"""The firmware against simulated sensors. The tests share one running panel."""

import asyncio

import simulator


async def test_reads_users_with_names_after_boot(panel):
    await panel.until(lambda: panel.states.get("AI User Count") == 3, 8)
    reply = await panel.ask("ai_users")
    assert reply["online"] and reply["loaded"]
    assert reply["users"] == [
        {"uid": 1, "name": "Anna", "admin": False},
        {"uid": 2, "name": "Jörg", "admin": True},
        {"uid": 1001, "name": "Anna Hand", "admin": False},
    ]


async def test_lists_occupied_finger_slots(panel):
    reply = await panel.ask("fp_slots")
    assert reply == {"ok": True, "capacity": 200, "count": 2, "slots": [0, 3]}


async def test_info(panel):
    assert await panel.ask("access_info") == {"protocol": 1, "managed": False, "seconds": 30}


async def scan(panel):
    await panel.call("ai_scan", seconds=60)
    await panel.until(lambda: panel.vision.verify)
    await panel.state("Auth State", "scanning")


async def test_stand_alone_lets_everyone_enrolled_in(panel):
    await scan(panel)
    assert panel.vision.show(2)
    event = await panel.event("credential")
    assert (event["method"], event["ref"], event["name"]) == ("face", "2", "Jörg")
    await panel.state("Authorized", True)
    assert panel.states["Auth Method"] == "Jörg (face)"
    assert panel.states["Auth State"] == "authorized"
    await panel.call("access_revoke")
    await panel.state("Authorized", False)
    await panel.state("Auth State", "scanning")


async def test_palm_is_told_apart_from_face(panel):
    await scan(panel)
    panel.vision.show(1001)
    assert (await panel.event("credential"))["method"] == "palm"


async def test_authorization_ends_by_itself(panel):
    panel.set_number("Authorization Time", 5)
    await panel.state("Authorization Time", 5)
    await scan(panel)
    panel.vision.show(1)
    await panel.state("Authorized", True)
    await asyncio.sleep(4)
    assert panel.states["Authorized"] is True
    await panel.state("Authorized", False, 2)


async def test_stranger_is_rejected(panel):
    await scan(panel)
    panel.vision.show_stranger()
    event = await panel.event("rejected")
    assert (event["method"], event["reason"]) == ("face", "unknown_user")
    await panel.state("Auth State", "rejected")
    assert panel.states["Authorized"] is not True
    await panel.state("Auth State", "scanning")


async def test_stranger_does_not_lock_out_the_person_let_in(panel):
    await scan(panel)
    panel.vision.show(1)
    await panel.state("Authorized", True)
    panel.vision.show_stranger()
    await panel.event("rejected")
    await asyncio.sleep(0.3)
    assert panel.states["Authorized"] is True


async def test_stopping_really_ends_the_scan(panel):
    """RESET alone leaves a continuous verify running on the sensor."""
    await scan(panel)
    await panel.call("ai_scan", seconds=0)
    await panel.until(lambda: panel.vision.verify is None)
    await panel.state("Auth State", "idle")
    assert not panel.vision.show(1)


async def test_stop_between_two_scans(panel):
    """After a rejection the scan is started again; a stop must work in that gap, too."""
    await scan(panel)
    panel.vision.show_stranger()
    await asyncio.sleep(2.05)
    await panel.call("ai_scan", seconds=0)
    await panel.until(lambda: panel.vision.verify is None)


async def test_scan_goes_on_when_the_sensor_gives_up(panel):
    await scan(panel)
    with panel.vision.lock:
        panel.vision.verify = (True, 0)  # Time is up
    await panel.until(lambda: panel.vision.verify is None or panel.vision.verify[1] > 0)
    await panel.until(lambda: panel.vision.verify)
    assert panel.states["Auth State"] == "scanning"
    assert panel.vision.show(1)
    await panel.state("Authorized", True)


async def test_managed_panel_waits_for_the_decision(panel):
    await panel.call("access_set_managed", managed=True)
    await scan(panel)
    panel.vision.show(1)
    await panel.event("credential")
    await panel.state("Auth State", "checking")
    assert panel.states["Authorized"] is not True
    await panel.call("access_grant", person="Anna B.", seconds=7)
    await panel.state("Authorized", True)
    assert panel.states["Auth Method"] == "Anna B."


async def test_managed_panel_stays_closed_without_an_answer(panel):
    await panel.call("access_set_managed", managed=True)
    await scan(panel)
    panel.vision.show(1)
    await panel.state("Auth State", "checking")
    await panel.state("Auth State", "no_response", 4)
    assert ("Authorized", True) not in panel.history


async def test_managed_panel_can_be_denied(panel):
    await panel.call("access_set_managed", managed=True)
    await scan(panel)
    panel.vision.show(1)
    await panel.event("credential")
    await panel.call("access_deny", reason="outside_schedule")
    await panel.state("Auth State", "outside_schedule")
    await panel.state("Auth State", "scanning")
    assert ("Authorized", True) not in panel.history


async def test_face_enrollment_reports_every_step(panel):
    await panel.call("ai_enroll", user_name="Größe", timeout=20)
    await panel.until(lambda: panel.vision.enroll)
    await panel.state("Auth State", "enrolling")
    panel.vision.position(6)
    assert (await panel.event("enroll_progress"))["reason"] == "too_far"
    panel.vision.position(0)
    assert (await panel.event("enroll_progress"))["reason"] == "hold"
    panel.vision.finish_enroll(4)
    event = await panel.event("enrolled")
    assert (event["method"], event["ref"], event["name"]) == ("face", "4", "Größe")
    await panel.event("users_updated")
    assert {"uid": 4, "name": "Größe", "admin": False} in (await panel.ask("ai_users"))["users"]

    await panel.call("ai_delete", uid=4)
    await panel.event("users_updated")
    assert 4 not in panel.vision.users
    assert len((await panel.ask("ai_users"))["users"]) == 3


async def test_motion_does_not_abort_an_enrollment(panel):
    """The old firmware reset the sensor here and lost the enrollment."""
    await panel.call("ai_enroll", user_name="Ben", timeout=20)
    await panel.until(lambda: panel.vision.enroll)
    panel.press("AI Start Recognition")
    await asyncio.sleep(0.5)
    panel.vision.finish_enroll(None, simulator.ALREADY_ENROLLED)
    assert (await panel.event("enroll_failed"))["reason"] == "already_enrolled"
    await panel.until(lambda: panel.vision.verify)  # Now the scan starts


async def test_enrollment_pauses_a_running_scan(panel):
    await scan(panel)
    await panel.call("ai_enroll", user_name="Ben", timeout=2)
    await panel.until(lambda: panel.vision.enroll)
    assert (await panel.event("enroll_failed"))["reason"] == "timeout"
    await panel.until(lambda: panel.vision.verify)


async def test_face_enrollment_can_be_cancelled(panel):
    await panel.call("ai_enroll", user_name="Ben", timeout=20)
    await panel.until(lambda: panel.vision.enroll)
    await panel.call("ai_cancel")
    assert (await panel.event("enroll_failed"))["reason"] == "cancelled"
    await panel.until(lambda: panel.vision.enroll is None)


async def test_long_names_are_cut_between_characters(panel):
    await panel.call("ai_enroll", user_name="x" * 30 + "äöü", timeout=20)
    enroll = await panel.until(lambda: panel.vision.enroll)
    assert enroll[0] == "x" * 30
    await panel.call("ai_cancel")


async def test_finger_opens(panel):
    panel.fingerprint.finger = "joerg-index"
    event = await panel.event("credential")
    assert (event["method"], event["ref"]) == ("finger", "3")
    await panel.state("Authorized", True)


async def test_unknown_finger_is_rejected(panel):
    panel.fingerprint.finger = "burglar"
    event = await panel.event("rejected")
    assert (event["method"], event["reason"]) == ("finger", "unknown_user")
    await panel.state("Auth State", "rejected")


async def test_finger_enrollment(panel):
    await panel.call("fp_enroll", finger_id=1, num_scans=2)
    await panel.state("Auth State", "enrolling")
    panel.fingerprint.finger = "ben-thumb"
    event = await panel.event("enroll_progress")
    assert (event["method"], event["ref"], event["step"]) == ("finger", "1", "1")
    await panel.lift_finger()
    panel.fingerprint.finger = "ben-thumb"
    assert (await panel.event("enroll_progress"))["step"] == "2"
    assert (await panel.event("enrolled"))["ref"] == "1"
    assert (await panel.ask("fp_slots"))["slots"] == [0, 1, 3]
    await panel.call("fp_delete", finger_id=1)
    await panel.until(lambda: 1 not in panel.fingerprint.templates)


async def test_finger_enrollment_with_different_fingers(panel):
    await panel.call("fp_enroll", finger_id=1, num_scans=2)
    panel.fingerprint.finger = "ben-thumb"
    await panel.event("enroll_progress")
    await panel.lift_finger()
    panel.fingerprint.finger = "ben-index"
    assert (await panel.event("enroll_failed"))["reason"] == "scans_differ"
    assert 1 not in panel.fingerprint.templates


async def test_finger_enrollment_with_a_bad_image_and_a_quick_retry(panel):
    await panel.call("fp_enroll", finger_id=1, num_scans=2)
    panel.fingerprint.finger = "messy"
    assert (await panel.event("enroll_failed"))["reason"] == "bad_image"
    await panel.call("fp_enroll", finger_id=1, num_scans=2)
    await panel.state("Auth State", "enrolling")
    await asyncio.sleep(2.2)
    assert panel.fingerprint.leds[-1][0] == 1  # Still breathing, waiting for the finger


async def test_finger_enrollment_gives_up_and_can_be_cancelled(panel):
    await panel.call("fp_enroll", finger_id=1, num_scans=2)
    await panel.state("Auth State", "enrolling")
    await panel.call("fp_cancel")
    assert (await panel.event("enroll_failed"))["reason"] == "cancelled"

    await panel.call("fp_enroll", finger_id=1, num_scans=2)
    assert (await panel.event("enroll_failed", 6))["reason"] == "timeout"


async def test_sensor_that_stops_answering(panel):
    panel.vision.silent = True
    await panel.call("ai_refresh")
    await panel.state("AI Sensor Online", False, 6)
    assert not (await panel.ask("ai_users"))["online"]
    panel.vision.silent = False
    await panel.call("ai_refresh")
    await panel.state("AI Sensor Online", True)


async def test_qr_code(panel):
    panel.press("AI Scan QR Code")
    await panel.until(lambda: simulator.SCAN_QR in panel.vision.commands)
    panel.vision.show_qr("hello-panel")
    assert (await panel.event("qr"))["ref"] == "hello-panel"
    await panel.state("AI QR Code", "hello-panel")
