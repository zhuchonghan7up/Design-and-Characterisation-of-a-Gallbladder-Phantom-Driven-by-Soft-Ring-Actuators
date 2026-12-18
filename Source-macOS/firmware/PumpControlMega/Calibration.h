#pragma once
#include <Arduino.h>

// Summary!B18:B30 / J18:J30: measured Valve 1 voltage curve.
// Shared temporarily by channels selected by the RUN calibration mask.
// Below raw PWM 70: assumed linear segment from (0,0 mV) to (70,740 mV).
const uint8_t CAL_RAW[] = {0,70,75,80,85,90,95,100,105,110,115,120,125,130};
const uint16_t CAL_MV[] = {0,740,820,910,1000,1100,1220,1340,1470,1620,1790,1970,2160,2360};
const uint8_t CAL_MAX_TARGET = 120;

uint8_t compensatedPWM(uint8_t target) {
  if (!target) return 0; // STOP/Exh always remain zero.
  // Input is validated before RUN; cap here as an additional bound.
  target = min(target, CAL_MAX_TARGET);
  uint32_t voltageScaled = (uint32_t)target * 5000UL;
  for (uint8_t i = 1; i < sizeof(CAL_RAW); ++i) {
    if (voltageScaled <= (uint32_t)CAL_MV[i] * 255UL) {
      uint32_t denominator = (uint32_t)(CAL_MV[i] - CAL_MV[i-1]) * 255UL;
      uint32_t numerator = (uint32_t)(CAL_RAW[i] - CAL_RAW[i-1]) *
          (voltageScaled - (uint32_t)CAL_MV[i-1] * 255UL);
      return CAL_RAW[i-1] + (numerator + denominator / 2UL) / denominator;
    }
  }
  return 130;
}
