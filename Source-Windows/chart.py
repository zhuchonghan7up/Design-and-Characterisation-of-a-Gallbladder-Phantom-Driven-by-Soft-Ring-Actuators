"""Lesson 7: draw live curves with QPainter; no web page, no plotting library."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QPen, QColor, QPainterPath
from PySide6.QtWidgets import QWidget
from theme import CHART_COLORS, font


class Timeline(QWidget):
    def __init__(self, trace, parent=None):
        super().__init__(parent)
        self.trace = trace
        self.setMinimumHeight(190)

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(),QColor('#fafafb'))
        p.setFont(font(10))
        left,top,right,bottom = 42,18,self.width()-22,self.height()-30
        width,height = right-left,bottom-top
        start = max(0,self.trace.elapsed-10000)
        for v in (0,25,50,75,100):
            y = bottom-v/100*height
            p.setPen(QPen(QColor('#e1e2e8'),1))
            p.drawLine(QPointF(left,y),QPointF(right,y))
            p.setPen(QColor('#85868d'))
            p.drawText(QPointF(8,y+4),str(v))
        for j in range(6):
            x = left+j/5*width
            p.setPen(QPen(QColor('#e7e7ed'),1))
            p.drawLine(QPointF(x,top),QPointF(x,bottom))
            p.setPen(QColor('#85868d'))
            p.drawText(QRectF(x-22,bottom+6,44,20),Qt.AlignCenter,f'{(start+j*2000)/1000:.1f}')
        p.save()
        p.setClipRect(QRectF(left,top,width,height))
        points = list(self.trace.points)
        for channel,color in enumerate(CHART_COLORS):
            path = QPainterPath()
            for j,(t,levels) in enumerate(points):
                point = QPointF(left+(t-start)/10000*width,bottom-levels[channel]*height)
                path.lineTo(point) if j else path.moveTo(point)
            p.setPen(QPen(QColor(color),1.6))
            p.drawPath(path)
        if self.trace.mode!='I':
            x = left+(self.trace.elapsed-start)/10000*width
            p.setPen(QColor('#494c56'))
            p.drawLine(QPointF(x,top),QPointF(x,bottom))
        p.restore()
        p.end()
