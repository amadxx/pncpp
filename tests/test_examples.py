"""Compiles and runs every example, compares the output with sample_output.txt"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import pncpp
from build import build_lib

here = os.path.dirname(os.path.abspath(__file__))
examples = os.path.join(here, "..", "examples")


def normalize(text):
    """Remove differences which are not important: addresses and trailing spaces"""
    text = re.sub(r"0x[0-9a-fA-F]+", "ADDRESS", text)
    return [line.rstrip() for line in text.strip().splitlines()]


class ExamplesTest(unittest.TestCase):

    def check(self, directory, name):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, directory)
            shutil.copytree(os.path.join(examples, directory), path)
            build_lib(os.path.join(path, name), os.path.join(path, name + ".cpp"))

            # use the same pncpp as this test
            env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(pncpp.__file__))))
            proc = subprocess.run([sys.executable, os.path.join(path, name + ".py")], env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(os.path.join(path, "sample_output.txt")) as f:
                self.assertEqual(normalize(proc.stdout), normalize(f.read()))

    def test_hello_world(self):
        self.check("hello_world", "hw")

    def test_simple_overloading(self):
        self.check("simple_overloading", "mt")

    def test_bidirectional(self):
        self.check("bidirectional", "bidirectional")


if __name__ == '__main__':
    unittest.main()
