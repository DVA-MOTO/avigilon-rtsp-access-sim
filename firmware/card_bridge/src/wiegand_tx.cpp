#include "wiegand_tx.h"
#include "bridge_pins.h"

namespace {
bool resolve_channel_pins(uint8_t channel, uint8_t& d0_pin, uint8_t& d1_pin) {
    switch (channel) {
        case 1: d0_pin = CH1_D0_PIN; d1_pin = CH1_D1_PIN; return true;
        case 2: d0_pin = CH2_D0_PIN; d1_pin = CH2_D1_PIN; return true;
        case 3: d0_pin = CH3_D0_PIN; d1_pin = CH3_D1_PIN; return true;
        case 4: d0_pin = CH4_D0_PIN; d1_pin = CH4_D1_PIN; return true;
        default: return false;
    }
}
}  // namespace

void wiegand_init_safe_pins() {
    const uint8_t all_pins[] = {
        CH1_D0_PIN, CH1_D1_PIN,
        CH2_D0_PIN, CH2_D1_PIN,
        CH3_D0_PIN, CH3_D1_PIN,
        CH4_D0_PIN, CH4_D1_PIN
    };
    for (uint8_t pin : all_pins) {
        pinMode(pin, OUTPUT);
        digitalWrite(pin, LOW);  // Idle LOW keeps optocoupler open -> panel lines remain High-Z 5V
    }
}

bool wiegand_transmit(uint8_t channel, const char* bitstring, uint32_t pulse_width_us, uint32_t pulse_interval_us) {
    uint8_t d0_pin = 0;
    uint8_t d1_pin = 0;
    if (!resolve_channel_pins(channel, d0_pin, d1_pin) || bitstring == nullptr) {
        return false;
    }

    const uint32_t pw = constrain(pulse_width_us, 20UL, 500UL);
    const uint32_t pi = constrain(pulse_interval_us, 200UL, 10000UL);
    const uint32_t inter_delay = (pi > pw) ? (pi - pw) : 100UL;

    for (size_t i = 0; bitstring[i] != '\0'; ++i) {
        const char bit = bitstring[i];
        if (bit != '0' && bit != '1') {
            return false;
        }
        const uint8_t active_pin = (bit == '0') ? d0_pin : d1_pin;

        noInterrupts();
        digitalWrite(active_pin, HIGH);
        delayMicroseconds(pw);
        digitalWrite(active_pin, LOW);
        interrupts();

        if (bitstring[i + 1] != '\0') {
            delayMicroseconds(inter_delay);
        }
        if ((i & 0x0F) == 0x0F) {
            rp2040.wdt_reset();
        }
    }
    return true;
}
