"""Sensor with the last person who was let in."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import AccessPanelEntity
from .panel import AccessPanelConfigEntry


async def async_setup_entry(
    hass: HomeAssistant, entry: AccessPanelConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the sensor."""
    async_add_entities([LastPersonSensor(entry.runtime_data, "last_person")])


class LastPersonSensor(AccessPanelEntity, SensorEntity):
    """The last person who was let in."""

    async def async_added_to_hass(self) -> None:
        """Show the last visit and listen for the next one."""
        if last := next((entry for entry in reversed(self._panel.history) if entry["result"] == "granted"), None):
            self._show(last)
        self.async_on_remove(self._panel.async_add_access_listener(self._on_access))

    def _show(self, entry: dict[str, Any]) -> None:
        self._attr_native_value = entry["name"]
        self._attr_extra_state_attributes = {
            "method": entry["method"],
            "label": entry["label"] or None,
            "time": entry["time"],
        }

    def _on_access(self, entry: dict[str, Any]) -> None:
        if entry["result"] == "granted":
            self._show(entry)
            self.async_write_ha_state()
