"""A stand-in for the ESPHome device: its actions, its events and one entity."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

MAC = "02:00:00:00:00:01"


class FakePanel:
    """Answers like packages/*.yaml."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.managed = False
        self.users: dict[int, str] = {1: "Anna", 2: "Jörg", 1001: "Anna"}
        self.slots: set[int] = {0, 3}
        self.slots_ok = True
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.entry = MockConfigEntry(
            domain="esphome", title="Terrace", unique_id=MAC, data={"device_name": "terrace-panel"}
        )
        self.entry.add_to_hass(hass)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=self.entry.entry_id, connections={(dr.CONNECTION_NETWORK_MAC, MAC)}, name="Terrace"
        )
        self.device_id = device.id
        self.entity_id = (
            er.async_get(hass)
            .async_get_or_create(
                "text_sensor", "esphome", "auth", device_id=device.id, config_entry=self.entry
            )
            .entity_id
        )
        self._action("access_info", lambda _: {"protocol": 1, "managed": self.managed, "seconds": 30})
        self._action("access_set_managed", self._set_managed)
        for action in ("access_grant", "access_deny", "ai_refresh", "ai_enroll", "ai_cancel", "fp_enroll", "fp_cancel"):
            self._action(action)
        self._action(
            "ai_users",
            lambda _: {
                "online": True,
                "loaded": True,
                "users": [{"uid": uid, "name": name, "admin": False} for uid, name in self.users.items()],
            },
        )
        self._action("ai_delete", lambda data: self.users.pop(data["uid"], None) and None)
        self._action(
            "fp_slots",
            lambda _: {"ok": self.slots_ok, "capacity": 200, "count": len(self.slots), "slots": sorted(self.slots)},
        )
        self._action("fp_delete", lambda data: self.slots.discard(data["finger_id"]))

    def _set_managed(self, data: dict[str, Any]) -> None:
        self.managed = data["managed"]

    def _action(self, name: str, func: Callable[[dict[str, Any]], Any] = lambda _: None) -> None:
        async def handle(call: ServiceCall) -> Any:
            if name not in ("access_info", "ai_users", "fp_slots"):
                self.calls.append((name, dict(call.data)))
            return func(call.data)

        asks = name in ("access_info", "ai_users", "fp_slots")
        self.hass.services.async_register(
            "esphome",
            f"terrace_panel_{name}",
            handle,
            supports_response=SupportsResponse.ONLY if asks else SupportsResponse.NONE,
        )

    def online(self, online: bool = True) -> None:
        self.hass.states.async_set(self.entity_id, "idle" if online else "unavailable")

    async def fire(self, type_: str, method: str = "", ref: str = "", **data: Any) -> None:
        self.hass.bus.async_fire(
            "esphome.access_panel",
            {
                "device_id": self.device_id,
                "type": type_,
                "method": method,
                "ref": ref,
                "name": data.pop("name", ""),
                "reason": data.pop("reason", ""),
                "step": str(data.pop("step", 0)),
            },
        )
        await self.hass.async_block_till_done()

    def called(self, name: str) -> list[dict[str, Any]]:
        return [data for action, data in self.calls if action == name]


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    pass


@pytest.fixture
async def fake(hass: HomeAssistant) -> FakePanel:
    for component in ("homeassistant", "http"):
        assert await async_setup_component(hass, component, {})
    return FakePanel(hass)


@pytest.fixture
async def entry(hass: HomeAssistant, fake: FakePanel) -> MockConfigEntry:
    fake.online()
    entry = MockConfigEntry(domain="access_panel", title="Terrace", unique_id=MAC, data={"mac": MAC})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await settle(hass)
    return entry


async def settle(hass: HomeAssistant, seconds: float = 2) -> None:
    """Let short timers run."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()
