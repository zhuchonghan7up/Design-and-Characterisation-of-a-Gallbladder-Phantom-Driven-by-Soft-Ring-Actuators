"""Exercise 3: read the default parameters and build the serial string, but never send it to hardware."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from protocol import DEFAULTS, run_command
from motion import sample, compensate, pressure_text


def main():
    values = list(DEFAULTS['P'])
    print('Parameters:',values)
    print('Command:',run_command('P',values,15))
    for elapsed in (0,500,1000,1500,2000):
        stage,targets = sample('P',values,elapsed)
        print(f'{elapsed:4} ms:',targets)
    target = 80
    print('Target PWM:',target)
    print('Actual PWM after correction:',compensate(target))
    print('Pressure estimated from the target PWM table:',pressure_text(target),'kPa')


if __name__=='__main__':main()
