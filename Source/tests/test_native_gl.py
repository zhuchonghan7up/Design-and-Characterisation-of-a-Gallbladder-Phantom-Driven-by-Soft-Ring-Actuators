"""Check buffer contents and 64-bit pointers through real ctypes C-ABI callbacks, not just by reading the source."""
import ctypes as C
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_gl import NativeGL, system_gl


class NativeGLTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        fp=C.POINTER(C.c_float)
        def record(name, signature, collect):
            return C.CFUNCTYPE(None, *signature)(lambda *args:self.calls.append((name,collect(args))))
        self.library=SimpleNamespace(
            glLightfv=record('light',[C.c_uint,C.c_uint,fp],lambda a:(a[0],a[1],list(a[2][:4]))),
            glLightModelfv=record('ambient',[C.c_uint,fp],lambda a:list(a[1][:4])),
            glLoadMatrixf=record('matrix',[fp],lambda a:list(a[0][:16])),
            glVertexPointer=record('vertex',[C.c_int,C.c_uint,C.c_int,C.c_void_p],lambda a:a),
            glNormalPointer=record('normal',[C.c_uint,C.c_int,C.c_void_p],lambda a:a),
            glDrawElements=record('draw',[C.c_uint,C.c_int,C.c_uint,C.c_void_p],lambda a:a))
        self.qt=SimpleNamespace(glEnable=lambda value:self.calls.append(('enable',value)))
        self.gl=NativeGL(self.qt,self.library)

    def test_vector_conversion_across_c_boundary(self):
        self.gl.glLightfv(0x4000,0x1203,[2,4,5,0])
        self.gl.glLightModelfv(0x0B53,[.35,.35,.38,1])
        self.assertEqual(self.calls[0],('light',(0x4000,0x1203,[2.,4.,5.,0.])))
        np.testing.assert_allclose(self.calls[1][1],[.35,.35,.38,1.],rtol=1e-6)

    def test_matrices_and_pointer_width(self):
        values=np.arange(16,dtype=np.float32)
        self.gl.glLoadMatrixf(values)
        self.gl.glVertexPointer(3,0x1406,0,values.ctypes.data)
        self.gl.glNormalPointer(0x1406,0,values.ctypes.data)
        indices=np.array([0,1,2],dtype=np.uint32)
        self.gl.glDrawElements(4,3,0x1405,indices.ctypes.data)
        self.assertEqual(self.calls[0][1],list(range(16)))
        self.assertEqual(self.calls[1][1][-1],values.ctypes.data)
        self.assertEqual(self.calls[2][1][-1],values.ctypes.data)
        self.assertEqual(self.calls[3][1][-1],indices.ctypes.data)

    def test_reject_bad_buffers_before_call(self):
        for values in ([1,2,3],[1,2,3,float('nan')],[1,2,3,float('inf')]):
            with self.assertRaises(ValueError):self.gl.glLightfv(0x4000,0x1203,values)
        with self.assertRaises(ValueError):self.gl.glLoadMatrixf([1]*15)
        self.assertEqual(self.calls,[])

    def test_scalar_calls_keep_qt_delegate(self):
        self.gl.glEnable(0x0B71)
        self.assertEqual(self.calls,[('enable',0x0B71)])

    def test_complete_model_frame_uses_native_pointer_calls(self):
        from model_data import Assembly
        from viewer import ModelView
        class Scalars:
            def __getattr__(self,name):
                return lambda *args: None
        self.gl.qt=Scalars()
        assembly=Assembly(Path(__file__).resolve().parents[1]/'assets/GallbladderDT.glb')
        assembly.deform('P',[.5,.2,.1,.6])
        frame=SimpleNamespace(gl=self.gl,assembly=assembly,targets=[80,0,0,80],selected=None,
                              width=lambda:650,height=lambda:430,devicePixelRatioF=lambda:1.,
                              yaw=0,pitch=0,zoom=1.,pan=np.zeros(2))
        frame.distance=lambda:ModelView.distance(frame)
        frame.projection=lambda:ModelView.projection(frame)
        frame.view_matrix=lambda:ModelView.view_matrix(frame)
        ModelView.draw_scene(frame)
        draws=[values for name,values in self.calls if name=='draw']
        self.assertEqual(len(draws),169)
        self.assertEqual(sum(values[1] for values in draws),475668*3)
        vertices=[values[-1] for name,values in self.calls if name=='vertex']
        self.assertEqual(vertices,[p.current.ctypes.data for p in assembly.parts])

    @unittest.skipUnless(sys.platform in ('darwin','win32'),'Mac OpenGL.framework / Windows opengl32.dll')
    def test_system_library_exports_all_required_functions(self):
        gl=NativeGL(self.qt,system_gl())
        self.assertEqual(len(gl.functions),6)


if __name__=='__main__':unittest.main()
