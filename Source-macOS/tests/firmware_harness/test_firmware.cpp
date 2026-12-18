#include "Arduino.h"
#include <assert.h>
#include <iostream>
#include <vector>
uint32_t fakeNow=0;
int fakePressure=97;
int fakePwm[80]={0};
uint8_t SREG=0;
bool fakeWeightReady=false;
int32_t fakeWeightValue=-406455;
int fakeClockState=0,fakeClockPulses=0;
FakeSerial Serial;
#include "../../firmware/PumpControlMega/PumpControlMega.ino"

void cmd(const char *s){std::vector<char> v(s,s+strlen(s)+1);command(v.data());}
void advance(unsigned ms,int32_t raw=-406455,bool weight=true){
  for(unsigned n=0;n<ms;n+=10){
    fakeNow+=10;
    if(weight&&fakeNow%100==0){fakeWeightValue=raw;fakeWeightReady=true;}
    loop();
  }
}
void off(){for(int pin=5;pin<=8;++pin)assert(fakePwm[pin]==0);assert(mode=='I');}
const char *run="RUN P 80 1000 2000 0 500 1000 1500 15";

void expectChannels(int a,int b,int c,int d) {
  const int expected[]={a,b,c,d};
  const int physicalPins[]={5,6,7,8};
  for(int i=0;i<4;++i) {
    assert(targets[i]==expected[i]);
    const int raw=(calibrationMask&(1<<i))?compensatedPWM(expected[i]):expected[i];
    assert(fakePwm[physicalPins[i]]==raw);
  }
}
void verifyChannelMapping() {
  // Test actual command parsing, logical state and hardware pin writes, not just PINS.
  for(int i=0;i<4;++i) {
    std::string line="RUN N "+std::to_string(1<<i)+" 40 1000 0 50 1000 0 60 1000 0 70 1000 0 0";
    cmd(line.c_str());updateMotion(millis());
    expectChannels(i==0?40:0,i==1?50:0,i==2?60:0,i==3?70:0);
    Serial.output.clear();reportState();
    if(i==2)assert(Serial.output.find("STATE,N,0,0,0,60,0,0,0,60,0,")!=std::string::npos);
    if(i==3)assert(Serial.output.find("STATE,N,0,0,0,0,70,0,0,0,70,")!=std::string::npos);
    cmd("STOP");off();
  }
  cmd("RUN P 80 100 400 0 100 200 300 0");updateMotion(millis());
  expectChannels(80,0,0,0);
  advance(100);expectChannels(0,80,0,0);
  advance(100);expectChannels(0,0,80,0);
  advance(100);expectChannels(0,0,0,80);
  cmd("STOP");off();
  cmd("RUN G 40 50 10 100 100 100 0");
  expectChannels(40,0,0,0);
  advance(100);expectChannels(40,40,0,0);
  advance(100);expectChannels(40,40,40,0);
  advance(100);expectChannels(40,40,40,40);
  cmd("STOP");off();
  cmd("RUN S 40 40 60 10 100 0 0");expectChannels(40,40,40,40);
  advance(100);expectChannels(50,50,50,50);cmd("STOP");off();
  // Compensation bits stay attached to logical Tube 3, D7.
  cmd("RUN N 12 40 1000 0 50 1000 0 60 1000 0 70 1000 0 4");updateMotion(millis());
  expectChannels(0,0,60,70);cmd("STOP");off();
}

void expectHoldCapabilities() {
  assert(Serial.output.find("CAPS,PROGRESSIVE_HOLD\n")!=std::string::npos);
  assert(Serial.output.find("CAPS,INDIVIDUAL_HOLD\n")!=std::string::npos);
}

void verifyProgressiveHold() {
  // Clamp a non-divisible last increment, keeping the normal tube order.
  const char *request="RUNH G 40 65 20 100 0 100 5";
  Serial.output.clear();cmd(request);
  assert(Serial.output.find("OK,RUNH,G\n")!=std::string::npos);
  assert(Serial.output.find(std::string(",0,0,")+request)!=std::string::npos);
  expectChannels(40,0,0,0);
  advance(400);expectChannels(60,40,40,40);
  advance(400);expectChannels(65,60,60,60);
  advance(290);expectChannels(65,65,65,60);assert(stage==0);
  advance(10);expectChannels(65,65,65,65);assert(stage==3);
  Serial.output.clear();reportState();reportSensors(millis());
  assert(Serial.output.find("STATE,G,3,65,65,65,65,")!=std::string::npos);
  assert(Serial.output.find(",G,1100,0,holding\n")!=std::string::npos);
  for(int i=0;i<6;++i) {
    cmd("KEEPALIVE");advance(1000);expectChannels(65,65,65,65);
    assert(stage==3 && completedCycles==0);
  }
  // An ordinary RUN must restore timed peak/recovery.
  cmd("RUN G 40 40 10 100 100 100 0");
  advance(400);expectChannels(40,40,40,40);assert(stage==1);
  advance(100);expectChannels(0,0,0,0);assert(stage==2);
  advance(100);expectChannels(40,0,0,0);assert(completedCycles==1);
  cmd("STOP");off();
  // Equal initial/maximum must still wait for the fourth channel.
  cmd("RUNH G 120 120 5 100 30 10 15");
  advance(290);expectChannels(120,120,120,0);assert(stage==0);
  advance(10);expectChannels(120,120,120,120);assert(stage==3);
  cmd("STOP");off();
  cmd("RUNH G 40 121 10 100 50 50 15");off();
  cmd(request);advance(5000);off();assert(sensors.reason==SensorCore::LINK_TIMEOUT);
  cmd("DISARM");
}

void verifyIndividualHold() {
  const char *request="RUNH N 10 40 10 90 67 20 80 80 30 70 120 40 60 2";
  Serial.output.clear();cmd(request);
  assert(Serial.output.find("OK,RUNH,N\n")!=std::string::npos);
  assert(Serial.output.find(std::string(",0,0,")+request)!=std::string::npos);
  assert(stage==2);expectChannels(0,67,0,120);
  advance(50);expectChannels(0,67,0,120); // Both would be off without hold.
  Serial.output.clear();reportState();reportSensors(millis());
  assert(Serial.output.find("STATE,N,2,0,67,0,120,")!=std::string::npos);
  assert(Serial.output.find(",N,50,-1,holding\n")!=std::string::npos);
  for(int i=0;i<6;++i) {
    cmd("KEEPALIVE");advance(1000);expectChannels(0,67,0,120);
  }
  cmd("RUN N 5 40 10 90 67 20 80 80 30 70 120 40 60 2");
  updateMotion(millis());expectChannels(40,0,80,0);assert(stage==0);
  advance(50);expectChannels(0,0,0,0);
  cmd("STOP");off();
  cmd("RUNH N 0 40 10 90 67 20 80 80 30 70 120 40 60 2");off();
  cmd(request);cmd("STOP");off();
  cmd(request);advance(5000);off();assert(sensors.reason==SensorCore::LINK_TIMEOUT);
  cmd("DISARM");
}

void verifyTonicHold() {
  // Non-divisible increments clamp exactly to the maximum and stay there.
  cmd("RUNH S 40 40 65 10 100 0 0");
  expectChannels(40,40,40,40);
  advance(100);expectChannels(50,50,50,50);
  advance(100);expectChannels(60,60,60,60);
  advance(100);expectChannels(65,65,65,65);assert(stage==2);
  for(int i=0;i<8;++i) {
    cmd("KEEPALIVE");advance(1000);expectChannels(65,65,65,65);
  }
  assert(Serial.output.find("OK,RUNH,S")!=std::string::npos);
  Serial.output.clear();reportState();
  assert(Serial.output.find("STATE,S,2,65,65,65,65,")!=std::string::npos);
  // An ordinary RUN replaces the hold with the original up/down cycle.
  cmd("RUN S 40 40 60 10 100 0 0");
  advance(200);expectChannels(60,60,60,60);
  advance(100);expectChannels(50,50,50,50);
  cmd("STOP");off();assert(!tonicHold);
  // Off intervals apply during the ascent, but never interrupt peak hold.
  cmd("RUNH S 40 40 60 10 100 50 0");
  advance(100);expectChannels(0,0,0,0);
  advance(50);expectChannels(50,50,50,50);
  advance(100);expectChannels(0,0,0,0);
  advance(50);expectChannels(60,60,60,60);assert(stage==2);
  advance(500);expectChannels(60,60,60,60);
  cmd("STOP");off();
  cmd("RUNH S 60 40 60 10 100 50 0");
  assert(stage==2);advance(300);expectChannels(60,60,60,60);
  cmd("STOP");off();
  cmd("RUNH P 80 1000 2000 0 500 1000 1500 15");off();
  // A new P/N/G run must clear the hold flag.
  cmd("RUNH S 40 40 60 10 100 0 0");advance(200);
  cmd(run);assert(mode=='P'&&!tonicHold);cmd("STOP");off();
  // The firmware watchdog still terminates a peak hold.
  cmd("RUNH S 40 40 60 10 100 0 0");advance(5100);
  off();assert(sensors.reason==SensorCore::LINK_TIMEOUT);
  cmd("DISARM");
}


void verifyTonicFixed() {
  assert(Serial.output.find("CAPS,TONIC_FIXED")!=std::string::npos);
  // Starting PWM = maximum, increment 0: on 100 ms, off 50 ms, repeat at one level.
  cmd("RUN S 80 80 80 0 100 50 0");assert(Serial.output.find("OK,RUN,S")!=std::string::npos);
  assert(tonicFixed);expectChannels(80,80,80,80);
  advance(100);expectChannels(0,0,0,0);
  advance(50);expectChannels(80,80,80,80);assert(completedCycles==1);
  advance(150);expectChannels(80,80,80,80);assert(completedCycles==2);
  cmd("STOP");off();assert(!tonicFixed);
  // Off interval 0 keeps the level on continuously.
  cmd("RUN S 60 60 60 0 100 0 0");
  advance(500);expectChannels(60,60,60,60);
  cmd("STOP");off();
  // Increment 0 is still rejected for a ramp.
  cmd("RUN S 40 40 60 0 100 0 0");off();
  // Hold at maximum with a fixed level holds at once.
  cmd("RUNH S 70 70 70 0 100 50 0");assert(stage==2);
  advance(300);expectChannels(70,70,70,70);
  cmd("STOP");off();
}

void verifyPeristalticHold() {
  assert(Serial.output.find("CAPS,PERISTALTIC_HOLD")!=std::string::npos);
  cmd("RUNP P 80 1000 2000 0 500 1000 1500 0");
  updateMotion(millis());expectChannels(80,0,0,80);
  advance(1990);expectChannels(0,0,80,80);assert(stage!=2);
  advance(10);expectChannels(80,80,80,80);assert(stage==2);
  assert(Serial.output.find("OK,RUNP,P")!=std::string::npos);
  for(int i=0;i<8;++i){cmd("KEEPALIVE");advance(1000);expectChannels(80,80,80,80);}
  cmd("STOP");off();assert(!peristalticHold);
  cmd("RUN P 80 1000 2000 0 500 1000 1500 0");
  advance(2000);expectChannels(80,0,0,80);assert(!peristalticHold);
  cmd("STOP");off();
  cmd("RUNP S 40 40 60 10 100 0 0");off();
  cmd("RUNP P 80 100 200 0 50 100 150 15");
  advance(200);expectChannels(80,80,80,80);
  advance(5100);off();assert(sensors.reason==SensorCore::LINK_TIMEOUT);
  cmd("DISARM");
  fakeNow=0xffffff00UL;
  cmd("RUNP P 80 100 400 0 100 200 300 0");
  advance(400);expectChannels(80,80,80,80);assert(stage==2);
  cmd("STOP");off();
  fakeNow=1000; // Restore 10 ms alignment for the sensor fixture.
}

void verifyRamp() {
  cmd("RUNR P 80 500 1000 0 200 400 600 0 40 10 100 0");
  updateMotion(millis());expectChannels(40,0,0,0);
  advance(100);expectChannels(50,0,0,0);
  advance(300);expectChannels(80,60,40,0);
  advance(100);expectChannels(0,70,50,0);
  advance(500);expectChannels(40,0,0,80);
  cmd("STOP");off();assert(!rampEnabled);
  cmd("RUNR P 80 500 1000 0 200 400 600 15 40 10 100 1");
  advance(990);int last[4];for(int i=0;i<4;++i)last[i]=targets[i];
  advance(10);for(int i=0;i<4;++i)assert(targets[i]==last[i]);
  advance(800);expectChannels(80,80,80,80);assert(stage==2);
  cmd("KEEPALIVE");advance(1000);expectChannels(80,80,80,80);
  cmd("STOP");off();
  cmd("RUNR P 80 100 1000 0 200 400 600 0 40 10 100 0");off();
  cmd("RUNR P 80 500 1000 0 200 400 600 0 40 0 100 0");off();
  cmd("RUNR P 80 500 1000 0 200 400 600 0 40 10 100 1");
  advance(5100);off();assert(sensors.reason==SensorCore::LINK_TIMEOUT);cmd("DISARM");
}

void verifyCycleCounts() {
  cmd("RUN P 80 100 400 0 100 200 300 0");
  uint32_t id=runId;
  advance(390);assert(completedCycles==0);
  advance(10);assert(completedCycles==1);
  advance(400);assert(completedCycles==2);
  cmd("STOP");assert(completedCycles==2 && stoppedElapsed==800);
  advance(100);assert(completedCycles==2 && stoppedElapsed==800);
  Serial.output.clear();reportSensors(millis());
  assert(Serial.output.find(",P,800,2,stopped")!=std::string::npos);
  cmd("RUNP P 80 100 400 0 100 200 300 0");assert(runId==id+1&&completedCycles==0);
  advance(1200);assert(completedCycles==1);cmd("STOP");
  // Initial PWM below the lower bound must not count as a completed cycle.
  cmd("RUN S 30 40 60 5 100 0 0");advance(100);assert(completedCycles==0);
  advance(400);assert(completedCycles==0);advance(400);assert(completedCycles==1);
  advance(800);assert(completedCycles==2);cmd("STOP");
  // Count only when the lower output is applied, after its off interval.
  cmd("RUN S 40 40 60 10 100 50 0");advance(550);assert(completedCycles==0);
  advance(50);assert(completedCycles==1);cmd("STOP");
  cmd("RUNH S 40 40 60 10 100 0 0");advance(1000);assert(completedCycles==0);cmd("STOP");
  cmd("RUN G 40 50 10 100 100 100 0");advance(990);assert(completedCycles==0);
  advance(10);assert(completedCycles==1);advance(1000);assert(completedCycles==2);cmd("STOP");
  cmd("RUN N 1 40 100 0 40 100 0 40 100 0 40 100 0 0");
  advance(200);Serial.output.clear();reportSensors(millis());
  assert(Serial.output.find(",N,200,-1,unsupported")!=std::string::npos);cmd("STOP");
}

void verifyRunConfiguration() {
  const char *expected="RUNR P 80 500 1000 0 200 400 600 15 40 10 100 1";
  Serial.output.clear();cmd(expected);
  assert(!strcmp(acceptedCommand,expected));
  assert(Serial.output.find(std::string(",0,0,")+expected)!=std::string::npos);
  uint32_t id=runId;
  cmd("RUNR P 80 100 1000 0 200 400 600 0 40 0 100 0");
  assert(runId==id && !strcmp(acceptedCommand,expected));
  cmd("STOP");Serial.output.clear();cmd("PING");
  assert(Serial.output.find(expected)!=std::string::npos);
  Serial.output.clear();cmd("HELLO");
  assert(Serial.output.find(expected)!=std::string::npos);
}

int main(){
  setup();off();assert(Serial.baud==9600);
  assert(WEIGHT_DATA_PIN==24&&WEIGHT_CLOCK_PIN==22);
  expectHoldCapabilities();
  Serial.output.clear();cmd("HELLO");expectHoldCapabilities();
  Serial.output.clear();
  cmd("PING");assert(Serial.output.find("FIRMWARE PUMP_UI_4")!=std::string::npos);
  expectHoldCapabilities();
  verifyTonicFixed();
  verifyPeristalticHold();
  verifyRamp();
  verifyCycleCounts();
  verifyRunConfiguration();
  verifyChannelMapping();
  verifyTonicHold();
  verifyProgressiveHold();
  verifyIndividualHold();
  cmd("ARM 1000");assert(!sensors.armed);
  cmd("SENSORCFG 412680 5000 500 4500");
  advance(200);
  cmd("TARE");assert(sensors.taring);
  advance(2100);
  assert(sensors.zeroValid&&!sensors.taring&&sensors.offset==-406455);
  assert(Serial.output.find("EVENT,TARE_DONE")!=std::string::npos);
  // Target-stop and sensor checks remain active throughout both indefinite holds.
  cmd("ARM 1000");assert(sensors.armed);
  cmd("RUNH G 50 50 10 10 0 10 0");advance(30);assert(mode=='G'&&stage==3);
  advance(200,-406042);off();assert(sensors.reason==SensorCore::TARGET_REACHED);
  cmd("DISARM");advance(200);cmd("ARM 1000");assert(sensors.armed);
  cmd("RUNH N 2 40 10 90 67 20 80 80 30 70 120 40 60 2");
  expectChannels(0,67,0,0);assert(mode=='N'&&stage==2);
  fakePressure=0;advance(30);off();assert(sensors.reason==SensorCore::PRESSURE_FAULT);
  fakePressure=97;cmd("DISARM");advance(200);
  cmd("ARM 1000");assert(sensors.armed);
  cmd("RUNP P 60 10 20 0 5 10 15 0");advance(30);
  assert(mode=='P'&&stage==2);assert(fakePwm[5]>0);
  const int32_t offset=sensors.offset;
  cmd("TARE");assert(!sensors.taring&&sensors.offset==offset);
  cmd("SENSORCFG 1000 5000 500 4500");assert(sensors.countsPerGram>412);
  advance(200,-406042);
  off();assert(sensors.reason==SensorCore::TARGET_REACHED&&sensors.latched);
  cmd(run);off(); // A target stop stays latched until an explicit user action.
  cmd("DISARM");advance(200);
  cmd("ARM 1000");assert(sensors.armed);cmd("RUNH S 40 40 60 10 10 0 0");
  advance(1200,-406455,false);
  off();assert(sensors.reason==SensorCore::WEIGHT_FAULT);
  cmd("DISARM");advance(200);cmd("ARM 1000");cmd("RUNH S 40 40 60 10 10 0 0");
  fakePressure=0;advance(30);off();assert(sensors.reason==SensorCore::PRESSURE_FAULT);
  fakePressure=97;cmd("DISARM");advance(200);cmd(run);
  advance(5100);off();assert(sensors.reason==SensorCore::LINK_TIMEOUT);
  cmd("DISARM");advance(200);cmd("TARE");advance(5100,0);
  assert(!sensors.taring&&!sensors.zeroValid);
  assert(Serial.output.find("EVENT,TARE_FAILED")!=std::string::npos);
  SensorCore wrapped;
  wrapped.pressureSample(97,0xfffffff0UL);
  wrapped.weightSample(-406455,0xfffffff0UL);
  assert(wrapped.weightFresh(20)&&wrapped.pressureFresh(20));
  std::cout<<"FIRMWARE_INTEGRATION_PASS: actual sketch commands, pins, tare, target stop, latch, sensor faults, watchdog, tare timeout, clock wrap\n";
}
