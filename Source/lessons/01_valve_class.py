"""Exercise 1: classes, objects, attributes, methods and self. No hardware is connected."""
class Valve:
    def __init__(self, name):
        self.name = name
        self.pwm = 0

    def set_pwm(self, value):
        if not 0 <= value <= 120:
            raise ValueError('PWM in this exercise must be 0–120')
        self.pwm = value

    def stop(self):
        self.pwm = 0


def main():
    valve1 = Valve('Tube 1')
    valve2 = Valve('Tube 2')
    print('After creation:', valve1.name, valve1.pwm)
    valve1.set_pwm(80)
    valve2.set_pwm(60)
    print('After change:', valve1.pwm, valve2.pwm)
    valve1.stop()
    print('Only the first tube stopped:', valve1.pwm, valve2.pwm)


if __name__ == '__main__':
    main()
