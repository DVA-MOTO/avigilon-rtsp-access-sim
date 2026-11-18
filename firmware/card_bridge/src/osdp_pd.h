#pragma once
#include <Arduino.h>

void osdp_init(uint32_t baudrate = 9600);
bool osdp_queue_raw_hex(uint8_t pd_address, uint16_t bit_count, const char* hex_payload);
void osdp_poll_service();
