#include <Arduino.h>
#include <cstring>
#include "bridge_pins.h"
#include "wiegand_tx.h"
#include "osdp_pd.h"

namespace {
char g_line_buf[512];
size_t g_line_len = 0;

bool extract_string_field(const char* json, const char* key, char* out, size_t out_size) {
    char pattern[32];
    snprintf(pattern, sizeof(pattern), "\"%s\":\"", key);
    const char* start = strstr(json, pattern);
    if (!start) return false;
    start += strlen(pattern);
    const char* end = strchr(start, '"');
    if (!end) return false;
    const size_t len = static_cast<size_t>(end - start);
    if (len >= out_size) return false;
    memcpy(out, start, len);
    out[len] = '\0';
    return true;
}

bool extract_int_field(const char* json, const char* key, long& out) {
    char pattern[32];
    snprintf(pattern, sizeof(pattern), "\"%s\":", key);
    const char* start = strstr(json, pattern);
    if (!start) return false;
    start += strlen(pattern);
    char* endptr = nullptr;
    out = strtol(start, &endptr, 10);
    return endptr != start;
}

void process_command(const char* line) {
    char cmd[24] = {0};
    if (!extract_string_field(line, "cmd", cmd, sizeof(cmd))) {
        Serial.println("{\"ok\":false,\"err\":\"missing_cmd\"}");
        return;
    }

    if (strcmp(cmd, "PING") == 0) {
        Serial.println("{\"ok\":true,\"fw\":\"" FW_VERSION "\"}");
        return;
    }

    if (strcmp(cmd, "WIEGAND") == 0) {
        long ch = 1;
        long pw = 50;
        long pi = 1000;
        char bits[260] = {0};
        extract_int_field(line, "ch", ch);
        extract_int_field(line, "pw", pw);
        extract_int_field(line, "pi", pi);
        if (!extract_string_field(line, "bits", bits, sizeof(bits))) {
            Serial.println("{\"ok\":false,\"err\":\"missing_bits\"}");
            return;
        }
        digitalWrite(STATUS_LED_PIN, HIGH);
        const bool ok = wiegand_transmit(static_cast<uint8_t>(ch), bits, static_cast<uint32_t>(pw), static_cast<uint32_t>(pi));
        digitalWrite(STATUS_LED_PIN, LOW);
        if (ok) {
            Serial.printf("{\"ok\":true,\"cmd\":\"WIEGAND\",\"ch\":%ld,\"len\":%u}\n", ch, static_cast<unsigned>(strlen(bits)));
        } else {
            Serial.println("{\"ok\":false,\"err\":\"wiegand_tx_failed\"}");
        }
        return;
    }

    if (strcmp(cmd, "OSDP_RAW") == 0) {
        long addr = 0;
        long bits = 26;
        char hex[96] = {0};
        extract_int_field(line, "addr", addr);
        extract_int_field(line, "bits", bits);
        if (!extract_string_field(line, "hex", hex, sizeof(hex))) {
            Serial.println("{\"ok\":false,\"err\":\"missing_hex\"}");
            return;
        }
        const bool ok = osdp_queue_raw_hex(static_cast<uint8_t>(addr), static_cast<uint16_t>(bits), hex);
        if (ok) {
            Serial.printf("{\"ok\":true,\"cmd\":\"OSDP_RAW\",\"addr\":%ld}\n", addr);
        } else {
            Serial.println("{\"ok\":false,\"err\":\"osdp_queue_failed\"}");
        }
        return;
    }

    Serial.println("{\"ok\":false,\"err\":\"unknown_cmd\"}");
}
}  // namespace

void setup() {
    wiegand_init_safe_pins();
    pinMode(STATUS_LED_PIN, OUTPUT);
    digitalWrite(STATUS_LED_PIN, LOW);

    Serial.begin(115200);
    osdp_init(9600);
    rp2040.wdt_begin(WDT_TIMEOUT_MS);
}

void loop() {
    rp2040.wdt_reset();
    osdp_poll_service();

    while (Serial.available() > 0) {
        const char c = static_cast<char>(Serial.read());
        if (c == '\r') continue;
        if (c == '\n') {
            if (g_line_len > 0) {
                g_line_buf[g_line_len] = '\0';
                process_command(g_line_buf);
                g_line_len = 0;
            }
        } else if (g_line_len < (sizeof(g_line_buf) - 1)) {
            g_line_buf[g_line_len++] = c;
        } else {
            g_line_len = 0;
        }
    }
}
