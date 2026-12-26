"""Reads which slots of a Grow/R503 fingerprint sensor are occupied.

ESPHome's fingerprint_grow only knows how many fingers are stored, not where. Using the
count as the next free slot overwrites a finger as soon as one in between was deleted.
Shares the UART with fingerprint_grow; both talk to the sensor from the main loop only,
request and answer in one go, so they cannot get in each other's way.
"""

import esphome.codegen as cg
from esphome.components import uart
import esphome.config_validation as cv
from esphome.const import CONF_ID

CODEOWNERS = ["@BobMcGlobus"]
DEPENDENCIES = ["uart", "fingerprint_grow"]

fingerprint_slots_ns = cg.esphome_ns.namespace("fingerprint_slots")
FingerprintSlots = fingerprint_slots_ns.class_(
    "FingerprintSlots", cg.Component, uart.UARTDevice
)

CONFIG_SCHEMA = (
    cv.Schema({cv.GenerateID(): cv.declare_id(FingerprintSlots)})
    .extend(uart.UART_DEVICE_SCHEMA)
    .extend(cv.COMPONENT_SCHEMA)
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await uart.register_uart_device(var, config)
