#include "osdp_pd.h"
#include "bridge_pins.h"
#include <cstring>

namespace {
constexpr uint8_t OSDP_SOM = 0x53;
constexpr uint8_t CMD_POLL = 0x60;
constexpr uint8_t CMD_ID   = 0x61;
constexpr uint8_t CMD_CAP  = 0x62;
constexpr uint8_t REPLY_ACK = 0x40;
constexpr uint8_t REPLY_PDID = 0x45;
constexpr uint8_t REPLY_PDCAP = 0x46;
constexpr uint8_t REPLY_RAW = 0x50;

struct QueuedCardRead {
    bool pending;
    uint8_t pd_address;
    uint16_t bit_count;
    uint8_t data[32];
    uint8_t data_len;
};

QueuedCardRead g_queued = {false, 0, 0, {0}, 0};
uint8_t g_rx_buf[128];
size_t g_rx_len = 0;

uint16_t calc_osdp_crc16(const uint8_t* buf, size_t len) {
    uint16_t crc = 0x1D0F;
    for (size_t i = 0; i < len; ++i) {
        crc ^= static_cast<uint16_t>(buf[i]) << 8;
        for (uint8_t b = 0; b < 8; ++b) {
            crc = (crc & 0x8000) ? ((crc << 1) ^ 0x1021) : (crc << 1);
        }
    }
    return crc;
}

void rs485_send_packet(uint8_t addr, uint8_t sqn, const uint8_t* payload, size_t payload_len) {
    uint8_t frame[96];
    const uint16_t total_len = static_cast<uint16_t>(5 + payload_len + 2);
    if (total_len > sizeof(frame)) return;

    frame[0] = OSDP_SOM;
    frame[1] = static_cast<uint8_t>(addr | 0x80);
    frame[2] = static_cast<uint8_t>(total_len & 0xFF);
    frame[3] = static_cast<uint8_t>((total_len >> 8) & 0xFF);
    frame[4] = static_cast<uint8_t>(0x04 | (sqn & 0x03));
    memcpy(&frame[5], payload, payload_len);

    const uint16_t crc = calc_osdp_crc16(frame, 5 + payload_len);
    frame[5 + payload_len] = static_cast<uint8_t>(crc & 0xFF);
    frame[6 + payload_len] = static_cast<uint8_t>((crc >> 8) & 0xFF);

    digitalWrite(RS485_DE_PIN, HIGH);
    delayMicroseconds(20);
    Serial1.write(frame, total_len);
    Serial1.flush();
    delayMicroseconds(20);
    digitalWrite(RS485_DE_PIN, LOW);
}

int hex_nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return 10 + (c - 'A');
    if (c >= 'a' && c <= 'f') return 10 + (c - 'a');
    return -1;
}
}  // namespace

void osdp_init(uint32_t baudrate) {
    pinMode(RS485_DE_PIN, OUTPUT);
    digitalWrite(RS485_DE_PIN, LOW);
    Serial1.setTX(RS485_TX_PIN);
    Serial1.setRX(RS485_RX_PIN);
    Serial1.begin(baudrate);
}

bool osdp_queue_raw_hex(uint8_t pd_address, uint16_t bit_count, const char* hex_payload) {
    if (hex_payload == nullptr) return false;
    const size_t hex_len = strlen(hex_payload);
    if (hex_len == 0 || (hex_len % 2) != 0 || (hex_len / 2) > sizeof(g_queued.data)) {
        return false;
    }
    const uint8_t byte_len = static_cast<uint8_t>(hex_len / 2);
    for (uint8_t i = 0; i < byte_len; ++i) {
        const int hi = hex_nibble(hex_payload[i * 2]);
        const int lo = hex_nibble(hex_payload[i * 2 + 1]);
        if (hi < 0 || lo < 0) return false;
        g_queued.data[i] = static_cast<uint8_t>((hi << 4) | lo);
    }
    g_queued.pd_address = pd_address & 0x7F;
    g_queued.bit_count = bit_count;
    g_queued.data_len = byte_len;
    g_queued.pending = true;
    return true;
}

void osdp_poll_service() {
    while (Serial1.available() > 0) {
        const uint8_t b = static_cast<uint8_t>(Serial1.read());
        if (g_rx_len == 0 && b != OSDP_SOM) continue;
        if (g_rx_len < sizeof(g_rx_buf)) {
            g_rx_buf[g_rx_len++] = b;
        } else {
            g_rx_len = 0;
        }

        if (g_rx_len >= 7) {
            const uint16_t expected_len = static_cast<uint16_t>(g_rx_buf[2]) | (static_cast<uint16_t>(g_rx_buf[3]) << 8);
            if (expected_len < 7 || expected_len > sizeof(g_rx_buf)) {
                g_rx_len = 0;
                continue;
            }
            if (g_rx_len >= expected_len) {
                const uint8_t addr = g_rx_buf[1] & 0x7F;
                const uint8_t sqn = g_rx_buf[4] & 0x03;
                const uint8_t cmd = g_rx_buf[5];

                if (cmd == CMD_POLL) {
                    if (g_queued.pending && g_queued.pd_address == addr) {
                        uint8_t raw_reply[40];
                        raw_reply[0] = REPLY_RAW;
                        raw_reply[1] = 0x00;  // Reader 0
                        raw_reply[2] = 0x01;  // Raw bit array
                        raw_reply[3] = static_cast<uint8_t>(g_queued.bit_count & 0xFF);
                        raw_reply[4] = static_cast<uint8_t>((g_queued.bit_count >> 8) & 0xFF);
                        memcpy(&raw_reply[5], g_queued.data, g_queued.data_len);
                        rs485_send_packet(addr, sqn, raw_reply, 5 + g_queued.data_len);
                        g_queued.pending = false;
                    } else {
                        const uint8_t ack = REPLY_ACK;
                        rs485_send_packet(addr, sqn, &ack, 1);
                    }
                } else if (cmd == CMD_ID) {
                    const uint8_t pdid[13] = {REPLY_PDID, 0x00, 0x06, 0x8E, 0x01, 0x01, 0x01, 0x00, 0x00, 0x01, 0x01, 0x00, 0x00};
                    rs485_send_packet(addr, sqn, pdid, sizeof(pdid));
                } else if (cmd == CMD_CAP) {
                    const uint8_t pdcap[4] = {REPLY_PDCAP, 0x04, 0x01, 0x01};
                    rs485_send_packet(addr, sqn, pdcap, sizeof(pdcap));
                }
                g_rx_len = 0;
            }
        }
    }
}
