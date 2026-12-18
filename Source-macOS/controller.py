"""Lesson 6: the controller connects user intent in the UI with the background serial link.
A Qt Signal carries data received by the worker thread back to the main thread; the worker never touches widgets directly.
"""
import time
import uuid
from PySide6.QtCore import QObject, Signal, QTimer, Qt
from run_metadata import parse_run_config
from serial_backend import SerialBackend
from protocol import VERSION, run_command, validate_command
from sensors import parse_sensor_line

RUN_COMMANDS = ('RUN', 'RUNH', 'RUNP', 'RUNR')
PROGRESSIVE_UPDATE = 'To hold in Progressive mode, upload the included PumpControlMega.ino and reconnect.'


def idle_state():
    """State sent to the UI once the Mega has stopped its outputs (a new object each time, so receivers may modify it)."""
    return dict(mode='I',stage=0,targets=[0]*4,raw=[0]*4,elapsed=0,mask=0,preview=False)


class Controller(QObject):
    packet = Signal(object)
    changed = Signal()
    state = Signal(object)
    error = Signal(str)
    log = Signal(str)
    acknowledged = Signal(str)
    sensor = Signal(object)
    sensor_event = Signal(str)
    sensor_config = Signal(object)

    def __init__(self, parent=None, factory=None):
        super().__init__(parent)
        self.packet.connect(self.on_packet, Qt.QueuedConnection)
        self.backend = SerialBackend(self.packet.emit, **({'factory':factory} if factory else {}))
        self.connected = self.ready = self.opening = self.closing = False
        self.version = 0
        self.baudrate=9600
        self.pending = None
        self.pending_at = 0.
        self.command_queue = []
        self.motion_running = False
        self.latest_sensor = None
        self.last_sensor = 0.
        self.tare_in_progress=False
        self.auto_active=False
        self.new_link()
        self.boot_until = self.deadline = self.last_state = self.last_ping = 0.
        self.counter = 0
        self.operations = {}
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def new_link(self):
        """Clear the previous connection's firmware capabilities, run configuration and receive buffer; a new connection must handshake again."""
        self.tonic_hold_supported = False
        self.progressive_hold_supported = False
        self.individual_hold_supported = False
        self.tonic_fixed_supported = False
        self.peristaltic_hold_supported = False
        self.ramp_supported = False
        self.tare_acknowledged = False
        self.run_configurations = {}
        self.connection_id = str(uuid.uuid4())
        self.buffer = ''

    def request(self,action,payload=None):
        self.counter += 1
        key = str(self.counter)
        self.operations[key] = action
        self.backend.submit(key,action,payload)

    def connect_port(self,path,baudrate=9600):
        if self.connected or self.opening or self.closing:
            return
        self.opening = True
        self.ready = False
        self.version = 0
        self.new_link()
        if baudrate != 9600:raise ValueError('Unsupported baud rate.')
        self.baudrate=baudrate
        self.changed.emit()
        self.request('open',dict(device=path,baudrate=baudrate))

    def disconnect(self):
        if self.closing:
            return
        self.closing, self.ready = True,False
        self.pending = None
        self.command_queue.clear()
        self.changed.emit()
        # The backend sends STOP before closing the port.
        self.request('close')

    def send(self,text):
        self.request('write',text)
        if text != 'KEEPALIVE':
            self.log.emit('→ '+text)

    def sequence(self,commands):
        if not self.ready or self.pending or self.closing:
            raise ValueError('Wait for firmware verification and command acknowledgement.')
        self.command_queue=[validate_command(c) for c in commands]
        self.next_command()

    def next_command(self):
        if not self.command_queue:return
        text=self.command_queue.pop(0)
        self.pending,self.pending_at=text.split()[0],time.monotonic()
        self.send(text)
        self.changed.emit()

    def sensor_command(self,text):
        if self.version<4:
            raise ValueError('Upload the included PUMP_UI_4 firmware for sensors.')
        if self.motion_running:
            raise ValueError('Stop the pump before calibration or tare.')
        self.sequence([text])

    def run(self,mode,values,mask,target_mg=None, *, hold_max=False, hold_cycle=False, ramp=None):
        if not self.ready or self.pending or self.closing:
            raise ValueError('Wait for firmware verification and command acknowledgement.')
        if mode=='N' and self.version<3:
            raise ValueError('Individual mode requires PUMP_UI_3 firmware.')
        if mode=='S' and values[0]==values[1]==values[2] and not self.tonic_fixed_supported:
            raise ValueError('Upload the firmware in this package and reconnect to use a fixed Tonic level.')
        if hold_max and mode == 'G' and not self.progressive_hold_supported:
            raise ValueError(PROGRESSIVE_UPDATE)
        if hold_max and mode == 'S' and not self.tonic_hold_supported:
            raise ValueError('Upload the V1 firmware and reconnect to use maximum PWM hold.')
        if hold_cycle and not self.peristaltic_hold_supported:
            raise ValueError('Upload V1 firmware and reconnect to use Peristaltic cycle hold.')
        if ramp is not None and not self.ramp_supported:
            raise ValueError('Upload V1 firmware to use ramped inflation.')
        command = run_command(mode,values,mask,hold_max=hold_max,hold_cycle=hold_cycle,ramp=ramp)
        if mode == 'N' and hold_max and not self.individual_hold_supported:
            # Existing PUMP_UI_3/4 runs continuously with zero exhaust time.
            # Override only the on-wire copy, preserving the user's cycle settings.
            continuous = list(values)
            for i in range(4):
                if values[0] & (1 << i):
                    continuous[3 + i * 3] = 0
            command = run_command('N', continuous, mask)
        commands=[]
        if target_mg is not None:
            if self.version<4:raise ValueError('Automatic emptying requires PUMP_UI_4.')
            if self.motion_running:raise ValueError('Stop before starting a new automatic emptying run.')
            if not self.latest_sensor or time.monotonic()-self.last_sensor>1:
                raise ValueError('No fresh sensor data.')
            commands.append(f'ARM {target_mg}')
        elif self.version>=4 and not self.motion_running:
            commands.append('DISARM')
        commands.append(command)
        self.sequence(commands)

    def stop(self):
        if not self.connected or self.closing:
            return
        self.pending, self.pending_at = 'STOP',time.monotonic()
        self.command_queue.clear()
        self.auto_active=False
        self.send('STOP')
        self.changed.emit()

    def tick(self):
        now = time.monotonic()
        if not self.connected or self.closing or now<self.boot_until:
            return
        if not self.ready:
            if now>self.deadline:
                self.error.emit('Firmware not recognized. Upload firmware/PumpControlMega and reconnect.')
                self.disconnect()
            elif now-self.last_ping>.7:
                if not self.last_ping:
                    self.send('STOP')
                self.send('PING')
                self.last_ping = now
            return
        if now-self.last_ping>.5:
            self.send('KEEPALIVE')
            self.last_ping = now
        if self.auto_active and self.motion_running and now-self.last_sensor>1.5 and self.pending!='STOP':
            self.error.emit('Sensor telemetry stale during automatic emptying. STOP requested.')
            self.stop()
        if now-self.last_state>4:
            self.error.emit('No Mega status for 4 seconds. STOP requested; connection closed.')
            self.disconnect()
        elif self.pending and now-self.pending_at>3:
            self.error.emit('No command acknowledgement. STOP requested; reconnect before running.')
            self.disconnect()

    def reset_connection(self):
        self.connected = self.ready = self.opening = self.closing = False
        self.pending = None
        self.command_queue.clear()
        self.latest_sensor=None
        self.last_sensor=0.
        self.motion_running=False
        self.tare_in_progress=False
        self.auto_active=False
        self.new_link()
        self.changed.emit()
        self.state.emit(None)
        self.sensor.emit(None)

    def on_packet(self,packet):
        kind = packet['type']
        if kind=='reply':
            action = self.operations.pop(packet['id'],None)
            if packet.get('error'):
                self.error.emit(packet['error'])
                if action=='open':
                    self.reset_connection()
                elif self.connected and not self.closing:
                    self.disconnect()
                return
            if action=='open':
                self.opening, self.connected = False,True
                self.boot_until = time.monotonic()+1.8
                self.deadline = self.boot_until+7
                self.last_state = self.boot_until
                self.last_ping = 0
                self.changed.emit()
            elif action=='close':
                self.reset_connection()
        elif kind=='disconnected':
            self.error.emit(packet.get('error','Disconnected'))
            self.reset_connection()
        elif kind=='data':
            self.buffer += bytes(packet['bytes']).decode('ascii',errors='replace')
            while '\n' in self.buffer:
                line,self.buffer = self.buffer.split('\n',1)
                self.on_line(line.strip())
            if len(self.buffer)>4096:
                self.buffer = ''
                self.error.emit('Oversized serial line discarded.')

    def on_line(self,line):
        if line in tuple(f'{prefix}PUMP_UI_{v}' for prefix in ('READY,','FIRMWARE ') for v in (2,3,4)):
            if not self.connected or self.closing or time.monotonic()<self.boot_until:
                return
            self.ready, self.version = True,int(line[-1])
            self.log.emit('Firmware verified: '+line)
            self.changed.emit()
        elif line.startswith('FIRMWARE '):
            self.error.emit('Incompatible firmware: '+line)
            self.disconnect()
        elif line == 'CAPS,PERISTALTIC_RAMP' and self.ready and self.version >= 4:
            self.ramp_supported = True
            self.changed.emit()
        elif line == 'CAPS,PERISTALTIC_HOLD' and self.ready and self.version >= 4:
            self.peristaltic_hold_supported = True
            self.changed.emit()
        elif line == 'CAPS,PROGRESSIVE_HOLD' and self.ready and self.version >= 4:
            self.progressive_hold_supported = True
            self.changed.emit()
        elif line == 'CAPS,INDIVIDUAL_HOLD' and self.ready and self.version >= 4:
            self.individual_hold_supported = True
            self.changed.emit()
        elif line == 'CAPS,TONIC_FIXED' and self.ready and self.version >= 4:
            self.tonic_fixed_supported = True
            self.changed.emit()
        elif line == 'CAPS,TONIC_HOLD' and self.ready and self.version >= 4:
            self.tonic_hold_supported = True
            self.changed.emit()
        elif line.startswith('SCFG,') and self.ready:
            try:
                p=line.split(',')
                if len(p)!=5:raise ValueError()
                command='SENSORCFG '+' '.join(p[1:])
                validate_command(command)
                self.sensor_config.emit(dict(zip(('counts_per_g','reference_v','zero_v','full_v'),
                                                 [int(v)/1000 for v in p[1:]])))
            except ValueError:self.log.emit('Invalid sensor configuration frame discarded.')
        elif line.startswith('SENS,') and self.ready:
            try:
                sample=parse_sensor_line(line)
            except ValueError:
                self.log.emit('Invalid sensor frame discarded.')
                return
            sample['connection_id']=self.connection_id
            sample['software_version']=VERSION
            sample['serial_baudrate']=self.baudrate
            sample['config_status']='unavailable'
            entry=self.run_configurations.get(sample.get('run_id'))
            if entry is not None and entry[0]==sample.get('run_mode'):
                sample.update(entry[1])
            self.latest_sensor=sample
            self.last_sensor=time.monotonic()
            self.tare_in_progress=sample['taring']
            self.sensor.emit(sample)
        elif line.startswith('RCFG,') and self.ready:
            try:
                run_id,mode,configuration=parse_run_config(line)
                self.run_configurations[run_id]=(mode,configuration)
            except ValueError:
                self.log.emit('Invalid run configuration discarded.')
        elif line.startswith('STATE,') and self.ready:
            a = line.split(',')
            if len(a)!=13 or a[1] not in ('P','S','G','N','I'):
                return
            try:
                v = [int(x) for x in a[2:]]
                last_stage = 3 if a[1] == 'G' else 2
                if not (0<=v[0]<=last_stage and all(0<=x<=255 for x in v[1:9]) and v[9]>=0 and 0<=v[10]<=15):
                    return
            except ValueError:
                return
            self.last_state = time.monotonic()
            self.motion_running=a[1]!='I'
            self.state.emit(dict(mode=a[1],stage=v[0],targets=v[1:5],raw=v[5:9],elapsed=v[9],mask=v[10],preview=False))
        elif line.startswith(tuple(f'OK,{c},' for c in RUN_COMMANDS)):
            # Once STOP has been sent, a late RUN acknowledgement must not cancel the pending STOP.
            if self.pending == line.split(',')[1]:
                self.pending = None
                self.motion_running=True
                self.acknowledged.emit('RUN')
            self.log.emit('← '+line)
            self.changed.emit()
        elif line=='OK,STOP':
            if self.pending=='STOP':
                self.pending = None
                self.motion_running=False
                self.acknowledged.emit('STOP')
            self.log.emit('← '+line)
            self.changed.emit()
        elif line in ('OK,SENSORCFG','OK,TARE','OK,ARM','OK,DISARM'):
            command=line.split(',')[1]
            if self.pending==command:
                self.pending=None
                if command=='TARE':
                    self.tare_in_progress=True
                    self.tare_acknowledged=True
                if command=='ARM':self.auto_active=True
                if command=='DISARM':self.auto_active=False
                self.acknowledged.emit(command)
                self.next_command()
            self.log.emit('← '+line)
            self.changed.emit()
        elif line.startswith('EVENT,') and line.split(',')[1] in (
                'TARE_DONE','TARE_FAILED','TARGET_REACHED','WEIGHT_FAULT','PRESSURE_FAULT'):
            event=line.split(',')[1]
            if event in ('TARE_DONE','TARE_FAILED'):
                if not self.tare_acknowledged:
                    self.log.emit('Ignoring unexpected tare result: ' + event)
                    return
                self.tare_acknowledged=False
                self.tare_in_progress=False
                # The pre-tare measurement must never be used to arm a new run.
                self.latest_sensor=None
                self.last_sensor=0.
            else:
                self.auto_active=False
                self.command_queue.clear()
                self.pending=None
                self.motion_running=False
                self.state.emit(idle_state())
            self.sensor_event.emit(event)
            self.log.emit('← '+line)
            self.changed.emit()
        elif line.startswith(('ERR,','EVENT,')):
            self.error.emit(line)
            self.command_queue.clear()
            if self.pending and self.pending!='STOP':
                self.pending=None
                self.stop()
            if line.startswith('EVENT,'):
                self.pending = None
                self.motion_running=False
                self.state.emit(idle_state())
            elif self.pending in RUN_COMMANDS:
                self.pending = None
            self.changed.emit()
        elif line=='PONG':
            self.log.emit('← PONG')

    def shutdown(self):
        self.timer.stop()
        return self.backend.shutdown()
