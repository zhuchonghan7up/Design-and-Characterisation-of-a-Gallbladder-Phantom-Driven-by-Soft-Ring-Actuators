"""Exercise 2: QApplication, a window, a layout and a button; offline, no hardware control."""
import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QPushButton


class PracticeWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('My first Python window')
        self.resize(400,250)
        self.pwm = 0
        layout = QVBoxLayout(self)
        self.readout = QLabel('PWM = 0')
        button = QPushButton('PWM + 10')
        button.clicked.connect(self.increase)
        layout.addWidget(self.readout)
        layout.addWidget(button)

    def increase(self):
        self.pwm = min(120,self.pwm+10)
        self.readout.setText(f'PWM = {self.pwm}')


def main():
    app = QApplication(sys.argv)
    window = PracticeWindow()
    window.show()
    return app.exec()


if __name__=='__main__':
    sys.exit(main())
