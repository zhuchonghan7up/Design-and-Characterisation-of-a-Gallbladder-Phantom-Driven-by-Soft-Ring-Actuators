"""Exercise 4: QTimer, time and a chart; no 3D model, no serial port."""
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton
from motion import MotionTrace, sample
from protocol import DEFAULTS
from chart import Timeline


class MotionWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Offline motion chart exercise')
        self.resize(700,300)
        self.trace = MotionTrace()
        self.start = time.monotonic()
        layout = QVBoxLayout(self)
        self.chart = Timeline(self.trace)
        layout.addWidget(self.chart)
        reset = QPushButton('Restart from 0 s')
        reset.clicked.connect(self.restart)
        layout.addWidget(reset)
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def restart(self):
        self.trace.clear()
        self.start = time.monotonic()

    def tick(self):
        now = time.monotonic()
        elapsed = (now-self.start)*1000
        _,targets = sample('P',DEFAULTS['P'],elapsed)
        self.trace.accept('P',elapsed,targets,True,now*1000)
        self.chart.update()


def main():
    app = QApplication(sys.argv)
    window = MotionWindow()
    window.show()
    return app.exec()


if __name__=='__main__':sys.exit(main())
