#pragma once
#include <Arduino.h>

void wiegand_init_safe_pins();
bool wiegand_transmit(uint8_t channel, const char* bitstring, uint32_t pulse_width_us, uint32_t pulse_interval_us);
