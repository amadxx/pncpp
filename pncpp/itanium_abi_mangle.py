"""
Utility classes for C++ name mangling (Itanium C++ ABI)

https://mentorembedded.github.io/cxx-abi/abi.html

"""

__author__ = "Dmitry Pavliuk"
__copyright__ = "Copyright 2016, Dmitry Pavliuk"
__credits__ = ["Dmitry Pavliuk"]
__license__ = "MIT"
__maintainer__ = "Dmitry Pavliuk"
__email__ = "dmitry.pavluk@gmail.com"
__status__ = "Development"


class Substitutions(object):
    """
    Components already written into one mangled name.

    The ABI replaces a repeated component with S_, S0_, S1_, ... (base 36),
    numbered in the order in which the components were completed.
    """

    DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def __init__(self):
        self._ids = {}

    def find(self, key):
        """Return the abbreviation for a component, or None if it is new"""
        idx = self._ids.get(key)
        if idx is None:
            return None
        if idx == 0:
            return "S_"
        idx -= 1
        seq = self.DIGITS[idx % 36]
        while idx >= 36:
            idx //= 36
            seq = self.DIGITS[idx % 36] + seq
        return "S%s_" % seq

    def add(self, key):
        self._ids.setdefault(key, len(self._ids))


class Node(object):
    """
    Part of a mangled name.

    key() identifies the entity regardless of abbreviations, encode() writes it
    using (and updating) the substitutions of the name being generated.
    """

    def key(self):
        raise NotImplementedError()

    def encode(self, subs):
        raise NotImplementedError()

    def __str__(self):
        return self.encode(Substitutions())


class SourceName(Node):

    def __init__(self, name):
        self.name = name

    def key(self):
        return "name", self.name

    def encode(self, subs):
        return "%d%s" % (len(self.name), self.name)


class Name(Node):
    """Possibly nested name: namespaces, classes and template arguments"""

    def __init__(self, *parts):
        self.parts = [SourceName(x) if isinstance(x, str) else x for x in parts]

    def is_nested(self):
        return len([x for x in self.parts if not isinstance(x, Template)]) > 1

    def key(self):
        return self._prefix_key(self.parts)

    @staticmethod
    def _prefix_key(parts):
        return ("prefix",) + tuple(x.key() for x in parts)

    def _encode_prefix(self, parts, subs):
        if not parts:
            return ""
        key = self._prefix_key(parts)
        found = subs.find(key)
        if found:
            return found
        result = self._encode_prefix(parts[:-1], subs) + parts[-1].encode(subs)
        subs.add(key)
        return result

    def encode(self, subs):
        """Encode as the name of a type"""
        found = subs.find(self.key())
        if found:
            return found
        return ["%s", "N%sE"][self.is_nested()] % self._encode_prefix(self.parts, subs)

    def encode_function(self, subs, const=False):
        """Encode as the name of a function, which is never abbreviated itself"""
        result = self._encode_prefix(self.parts[:-1], subs) + self.parts[-1].encode(subs)
        if self.is_nested():
            return "N%s%sE" % (["", "K"][const], result)
        return result


class Ref:

    BY_VALUE = 0
    BY_POINTER = 1
    BY_REFERENCE = 2

    mflags = ["", "P", "R"]


class BType(Node):
    def __init__(self, short_typename):
        self.short_typename = short_typename

    def key(self):
        return "builtin", self.short_typename

    def encode(self, subs):
        return self.short_typename


class TemplateArg(Node):

    def __init__(self, idx):
        self.idx = idx

    def key(self):
        return "template_arg", self.idx

    def encode(self, subs):
        found = subs.find(self.key())
        if found:
            return found
        subs.add(self.key())
        if (self.idx == 0):
            return "T_"
        else:
            return "T%d_" % (self.idx - 1)


class VTable(object):

    def __init__(self, name):
        self.name = name

    def __str__(self):
        return "_ZTV%s" % self.name


class Type(Node):
    """
    Value of type_obj, or a pointer/reference to it.

    const applies to the outermost level, as in C++ read from right to left:
    m_char.const().ptr() is "const char*", m_char.ptr().const() is "char* const".
    """

    def __init__(self, type_obj, reference_type = 0, const = False):
        self.type_obj = type_obj
        self._const = const
        self._reference_type = reference_type

    def ptr(self):
        return Type(self, Ref.BY_POINTER)

    def ref(self):
        return Type(self, Ref.BY_REFERENCE)

    def const(self):
        if self._reference_type == Ref.BY_REFERENCE:
            return self  # references can't be const
        return Type(self.type_obj, self._reference_type, True)

    def non_const(self):
        return Type(self.type_obj, self._reference_type, False)

    def deref(self):
        if self.is_ref():
            return self.type_obj
        else:
            raise ValueError("Can't dereference non-reference type")

    def is_ref(self):
        return self._reference_type > 0

    def is_const(self):
        return self._const

    def key(self):
        if self._const:
            return "K", self.non_const().key()
        if self.is_ref():
            return Ref.mflags[self._reference_type], self.type_obj.key()
        return self.type_obj.key()

    def encode(self, subs):
        if self._const:
            flag, inner = "K", self.non_const()
        elif self.is_ref():
            flag, inner = Ref.mflags[self._reference_type], self.type_obj
        else:
            return self.type_obj.encode(subs)

        found = subs.find(self.key())
        if found:
            return found
        result = flag + inner.encode(subs)
        subs.add(self.key())
        return result


def mkstype(c):
    return Type(BType(c))


def t_arg(idx, reference_type = 0, const = False):
    result = Type(TemplateArg(idx), Ref.BY_VALUE, const)
    return [result, result.ptr(), result.ref()][reference_type]


def s_arg(idx):
        if (idx == 0):
            return  mkstype("S_")
        else:
            return mkstype("S%d_" % (idx - 1))

# <builtin-type> ::= v	# void
# 	 ::= w	# wchar_t
# 	 ::= b	# bool
# 	 ::= c	# char
# 	 ::= a	# signed char
# 	 ::= h	# unsigned char
# 	 ::= s	# short
# 	 ::= t	# unsigned short
# 	 ::= i	# int
# 	 ::= j	# unsigned int
# 	 ::= l	# long
# 	 ::= m	# unsigned long
# 	 ::= x	# long long, __int64
# 	 ::= y	# unsigned long long, __int64
# 	 ::= n	# __int128
# 	 ::= o	# unsigned __int128
# 	 ::= f	# float
# 	 ::= d	# double
# 	 ::= e	# long double, __float80
# 	 ::= g	# __float128
# 	 ::= z	# ellipsis
# 	 ::= Dd # IEEE 754r decimal floating point (64 bits)
# 	 ::= De # IEEE 754r decimal floating point (128 bits)
# 	 ::= Df # IEEE 754r decimal floating point (32 bits)
# 	 ::= Dh # IEEE 754r half-precision floating point (16 bits)
# 	 ::= Di # char32_t
# 	 ::= Ds # char16_t
# 	 ::= Da # auto
# 	 ::= Dc # decltype(auto)
# 	 ::= Dn # std::nullptr_t (i.e., decltype(nullptr))
# 	 ::= u <source-name>	# vendor extended type

m_void = mkstype("v")
m_bool = mkstype("b")
m_wchar_t = mkstype("w")
m_char = mkstype("c")
m_signed_char = mkstype("a")
m_unsigned_char = mkstype("h")
m_short = mkstype("s")
m_unsigned_short = mkstype("t")
m_int = mkstype("i")
m_unsigned_int = mkstype("j")
m_long = mkstype("l")
m_unsigned_long = mkstype("m")
m_long_long = mkstype("x")
m_unsigned_long_long = mkstype("y")
m__int128 = mkstype("n")
m_unsigned__int128 = mkstype("o")
m_float = mkstype("f")
m_double = mkstype("d")
m_long_double = mkstype("e")


class Template(Node):
    def __init__(self, *types):
        self.types = types

    def key(self):
        return ("template",) + tuple(t.key() for t in self.types)

    def encode(self, subs):
        return "I%sE" % "".join([t.encode(subs) for t in self.types])


class Args(object):

    def __init__(self, *args):
        self.args = args

    def encode(self, subs):
        # functions with no arguments always have void in mangled name
        # const of the argument itself is not a part of the signature
        return "".join([t.non_const().encode(subs) for t in self.args or (m_void,)])

    def __str__(self):
        return self.encode(Substitutions())


class FnSig(object):
    def __init__(self, name, args, const=False):
        self.name = name
        self.args = args
        self._const = const

    def const(self):
        """Signature of the const member function"""
        return FnSig(self.name, self.args, True)

    def __str__(self):
        subs = Substitutions()
        name = self.name.encode_function(subs, self._const)
        return "_Z%s%s" % (name, self.args.encode(subs))


class TypeSig(object):
    def __init__(self, name):
        self.name = name

    def __str__(self):
        return "_Z%s" % (self.name)

    def method(self, name, *args):
        parts = self.name.parts + [name]
        return FnSig(Name(*parts), Args(*args))

    def struct(self, name):
        args = self.name.parts + [name]
        return TypeSig(Name(*args))

    def constructor(self, idx, *args):
        return self.method(Constructor(idx), *args)

    def destructor(self, idx):
        return self.method(Destructor(idx), m_void)

    def template(self, *types):
        return TemplateProxy(self.name.parts, types)

    def type(self):
        return Type(self.name, Ref.BY_VALUE)

    def ptr_type(self, const = False):
        return Type(self.name, Ref.BY_VALUE, const).ptr()

    def ref_type(self, const = False):
        return Type(self.name, Ref.BY_VALUE, const).ref()

    def vtable(self):
        return VTable(self.name)


def struct(name):
    return TypeSig(Name(name))


def method(name, *args):
    return FnSig(Name(name), Args(*args))


def template(*types):
    return TemplateProxy([], types)


class TemplateProxy(object):
    def __init__(self, parent_ns, types):
        self.template = Template(*types)
        self.parent_ns = parent_ns

    def struct(self, name):
        ns_parts = self.parent_ns + [name, self.template]
        name = Name(*ns_parts)
        return TypeSig(name)

    def method(self, name, *args):
        ns_parts = self.parent_ns + [name, self.template]
        name_ = Name(*ns_parts)
        args = Args(*args)
        return FnSig(name_, args)

    def constructor(self, idx, *args):
        return self.method(Constructor(idx), *args)

    def destructor(self, idx, *args):
        return self.method(Destructor(idx), *args)


class Constructor(Node):

    def __init__(self, idx):
        self.idx = idx

    def key(self):
        return "constructor", self.idx

    def encode(self, subs):
        return "C%d" % self.idx


class Destructor(Node):
    def __init__(self, idx):
        self.idx = idx

    def key(self):
        return "destructor", self.idx

    def encode(self, subs):
        return "D%d" % self.idx
