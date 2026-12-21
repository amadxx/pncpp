# pncpp

[![tests](https://github.com/amadxx/pncpp/actions/workflows/tests.yml/badge.svg)](https://github.com/amadxx/pncpp/actions/workflows/tests.yml)

Python native C++ library wrapper and name mangle tool

See [wiki](https://github.com/amadxx/pncpp/wiki) for more information.

## Overview 

pncpp allows to easily wrap C++ classes in shared libraries loaded by ctypes on Linux and Windows.

It calls methods directrly using ctypes, so nothing should be modified in library.

GCC style name mangling (Itanium C++ ABI) is used to generate function name signature, so only libraries compiled by gcc are supported.

Python 3 is required.

## Installation

```bash
# from sources
pip install git+https://github.com/amadxx/pncpp.git
```

## Wrapping a C++ class example

C++ code:
```cpp
#include <iostream>

using namespace std;

class HelloWorld
{
    public:
        const char* text;
        HelloWorld(const char* text);
        void print_text(int some_int);
        ~HelloWorld();
};

HelloWorld::HelloWorld(const char* text):text(text)
{
    cout<<"HelloWorld::HelloWorld("<<this<<")"<<endl;
}

void HelloWorld::print_text(int some_int)
{
    cout<<"print_text: "<<text<<endl;
    cout<<"some_int: "<<some_int<<endl;
}

HelloWorld::~HelloWorld()
{
    cout<<"HelloWorld::~HelloWorld("<<this<<")"<<endl;
}
```
Compile it to a shared library:
```bash
g++ -shared -fPIC -o hw.so hw.cpp     # Linux
g++ -shared -static -o hw.dll hw.cpp  # Windows (MinGW)
```
Python wrapper:
```python
from pncpp import *
import ctypes

@cxx_struct(virtual=0)
class HelloWorld(CXXStruct):

    _fields_ = [("text", ctypes.c_char_p)]

    def __init__(self, text):
        super(HelloWorld, self).__init__()
        self.construct(text)

    @cxx_constructor(t_char.const().ptr())
    def construct(self, text):
        pass

    @cxx_method(t_void, t_int)
    def print_text(self, some_int):
        pass

    @cxx_destructor()
    def destroy(self):
        pass
```
Usage:
```python
if __name__ == '__main__':

    hw_lib = ctypes.CDLL("./hw.so")  # or full path to 'hw.dll' on Windows

    HelloWorld.link_with(hw_lib)

    x = HelloWorld(b"Hello, world!")  # char* is bytes in Python 3
    x.print_text(42)
    x.text = b"Other text from python"
    x.print_text(777)

    x.destroy()
```
Output:
```
HelloWorld::HelloWorld(0x24f0090)
print_text: Hello, world!
some_int: 42
print_text: Other text from python
some_int: 777
HelloWorld::~HelloWorld(0x24f0090)
```

More examples are in the [examples](examples) directory. Compile the `.cpp` file next to the script in the same way before running it.

## Declaring methods

| C++ | Python |
|---|---|
| `int get() const;` | `@cxx_method(t_int, const=True)` |
| `static int add(int, int);` | `@cxx_method(t_int, t_int, t_int, static=True)` |
| `void foo(int); void foo(int*);` | `@cxx_method(t_void, t_int, name="foo")` and `@cxx_method(t_void, t_int.ptr(), name="foo")` |
| virtual method implemented in Python | `@cxx_method(t_void, override=True)`, see [bidirectional](examples/bidirectional) |

Type modifiers are applied from left to right:

| C++ | Python |
|---|---|
| `const char*` | `t_char.const().ptr()` |
| `char* const` | `t_char.ptr().const()` |
| `int**` | `t_int.ptr().ptr()` |
| `SomeClass&` | `SomeClass.ref()` |
| pointer to the class being defined | `Self.ptr()`, where `Self = SelfTypeProxy()` is an attribute of the class |

A method which is not found in the library causes a warning in `link_with()` and an `AttributeError` when called.

C++ destructors are not called automatically: call the method declared with `@cxx_destructor()` exactly once.

## Running tests

`g++` and binutils are required.

```bash
cd tests
PYTHONPATH=.. python3 -m unittest test test_mangle test_examples
```

The same tests run on GitHub Actions: Linux (x86-64, ARM64) and Windows (x86-64).
