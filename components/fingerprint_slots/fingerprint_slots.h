#pragma once

#include "esphome/components/uart/uart.h"
#include "esphome/core/component.h"

#include <vector>

namespace esphome {
namespace fingerprint_slots {

class FingerprintSlots : public Component, public uart::UARTDevice {
 public:
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::LATE; }

  /// Ask the sensor which slots are in use. Blocks for the answer, typically a few milliseconds.
  /// Returns false if the sensor did not answer; `slots` is empty then.
  bool read(uint16_t capacity, std::vector<uint16_t> &slots);

 protected:
  bool read_page_(uint8_t page, uint8_t *table);
};

}  // namespace fingerprint_slots
}  // namespace esphome
