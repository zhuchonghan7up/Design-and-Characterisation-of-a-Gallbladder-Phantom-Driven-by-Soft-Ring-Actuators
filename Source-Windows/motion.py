"""Lesson 5: pure functions evaluate the protocol; MotionTrace turns step commands into smooth illustrative motion.
This module does not depend on Qt and never touches the serial port. Units: time in ms, PWM as integers, motion level 0–1.
"""
import math
from collections import deque

RAW_PWM = [0, 70, 75, 80, 85, 90, 95, 100, 105, 110, 115, 120, 125, 130]
ACTUAL_MV = [0, 740, 820, 910, 1000, 1100, 1220, 1340, 1470, 1620, 1790, 1970, 2160, 2360]
# Combined user-approved table, 2026-11-10, shared by all four channels.
# Low range: Tube 4 trial; 40=9.50 assigned by user.
# High range: user-supplied readings. 45=11.25 and 55=17.00 are interpolated.
PRESSURE = [(0, 0), (5, 0), (10, 0.42), (15, 0.81), (20, 1.59), (25, 2.94), (30, 5.43), (35, 8.31), (40, 9.5), (45, 11.25), (50, 13), (55, 17), (60, 21), (65, 25), (70, 30), (75, 33), (80, 38), (85, 42), (90, 46), (95, 50), (100, 53), (105, 58), (110, 63), (115, 66), (120, 71)]
CALIBRATED_CHANNELS = {1, 2, 3, 4}


def compensate(target):
    """Same integer interpolation as the Mega; returns the actual output PWM, not a pressure."""
    if type(target) is not int or not 0 <= target <= 120:
        raise ValueError('Corrected target PWM must be 0–120.')
    for i in range(1, len(RAW_PWM)):
        if target * 5000 <= ACTUAL_MV[i] * 255:
            d = (ACTUAL_MV[i] - ACTUAL_MV[i-1]) * 255
            n = (RAW_PWM[i]-RAW_PWM[i-1]) * (target*5000-ACTUAL_MV[i-1]*255)
            return RAW_PWM[i-1] + (n+d//2)//d
    return 130


PRESSURE_MAX = PRESSURE[-1][1]   # kPa at the top of the table (PWM 120)


def pressure_value(target, channel=4):
    """Shared PWM → pressure estimate in kPa; None outside PWM 0–120."""
    if (channel not in CALIBRATED_CHANNELS or target is None or
            not math.isfinite(target) or not 0 <= target <= PRESSURE[-1][0]):
        return None
    for (x0, y0), (x1, y1) in zip(PRESSURE, PRESSURE[1:]):
        if target <= x1:
            return y0 + (target-x0)/(x1-x0)*(y1-y0)


def pressure_text(target, channel=4):
    """Shared PWM estimate, two decimals; no extrapolation beyond 0–120."""
    value = pressure_value(target, channel)
    return '—' if value is None else f'{value:.2f}'


def pwm_for_pressure(kpa):
    """Inverse of the shared table: nearest integer target PWM for a pressure in kPa.

    The table is monotonic, so each pressure has one PWM. Flat segments (PWM 0–5 = 0 kPa)
    are skipped, so 0 kPa returns PWM 0. Returns None outside 0–PRESSURE_MAX.
    """
    if kpa is None or not math.isfinite(kpa) or not 0 <= kpa <= PRESSURE_MAX:
        return None
    if kpa == 0:
        return 0
    for (x0, y0), (x1, y1) in zip(PRESSURE, PRESSURE[1:]):
        if y1 > y0 and kpa <= y1:
            return math.floor(x0 + (kpa-y0)/(y1-y0)*(x1-x0) + 0.5)
    return PRESSURE[-1][0]


def sample(mode, v, elapsed):
    """Given the mode, parameters and elapsed time, return (phase, target PWM of the four tubes). Same as the earlier version."""
    if mode == 'I':
        return 0, [0]*4
    if mode == 'P':
        t = elapsed % v[2]
        return 0, [v[0] if (t+v[2]-s) % v[2] < v[1] else 0 for s in v[3:]]
    if mode == 'N':
        return 0, [v[j] if v[0] & (1 << i) and elapsed % (v[j+1]+v[j+2]) < v[j+1]
                   else 0 for i, j in enumerate((1,4,7,10))]
    if mode == 'S' and v[0] == v[1] == v[2]:
        # Fixed level: on for the step duration, off for the off interval, repeat.
        off = elapsed % (v[4]+v[5]) >= v[4]
        return int(off), [0 if off else v[2]]*4
    if mode == 'S':
        slot = v[4]+v[5]
        ticks = int(elapsed//slot)
        level, direction, k, seen = v[0], 1, 0, {}
        while k < ticks:
            key = (level, direction)
            if key in seen:
                skip = ((ticks-k)//(k-seen[key]))*(k-seen[key])
                if skip:
                    k += skip
                    continue
            else:
                seen[key] = k
            level += direction*v[3]
            if level >= v[2]:
                level, direction = v[2], -1
            elif level <= v[1]:
                level, direction = v[1], 1
            k += 1
        off = elapsed % slot >= v[4]
        return int(off), [0 if off else level]*4
    rounds = math.ceil((v[1]-v[0])/v[2])+1
    ramp = rounds*4*v[3]
    t = elapsed % (ramp+v[4]+v[5])
    if t >= ramp+v[4]:
        return 2, [0]*4
    if t >= ramp:
        return 1, [v[1]]*4
    tick = int(t//v[3])
    step, channel = divmod(tick, 4)
    return 0, [min(v[1], v[0]+step*v[2]) if i <= channel else
               (0 if step == 0 else min(v[1], v[0]+(step-1)*v[2])) for i in range(4)]


class MotionTrace:
    """Shared by the model and the chart, so they cannot drift apart."""
    inflate95_ms = 1500
    release95_ms = 2000

    def __init__(self):
        self.clear()

    def clear(self):
        self.mode, self.preview = 'I', False
        self.elapsed = self.status_elapsed = self.at = 0.0
        self.targets = [0]*4
        self.levels = [0.0]*4
        self.points = deque(maxlen=3000)

    def advance(self, elapsed):
        dt = max(0, elapsed-self.elapsed)
        if self.mode != 'I':
            for i, level in enumerate(self.levels):
                desired = min(1, max(0, self.targets[i]/120))
                settle = self.inflate95_ms if desired > level else self.release95_ms
                value = desired+(level-desired)*math.exp(-math.log(20)*dt/settle)
                self.levels[i] = 0 if desired == 0 and value < .0001 else value
        self.elapsed = max(self.elapsed, elapsed)

    def accept(self, mode, elapsed, targets, preview, now):
        if mode == 'I':
            self.clear()
            return
        if mode != self.mode or preview != self.preview or elapsed < self.status_elapsed:
            self.clear()
            self.mode, self.preview, self.elapsed = mode, preview, elapsed
        self.advance(elapsed)
        self.targets, self.status_elapsed, self.at = list(targets), elapsed, now
        self.record()

    def record(self):
        if not self.points or self.points[-1][0] < self.elapsed:
            self.points.append((self.elapsed, tuple(self.levels)))
        while self.points and self.points[0][0] < self.elapsed-30000:
            self.points.popleft()

    def snapshot(self, now):
        if self.mode != 'I':
            # When hardware data stops, extrapolate for at most 250 ms so the animation does not pretend that state is still arriving.
            self.advance(self.status_elapsed+min(max(0, now-self.at), 50 if self.preview else 250))
            self.record()
        return tuple(self.levels)
