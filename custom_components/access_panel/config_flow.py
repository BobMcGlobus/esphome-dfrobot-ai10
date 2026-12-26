"""Config flow: choose the ESPHome device that is an access panel."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.selector import SelectOptionDict, SelectSelector, SelectSelectorConfig

from .const import CONF_MAC, DOMAIN
from .panel import action_name


class AccessPanelConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Let the user choose the panel."""
        configured = self._async_current_ids()
        panels = {
            entry.unique_id: entry.title
            for entry in self.hass.config_entries.async_entries("esphome")
            if entry.unique_id is not None
            and entry.unique_id not in configured
            and self.hass.services.has_service("esphome", action_name(entry, "access_info"))
        }
        if user_input is not None:
            mac = user_input[CONF_MAC]
            await self.async_set_unique_id(mac)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=panels[mac], data={CONF_MAC: mac})
        if not panels:
            return self.async_abort(reason="no_panels")

        options = [SelectOptionDict(value=mac, label=title) for mac, title in panels.items()]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MAC, default=options[0]["value"]): SelectSelector(
                        SelectSelectorConfig(options=options)
                    )
                }
            ),
        )
