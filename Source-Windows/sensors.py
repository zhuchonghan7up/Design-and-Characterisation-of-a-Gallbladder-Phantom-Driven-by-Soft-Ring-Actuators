"""Measured sensor data, calibration settings and CSV. No Qt dependency; not used by the illustrative 3D animation."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import csv
from run_metadata import CONFIG_FIELDS
import math


@dataclass
class SensorSettings:
    counts_per_g: float = 412.68
    reference_v: float = 5.0
    zero_v: float = 0.5
    full_v: float = 4.5
    density_g_ml: float = 1.0
    target_ml: float = 10.0
    pressure_location: str = 'GB outlet liquid pressure'

    def validate(self):
        numbers = (self.counts_per_g,self.reference_v,self.zero_v,self.full_v,
                   self.density_g_ml,self.target_ml)
        if not all(type(v) in (int,float) and math.isfinite(v) for v in numbers):
            raise ValueError('Sensor settings must be finite numbers.')
        if not 1<=self.counts_per_g<=1_000_000:
            raise ValueError('Weight calibration must be 1–1000000 counts/g.')
        if not (4<=self.reference_v<=5.5 and 0<=self.zero_v<=1.5 and
                self.zero_v+1<=self.full_v<=min(5,self.reference_v)):
            raise ValueError('Check ADC reference and pressure calibration voltages.')
        if not .1<=self.density_g_ml<=5 or not .01<=self.target_ml<=5000:
            raise ValueError('Check liquid density and target volume.')
        if not 10<=self.target_mass_mg<=5_000_000:
            raise ValueError('Target mass must be 0.01–5000 g; also respect the scale capacity.')
        if self.pressure_location != 'GB outlet liquid pressure':
            raise ValueError('Unsupported pressure location.')
        return self

    @property
    def target_mass_mg(self):
        return round(self.target_ml*self.density_g_ml*1000)

    def command(self):
        self.validate()
        return 'SENSORCFG {} {} {} {}'.format(round(self.counts_per_g*1000),
            round(self.reference_v*1000),round(self.zero_v*1000),round(self.full_v*1000))

    @classmethod
    def load(cls, data):
        try:
            return cls(**data).validate()
        except (TypeError,ValueError,AttributeError):
            return cls()


STOP_REASONS = {0:'None',1:'Target reached',2:'Weight sensor fault / stale',
                3:'Pressure sensor fault / range',4:'Link timeout',5:'Manual stop'}


def parse_sensor_line(line):
    fields=line.split(',')
    if len(fields) not in (11,16) or fields[0]!='SENS':
        raise ValueError('Invalid sensor frame.')
    try:
        tick,seq,raw,mg,adc,pa,flags,target,reason,reserved = map(int,fields[1:11])
    except ValueError as error:
        raise ValueError('Non-integer sensor field.') from error
    if not (0<=tick<=0xffffffff and 0<=seq<=0xffffffff and -8388608<=raw<=8388607
            and -20_000_000<=mg<=20_000_000 and 0<=adc<=1023 and -1_000_000<=pa<=1_000_000
            and 0<=flags<=63 and 0<=target<=5_000_000 and reason in STOP_REASONS and reserved==0):
        raise ValueError('Sensor frame out of range.')
    metadata={}
    if len(fields)==16:
        run_id,run_elapsed,cycles=map(int,(fields[11],fields[13],fields[14]))
        run_mode,phase=fields[12],fields[15]
        if not (0<=run_id<=0xffffffff and 0<=run_elapsed<=0xffffffff and -1<=cycles<=0xffffffff
                and run_mode in 'IPSGN' and len(run_mode)==1
                and phase in ('idle','cycling','holding','stopped','unsupported')
                and ((cycles==-1)==(run_mode=='N'))):
            raise ValueError('Invalid cycle metadata.')
        metadata=dict(run_id=run_id,run_mode=run_mode,run_elapsed_s=run_elapsed/1000,
                      completed_cycles=cycles if cycles>=0 else '',cycle_phase=phase)
    return dict(**metadata,tick=tick,seq=seq,raw=raw,mass_g=mg/1000,adc=adc,pressure_kpa=pa/1000,
                weight_valid=bool(flags&1),zero_valid=bool(flags&2),pressure_valid=bool(flags&4),
                taring=bool(flags&8),armed=bool(flags&16),latched=bool(flags&32),
                target_g=target/1000,reason=STOP_REASONS[reason],reason_code=reason)


CSV_FIELDS = ['utc','elapsed_s','mega_ms','sequence','raw_weight','mass_g','volume_ml',
              'pressure_adc','pressure_kpa','weight_valid','tare_valid','pressure_valid',
              'armed','latched','stop_reason','density_g_ml','counts_per_g',
              'adc_reference_v','pressure_zero_v','pressure_full_scale_v','pressure_location',
              'run_id','run_mode','run_elapsed_s','completed_cycles','cycle_phase'] + ['connection_id','software_version','serial_baudrate'] + CONFIG_FIELDS


def csv_row(sample, elapsed, settings):
    valid=sample['weight_valid'] and sample['zero_valid']
    return [sample.get('utc',datetime.now(timezone.utc).isoformat()),f'{elapsed:.3f}',sample['tick'],sample['seq'],sample['raw'],
            sample['mass_g'] if valid else '',sample['mass_g']/settings.density_g_ml if valid else '',
            sample['adc'],sample['pressure_kpa'] if sample['pressure_valid'] else '',
            int(sample['weight_valid']),int(sample['zero_valid']),int(sample['pressure_valid']),
            int(sample['armed']),int(sample['latched']),sample['reason'],settings.density_g_ml,
            settings.counts_per_g,settings.reference_v,settings.zero_v,settings.full_v,settings.pressure_location]+[sample.get(k,'') for k in
                ('run_id','run_mode','run_elapsed_s','completed_cycles','cycle_phase',
                 'connection_id','software_version','serial_baudrate')]+[sample.get(k,'unavailable' if k=='config_status' else '') for k in CONFIG_FIELDS]
