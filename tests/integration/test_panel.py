"""Decisions, history and enrollment."""

from datetime import timedelta

from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import settle


async def ws(hass, hass_ws_client):
    client = await hass_ws_client(hass)

    async def send(command, **data):
        await client.send_json_auto_id({"type": f"access_panel/{command}", **data})
        return await client.receive_json()

    return send


def person(entry, name):
    return next(p for p in entry.runtime_data.people.values() if p.name == name)


async def test_first_setup_keeps_access_for_known_faces(hass, fake, entry):
    assert fake.managed
    assert {p.name: [c.ref for c in p.credentials] for p in entry.runtime_data.people.values()} == {
        "Anna": ["1", "1001"],
        "Jörg": ["2"],
    }
    snapshot = entry.runtime_data.snapshot()
    assert snapshot["unassigned"] == [
        {"method": "finger", "ref": "0", "name": ""},
        {"method": "finger", "ref": "3", "name": ""},
    ]
    assert snapshot["methods"] == ["vision", "finger"]
    assert snapshot["available"]


async def test_grant(hass, fake, entry):
    await fake.fire("credential", "face", "1", name="Anna")
    assert fake.called("access_grant") == [{"person": "Anna", "seconds": 0}]
    states = {s.entity_id: s for s in hass.states.async_all() if s.domain in ("event", "sensor")}
    event = next(s for s in states.values() if s.domain == "event")
    assert event.attributes["event_type"] == "granted"
    assert event.attributes["person"] == "Anna"
    assert next(s for s in states.values() if s.domain == "sensor").state == "Anna"


async def test_same_visit_is_one_history_entry(hass, fake, entry):
    for _ in range(3):
        await fake.fire("credential", "face", "1", name="Anna")
    assert len(fake.called("access_grant")) == 3  # The authorization is extended every time
    assert [(e["name"], e["count"]) for e in entry.runtime_data.history] == [("Anna", 3)]
    await fake.fire("credential", "face", "2", name="Jörg")
    assert [e["name"] for e in entry.runtime_data.async_history()] == ["Jörg", "Anna"]


async def test_unassigned_finger_is_denied_until_assigned(hass, fake, entry, hass_ws_client):
    await fake.fire("credential", "finger", "3")
    assert fake.called("access_deny") == [{"reason": "unassigned"}]
    send = await ws(hass, hass_ws_client)
    reply = await send(
        "credential/assign",
        entry_id=entry.entry_id, method="finger", ref="3", person_id=person(entry, "Jörg").id, label="Index",
    )
    assert reply["success"]
    await fake.fire("credential", "finger", "3")
    assert fake.called("access_grant") == [{"person": "Jörg", "seconds": 0}]
    assert entry.runtime_data.history[-1]["label"] == "Index"


async def test_uid_given_to_somebody_else_is_denied(hass, fake, entry):
    await fake.fire("credential", "face", "1", name="Mallory")
    assert fake.called("access_deny") == [{"reason": "unassigned"}]
    assert not fake.called("access_grant")


async def test_event_of_another_panel_is_ignored(hass, fake, entry):
    fake.device_id = "another"
    await fake.fire("credential", "face", "1", name="Anna")
    assert not fake.calls or not fake.called("access_grant")
    assert not entry.runtime_data.history


async def test_disabled_and_deleted_person(hass, fake, entry, hass_ws_client):
    send = await ws(hass, hass_ws_client)
    anna = person(entry, "Anna")
    reply = await send(
        "person/save", entry_id=entry.entry_id, person={"id": anna.id, "name": "Anna", "enabled": False}
    )
    assert reply["success"]
    assert len(person(entry, "Anna").credentials) == 2
    await fake.fire("credential", "face", "1", name="Anna")
    assert fake.called("access_deny") == [{"reason": "disabled"}]

    assert (await send("person/delete", entry_id=entry.entry_id, person_id=anna.id))["success"]
    assert fake.users == {2: "Jörg"}
    assert anna.id not in entry.runtime_data.people


async def test_people_and_history_survive_a_restart(hass, fake, entry):
    await fake.fire("credential", "face", "1", name="Anna")
    await settle(hass, 40)
    del fake.users[2]  # Must not be imported or dropped again
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert {p.name for p in entry.runtime_data.people.values()} == {"Anna", "Jörg"}
    assert [e["name"] for e in entry.runtime_data.history] == ["Anna"]
    joerg = next(p for p in entry.runtime_data.snapshot()["people"] if p["name"] == "Jörg")
    assert joerg["credentials"][0]["missing"]


async def test_face_enrollment(hass, fake, entry, hass_ws_client):
    send = await ws(hass, hass_ws_client)
    anna = person(entry, "Anna")
    reply = await send(
        "enroll/start", entry_id=entry.entry_id, person_id=anna.id, method="vision", label="With glasses"
    )
    assert reply["success"]
    # "Anna" is taken on the sensor, and names have to tell uids apart
    assert fake.called("ai_enroll") == [{"user_name": "Anna 2", "timeout": 30}]
    reply = await send("enroll/start", entry_id=entry.entry_id, person_id=anna.id, method="finger")
    assert not reply["success"]

    await fake.fire("enroll_progress", "ai", reason="too_far")
    assert entry.runtime_data.enrollment.hint == "too_far"
    fake.users[3] = "Anna 2"
    await fake.fire("enrolled", "face", "3", name="Anna 2")
    assert entry.runtime_data.enrollment.state == "done"
    credential = person(entry, "Anna").credentials[-1]
    assert (credential.ref, credential.label) == ("3", "With glasses")
    await fake.fire("credential", "face", "3", name="Anna 2")
    assert fake.called("access_grant") == [{"person": "Anna", "seconds": 0}]


async def test_finger_goes_to_a_free_slot(hass, fake, entry, hass_ws_client):
    send = await ws(hass, hass_ws_client)
    joerg = person(entry, "Jörg")
    await send("credential/assign", entry_id=entry.entry_id, method="finger", ref="1", person_id=joerg.id)
    await send("enroll/start", entry_id=entry.entry_id, person_id=joerg.id, method="finger", label="Thumb")
    assert fake.called("fp_enroll") == [{"finger_id": 2, "num_scans": 2}]
    assert entry.runtime_data.enrollment.steps == 2
    await fake.fire("enroll_progress", "finger", "2", step=1)
    assert (entry.runtime_data.enrollment.step, entry.runtime_data.enrollment.steps) == (1, 2)
    await fake.fire("enrolled", "finger", "2")
    assert person(entry, "Jörg").credentials[-1].ref == "2"
    assert not entry.runtime_data.snapshot()["people"][1]["credentials"][-1]["missing"]


async def test_finger_is_not_enrolled_without_knowing_the_free_slots(hass, fake, entry, hass_ws_client):
    fake.slots_ok = False
    send = await ws(hass, hass_ws_client)
    reply = await send(
        "enroll/start", entry_id=entry.entry_id, person_id=person(entry, "Anna").id, method="finger"
    )
    assert not reply["success"]
    assert not fake.called("fp_enroll")
    assert entry.runtime_data.enrollment is None


async def test_enrollment_failure_cancel_and_watchdog(hass, fake, entry, hass_ws_client):
    send = await ws(hass, hass_ws_client)
    start = {"entry_id": entry.entry_id, "person_id": person(entry, "Anna").id, "method": "vision"}
    await send("enroll/start", **start)
    await fake.fire("enroll_failed", "ai", reason="already_enrolled")
    assert entry.runtime_data.enrollment.reason == "already_enrolled"
    await send("enroll/cancel", entry_id=entry.entry_id)
    assert entry.runtime_data.enrollment is None
    assert not fake.called("ai_cancel")

    await send("enroll/start", **start)
    await send("enroll/cancel", entry_id=entry.entry_id)
    assert len(fake.called("ai_cancel")) == 1

    await send("enroll/start", **start)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=80))
    await hass.async_block_till_done()
    assert entry.runtime_data.enrollment.reason == "no_response"


async def test_card_subscription(hass, fake, entry, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "access_panel/panels"})
    assert (await client.receive_json())["result"] == [{"entry_id": entry.entry_id, "name": "Terrace"}]
    await client.send_json_auto_id({"type": "access_panel/subscribe", "entry_id": entry.entry_id})
    assert (await client.receive_json())["success"]
    assert len((await client.receive_json())["event"]["people"]) == 2
    await fake.fire("rejected", "face", reason="unknown_user")
    history = (await client.receive_json())["event"]["history"]
    assert (history[0]["result"], history[0]["reason"]) == ("rejected", "unknown_user")


async def test_only_admins(hass, fake, entry, hass_ws_client, hass_admin_user):
    hass_admin_user.groups = []
    client = await hass_ws_client(hass)
    for command in ("panels", "subscribe", "history", "enroll/cancel", "refresh"):
        data = {} if command == "panels" else {"entry_id": entry.entry_id}
        await client.send_json_auto_id({"type": f"access_panel/{command}", **data})
        reply = await client.receive_json()
        assert reply["error"]["code"] == "unauthorized", command


async def test_bad_input_is_refused(hass, fake, entry, hass_ws_client):
    send = await ws(hass, hass_ws_client)
    for data in (
        {"name": "  "},
        {"name": "A", "valid_until": "tomorrow"},
        {"name": "A", "schedule": [{"days": [7], "start": "08:00", "end": "09:00"}]},
        {"name": "A", "schedule": [{"days": [0], "start": "8", "end": "09:00"}]},
    ):
        reply = await send("person/save", entry_id=entry.entry_id, person=data)
        assert not reply["success"], data


async def test_panel_that_comes_online_later(hass, fake):
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    fake.online(False)
    entry = MockConfigEntry(domain="access_panel", title="T", unique_id="x", data={"mac": "02:00:00:00:00:01"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert not fake.managed
    fake.online()
    await hass.async_block_till_done()
    await settle(hass)
    assert fake.managed
    assert len(entry.runtime_data.people) == 2


async def test_panel_decides_itself_after_removal(hass, fake, entry):
    assert await hass.config_entries.async_remove(entry.entry_id)
    await settle(hass, 20)
    assert not fake.managed


async def test_panel_decides_itself_while_disabled_but_not_during_a_reload(hass, fake, entry):
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert {"managed": False} not in fake.called("access_set_managed")
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    await hass.async_block_till_done()
    assert not fake.managed


async def test_config_flow(hass, fake):
    result = await hass.config_entries.flow.async_init("access_panel", context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"mac": "02:00:00:00:00:01"})
    assert result["type"] == "create_entry"
    assert result["title"] == "Terrace"
    await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_init("access_panel", context={"source": "user"})
    assert (result["type"], result["reason"]) == ("abort", "no_panels")
