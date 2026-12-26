"""Constants for the Access Panel integration."""

from homeassistant.const import Platform

DOMAIN = "access_panel"
PLATFORMS = [Platform.EVENT, Platform.SENSOR]

CONF_MAC = "mac"

# Fired by the panel firmware (packages/core.yaml); Home Assistant adds the device_id
EVENT_PANEL = "esphome.access_panel"

# What a person can be enrolled with. The vision sensor itself tells faces from palms.
METHOD_VISION = "vision"
METHOD_FINGER = "finger"

HISTORY_LIMIT = 1000
