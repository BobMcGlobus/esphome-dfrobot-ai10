"""When a person may enter."""

from datetime import datetime

import pytest

from custom_components.access_panel.model import Person, TimeWindow

# 2026-01-05 is a Monday
MONDAY_8 = datetime(2026, 1, 5, 8, 0)


@pytest.mark.parametrize(
    ("person", "now", "reason"),
    [
        (Person("A"), MONDAY_8, None),
        (Person("A", enabled=False), MONDAY_8, "disabled"),
        (Person("A", valid_from="2026-01-06"), MONDAY_8, "not_yet_valid"),
        (Person("A", valid_from="2026-01-05"), MONDAY_8, None),
        (Person("A", valid_until="2026-01-05"), datetime(2026, 1, 5, 23, 59), None),
        (Person("A", valid_until="2026-01-05"), datetime(2026, 1, 6, 0, 0), "expired"),
        (Person("A", schedule=[TimeWindow([0], "08:00", "17:00")]), MONDAY_8, None),
        (Person("A", schedule=[TimeWindow([0], "08:00", "17:00")]), datetime(2026, 1, 5, 17, 0), "outside_schedule"),
        (Person("A", schedule=[TimeWindow([1], "08:00", "17:00")]), MONDAY_8, "outside_schedule"),
        # Two windows, the second one matches
        (Person("A", schedule=[TimeWindow([1], "00:00", "23:59"), TimeWindow([0], "07:00", "09:00")]), MONDAY_8, None),
        # Sunday 22:00 to Monday 06:00
        (Person("A", schedule=[TimeWindow([6], "22:00", "06:00")]), datetime(2026, 1, 5, 5, 59), None),
        (Person("A", schedule=[TimeWindow([6], "22:00", "06:00")]), datetime(2026, 1, 4, 22, 0), None),
        (Person("A", schedule=[TimeWindow([6], "22:00", "06:00")]), datetime(2026, 1, 4, 5, 0), "outside_schedule"),
        # The whole day
        (Person("A", schedule=[TimeWindow([0], "00:00", "00:00")]), datetime(2026, 1, 5, 23, 59, 59), None),
    ],
)
def test_denied_because(person: Person, now: datetime, reason: str | None) -> None:
    assert person.denied_because(now) == reason
    assert Person.from_dict(person.as_dict()) == person
