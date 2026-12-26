#include "fingerprint_slots.h"

#include "esphome/core/hal.h"
#include "esphome/core/log.h"

#include <cstring>

namespace esphome {
namespace fingerprint_slots {

static const char *const TAG = "fingerprint_slots";

static const uint8_t CMD_READ_INDEX_TABLE = 0x1F;
static const uint8_t PACKET_COMMAND = 0x01;
static const uint8_t PACKET_ACK = 0x07;
static const size_t TABLE_SIZE = 32;  // Bytes per page, one bit per slot
static const uint16_t SLOTS_PER_PAGE = TABLE_SIZE * 8;
// start(2) + address(4) + type(1) + length(2) + confirmation(1) + table(32) + checksum(2)
static const size_t REPLY_SIZE = 44;
static const uint32_t REPLY_TIMEOUT_MS = 500;

void FingerprintSlots::dump_config() { ESP_LOGCONFIG(TAG, "Fingerprint slot reader"); }

bool FingerprintSlots::read(uint16_t capacity, std::vector<uint16_t> &slots) {
  slots.clear();
  for (uint16_t first = 0; first < capacity; first += SLOTS_PER_PAGE) {
    uint8_t table[TABLE_SIZE];
    if (!this->read_page_(first / SLOTS_PER_PAGE, table)) {
      slots.clear();
      return false;
    }
    for (uint16_t i = 0; i < SLOTS_PER_PAGE && first + i < capacity; i++) {
      if (table[i / 8] & (1 << (i % 8)))
        slots.push_back(first + i);
    }
  }
  return true;
}

bool FingerprintSlots::read_page_(uint8_t page, uint8_t *table) {
  uint8_t stale;
  while (this->available() && this->read_byte(&stale)) {
  }

  const uint16_t checksum = PACKET_COMMAND + 4 + CMD_READ_INDEX_TABLE + page;
  const uint8_t request[] = {0xEF,
                             0x01,
                             0xFF,
                             0xFF,
                             0xFF,
                             0xFF,
                             PACKET_COMMAND,
                             0x00,
                             0x04,
                             CMD_READ_INDEX_TABLE,
                             page,
                             static_cast<uint8_t>(checksum >> 8),
                             static_cast<uint8_t>(checksum & 0xFF)};
  this->write_array(request, sizeof(request));

  uint8_t reply[REPLY_SIZE];
  size_t pos = 0;
  const uint32_t start = millis();
  while (pos < REPLY_SIZE && millis() - start < REPLY_TIMEOUT_MS) {
    uint8_t byte;
    if (!this->available()) {
      delay(1);
      continue;
    }
    if (!this->read_byte(&byte))
      continue;
    // Find the start code before collecting
    if ((pos == 0 && byte != 0xEF) || (pos == 1 && byte != 0x01)) {
      pos = 0;
      continue;
    }
    reply[pos++] = byte;
    // An error answer is short: length 3, confirmation code != 0
    if (pos == 10 && (reply[6] != PACKET_ACK || reply[9] != 0x00)) {
      ESP_LOGW(TAG, "Sensor refused to list its slots (0x%02X)", reply[9]);
      return false;
    }
  }
  if (pos < REPLY_SIZE) {
    ESP_LOGW(TAG, "No answer from the fingerprint sensor");
    return false;
  }

  uint16_t sum = 0;
  for (size_t i = 6; i < REPLY_SIZE - 2; i++)
    sum += reply[i];
  if (sum != ((reply[REPLY_SIZE - 2] << 8) | reply[REPLY_SIZE - 1])) {
    ESP_LOGW(TAG, "Checksum mismatch in the slot list");
    return false;
  }
  memcpy(table, &reply[10], TABLE_SIZE);
  return true;
}

}  // namespace fingerprint_slots
}  // namespace esphome
