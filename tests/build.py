"""Compiles shared libraries for tests"""

import platform
import subprocess

if platform.system() == "Windows":
    LIB_EXT = ".dll"
    # Python doesn't search PATH for libstdc++ and other dependencies of dll
    LIB_FLAGS = ["-shared", "-static"]
elif platform.system() == "Linux":
    LIB_EXT = ".so"
    LIB_FLAGS = ["-shared", "-fPIC"]
else:
    raise Exception("Unsupported system: %s" % platform.system())


def build_lib(target, *sources):
    """Compile sources to target (path without extension), return path of the library"""
    lib_path = target + LIB_EXT
    subprocess.check_call(["g++"] + LIB_FLAGS + ["-o", lib_path] + list(sources))
    return lib_path
