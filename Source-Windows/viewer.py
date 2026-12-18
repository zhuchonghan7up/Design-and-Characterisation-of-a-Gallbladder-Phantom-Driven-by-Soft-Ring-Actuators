"""Lesson 9: native Qt 3D view using the OpenGL 2.1 fixed-function pipeline."""
import math
import numpy as np
from PySide6.QtCore import QCoreApplication, Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLVersionProfile, QOpenGLVersionFunctionsFactory
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QApplication
from i18n import tr
from model_data import rotation
from native_gl import NativeGL
from motion import pressure_text
from theme import COLORS, font


def surface_format():
    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.OpenGL)
    fmt.setVersion(2,1)
    fmt.setProfile(QSurfaceFormat.NoProfile)
    fmt.setDepthBufferSize(24)
    # Keep the full renderer on Mesa while avoiding multisample overhead in software.
    fmt.setSamples(0 if QCoreApplication.testAttribute(Qt.AA_UseSoftwareOpenGL) else 4)
    return fmt


def probe_native_gl():
    """Exercise the viewer in an isolated process before the main app selects a backend."""
    from types import SimpleNamespace

    class ProbeView(ModelView):
        def draw_labels(self, painter):
            pass

        def draw_axes(self, painter):
            pass

    positions = np.array([[-1, -1, 0], [1, -1, 0], [0, 1, 0]], dtype=np.float32)
    normals = np.array([[0, 0, 1]] * 3, dtype=np.float32)
    face = SimpleNamespace(channel=None, color=(.8, .25, .2, 1), current=positions,
                           normals=normals, indices=np.array([0, 1, 2], dtype=np.uint32))
    view = ProbeView(SimpleNamespace(parts=[face]))
    view.setAttribute(Qt.WA_DontShowOnScreen)
    view.resize(420, 350)
    try:
        view.show()
        QApplication.processEvents()
        if not view.isValid() or view.gl is None or view.render_error:
            return False
        frame = view.grabFramebuffer()
        if frame.isNull() or view.render_error:
            return False
        center = frame.pixelColor(frame.width() // 2, frame.height() // 2)
        return center.red() - center.green() > 40
    finally:
        view.close()


class ModelView(QOpenGLWidget):
    labels_changed = Signal(object)
    selected_part = Signal(str)

    def __init__(self, assembly, parent=None):
        super().__init__(parent)
        self.setFormat(surface_format())
        self.setMinimumSize(420,350)
        self.assembly = assembly
        self.yaw, self.pitch, self.zoom = 0.,0.,1.
        self.pan = np.zeros(2)
        self.targets = [None]*4
        self.labels = [None]*4
        self.cards = []
        self.axes = []
        self.last = None
        self.drag_label = None
        self.selected = None
        self.gl = None
        self.render_error = ''
        self.setToolTip('Left drag: rotate · Right drag: pan · Wheel: zoom · Double-click: reset')

    def initializeGL(self):
        self.gl = None
        self.render_error = ''
        try:
            context = self.context()
            profile = QOpenGLVersionProfile()
            profile.setVersion(2,1)
            functions = QOpenGLVersionFunctionsFactory.get(profile,context)
            if functions is None or not functions.initializeOpenGLFunctions():
                raise RuntimeError('OpenGL 2.1 compatibility functions are unavailable.')
            self.gl = NativeGL(functions, get_proc_address=context.getProcAddress)
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError) as error:
            self.render_error = f'OpenGL initialization failed: {error}'

    def set_view(self, name):
        self.yaw, self.pitch = {'Default':(0,0),'Front':(0,0),'Side':(90,0),'Top':(0,90),
                               '+X':(90,0),'-X':(-90,0),'+Y':(0,90),'-Y':(0,-90),
                               '+Z':(0,0),'-Z':(180,0)}[name]
        self.zoom, self.pan = 1.,np.zeros(2)
        self.update()

    def orbit(self, yaw, pitch):
        self.yaw += yaw
        self.pitch = max(-90,min(90,self.pitch+pitch))
        self.update()

    def reset_labels(self):
        self.labels = [None]*4
        self.labels_changed.emit(self.labels)
        self.update()

    def view_matrix(self):
        r = rotation(0,self.pitch) @ rotation(1,self.yaw)
        view = np.eye(4,dtype=np.float32)
        view[:3,:3] = r
        view[:2,3] = self.pan
        view[2,3] = -self.distance()
        return view

    def distance(self):
        aspect = max(.2,self.width()/max(1,self.height()))
        return max(3.7, 3.6/aspect)*self.zoom

    def projection(self):
        f = 1/math.tan(math.radians(32)/2)
        aspect = self.width()/max(1,self.height())
        near, far = .01,100.
        return np.array([[f/aspect,0,0,0],[0,f,0,0],
                         [0,0,(far+near)/(near-far),2*far*near/(near-far)],
                         [0,0,-1,0]],dtype=np.float32)

    def project(self, points):
        p = np.column_stack((points,np.ones(len(points))))
        clip = p @ (self.projection() @ self.view_matrix()).T
        ndc = clip[:,:3]/np.maximum(clip[:,3,None],1e-6)
        return np.column_stack(((ndc[:,0]+1)*self.width()/2,(1-ndc[:,1])*self.height()/2,ndc[:,2]))

    def paintGL(self):
        painter = QPainter(self)
        painter.beginNativePainting()
        if self.gl and not self.render_error:
            try:
                self.draw_scene()
            except Exception as error:
                self.render_error = f'3D renderer v1.0.2: {error}'
        painter.endNativePainting()
        painter.setRenderHint(QPainter.Antialiasing)
        if self.render_error:
            painter.fillRect(self.rect(),QColor('#f2f3f4'))
            painter.setPen(QColor('#a04444'))
            painter.drawText(self.rect().adjusted(20,20,-20,-20),Qt.AlignCenter|Qt.TextWordWrap,self.render_error)
        else:
            self.draw_labels(painter)
            self.draw_axes(painter)
        painter.end()

    def draw_scene(self):
        gl = self.gl
        gl.glViewport(0,0,int(self.width()*self.devicePixelRatioF()),int(self.height()*self.devicePixelRatioF()))
        gl.glUseProgram(0)
        gl.glDisable(0x0C11)  # SCISSOR_TEST
        gl.glDisable(0x0DE1)  # TEXTURE_2D
        gl.glDepthMask(True)
        gl.glColorMask(True,True,True,True)
        gl.glClearColor(.949,.953,.957,1)
        gl.glClear(0x4000|0x0100)  # COLOR_BUFFER_BIT | DEPTH_BUFFER_BIT
        gl.glEnable(0x0B71)  # DEPTH_TEST
        gl.glDisable(0x0BE2)  # BLEND
        gl.glDisable(0x0B44)  # CULL_FACE: draw both faces
        gl.glEnable(0x0BA1)  # NORMALIZE
        gl.glMatrixMode(0x1701)
        gl.glLoadMatrixf(self.projection().T.ravel().tolist())
        gl.glMatrixMode(0x1700)
        gl.glLoadMatrixf(self.view_matrix().T.ravel().tolist())
        gl.glEnable(0x0B50)  # LIGHTING
        gl.glEnable(0x4000)  # LIGHT0
        gl.glLightfv(0x4000,0x1203,[2.0,4.0,5.0,0.0])
        gl.glLightfv(0x4000,0x1201,[.85,.85,.85,1.0])
        gl.glLightModelfv(0x0B53,[.35,.35,.38,1.0])
        gl.glLightModeli(0x0B52,1)  # TWO_SIDE
        gl.glEnable(0x0B57)  # COLOR_MATERIAL
        gl.glColorMaterial(0x0408,0x1602)
        gl.glEnableClientState(0x8074)  # VERTEX_ARRAY
        gl.glEnableClientState(0x8075)  # NORMAL_ARRAY
        gl.glBindBuffer(0x8892,0)
        gl.glBindBuffer(0x8893,0)
        for index, part in enumerate(self.assembly.parts):
            color = part.color[:3]
            if part.channel is not None and (self.targets[part.channel] or 0)>0:
                c = QColor(COLORS[part.channel])
                gain = .8+.2*self.targets[part.channel]/255
                color = (c.redF()*gain,c.greenF()*gain,c.blueF()*gain)
            if self.selected == index:
                color = (.35,.65,.65)
            gl.glColor4f(*color,1.)
            gl.glVertexPointer(3,0x1406,0,int(part.current.ctypes.data))
            gl.glNormalPointer(0x1406,0,int(part.normals.ctypes.data))
            gl.glDrawElements(0x0004,len(part.indices),0x1405,int(part.indices.ctypes.data))
        gl.glDisableClientState(0x8074)
        gl.glDisableClientState(0x8075)
        gl.glDisable(0x0B50)
        gl.glDisable(0x0B57)
        gl.glDisable(0x0B71)

    def draw_labels(self, painter):
        anchors = self.project(self.assembly.current_anchors())
        self.cards = []
        w,h = 124,64
        for i,p in enumerate(anchors):
            x = 10 if i<2 else self.width()-w-10
            y = self.height()*.25+(i%2)*(h+26)
            if self.labels[i] is not None:
                x,y = self.labels[i][0]*max(1,self.width()-w),self.labels[i][1]*max(1,self.height()-h)
            rect = QRectF(max(0,min(self.width()-w,x)),max(0,min(self.height()-h,y)),w,h)
            self.cards.append(rect)
            c = QColor(COLORS[i])
            painter.setPen(QPen(c,1))
            painter.drawLine(rect.center(),QPointF(float(p[0]),float(p[1])))
            painter.setBrush(QColor(255,255,255,235))
            painter.drawRoundedRect(rect,5,5)
            painter.setFont(font(10))
            painter.drawText(rect.adjusted(9,5,-4,-4),Qt.AlignTop,f'● Tube {i+1}')
            painter.setFont(font(15))
            painter.drawText(QPointF(rect.x()+9,rect.y()+36),pressure_text(self.targets[i])+tr(' kPa est.'))
            painter.setFont(font(9))
            painter.setPen(QColor('#85868d'))
            pwm = '—' if self.targets[i] is None else self.targets[i]
            painter.drawText(QPointF(rect.x()+9,rect.y()+54),tr(f'PWM {pwm} · estimate'))
        painter.setPen(QColor('#85868d'))
        painter.drawText(12,self.height()-12,tr('Drag to rotate · Scroll to zoom · Right-drag to pan'))

    def draw_axes(self, painter):
        r = self.view_matrix()[:3,:3]
        origin = QPointF(48,48)
        self.axes = []
        for i,(name,color) in enumerate(zip('XYZ',['#bb6669','#679172','#668bbe'])):
            for sign in (-1,1):
                v = r[:,i]*sign
                p = origin+QPointF(float(v[0]*29),float(-v[1]*29))
                painter.setPen(QPen(QColor(color),1.5))
                painter.drawLine(origin,p)
                painter.setBrush(QColor(color) if sign>0 else QColor('#eeeeef'))
                painter.drawEllipse(p,8,8)
                painter.setPen(QColor('white') if sign>0 else QColor(color))
                painter.drawText(QRectF(p.x()-8,p.y()-8,16,16),Qt.AlignCenter,name if sign>0 else '−')
                self.axes.append((p,('+' if sign>0 else '-')+name))

    def mousePressEvent(self, event):
        self.last = event.position()
        self.down = event.position()
        if event.button()==Qt.LeftButton:
            for p,name in self.axes:
                if (p-event.position()).manhattanLength()<13:
                    self.set_view(name)
                    self.last = None
                    return
            for i,rect in enumerate(self.cards):
                if rect.contains(event.position()):
                    self.drag_label = i
                    self.label_offset = event.position()-rect.topLeft()
                    return

    def mouseMoveEvent(self, event):
        if self.last is None:
            return
        delta = event.position()-self.last
        self.last = event.position()
        if self.drag_label is not None:
            p = event.position()-self.label_offset
            self.labels[self.drag_label] = [max(0,min(1,p.x()/max(1,self.width()-124))),
                                           max(0,min(1,p.y()/max(1,self.height()-64)))]
        elif event.buttons() & Qt.RightButton:
            scale = self.distance()*.55/max(1,self.height())
            self.pan += [delta.x()*scale,-delta.y()*scale]
        elif event.buttons() & Qt.LeftButton:
            self.yaw += delta.x()*.4
            self.pitch = max(-90,min(90,self.pitch+delta.y()*.4))
        self.update()

    def mouseReleaseEvent(self, event):
        if self.drag_label is not None:
            self.labels_changed.emit(self.labels)
        elif self.last is not None and event.button()==Qt.LeftButton and (event.position()-self.down).manhattanLength()<5:
            self.pick(event.position())
        self.drag_label, self.last = None,None

    def pick(self, pos):
        """Unproject the click into a ray, intersect it with every triangle and pick the nearest part."""
        x,y = 2*pos.x()/self.width()-1,1-2*pos.y()/self.height()
        inv = np.linalg.inv(self.projection() @ self.view_matrix())
        a,b = inv @ [x,y,-1,1],inv @ [x,y,1,1]
        origin = a[:3]/a[3]
        direction = b[:3]/b[3]-origin
        direction /= np.linalg.norm(direction)
        best, self.selected = float('inf'),None
        for index,part in enumerate(self.assembly.parts):
            triangles = part.current[part.indices.reshape(-1,3)]
            e1,e2 = triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]
            h = np.cross(np.broadcast_to(direction,e2.shape),e2)
            det = np.einsum('ij,ij->i',e1,h)
            valid = abs(det)>1e-9
            f = np.divide(1,det,out=np.zeros_like(det),where=valid)
            s = origin-triangles[:,0]
            u = f*np.einsum('ij,ij->i',s,h)
            q = np.cross(s,e1)
            v = f*(q @ direction)
            t = f*np.einsum('ij,ij->i',e2,q)
            valid &= (u>=0)&(v>=0)&(u+v<=1)&(t>0)
            if np.any(valid) and float(t[valid].min())<best:
                best,self.selected = float(t[valid].min()),index
        if self.selected is None:
            self.selected_part.emit('Drag to rotate · Scroll to zoom')
        else:
            p = self.assembly.parts[self.selected]
            self.selected_part.emit(f'Selected: {p.name}'+('' if p.channel is None else f' · Tube {p.channel+1} · D{(5,6,7,8)[p.channel]}'))
        self.update()

    def mouseDoubleClickEvent(self,event):
        for i,rect in enumerate(self.cards):
            if rect.contains(event.position()):
                self.labels[i] = None
                self.labels_changed.emit(self.labels)
                self.update()
                return
        self.set_view('Default')

    def wheelEvent(self,event):
        self.zoom = max(.35,min(5.,self.zoom*math.exp(-event.angleDelta().y()/1200)))
        self.update()
        event.accept()
