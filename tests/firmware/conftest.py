"""Builds the panel as a Linux program and runs it against simulated sensors."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import os
from pathlib import Path
import subprocess
import sys

from aioesphomeapi import APIClient
import pytest

from simulator import FingerprintSensor, VisionSensor

HERE = Path(__file__).parent
PROGRAM = HERE / ".esphome/build/test-panel/.pioenvs/test-panel/program"


class Panel:
    """The running firmware as Home Assistant sees it."""

    def __init__(self, vision: VisionSensor, fingerprint: FingerprintSensor, prefs: Path) -> None:
        self.vision = vision
        self.fingerprint = fingerprint
        self.events: list[dict[str, str]] = []
        self.states: dict[str, object] = {}
        self.history: list[tuple[str, object]] = []
        self._prefs = prefs
        self._changed = asyncio.Event()

    async def start(self) -> None:
        self._log = open(self._prefs / "panel.log", "w")
        self._process = subprocess.Popen(
            [PROGRAM],
            env={**os.environ, "ESPHOME_PREFDIR": str(self._prefs)},
            stdout=self._log,
            stderr=subprocess.STDOUT,
        )
        for attempt in range(50):
            self._client = APIClient("127.0.0.1", 6153, None)
            try:
                await self._client.connect(login=True)
                break
            except Exception:
                if attempt == 49:
                    raise
                await asyncio.sleep(0.1)
        entities, services = await self._client.list_entities_services()
        self._names = {entity.key: entity.name for entity in entities}
        self._keys = {entity.name: entity.key for entity in entities}
        self._services = {service.name: service for service in services}
        self._client.subscribe_states(self._on_state)
        self._client.subscribe_service_calls(self._on_event)

    async def stop(self) -> None:
        await self._client.disconnect()
        self._process.terminate()
        self._process.wait(timeout=5)
        self._log.close()

    def _on_state(self, state) -> None:
        name = self._names[state.key]
        self.states[name] = getattr(state, "state", None)
        self.history.append((name, self.states[name]))
        self._changed.set()

    def _on_event(self, call) -> None:
        if call.is_event and call.service == "esphome.access_panel":
            self.events.append(dict(call.data))
            self._changed.set()

    async def call(self, action: str, **data) -> None:
        await self._client.execute_service(self._services[action], data)

    async def ask(self, action: str) -> dict:
        reply = await self._client.execute_service(self._services[action], {}, return_response=True)
        assert reply.success, reply.error_message
        return json.loads(reply.response_data)

    def press(self, name: str) -> None:
        self._client.button_command(self._keys[name])

    def set_number(self, name: str, value: float) -> None:
        self._client.number_command(self._keys[name], value)

    async def until(self, condition: Callable[[], object], timeout: float = 5):
        """Wait for a condition that depends on states, events or the simulators."""
        async with asyncio.timeout(timeout):
            while not (result := condition()):
                self._changed.clear()
                try:
                    await asyncio.wait_for(self._changed.wait(), 0.05)
                except TimeoutError:
                    pass
        return result

    async def event(self, type_: str, timeout: float = 5) -> dict[str, str]:
        """The next event of this type, looking past the others."""

        def find():
            return next((event for event in self.events if event["type"] == type_), None)

        event = await self.until(find, timeout)
        del self.events[: self.events.index(event) + 1]
        return event

    async def state(self, name: str, value: object, timeout: float = 5) -> None:
        await self.until(lambda: self.states.get(name) == value, timeout)

    async def lift_finger(self) -> None:
        """The driver looks twice a second and has to notice that the finger is gone."""
        self.fingerprint.finger = None
        await asyncio.sleep(0.7)

    async def reset(self) -> None:
        """Back to an idle panel that decides on its own."""
        self.vision.silent = False
        if self.fingerprint.finger is not None:
            await self.lift_finger()
        await self.call("ai_cancel")
        await self.call("fp_cancel")
        await self.call("ai_scan", seconds=0)
        await self.call("access_set_managed", managed=False)
        await self.call("access_revoke")
        await self.until(lambda: self.vision.verify is None and self.vision.enroll is None)
        await self.state("Auth State", "idle", 6)
        self.events.clear()
        self.history.clear()


@pytest.fixture(scope="session", autouse=True)
def program() -> None:
    subprocess.run([sys.executable, "-m", "esphome", "compile", HERE / "host.yaml"], check=True)


@pytest.fixture(scope="session")
async def running_panel(program, tmp_path_factory):
    vision = VisionSensor("/tmp/access-panel-ai10")
    vision.users = {1: ("Anna", False), 2: ("Jörg", True), 1001: ("Anna Hand", False)}
    fingerprint = FingerprintSensor("/tmp/access-panel-fingerprint")
    fingerprint.templates = {0: "anna-thumb", 3: "joerg-index"}
    vision.start()
    fingerprint.start()
    panel = Panel(vision, fingerprint, tmp_path_factory.mktemp("panel"))
    await panel.start()
    yield panel
    await panel.stop()
    vision.close()
    fingerprint.close()


@pytest.fixture
async def panel(running_panel):
    yield running_panel
    await running_panel.reset()
