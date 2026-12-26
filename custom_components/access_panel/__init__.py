"""Access Panel: who may open the door, managed from Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import websocket_api
from .const import DOMAIN, PLATFORMS
from .panel import AccessPanel, AccessPanelConfigEntry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_URL = f"/{DOMAIN}/access-panel-card.js"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the commands and the card."""
    websocket_api.async_setup(hass)
    integration = await async_get_integration(hass, DOMAIN)
    card = Path(__file__).parent / "frontend" / "access-panel-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), True)])
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AccessPanelConfigEntry) -> bool:
    """Set up a panel."""
    panel = AccessPanel(hass, entry)
    if not await panel.async_setup():
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="no_device")
    entry.runtime_data = panel
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AccessPanelConfigEntry) -> bool:
    """Unload a panel."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    entry.runtime_data.async_close()
    if entry.disabled_by:
        await entry.runtime_data.async_release()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: AccessPanelConfigEntry) -> None:
    """Hand the decision back to the panel and forget everybody."""
    panel = AccessPanel(hass, entry)
    await panel.async_release()
    await panel.async_remove_storage()
