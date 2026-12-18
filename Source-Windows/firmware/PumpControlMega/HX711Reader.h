#pragma once
#include <Arduino.h>

// Bounded HX711 channel-A / gain-128 reader. No wait loop can block pump control.
// 24 signed data bits followed by one gain-selection clock pulse.
class HX711Reader {
  uint8_t dataPin,clockPin;
public:
  void begin(uint8_t data,uint8_t clock) {
    dataPin=data;clockPin=clock;
    digitalWrite(clockPin,LOW);pinMode(clockPin,OUTPUT);
    pinMode(dataPin,INPUT_PULLUP);
  }
  bool is_ready() const {return digitalRead(dataPin)==LOW;}
  int32_t read() {
    uint32_t value=0;
    const uint8_t previousInterruptState=SREG;
    noInterrupts();
    for(uint8_t i=0;i<24;++i) {
      digitalWrite(clockPin,HIGH);delayMicroseconds(1);
      value=(value<<1)|(digitalRead(dataPin)?1UL:0UL);
      digitalWrite(clockPin,LOW);delayMicroseconds(1);
    }
    digitalWrite(clockPin,HIGH);delayMicroseconds(1);
    digitalWrite(clockPin,LOW);delayMicroseconds(1);
    SREG=previousInterruptState;
    if(value&0x800000UL)value|=0xff000000UL;
    return (int32_t)value;
  }
};
