from pncpp import *
import ctypes
import os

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

if __name__ == '__main__':
    lib_ext = ".dll" if os.name == "nt" else ".so"
    lib_dir = os.path.dirname(os.path.abspath(__file__))
    hw_lib = ctypes.CDLL(os.path.join(lib_dir, "hw" + lib_ext))

    HelloWorld.link_with(hw_lib)

    x = HelloWorld(b"Hello, world!")
    print("text: %s" % x.text.decode(), flush=True)
    x.print_text(42)
    x.text = b"Other text from python"
    x.print_text(777)

    x.destroy()

