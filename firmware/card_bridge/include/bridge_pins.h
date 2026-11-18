#pragma once
#include <Arduino.h>

// Optocoupler-isolated Wiegand output channels (Active HIGH drives 6N137 LED -> pulls panel D0/D1 LOW)
constexpr uint8_t CH1_D0_PIN = 2;   // Mercury MP1501 Reader Port 1 D0
constexpr uint8_t CH1_D1_PIN = 3;   // Mercury MP1501 Reader Port 1 D1
constexpr uint8_t CH2_D0_PIN = 4;   // Mercury MP1501 Reader Port 2 D0
constexpr uint8_t CH2_D1_PIN = 5;   // Mercury MP1501 Reader Port 2 D1
constexpr uint8_t CH3_D0_PIN = 6;   // Avigilon OP-CR-SDC Reader D0
constexpr uint8_t CH3_D1_PIN = 7;   // Avigilon OP-CR-SDC Reader D1
constexpr uint8_t CH4_D0_PIN = 8;   // Spare Channel 4 D0
constexpr uint8_t CH4_D1_PIN = 9;   // Spare Channel 4 D1

// RS-485 OSDP UART1 interface (connects to isolated RS-485 transceiver)
constexpr uint8_t RS485_TX_PIN = 12;
constexpr uint8_t RS485_RX_PIN = 13;
constexpr uint8_t RS485_DE_PIN = 14;

constexpr uint8_t STATUS_LED_PIN = LED_BUILTIN;
constexpr uint32_t WDT_TIMEOUT_MS = 500;
