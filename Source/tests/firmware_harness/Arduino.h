#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <string>
using byte=uint8_t;
constexpr int LOW=0,HIGH=1,INPUT=0,OUTPUT=1,INPUT_PULLUP=2,A0=54,DEFAULT=1;
#define F(x) x
extern uint32_t fakeNow;
extern int fakePressure;
extern int fakePwm[80];
extern uint8_t SREG;
extern bool fakeWeightReady;
extern int32_t fakeWeightValue;
extern int fakeClockState,fakeClockPulses;
inline uint32_t millis(){return fakeNow;}
inline void pinMode(int,int){}
inline void digitalWrite(int pin,int state){
  if(pin==22){
    fakeClockState=state;
    if(state==HIGH)++fakeClockPulses;
    else if(fakeClockPulses==25){fakeClockPulses=0;fakeWeightReady=false;}
  }
}
inline int digitalRead(int pin){
  if(pin!=24)return HIGH;
  if(fakeClockState==HIGH&&fakeClockPulses>=1&&fakeClockPulses<=24)
    return ((uint32_t)fakeWeightValue>>(24-fakeClockPulses))&1;
  return fakeWeightReady?LOW:HIGH;
}
inline void delayMicroseconds(int){}
inline void noInterrupts(){}
inline void analogWrite(int pin,int value){fakePwm[pin]=value;}
inline void analogReference(int){}
inline int analogRead(int){return fakePressure;}
template<class T,class U> auto min(T a,U b)->decltype(a+b){return a<b?a:b;}
template<class T,class U> auto max(T a,U b)->decltype(a+b){return a>b?a:b;}
inline int constrain(int x,int a,int b){return x<a?a:x>b?b:x;}
struct FakeSerial {
  std::string output;
  int baud=0;
  void begin(int value){baud=value;}
  int available(){return 0;}
  int read(){return -1;}
  void print(const char *s){output+=s;}
  void print(char *s){output+=s;}
  void print(char c){output+=c;}
  void print(uint8_t n){output+=std::to_string((unsigned)n);}
  template<class T>void print(T n){output+=std::to_string(n);}
  template<class T>void println(T n){print(n);output+='\n';}
};
extern FakeSerial Serial;
