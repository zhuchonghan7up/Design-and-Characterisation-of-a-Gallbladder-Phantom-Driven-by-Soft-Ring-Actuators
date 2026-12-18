"""Actual accepted Mega run configuration, flattened for CSV readers."""
from protocol import validate_command

CONFIG_FIELDS = ['config_status','config_mode_name','config_command','config_target_pwm',
    'config_initial_pwm','config_lower_pwm','config_pwm_step','config_step_duration_ms',
    'config_on_ms','config_cycle_ms'] + [f'config_tube{i}_start_ms' for i in range(1,5)] + [
    'config_off_interval_ms','config_channel_interval_ms','config_peak_hold_ms','config_recovery_ms',
    'config_tube_selection_mask','config_compensation_mask','config_hold_max','config_hold_cycle',
    'config_ramp_enabled','config_ramp_initial_pwm','config_ramp_pwm_step','config_ramp_step_ms',
    'config_auto_stop_enabled','config_auto_stop_target_g'] + [
    f'config_tube{i}_{field}' for i in range(1,5) for field in ('target_pwm','on_ms','off_ms')]


def parse_run_config(line):
    fields=line.split(',',4)
    if len(fields)!=5 or fields[0]!='RCFG':
        raise ValueError('Invalid run configuration frame.')
    run_id,armed,target=map(int,fields[1:4])
    if not (1<=run_id<=0xffffffff and armed in (0,1) and 0<=target<=5000000):
        raise ValueError('Invalid run configuration metadata.')
    command=validate_command(fields[4])
    parts=command.split()
    if parts[0] not in ('RUN','RUNP','RUNH','RUNR'):
        raise ValueError('Not a motion command.')
    mode=parts[1]; values=list(map(int,parts[2:]))
    count={'P':7,'S':6,'G':6,'N':13}[mode]
    v=values[:count]
    result={key:'' for key in CONFIG_FIELDS}
    def put(**kw):
        result.update({'config_'+key:value for key,value in kw.items()})
    put(status='firmware_confirmed', mode_name={'P':'Peristaltic','S':'Tonic',
        'G':'Progressive sequential inflation','N':'Individual'}[mode],command=command,
        compensation_mask=values[count],hold_max=int(parts[0]=='RUNH'),
        hold_cycle=int(parts[0]=='RUNP' or parts[0]=='RUNR' and values[-1]==1),
        ramp_enabled=int(parts[0]=='RUNR'),auto_stop_enabled=armed,
        auto_stop_target_g=target/1000 if armed else '')
    if mode=='P':
        put(target_pwm=v[0],on_ms=v[1],cycle_ms=v[2])
        for i in range(1,5):result[f'config_tube{i}_start_ms']=v[i+2]
    elif mode=='S':
        put(initial_pwm=v[0],lower_pwm=v[1],target_pwm=v[2],pwm_step=v[3],
            step_duration_ms=v[4],off_interval_ms=v[5])
    elif mode=='G':
        put(initial_pwm=v[0],target_pwm=v[1],pwm_step=v[2],channel_interval_ms=v[3],
            peak_hold_ms=v[4],recovery_ms=v[5])
    else:
        put(tube_selection_mask=v[0])
        for i in range(1,5):
            for j,key in enumerate(('target_pwm','on_ms','off_ms')):
                result[f'config_tube{i}_{key}']=v[1+3*(i-1)+j]
    if parts[0]=='RUNR':
        put(ramp_initial_pwm=values[8],ramp_pwm_step=values[9],ramp_step_ms=values[10])
    return run_id,mode,result
