"""Mega command format and parameter checks. No Qt dependency, so it can be studied and tested on its own."""

VERSION = '1.0'  # PC software version; written to the software_version column of the CSV

MAX_TARGET_PWM = 120  # highest target PWM the software accepts: about 71 kPa in the shared calibration table (firmware CAL_MAX_TARGET)

DEFAULTS = {
    'P': [77, 1000, 2000, 0, 500, 1000, 1500],
    'S': [40, 40, 77, 5, 500, 0],
    'G': [40, 77, 10, 200, 3000, 2000],
    'N': [1, 77, 1000, 1000, 77, 1000, 1000, 77, 1000, 1000, 77, 1000, 1000],
}


def validate(mode, values, mask=0):
    """Validate against the existing PUMP_UI_3 protocol; return a copy and leave the caller's list unchanged."""
    if (mode not in DEFAULTS or len(values) != len(DEFAULTS[mode])
            or any(type(x) is not int or not 0 <= x <= 600000 for x in values)):
        raise ValueError('Parameters must be integers between 0 and 600000.')
    if type(mask) is not int or not 0 <= mask <= 15:
        raise ValueError('Invalid correction channel mask.')
    v = values
    def duration(x, zero=False):
        return 10 <= x <= 600000 or (zero and x == 0)
    if mode == 'P':
        valid = (v[0] <= 255 and duration(v[1]) and duration(v[2])
                 and v[1] <= v[2] and all(x < v[2] for x in v[3:]))
        maximum = v[0]
    elif mode == 'S':
        fixed = v[0] == v[1] == v[2]   # fixed level: the increment is unused and may be 0
        valid = (v[2] <= 255 and v[0] <= v[2] and (fixed or v[1] < v[2])
                 and (0 if fixed else 1) <= v[3] <= 255 and duration(v[4]) and duration(v[5], True))
        maximum = v[2]
    elif mode == 'G':
        valid = (v[1] <= 255 and v[0] <= v[1] and 1 <= v[2] <= 255
                 and duration(v[3]) and duration(v[4], True) and duration(v[5]))
        maximum = v[1]
    else:
        valid = v[0] <= 15 and all(
            v[j] <= 255 and duration(v[j+1]) and duration(v[j+2], True)
            for j in (1, 4, 7, 10))
        maximum = max(v[j] for j in (1, 4, 7, 10))
    if not valid:
        raise ValueError('Invalid PWM, timing, start offsets or tube selection.')
    if maximum > MAX_TARGET_PWM:
        raise ValueError('Maximum target PWM is 120 (about 71 kPa).')
    return list(v)


def validate_command(text):
    """Accept only complete commands from this tool, so a line break cannot inject an extra serial command."""
    if (not isinstance(text, str) or len(text) > 256 or not text.isascii()
            or '\n' in text or '\r' in text):
        raise ValueError('One complete serial command is required.')
    if text in ('PING', 'STOP', 'KEEPALIVE', 'TARE', 'DISARM'):
        return text
    parts = text.split()
    if parts and parts[0] in ('ARM','SENSORCFG'):
        try:
            if any(not p.isdecimal() for p in parts[1:]):raise ValueError()
            v=[int(p) for p in parts[1:]]
            if parts[0]=='ARM':
                valid=len(v)==1 and 10<=v[0]<=5_000_000
            else:
                valid=(len(v)==4 and 1000<=v[0]<=1_000_000_000 and 4000<=v[1]<=5500
                       and 0<=v[2]<=1500 and v[2]+1000<=v[3]<=min(5000,v[1]))
            if not valid:raise ValueError()
        except ValueError as error:
            raise ValueError('Invalid sensor command parameters.') from error
        return ' '.join(parts)
    if len(parts) < 4 or parts[0] not in ('RUN', 'RUNH', 'RUNP', 'RUNR'):
        raise ValueError('Unsupported serial command.')
    try:
        values = [int(x) for x in parts[2:]]
    except ValueError as error:
        raise ValueError('RUN values must be integers.') from error
    if parts[0] == 'RUNH' and parts[1] not in ('S', 'G', 'N'):
        raise ValueError('Target hold requires Tonic, Progressive or Individual mode.')
    if parts[0] == 'RUNP' and parts[1] != 'P':
        raise ValueError('Cycle hold is only available in Peristaltic mode.')
    if parts[0] == 'RUNR':
        if parts[1] != 'P' or len(values) != 12:
            raise ValueError('Invalid ramp command.')
        validate('P', values[:7], values[7])
        initial, step, duration, hold = values[8:]
        if not (0 <= initial <= values[0] and 1 <= step <= 255 and 10 <= duration <= 600000 and hold in (0, 1)):
            raise ValueError('Invalid ramp parameters.')
        if ((values[0]-initial+step-1)//step)*duration >= values[1] and initial != values[0]:
            raise ValueError('Ramp time must be shorter than On time.')
        return ' '.join(parts)
    validate(parts[1], values[:-1], values[-1])
    if parts[1] == 'N' and values[0] == 0:
        raise ValueError('Select at least one tube.')
    return ' '.join(parts)


def run_command(mode, values, mask=15, *, hold_max=False, hold_cycle=False, ramp=None):
    values = validate(mode, values, mask)
    if hold_max and hold_cycle:
        raise ValueError('Choose one hold mode.')
    if ramp is not None:
        if mode != 'P' or hold_max or len(ramp) != 3 or any(type(x) is not int for x in ramp):
            raise ValueError('Invalid ramp parameters.')
        return validate_command(f"RUNR P {' '.join(map(str, values))} {mask} {' '.join(map(str, ramp))} {int(hold_cycle)}")
    command = 'RUNP' if hold_cycle else 'RUNH' if hold_max else 'RUN'
    return validate_command(f"{command} {mode} {' '.join(map(str, values))} {mask}")
