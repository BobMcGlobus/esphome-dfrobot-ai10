"""Base entity of the Access Panel integration."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .panel import AccessPanel


class AccessPanelEntity(Entity):
    """An entity fed by the history of the panel."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, panel: AccessPanel, key: str) -> None:
        """Initialize the entity."""
        self._panel = panel
        self._attr_translation_key = key
        self._attr_unique_id = f"{panel.mac}-{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, panel.mac)},
            translation_key="panel",
            translation_placeholders={"name": panel.entry.title},
        )
