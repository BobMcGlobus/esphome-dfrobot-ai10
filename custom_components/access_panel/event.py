"""Event entity: someone was let in, denied or not recognized."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import AccessPanelEntity
from .panel import AccessPanelConfigEntry


async def async_setup_entry(
    hass: HomeAssistant, entry: AccessPanelConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the event entity."""
    async_add_entities([AccessEvent(entry.runtime_data, "access")])


class AccessEvent(AccessPanelEntity, EventEntity):
    """Fires once per visit, not for every time the sensor looks again."""

    _attr_name = None  # The main entity of the device
    _attr_event_types = ["granted", "denied", "rejected"]

    async def async_added_to_hass(self) -> None:
        """Listen for access."""
        await super().async_added_to_hass()
        self.async_on_remove(self._panel.async_add_access_listener(self._on_access))

    @callback
    def _on_access(self, entry: dict[str, Any]) -> None:
        self._trigger_event(
            entry["result"],
            {
                "person": entry["name"] or None,
                "person_id": entry["person_id"],
                "method": entry["method"],
                "label": entry["label"] or None,
                "reason": entry["reason"],
            },
        )
        self.async_write_ha_state()
