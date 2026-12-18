#include <Arduino.h>
#include <stdlib.h>
#include <string.h>
#include "Calibration.h"
#include "HX711Reader.h"
#include "SensorCore.h"

// Confirmed actual wiring: HX711 SCL/CLK=D22, DAT/DOUT=D24; pressure output=A0.
const uint8_t WEIGHT_CLOCK_PIN=22, WEIGHT_DATA_PIN=24;
HX711Reader scale;
SensorCore sensors;
uint32_t lastSensorReport=0,lastPressureSample=0,sensorSequence=0;

// Mega 2560: Tube 1=D5, Tube 2=D6, Tube 3=D7, Tube 4=D8. PUMP_UI_4 USB serial: 9600 baud.
// Power-on stays OFF. RUN starts a mode; STOP switches all outputs OFF.
// Loss of browser heartbeat for 5 seconds also switches outputs OFF.
// Channel order follows the user-provided v1.1.5 desktop firmware.
const uint8_t PINS[4] = {5, 6, 7, 8};
uint8_t outputs[4] = {0, 0, 0, 0};
uint8_t targets[4] = {0, 0, 0, 0};
uint8_t calibrationMask = 15;
bool tonicHold = false;
bool tonicFixed = false; // Tonic with starting PWM = maximum: on/off cycles at one level
bool peristalticHold = false;
bool progressiveHold = false; // In G, stage 3 holds; stages 1 and 2 remain timed peak/recovery.
bool rampEnabled = false;
uint32_t rampInitial=0, rampStep=1, rampDuration=50, holdStarted=0;
uint16_t holdBase[4]={0,0,0,0};

char mode = 'I'; // I=idle, P=peristaltic, S=tonic, G=gradual, N=individual tubes
uint32_t cfg[13], started, phaseStarted, lastPing, lastReport;
uint8_t stage = 0, channel = 0;
int level = 0, direction = 1;
// Counts completed physical command cycles, not host UI timer ticks.
uint32_t runId=0, completedCycles=0, stoppedElapsed=0;
char runMode='I';
bool pendingTonicCycle=false;
void snapshotCycles(uint32_t now) {
  if(mode=='P') completedCycles=peristalticHold?min((uint32_t)1,(uint32_t)((now-started)/cfg[2])):(now-started)/cfg[2];
}
char acceptedCommand[120]={0};
bool runAutoStop=false;
uint32_t runTargetMg=0;
void reportRunConfig() {
  if(!runId || !acceptedCommand[0])return;
  Serial.print(F("RCFG,"));Serial.print(runId);
  Serial.print(',');Serial.print(runAutoStop?1:0);
  Serial.print(',');Serial.print(runTargetMg);
  Serial.print(',');Serial.println(acceptedCommand);
}
char lineBuffer[120];
uint8_t lineLength = 0;
bool lineOverflow = false;

void reportCapabilities() {
  Serial.println(F("CAPS,TONIC_HOLD"));
  Serial.println(F("CAPS,TONIC_FIXED"));
  Serial.println(F("CAPS,PERISTALTIC_HOLD"));
  Serial.println(F("CAPS,PERISTALTIC_RAMP"));
  Serial.println(F("CAPS,PROGRESSIVE_HOLD"));
  Serial.println(F("CAPS,INDIVIDUAL_HOLD"));
}

void reportSensorConfig() {
  Serial.print(F("SCFG,"));Serial.print((uint32_t)lroundf(sensors.countsPerGram*1000.0f));
  Serial.print(',');Serial.print(sensors.referenceMv);
  Serial.print(',');Serial.print(sensors.zeroMv);
  Serial.print(',');Serial.println(sensors.fullMv);
}

bool unsignedParameter(char *text,uint32_t &value) {
  if(!text||!*text)return false;
  for(char *p=text;*p;++p)if(*p<'0'||*p>'9')return false;
  char *end; unsigned long number=strtoul(text,&end,10);
  if(*end||number>1000000000UL)return false;
  value=number;return true;
}

bool sensorCommand(char *text) {
  if(!strcmp(text,"TARE")) {
    if(mode!='I'||sensors.armed) {Serial.println(F("ERR,TARE_REQUIRES_STOP"));return true;}
    if(!sensors.weightFresh(millis())) {Serial.println(F("ERR,WEIGHT_NOT_READY"));return true;}
    sensors.startTare(millis());Serial.println(F("OK,TARE"));return true;
  }
  if(!strcmp(text,"DISARM")) {
    if(mode!='I') {Serial.println(F("ERR,DISARM_REQUIRES_STOP"));return true;}
    sensors.disarm();Serial.println(F("OK,DISARM"));return true;
  }
  if(!strncmp(text,"ARM ",4)) {
    uint32_t target;
    if(mode!='I'||!unsignedParameter(text+4,target)||!sensors.arm(target,millis()))
      Serial.println(F("ERR,ARM_CHECK_TARE_SENSORS_TARGET"));
    else Serial.println(F("OK,ARM"));
    return true;
  }
  if(!strncmp(text,"SENSORCFG ",10)) {
    if(mode!='I'||sensors.armed) {Serial.println(F("ERR,CONFIG_REQUIRES_STOP"));return true;}
    strtok(text," ");uint32_t v[4];bool valid=true;
    for(uint8_t i=0;i<4;++i)valid=unsignedParameter(strtok(NULL," "),v[i])&&valid;
    valid=valid&&strtok(NULL," ")==NULL;
    if(valid&&sensors.configure(v[0],v[1],v[2],v[3])) {
      Serial.println(F("OK,SENSORCFG"));reportSensorConfig();
    }
    else Serial.println(F("ERR,SENSOR_CONFIG"));
    return true;
  }
  return false;
}

void reportSensors(uint32_t now) {
  Serial.print(F("SENS,"));Serial.print(now);
  Serial.print(',');Serial.print(++sensorSequence);
  Serial.print(',');Serial.print(sensors.raw);
  Serial.print(',');Serial.print(sensors.massMg);
  Serial.print(',');Serial.print(sensors.adc);
  Serial.print(',');Serial.print(sensors.pressurePa);
  Serial.print(',');Serial.print(sensors.flags(now));
  Serial.print(',');Serial.print(sensors.targetMg);
  Serial.print(',');Serial.print(sensors.reason);
  Serial.print(F(",0,"));Serial.print(runId);
  Serial.print(',');Serial.print(runMode);
  Serial.print(',');Serial.print(mode=='I'?stoppedElapsed:now-started);
  Serial.print(',');if(runMode=='N')Serial.print(-1);else Serial.print(completedCycles);
  Serial.print(',');
  if(runId==0)Serial.println(F("idle"));
  else if(mode=='I')Serial.println(F("stopped"));
  else if((mode=='P'&&peristalticHold&&stage==2)||(mode=='S'&&tonicHold&&stage==2)||
          (mode=='G'&&stage==3)||(mode=='N'&&stage==2))Serial.println(F("holding"));
  else if(mode=='N')Serial.println(F("unsupported"));
  else Serial.println(F("cycling"));
}

void setOutput(uint8_t i, int value) {
  targets[i] = (uint8_t)constrain(value, 0, 255);
  uint8_t v = calibrationMask & (1 << i) ? compensatedPWM(targets[i]) : targets[i];
  if (outputs[i] != v) {
    outputs[i] = v;
    analogWrite(PINS[i], v);
  }
}
void setAll(int value) {
  for (uint8_t i = 0; i < 4; ++i) setOutput(i, value);
}
void stopMotion() {
  if(mode!='I') {snapshotCycles(millis());stoppedElapsed=millis()-started;}
  mode = 'I'; stage = 0; tonicHold = false; tonicFixed = false; peristalticHold = false;
  progressiveHold = false; rampEnabled = false; setAll(0);
}
void reportState() {
  Serial.print(F("STATE,")); Serial.print(mode);
  Serial.print(','); Serial.print(stage);
  for (uint8_t i = 0; i < 4; ++i) {
    Serial.print(','); Serial.print(targets[i]);
  }
  for (uint8_t i = 0; i < 4; ++i) {
    Serial.print(','); Serial.print(outputs[i]);
  }
  Serial.print(','); Serial.print(mode == 'I' ? 0UL : millis() - started);
  Serial.print(','); Serial.println(calibrationMask);
}
bool timeOK(uint32_t value, bool zeroAllowed = false) {
  return value <= 600000UL && (zeroAllowed || value >= 10UL);
}
void nextSimLevel() {
  level += direction * (int)cfg[3];
  if (level >= (int)cfg[2]) { level = cfg[2]; direction = -1; }
  else if (level <= (int)cfg[1]) { level = cfg[1]; pendingTonicCycle=direction<0; direction = 1; }
}
void beginMotion(char newMode, const uint32_t *values, uint8_t n, bool holdMaximum = false, bool holdCycle = false) {
  stopMotion();
  for (uint8_t i = 0; i < n - 1; ++i) cfg[i] = values[i];
  calibrationMask = values[n - 1];
  mode = newMode;
  ++runId; runMode=newMode; completedCycles=0; stoppedElapsed=0; pendingTonicCycle=false;
  tonicHold = holdMaximum && mode == 'S';
  tonicFixed = mode == 'S' && cfg[0] == cfg[2] && cfg[1] == cfg[2];
  peristalticHold = holdCycle && mode == 'P';
  progressiveHold = holdMaximum && mode == 'G';
  started = phaseStarted = lastPing = millis();
  channel = 0; stage = 0; direction = 1; level = cfg[0];
  if (mode == 'S') {
    setAll(level);
    if (tonicHold && level >= (int)cfg[2]) stage = 2;
  }
  if (mode == 'G') setOutput(0, level);
  if (mode == 'N' && holdMaximum) {
    // Individual outputs reach their selected targets immediately, with no off interval.
    stage = 2;
    for (uint8_t i = 0; i < 4; ++i) setOutput(i, (cfg[0] & (1 << i)) ? cfg[1 + 3*i] : 0);
  }
}
void command(char *text) {
  if (!strcmp(text, "KEEPALIVE")) { lastPing = millis(); return; }
  if (!strcmp(text, "PING")) {
    lastPing = millis();
    Serial.println(F("PONG"));
    Serial.println(F("FIRMWARE PUMP_UI_4"));
    reportCapabilities();
    reportSensorConfig();reportRunConfig();
    return;
  }
  if (!strcmp(text, "HELLO")) {
    // Reconnecting takes control in a stopped state.
    stopMotion(); sensors.disarm(); lastPing = millis();
    Serial.println(F("READY,PUMP_UI_4")); reportCapabilities(); reportState();reportRunConfig(); return;
  }
  if (!strcmp(text, "STOP")) {
    const bool wasRunning=mode!='I';
    stopMotion(); sensors.manualStop();
    if(wasRunning&&!sensors.latched)sensors.reason=SensorCore::MANUAL_STOP;
    Serial.println(F("OK,STOP")); reportState(); return;
  }
  if(sensorCommand(text))return;
  char original[120];
  if(strlen(text)>=sizeof(original)){Serial.println(F("ERR,COMMAND"));return;}
  strcpy(original,text);
  char *token = strtok(text, " ");
  const bool holdMaximum = token && !strcmp(token, "RUNH");
  const bool rampCommand = token && !strcmp(token, "RUNR");
  const bool holdCycle = token && !strcmp(token, "RUNP");
  if (!token || (strcmp(token, "RUN") && !holdMaximum && !holdCycle && !rampCommand)) { Serial.println(F("ERR,COMMAND")); return; }
  token = strtok(NULL, " ");
  if (!token || strlen(token) != 1) { Serial.println(F("ERR,MODE")); return; }
  char requestedMode = token[0];
  if ((holdCycle || rampCommand) && requestedMode != 'P') { Serial.println(F("ERR,MODE")); return; }
  if (holdMaximum && requestedMode != 'S' && requestedMode != 'G' && requestedMode != 'N') {
    Serial.println(F("ERR,MODE")); return;
  }
  uint8_t count = requestedMode == 'N' ? 14 : requestedMode == 'P' ? 8 : 7;
  if (requestedMode != 'P' && requestedMode != 'S' && requestedMode != 'G' && requestedMode != 'N') {
    Serial.println(F("ERR,MODE")); return;
  }
  uint32_t values[14];
  for (uint8_t i = 0; i < count; ++i) {
    token = strtok(NULL, " ");
    if (!token || !*token) { Serial.println(F("ERR,PARAMETERS")); return; }
    for (char *p = token; *p; ++p) {
      if (*p < '0' || *p > '9') { Serial.println(F("ERR,NUMBER")); return; }
    }
    char *end;
    unsigned long v = strtoul(token, &end, 10);
    if (*end || v > 600000UL) { Serial.println(F("ERR,RANGE")); return; }
    values[i] = v;
  }
  uint32_t rv[4]={0,1,50,0};
  if(rampCommand) {
    for(uint8_t i=0;i<4;++i) {
      token=strtok(NULL," ");
      if(!token||!*token||strlen(token)>6){Serial.println(F("ERR,RANGE"));return;}
      for(char *p=token;*p;++p)if(*p<'0'||*p>'9'){Serial.println(F("ERR,NUMBER"));return;}
      rv[i]=strtoul(token,NULL,10);
    }
    if(rv[0]>values[0]||rv[1]<1||rv[1]>255||rv[2]<10||rv[2]>600000||rv[3]>1){Serial.println(F("ERR,RANGE"));return;}
    if(rv[0]!=values[0] && ((values[0]-rv[0]+rv[1]-1)/rv[1])*rv[2]>=values[1]){Serial.println(F("ERR,RANGE"));return;}
  }
  bool valid = strtok(NULL, " ") == NULL;
  valid &= values[count - 1] <= 15;
  uint16_t maxTarget = values[count - 1] ? CAL_MAX_TARGET : 255;
  if (requestedMode == 'P') {
    valid &= values[0] <= maxTarget && timeOK(values[1]) && timeOK(values[2]);
    valid &= values[1] <= values[2];
    for (uint8_t i = 3; i < 7; ++i) valid &= values[i] < values[2];
  } else if (requestedMode == 'S') {
    // Initial PWM may be below the lower bound: original sketch starts at 30.
    // Starting PWM = lower = maximum selects a fixed level; the increment is then unused and may be 0.
    const bool fixedLevel = values[0] == values[2] && values[1] == values[2];
    valid &= values[0] <= values[2] && (fixedLevel || values[1] < values[2]) && values[2] <= maxTarget;
    valid &= values[3] <= 255 && (fixedLevel || values[3] >= 1);
    valid &= timeOK(values[4]) && timeOK(values[5], true);
  } else if(requestedMode=='N'){
    valid &= values[0]>=1 && values[0]<=15;
    for(uint8_t i=0;i<4;++i){
      uint8_t j=1+3*i;
      valid &= values[j]<=maxTarget && timeOK(values[j+1]) && timeOK(values[j+2],true);
    }
  } else {
    valid &= values[0] <= values[1] && values[1] <= maxTarget;
    valid &= values[2] >= 1 && values[2] <= 255;
    valid &= timeOK(values[3]) && timeOK(values[4], true) && timeOK(values[5]);
  }
  if (!valid) { Serial.println(F("ERR,RANGE")); return; }
  if(sensors.latched) {Serial.println(F("ERR,AUTO_STOP_LATCHED"));return;}
  if(sensors.armed && (!sensors.zeroValid||!sensors.weightFresh(millis())||
     !sensors.pressureFresh(millis())||sensors.massMg>=(int32_t)sensors.targetMg)) {
    stopMotion();sensors.armed=false;sensors.latched=true;
    sensors.reason=(!sensors.zeroValid||!sensors.weightFresh(millis()))?SensorCore::WEIGHT_FAULT:
       !sensors.pressureFresh(millis())?SensorCore::PRESSURE_FAULT:SensorCore::TARGET_REACHED;
    Serial.println(F("ERR,SENSOR_NOT_READY"));return;
  }
  beginMotion(requestedMode, values, count, holdMaximum, holdCycle || (rampCommand && rv[3]));
  rampEnabled=rampCommand; rampInitial=rv[0]; rampStep=rv[1]; rampDuration=rv[2];
  strcpy(acceptedCommand,original);runAutoStop=sensors.armed;runTargetMg=runAutoStop?sensors.targetMg:0;
  if (rampCommand) Serial.print(F("OK,RUNR,"));
  else if (holdCycle) Serial.print(F("OK,RUNP,"));
  else if (holdMaximum) Serial.print(F("OK,RUNH,"));
  else Serial.print(F("OK,RUN,")); Serial.println(mode);
  reportRunConfig();
}
void readCommands() {
  // Bounded work per loop keeps output timing and STOP responsive.
  for (uint8_t n = 0; n < 64 && Serial.available(); ++n) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      if (lineOverflow) { stopMotion(); Serial.println(F("ERR,LINE")); }
      else if (lineLength) { lineBuffer[lineLength] = 0; command(lineBuffer); }
      lineLength = 0; lineOverflow = false;
    } else if (lineLength < sizeof(lineBuffer) - 1 && !lineOverflow) {
      lineBuffer[lineLength++] = c;
    } else lineOverflow = true;
  }
}
uint16_t rampValue(uint16_t base, uint32_t elapsed) {
  uint32_t steps=(cfg[0]-base+rampStep-1)/rampStep;
  uint32_t n=elapsed/rampDuration;
  return n>=steps?cfg[0]:base+n*rampStep;
}
void updateMotion(uint32_t now) {
  if (mode == 'I') return;
  if (now - lastPing >= 5000UL) {
    sensors.armed=false;sensors.latched=true;sensors.reason=SensorCore::LINK_TIMEOUT;
    stopMotion(); Serial.println(F("EVENT,LINK_TIMEOUT")); return;
  }
  if (mode == 'N') {
    if (stage == 2) return; // Hold only after the watchdog and sensor checks.
    uint32_t elapsed=now-started;
    for(uint8_t i=0;i<4;++i){
      uint8_t j=1+3*i;
      uint32_t cycle=cfg[j+1]+cfg[j+2];
      setOutput(i,(cfg[0]&(1<<i)) && elapsed%cycle<cfg[j+1]?cfg[j]:0);
    }
  } else if (mode == 'P') {
    snapshotCycles(now);
    if (peristalticHold && (stage == 2 || now - started >= cfg[2])) {
      if(rampEnabled) {
        if(stage!=2) {
          holdStarted=now;
          for(uint8_t i=0;i<4;++i) holdBase[i]=targets[i];
        }
        stage=2;
        for(uint8_t i=0;i<4;++i)setOutput(i,rampValue(holdBase[i],now-holdStarted));
      } else {stage = 2; setAll(cfg[0]);}
      return; // STOP, target/fault stops and watchdog remain active.
    }
    uint32_t elapsed = (now - started) % cfg[2];
    for (uint8_t i = 0; i < 4; ++i) {
      uint32_t local = (elapsed + cfg[2] - cfg[i + 3]) % cfg[2];
      // First cycle has no imaginary previous pulse: wait for the actual offset.
      if(rampEnabled && now-started<cfg[i+3]) {setOutput(i,0);continue;}
      setOutput(i, local < cfg[1] ? (rampEnabled?rampValue(rampInitial,local):cfg[0]) : 0);
    }
  } else if (mode == 'S') {
    if (stage == 2) return; // Hold remains subject to loop-level STOP/fault/watchdog checks.
    if (tonicFixed) {
      // Fixed level: on for the step duration, off for the off interval, repeat; off interval 0 = continuous.
      if (!cfg[5] || now - phaseStarted < (stage == 0 ? cfg[4] : cfg[5])) return;
      phaseStarted = now;
      if (stage == 0) { stage = 1; setAll(0); }
      else { stage = 0; setAll(level); ++completedCycles; }
      return;
    }
    if (now - phaseStarted < (stage == 0 ? cfg[4] : cfg[5])) return;
    phaseStarted = now;
    if (stage == 0) {
      nextSimLevel();
      if (cfg[5]) { stage = 1; setAll(0); }
      else {
        setAll(level);
        if(pendingTonicCycle){++completedCycles;pendingTonicCycle=false;}
        if (tonicHold && level >= (int)cfg[2]) stage = 2;
      }
    } else {
      stage = tonicHold && level >= (int)cfg[2] ? 2 : 0;
      setAll(level);
      if(pendingTonicCycle){++completedCycles;pendingTonicCycle=false;}
    }
  } else if (mode == 'G') {
    if (stage == 3) return; // All four reached the maximum. Skip timed peak/recovery.
    uint32_t wait = stage == 0 ? cfg[3] : (stage == 1 ? cfg[4] : cfg[5]);
    if (now - phaseStarted < wait) return;
    phaseStarted = now;
    if (stage == 0) {
      if (channel < 3) {
        ++channel; setOutput(channel, level);
        if (progressiveHold && channel == 3 && level == (int)cfg[1]) stage = 3;
      }
      else if (level < (int)cfg[1]) {
        level = min((int)cfg[1], level + (int)cfg[2]);
        channel = 0; setOutput(channel, level);
      } else stage = 1;
    } else if (stage == 1) { stage = 2; setAll(0); }
    else { ++completedCycles; stage = 0; channel = 0; level = cfg[0]; setOutput(0, level); }
  }
}
void setup() {
  for (uint8_t i = 0; i < 4; ++i) {
    pinMode(PINS[i], OUTPUT); analogWrite(PINS[i], 0);
  }
  Serial.begin(9600);
  scale.begin(WEIGHT_DATA_PIN,WEIGHT_CLOCK_PIN);
  analogReference(DEFAULT);
  pinMode(A0,INPUT);
  Serial.println(F("READY,PUMP_UI_4"));
  reportCapabilities();
}
void loop() {
  readCommands();
  uint32_t now = millis();
  if(scale.is_ready()) {
    const bool wasTaring=sensors.taring;
    sensors.weightSample(scale.read(),now);
    if(wasTaring&&!sensors.taring&&sensors.zeroValid)Serial.println(F("EVENT,TARE_DONE"));
  }
  if(now-lastPressureSample>=20UL) {
    lastPressureSample=now;uint16_t sum=0;
    for(uint8_t i=0;i<8;++i)sum+=analogRead(A0);
    sensors.pressureSample((sum+4)/8,now);
  }
  const bool wasTaring=sensors.taring;
  const uint8_t reason=sensors.check(now,mode!='I');
  if(wasTaring&&!sensors.taring&&!sensors.zeroValid)Serial.println(F("EVENT,TARE_FAILED"));
  if(reason) {
    stopMotion();
    if(reason==SensorCore::TARGET_REACHED)Serial.println(F("EVENT,TARGET_REACHED"));
    else if(reason==SensorCore::WEIGHT_FAULT)Serial.println(F("EVENT,WEIGHT_FAULT"));
    else Serial.println(F("EVENT,PRESSURE_FAULT"));
    reportState();
  }
  updateMotion(now);
  if (now - lastReport >= 200UL) { lastReport = now; reportState(); }
  // 5 Hz sensor telemetry and 5 Hz state reports, staggered for 9600 baud.
  if(now-lastSensorReport>=200UL && now-lastReport>=80UL) {
    lastSensorReport=now;reportSensors(now);
  }
}
