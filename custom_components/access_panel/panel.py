"""The access panel: decides who gets in and keeps people and history."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_ID, STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import CONF_MAC, DOMAIN, EVENT_PANEL, HISTORY_LIMIT, METHOD_FINGER, METHOD_VISION
from .model import Credential, Enrollment, Person

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
HISTORY_SAVE_DELAY = 30
SYNC_RETRY_SECONDS = 15
VISION_TIMEOUT_SECONDS = 30
# The panel reports the end of an enrollment itself. This only catches a panel that went away.
ENROLL_WATCHDOG_SECONDS = 75
FINGER_SCANS = 2
MAX_SENSOR_NAME_BYTES = 31

type AccessPanelConfigEntry = ConfigEntry[AccessPanel]


def find_esphome_device(hass: HomeAssistant, mac: str) -> tuple[ConfigEntry, dr.DeviceEntry] | None:
    """Return the ESPHome config entry and device of a panel."""
    entry = hass.config_entries.async_entry_for_domain_unique_id("esphome", mac)
    if entry is None:
        return None
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        if (dr.CONNECTION_NETWORK_MAC, mac) in device.connections:
            return entry, device
    return None


def action_name(esphome_entry: ConfigEntry, action: str) -> str:
    """Return the name of an action the panel provides in the esphome domain."""
    return f"{esphome_entry.data.get('device_name', '').replace('-', '_')}_{action}"


def _fit_sensor_name(name: str, suffix: str = "") -> str:
    """Cut a name to what the vision sensor can store."""
    room = MAX_SENSOR_NAME_BYTES - len(suffix.encode())
    return name.encode()[:room].decode(errors="ignore").rstrip() + suffix


class AccessPanel:
    """One access panel."""

    def __init__(self, hass: HomeAssistant, entry: AccessPanelConfigEntry) -> None:
        """Initialize the panel."""
        self.hass = hass
        self.entry = entry
        self.mac: str = entry.data[CONF_MAC]
        self.people: dict[str, Person] = {}
        self.history: list[dict[str, Any]] = []  # Oldest first
        self.enrollment: Enrollment | None = None
        self.available = False
        self.vision_online = False
        self.closed = False

        self._esphome: ConfigEntry | None = None
        self._device_id: str | None = None
        self._entities: list[str] = []
        self._seconds = 30
        self._imported = False
        self._vision_users: dict[int, str] | None = None
        self._finger_slots: set[int] | None = None
        self._listeners: list[CALLBACK_TYPE] = []
        self._access_listeners: list[Callable[[dict[str, Any]], None]] = []
        self._cancel_retry: CALLBACK_TYPE | None = None
        self._cancel_watchdog: CALLBACK_TYPE | None = None
        self._people_store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}", private=True
        )
        self._history_store: Store[list[dict[str, Any]]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.history", private=True
        )

    # ----- Setup -----

    def _find_device(self) -> bool:
        if (found := find_esphome_device(self.hass, self.mac)) is None:
            return False
        self._esphome, device = found
        self._device_id = device.id
        return True

    async def async_setup(self) -> bool:
        """Load the stored data and start listening. False if the ESPHome device is gone."""
        if not self._find_device():
            return False

        if (data := await self._people_store.async_load()) is not None:
            self._imported = data["imported"]
            self.people = {person["id"]: Person.from_dict(person) for person in data["people"]}
        self.history = await self._history_store.async_load() or []

        self._entities = [
            entity.entity_id
            for entity in er.async_entries_for_device(er.async_get(self.hass), self._device_id)
            if entity.platform == "esphome"
        ]
        self.entry.async_on_unload(self.hass.bus.async_listen(EVENT_PANEL, self._on_panel_event))
        self.entry.async_on_unload(
            async_track_state_change_event(self.hass, self._entities, self._on_entity_change)
        )
        self.entry.async_on_unload(self._stop_timers)
        self._update_available()
        return True

    async def async_release(self) -> None:
        """Let the panel decide on its own again."""
        if not self._find_device():
            return
        try:
            await self._call("access_set_managed", managed=False)
        except HomeAssistantError as err:
            _LOGGER.warning("The panel still waits for Home Assistant to decide: %s", err)

    @callback
    def async_close(self) -> None:
        """Tell open cards that this object is not used any more."""
        self.closed = True
        self._changed()

    async def async_remove_storage(self) -> None:
        """Delete everything stored about this panel."""
        await self._people_store.async_remove()
        await self._history_store.async_remove()

    @callback
    def _stop_timers(self) -> None:
        for cancel in (self._cancel_retry, self._cancel_watchdog):
            if cancel is not None:
                cancel()
        self._cancel_retry = self._cancel_watchdog = None

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Call the listener whenever anything changed."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def async_add_access_listener(self, listener: Callable[[dict[str, Any]], None]) -> CALLBACK_TYPE:
        """Call the listener with every new history entry."""
        self._access_listeners.append(listener)
        return lambda: self._access_listeners.remove(listener)

    @callback
    def _changed(self) -> None:
        for listener in list(self._listeners):
            listener()

    # ----- Talking to the panel -----

    def _has(self, action: str) -> bool:
        assert self._esphome is not None
        return self.hass.services.has_service("esphome", action_name(self._esphome, action))

    @property
    def methods(self) -> list[str]:
        """Return what this panel can enroll people with."""
        return [
            method
            for method, action in ((METHOD_VISION, "ai_enroll"), (METHOD_FINGER, "fp_enroll"))
            if self._has(action)
        ]

    async def _call(self, action: str, **data: Any) -> None:
        assert self._esphome is not None
        await self.hass.services.async_call(
            "esphome", action_name(self._esphome, action), data, blocking=True
        )

    async def _ask(self, action: str) -> dict[str, Any]:
        assert self._esphome is not None
        response = await self.hass.services.async_call(
            "esphome", action_name(self._esphome, action), {}, blocking=True, return_response=True
        )
        return response or {}

    @callback
    def _on_entity_change(self, _event: Event[Any]) -> None:
        self._update_available()

    @callback
    def _update_available(self) -> None:
        available = any(
            (state := self.hass.states.get(entity_id)) is not None and state.state != STATE_UNAVAILABLE
            for entity_id in self._entities
        )
        if available == self.available:
            return
        self.available = available
        if available:
            self._schedule_sync(1)
        self._changed()

    @callback
    def _schedule_sync(self, delay: float) -> None:
        if self._cancel_retry is not None:
            self._cancel_retry()

        async def sync(_now: datetime) -> None:
            self._cancel_retry = None
            await self.async_sync()

        self._cancel_retry = async_call_later(self.hass, delay, sync)

    async def async_sync(self) -> None:
        """Read what the sensors have stored and take over the decision."""
        if not self.available:
            return
        try:
            info = await self._ask("access_info")
            self._seconds = info["seconds"]
            if self._has("ai_users"):
                users = await self._ask("ai_users")
                self.vision_online = users["online"]
                if users["loaded"]:
                    self._vision_users = {user["uid"]: user["name"] for user in users["users"]}
                    await self._import_users()
            await self._read_slots()
            if not info["managed"]:
                await self._call("access_set_managed", managed=True)
        except (HomeAssistantError, KeyError) as err:
            _LOGGER.debug("Reading the panel failed, trying again: %r", err)
            self._schedule_sync(SYNC_RETRY_SECONDS)
        self._changed()

    async def _read_slots(self) -> None:
        if not self._has("fp_slots"):
            return
        reply = await self._ask("fp_slots")
        self._finger_slots = set(reply["slots"]) if reply["ok"] else None

    async def _import_users(self) -> None:
        """Turn the users found on the vision sensor into people, once.

        They could open the door before, so they still can afterwards.
        """
        if self._imported or self._vision_users is None:
            return
        by_name = {person.name: person for person in self.people.values()}
        for uid, name in self._vision_users.items():
            if not name or self._find_credential(_vision_method(uid), str(uid)) is not None:
                continue
            person = by_name.setdefault(name, Person(name=name))
            self.people[person.id] = person
            person.credentials.append(Credential(_vision_method(uid), str(uid), sensor_name=name))
        self._imported = True
        await self._save_people()

    # ----- Decisions -----

    def _find_credential(self, method: str, ref: str) -> tuple[Person, Credential] | None:
        for person in self.people.values():
            for credential in person.credentials:
                if credential.method == method and credential.ref == ref:
                    return person, credential
        return None

    @callback
    def _on_panel_event(self, event: Event) -> None:
        if event.data.get(ATTR_DEVICE_ID) != self._device_id:
            return
        data = event.data
        match data.get("type"):
            case "credential":
                self._on_credential(data["method"], data["ref"], data["name"])
            case "rejected":
                self._record("rejected", method=data["method"], reason=data["reason"])
            case "enroll_progress" | "enrolled" | "enroll_failed":
                self._on_enrollment_event(data)
            case "users_updated":
                self._schedule_sync(0.5)

    @callback
    def _on_credential(self, method: str, ref: str, sensor_name: str) -> None:
        found = self._find_credential(method, ref)
        if found is not None and method != "finger" and found[1].sensor_name != sensor_name:
            found = None  # Enrolled past us: this is somebody else now
        if found is None:
            self._answer("access_deny", reason="unassigned")
            self._record("denied", method=method, ref=ref, name=sensor_name, reason="unassigned")
            return

        person, credential = found
        if (reason := person.denied_because(dt_util.now())) is not None:
            self._answer("access_deny", reason=reason)
            self._record("denied", person=person, credential=credential, method=method, reason=reason)
            return
        self._answer("access_grant", person=person.name, seconds=0)
        credential.last_used = dt_util.utcnow().isoformat()
        self._record("granted", person=person, credential=credential, method=method)

    @callback
    def _answer(self, action: str, **data: Any) -> None:
        async def answer() -> None:
            try:
                await self._call(action, **data)
            except HomeAssistantError as err:
                _LOGGER.error("The decision did not reach the panel: %s", err)

        self.entry.async_create_task(self.hass, answer(), f"{DOMAIN} {action}")

    @callback
    def _record(
        self,
        result: str,
        *,
        method: str,
        person: Person | None = None,
        credential: Credential | None = None,
        ref: str | None = None,
        name: str = "",
        reason: str | None = None,
    ) -> None:
        """Add to the history. The sensors report someone standing there again and again."""
        now = dt_util.utcnow()
        entry: dict[str, Any] = {
            "result": result,
            "person_id": person.id if person else None,
            "name": person.name if person else name,
            "method": method,
            "ref": credential.ref if credential else ref,
            "label": credential.label if credential else "",
            "reason": reason,
        }
        if self.history:
            last = self.history[-1]
            recent = now - datetime.fromisoformat(last["last"]) < timedelta(seconds=self._seconds)
            if recent and all(last[key] == value for key, value in entry.items()):
                last["last"] = now.isoformat()
                last["count"] += 1
                self._save_history()
                self._changed()
                return
        entry |= {"time": now.isoformat(), "last": now.isoformat(), "count": 1}
        self.history.append(entry)
        del self.history[:-HISTORY_LIMIT]
        self._save_history()
        for listener in list(self._access_listeners):
            listener(entry)
        self._changed()

    # ----- Enrollment -----

    async def async_start_enrollment(self, person_id: str, method: str, label: str) -> None:
        """Ask the panel to enroll a face, palm or finger for a person."""
        person = self._person(person_id)
        if self.enrollment is not None and self.enrollment.state == "running":
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="enrollment_running")
        if not self.available or method not in self.methods:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="panel_unavailable")

        self.enrollment = enrollment = Enrollment(
            person_id, method, label, steps=FINGER_SCANS if method == METHOD_FINGER else 0
        )
        self._arm_watchdog()
        self._changed()
        try:
            if method == METHOD_VISION:
                enrollment.sensor_name = self._unused_sensor_name(person.name)
                await self._call(
                    "ai_enroll", user_name=enrollment.sensor_name, timeout=VISION_TIMEOUT_SECONDS
                )
            else:
                enrollment.slot = await self._unused_slot()
                await self._call("fp_enroll", finger_id=enrollment.slot, num_scans=FINGER_SCANS)
        except HomeAssistantError:
            self.enrollment = None
            self._end_enrollment("")
            raise

    def _unused_sensor_name(self, name: str) -> str:
        """Return a name that tells the uid apart, even if a person has several faces and palms."""
        taken = set((self._vision_users or {}).values()) | {
            credential.sensor_name for person in self.people.values() for credential in person.credentials
        }
        candidate, number = _fit_sensor_name(name), 2
        while candidate in taken:
            candidate = _fit_sensor_name(name, f" {number}")
            number += 1
        return candidate

    async def _unused_slot(self) -> int:
        """Return a free slot. Storing to an occupied one would silently replace a finger."""
        reply = await self._ask("fp_slots")
        if not reply["ok"]:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="slots_unknown")
        self._finger_slots = set(reply["slots"])
        taken = self._finger_slots | {
            int(credential.ref)
            for person in self.people.values()
            for credential in person.credentials
            if credential.method == METHOD_FINGER
        }
        for slot in range(reply["capacity"]):
            if slot not in taken:
                return slot
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="fingerprint_full")

    @callback
    def _on_enrollment_event(self, data: dict[str, Any]) -> None:
        enrollment = self.enrollment
        method = METHOD_FINGER if data["method"] == "finger" else METHOD_VISION
        if enrollment is None or enrollment.state != "running" or enrollment.method != method:
            return
        if method == METHOD_FINGER and data["ref"] != str(enrollment.slot):
            return
        match data["type"]:
            case "enroll_progress":
                enrollment.hint = data["reason"] or None
                enrollment.step = int(data["step"])
                self._arm_watchdog()
                self._changed()
            case "enroll_failed":
                self._end_enrollment("failed", data["reason"])
            case "enrolled":
                if method == METHOD_VISION and data["name"] != enrollment.sensor_name:
                    return
                if (person := self.people.get(enrollment.person_id)) is not None:
                    self._take_credential(data["method"], data["ref"])
                    self._remember_on_sensor(data["method"], data["ref"], enrollment.sensor_name or "")
                    person.credentials.append(
                        Credential(
                            data["method"],
                            data["ref"],
                            label=enrollment.label,
                            sensor_name=enrollment.sensor_name or "",
                            created=dt_util.utcnow().isoformat(),
                        )
                    )
                    self.entry.async_create_task(self.hass, self._save_people())
                self._end_enrollment("done")
                self._schedule_sync(0.5)

    @callback
    def _end_enrollment(self, state: str, reason: str | None = None) -> None:
        if self._cancel_watchdog is not None:
            self._cancel_watchdog()
            self._cancel_watchdog = None
        if self.enrollment is not None:
            self.enrollment.state = state
            self.enrollment.reason = reason
        self._changed()

    @callback
    def _arm_watchdog(self) -> None:
        if self._cancel_watchdog is not None:
            self._cancel_watchdog()

        @callback
        def expired(_now: datetime) -> None:
            self._cancel_watchdog = None
            self._end_enrollment("failed", "no_response")

        self._cancel_watchdog = async_call_later(self.hass, ENROLL_WATCHDOG_SECONDS, expired)

    async def async_cancel_enrollment(self) -> None:
        """Cancel a running enrollment, or clear the result of a finished one."""
        enrollment, self.enrollment = self.enrollment, None
        self._end_enrollment("")
        if enrollment is not None and enrollment.state == "running":
            await self._call("ai_cancel" if enrollment.method == METHOD_VISION else "fp_cancel")

    # ----- People -----

    def _person(self, person_id: str) -> Person:
        if (person := self.people.get(person_id)) is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="unknown_person")
        return person

    async def async_save_person(self, data: dict[str, Any]) -> str:
        """Add or change a person. Credentials are kept."""
        old = self._person(data["id"]).as_dict() if "id" in data else Person(name="").as_dict()
        person = Person.from_dict({**old, **data})
        self.people[person.id] = person
        await self._save_people()
        return person.id

    async def async_delete_person(self, person_id: str) -> None:
        """Delete a person including everything stored on the sensors."""
        person = self._person(person_id)
        for credential in list(person.credentials):
            if self._on_sensor(credential) is not False:
                await self.async_delete_credential(credential.method, credential.ref)
        del self.people[person_id]
        await self._save_people()

    async def async_assign_credential(self, method: str, ref: str, person_id: str, label: str) -> None:
        """Give a credential to a person or change its label."""
        person = self._person(person_id)
        credential = self._take_credential(method, ref) or Credential(
            method,
            ref,
            sensor_name="" if method == "finger" else (self._vision_users or {}).get(int(ref), ""),
        )
        credential.label = label
        person.credentials.append(credential)
        await self._save_people()

    async def async_delete_credential(self, method: str, ref: str) -> None:
        """Delete a credential from the sensor and from its owner."""
        if method == "finger":
            await self._call("fp_delete", finger_id=int(ref))
        else:
            await self._call("ai_delete", uid=int(ref))
        self._take_credential(method, ref)
        self._remember_on_sensor(method, ref, None)
        # Anything the sensor kept shows up as unassigned
        if method == "finger":
            await self._read_slots()
        else:
            # The sensor may have to end a scan first. The panel reports users_updated when it is done,
            # so this is only for the case that it fails.
            self._schedule_sync(10)
        await self._save_people()

    def _take_credential(self, method: str, ref: str) -> Credential | None:
        """Remove a credential from its owner."""
        if (found := self._find_credential(method, ref)) is None:
            return None
        person, credential = found
        person.credentials.remove(credential)
        return credential

    def _remember_on_sensor(self, method: str, ref: str, name: str | None) -> None:
        """Expect a credential on (or, without a name, gone from) its sensor until the next sync."""
        if method == "finger" and self._finger_slots is not None:
            (self._finger_slots.discard if name is None else self._finger_slots.add)(int(ref))
        elif method != "finger" and self._vision_users is not None:
            self._vision_users.pop(int(ref), None)
            if name is not None:
                self._vision_users[int(ref)] = name

    async def _save_people(self) -> None:
        self._changed()
        await self._people_store.async_save(
            {"imported": self._imported, "people": [person.as_dict() for person in self.people.values()]}
        )

    @callback
    def _save_history(self) -> None:
        self._history_store.async_delay_save(lambda: self.history, HISTORY_SAVE_DELAY)

    async def async_refresh(self) -> None:
        """Read everything from the sensors again."""
        if self._has("ai_refresh"):
            await self._call("ai_refresh")  # Answers with users_updated
        self._schedule_sync(1)

    # ----- For the card -----

    def _on_sensor(self, credential: Credential) -> bool | None:
        """Return whether the sensor still knows a credential, None if that is not known."""
        if credential.method == "finger":
            return None if self._finger_slots is None else int(credential.ref) in self._finger_slots
        if self._vision_users is None:
            return None
        return self._vision_users.get(int(credential.ref)) == credential.sensor_name

    def _unassigned(self) -> list[dict[str, Any]]:
        stored = [
            {"method": _vision_method(uid), "ref": str(uid), "name": name}
            for uid, name in (self._vision_users or {}).items()
        ] + [
            {"method": "finger", "ref": str(slot), "name": ""} for slot in sorted(self._finger_slots or ())
        ]
        return [
            item
            for item in stored
            if (found := self._find_credential(item["method"], item["ref"])) is None
            or (item["method"] != "finger" and found[1].sensor_name != item["name"])
        ]

    def snapshot(self) -> dict[str, Any]:
        """Return everything the card shows, except for the older history."""
        now = dt_util.now()
        return {
            "entry_id": self.entry.entry_id,
            "name": self.entry.title,
            "available": self.available,
            "vision_online": self.vision_online,
            "methods": self.methods,
            "people": [
                {
                    **person.as_dict(),
                    "denied": person.denied_because(now),
                    "credentials": [
                        {**asdict(credential), "missing": self._on_sensor(credential) is False}
                        for credential in person.credentials
                    ],
                }
                for person in sorted(self.people.values(), key=lambda person: person.name.casefold())
            ],
            "unassigned": self._unassigned(),
            "enrollment": asdict(self.enrollment) if self.enrollment else None,
            "history": self.async_history(),
        }

    def async_history(
        self, before: str | None = None, person_id: str | None = None, limit: int = 30
    ) -> list[dict[str, Any]]:
        """Return history entries, newest first."""
        entries = (
            entry
            for entry in reversed(self.history)
            if (before is None or entry["time"] < before)
            and (person_id is None or entry["person_id"] == person_id)
        )
        return [entry for entry, _ in zip(entries, range(limit), strict=False)]


def _vision_method(uid: int) -> str:
    """Return the kind of a user on the vision sensor: uids above 1000 are palms."""
    return "palm" if uid > 1000 else "face"
