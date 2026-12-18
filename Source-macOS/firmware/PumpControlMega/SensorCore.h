#pragma once
#include <stdint.h>
#include <math.h>

// Hardware-independent sensor/stop logic, also exercised by host-side C++ tests.
struct SensorCore {
  enum Reason { NONE=0, TARGET_REACHED=1, WEIGHT_FAULT=2, PRESSURE_FAULT=3,
                LINK_TIMEOUT=4, MANUAL_STOP=5 };
  float countsPerGram = 412.68f;
  uint16_t referenceMv=5000, zeroMv=500, fullMv=4500;
  int32_t raw=0, offset=0, massMg=0, pressurePa=0;
  uint16_t adc=0;
  uint32_t weightAt=0, pressureAt=0, targetMg=0;
  uint32_t tareStarted=0;
  bool hasWeight=false, hasPressure=false, zeroValid=false, taring=false;
  bool armed=false, latched=false, weightValid=false, pressureValid=false;
  uint8_t reason=NONE, tareCount=0, reachedCount=0;
  int64_t tareSum=0;

  bool configure(uint32_t factorMilli, uint32_t ref, uint32_t zero, uint32_t full) {
    if(factorMilli<1000UL || factorMilli>1000000000UL || ref<4000 || ref>5500 ||
       zero>1500 || full>5000 || full>ref || full<zero+1000) return false;
    countsPerGram=factorMilli/1000.0f; referenceMv=ref; zeroMv=zero; fullMv=full;
    disarm(); zeroValid=false; taring=false; hasWeight=false; hasPressure=false;
    return true;
  }
  void disarm() { armed=false;latched=false;reason=NONE;targetMg=0;reachedCount=0; }
  void manualStop() { if(armed)reason=MANUAL_STOP;armed=false; }
  void startTare(uint32_t now=0) {
    disarm();zeroValid=false;taring=true;tareSum=0;tareCount=0;massMg=0;
    tareStarted=now;
  }
  bool weightFresh(uint32_t now) const {
    return hasWeight && weightValid && (uint32_t)(now-weightAt)<=1000UL;
  }
  bool pressureFresh(uint32_t now) const {
    return hasPressure && pressureValid && (uint32_t)(now-pressureAt)<=500UL;
  }
  void weightSample(int32_t value,uint32_t now) {
    raw=value;weightAt=now;hasWeight=true;
    weightValid=value>-8388600L && value<8388600L && value!=-1 && value!=0;
    if(!weightValid) {reachedCount=0;return;}
    if(taring) {
      tareSum+=value;
      if(++tareCount>=20) {offset=(int32_t)(tareSum/20);zeroValid=true;taring=false;}
    }
    if(zeroValid) {
      const float mg=((float)value-(float)offset)*1000.0f/countsPerGram;
      if(!isfinite(mg) || fabs(mg)>20000000.0f) {weightValid=false;return;}
      massMg=(int32_t)lroundf(mg);
      if(armed && massMg>=(int32_t)targetMg) {
        if(reachedCount<2)++reachedCount;
      } else reachedCount=0;
    }
  }
  void pressureSample(uint16_t value,uint32_t now) {
    adc=value;pressureAt=now;hasPressure=true;
    // AVR int is 16-bit: convert BEFORE multiplying to avoid unsigned overflow.
    const float mv=static_cast<float>(value)*referenceMv/1023.0f;
    pressurePa=(int32_t)lroundf((mv-zeroMv)*10000.0f/(fullMv-zeroMv));
    // Allow a modest negative zero offset; do not silently auto-zero or clamp it.
    pressureValid=mv>=300.0f && mv<=4700.0f && pressurePa<10000L;
  }
  bool arm(uint32_t target,uint32_t now) {
    if(target<10UL || target>5000000UL || !zeroValid || taring ||
       !weightFresh(now) || !pressureFresh(now) || massMg>=(int32_t)target) return false;
    disarm();targetMg=target;armed=true;return true;
  }
  uint8_t check(uint32_t now,bool running) {
    if(taring && ((hasWeight && (uint32_t)(now-weightAt)>1000UL) ||
                  (uint32_t)(now-tareStarted)>5000UL)) {
      taring=false;zeroValid=false;
    }
    if(!armed || !running)return NONE;
    uint8_t result=NONE;
    if(!weightFresh(now)||!zeroValid)result=WEIGHT_FAULT;
    else if(!pressureFresh(now))result=PRESSURE_FAULT;
    else if(reachedCount>=2)result=TARGET_REACHED;
    if(result) {reason=result;armed=false;latched=true;}
    return result;
  }
  uint8_t flags(uint32_t now) const {
    return (weightFresh(now)?1:0)|(zeroValid?2:0)|(pressureFresh(now)?4:0)|
           (taring?8:0)|(armed?16:0)|(latched?32:0);
  }
};
