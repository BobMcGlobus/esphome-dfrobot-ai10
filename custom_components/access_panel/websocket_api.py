"""Commands for the card. All of them are for administrators only."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, METHOD_FINGER, METHOD_VISION
from .panel import AccessPanel

_CLOCK = vol.Match(r"^([01]\d|2[0-3]):[0-5]\d$")


def _iso_date(value: Any) -> str:
    return cv.date(value).isoformat()


PERSON = vol.Schema(
    {
        vol.Optional("id"): str,
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=60)),
        vol.Optional("ha_person"): vol.Any(None, cv.entity_domain("person")),
        vol.Optional("enabled"): bool,
        vol.Optional("valid_from"): vol.Any(None, _iso_date),
        vol.Optional("valid_until"): vol.Any(None, _iso_date),
        vol.Optional("schedule"): [
            {
                vol.Required("days"): vol.All([vol.All(int, vol.Range(0, 6))], vol.Length(min=1)),
                vol.Required("start"): _CLOCK,
                vol.Required("end"): _CLOCK,
            }
        ],
    }
)
CREDENTIAL = {
    vol.Required("method"): vol.In(["face", "palm", "finger"]),
    vol.Required("ref"): vol.Match(r"^\d+$"),
}
LABEL = vol.All(str, vol.Strip, vol.Length(max=40))

type Handler = Callable[[HomeAssistant, AccessPanel, dict[str, Any]], Awaitable[Any]]


def _panel(hass: HomeAssistant, entry_id: str) -> AccessPanel:
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="panel_unavailable")
    return entry.runtime_data


def _command(name: str, schema: dict[Any, Any]) -> Callable[[Handler], Callable[..., None]]:
    """Turn a coroutine into an admin-only command for one panel."""

    def decorator(func: Handler) -> Callable[..., None]:
        @websocket_api.websocket_command(
            {vol.Required("type"): f"{DOMAIN}/{name}", vol.Required("entry_id"): str, **schema}
        )
        @websocket_api.require_admin
        @websocket_api.async_response
        @wraps(func)
        async def handler(
            hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
        ) -> None:
            connection.send_result(msg["id"], await func(hass, _panel(hass, msg["entry_id"]), msg))

        return handler

    return decorator


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/panels"})
@websocket_api.require_admin
@callback
def ws_panels(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """List all panels."""
    connection.send_result(
        msg["id"],
        [
            {"entry_id": entry.entry_id, "name": entry.title}
            for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        ],
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe", vol.Required("entry_id"): str})
@websocket_api.require_admin
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Send the state of the panel now and after every change."""
    panel = _panel(hass, msg["entry_id"])

    @callback
    def send() -> None:
        # None asks the card to subscribe again, as the panel was reloaded or removed
        connection.send_event(msg["id"], None if panel.closed else panel.snapshot())

    connection.subscriptions[msg["id"]] = panel.async_add_listener(send)
    connection.send_result(msg["id"])
    send()


@_command(
    "history",
    {vol.Optional("before"): str, vol.Optional("person_id"): str, vol.Optional("limit", default=30): vol.Range(1, 200)},
)
async def ws_history(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> list[dict[str, Any]]:
    """Return older history."""
    return panel.async_history(msg.get("before"), msg.get("person_id"), msg["limit"])


@_command("person/save", {vol.Required("person"): PERSON})
async def ws_person_save(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> str:
    """Add or change a person."""
    return await panel.async_save_person(msg["person"])


@_command("person/delete", {vol.Required("person_id"): str})
async def ws_person_delete(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> None:
    """Delete a person."""
    await panel.async_delete_person(msg["person_id"])


@_command(
    "credential/assign",
    {**CREDENTIAL, vol.Required("person_id"): str, vol.Optional("label", default=""): LABEL},
)
async def ws_credential_assign(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> None:
    """Give a credential to a person."""
    await panel.async_assign_credential(msg["method"], msg["ref"], msg["person_id"], msg["label"])


@_command("credential/delete", CREDENTIAL)
async def ws_credential_delete(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> None:
    """Delete a credential from its sensor."""
    await panel.async_delete_credential(msg["method"], msg["ref"])


@_command(
    "enroll/start",
    {
        vol.Required("person_id"): str,
        vol.Required("method"): vol.In([METHOD_VISION, METHOD_FINGER]),
        vol.Optional("label", default=""): LABEL,
    },
)
async def ws_enroll_start(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> None:
    """Start an enrollment."""
    await panel.async_start_enrollment(msg["person_id"], msg["method"], msg["label"])


@_command("enroll/cancel", {})
async def ws_enroll_cancel(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> None:
    """Cancel an enrollment or clear its result."""
    await panel.async_cancel_enrollment()


@_command("refresh", {})
async def ws_refresh(hass: HomeAssistant, panel: AccessPanel, msg: dict[str, Any]) -> None:
    """Read the sensors again."""
    await panel.async_refresh()


@callback
def async_setup(hass: HomeAssistant) -> None:
    """Register the commands."""
    for command in (
        ws_panels,
        ws_subscribe,
        ws_history,
        ws_person_save,
        ws_person_delete,
        ws_credential_assign,
        ws_credential_delete,
        ws_enroll_start,
        ws_enroll_cancel,
        ws_refresh,
    ):
        websocket_api.async_register_command(hass, command)
