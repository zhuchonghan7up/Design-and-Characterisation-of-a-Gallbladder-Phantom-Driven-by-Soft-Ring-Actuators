"""Qt manages the window and context; array/pointer calls pass C data explicitly through the standard-library ctypes.

This avoids relying on PySide6's automatic conversion of Sequence[float] and void*.
No PyOpenGL or other extra package is needed. Drawing works only while the current thread has a GL context.
Resolve the entry points through Qt's active context so the calls use its chosen backend, including Mesa on Windows.
"""
import ctypes as C
from ctypes.util import find_library
import math
import sys


def system_gl():
    if sys.platform == 'darwin':
        return C.CDLL('/System/Library/Frameworks/OpenGL.framework/OpenGL')
    if sys.platform == 'win32':
        # WinDLL = stdcall (OpenGL's calling convention on 32-bit Windows; 64-bit has a single convention, so both are equivalent).
        # Used when no context resolver is provided, for example when testing the system exports.
        return C.WinDLL('opengl32.dll')
    name = find_library('GL')
    if not name:
        raise RuntimeError('System OpenGL library was not found.')
    return C.CDLL(name)


class NativeGL:
    """Keep Qt's scalar calls; give the six array/pointer calls full C function signatures."""
    def __init__(self, qt_functions, library=None, *, get_proc_address=None):
        self.qt = qt_functions
        self.library = library
        if self.library is None and get_proc_address is None:
            self.library = system_gl()
        float_pointer = C.POINTER(C.c_float)
        signatures = {
            'glLightfv': [C.c_uint, C.c_uint, float_pointer],
            'glLightModelfv': [C.c_uint, float_pointer],
            'glLoadMatrixf': [float_pointer],
            'glVertexPointer': [C.c_int, C.c_uint, C.c_int, C.c_void_p],
            'glNormalPointer': [C.c_uint, C.c_int, C.c_void_p],
            'glDrawElements': [C.c_uint, C.c_int, C.c_uint, C.c_void_p],
        }
        prototype = C.WINFUNCTYPE if sys.platform == 'win32' else C.CFUNCTYPE
        self.functions = {}
        for name, args in signatures.items():
            if get_proc_address is None:
                function = getattr(self.library, name)
                function.argtypes = args
                function.restype = None
            else:
                address = get_proc_address(name.encode('ascii'))
                if not address or address in (1, 2, 3, -1, C.c_void_p(-1).value):
                    raise RuntimeError(f'The OpenGL context does not provide {name}.')
                function = prototype(None, *args)(address)
            self.functions[name] = function

    def __getattr__(self, name):
        return getattr(self.qt, name)

    @staticmethod
    def floats(values, count):
        """Build a contiguous 32-bit GLfloat array that lives for the whole synchronous call."""
        values = tuple(float(value) for value in values)
        if len(values) != count or not all(math.isfinite(value) for value in values):
            raise ValueError(f'Expected {count} finite OpenGL float values.')
        return (C.c_float * count)(*values)

    def glLightfv(self, light, pname, values):
        # The renderer uses only position and diffuse colour, both four-component vectors.
        if pname not in (0x1203, 0x1201):
            raise ValueError('Only four-component position/diffuse light vectors are supported.')
        buffer = self.floats(values, 4)
        self.functions['glLightfv'](light, pname, buffer)

    def glLightModelfv(self, pname, values):
        if pname != 0x0B53:
            raise ValueError('Only the four-component ambient light model is supported.')
        buffer = self.floats(values, 4)
        self.functions['glLightModelfv'](pname, buffer)

    def glLoadMatrixf(self, values):
        buffer = self.floats(values, 16)
        self.functions['glLoadMatrixf'](buffer)

    def glVertexPointer(self, size, kind, stride, address):
        self.functions['glVertexPointer'](size, kind, stride, C.c_void_p(address))

    def glNormalPointer(self, kind, stride, address):
        self.functions['glNormalPointer'](kind, stride, C.c_void_p(address))

    def glDrawElements(self, mode, count, kind, address):
        self.functions['glDrawElements'](mode, count, kind, C.c_void_p(address))
