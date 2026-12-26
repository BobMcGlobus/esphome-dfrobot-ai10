"""People, what they open the door with, and when they may."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Self
from uuid import uuid4


@dataclass
class Credential:
    """A face, palm or finger stored on one of the sensors."""

    method: str  # face, palm or finger
    ref: str  # uid on the vision sensor or slot of the fingerprint sensor
    label: str = ""
    # Name stored on the vision sensor. A different name means that the uid was given to someone else.
    sensor_name: str = ""
    created: str | None = None
    last_used: str | None = None


@dataclass
class TimeWindow:
    """Weekly time window. An end before the start reaches into the next day."""

    days: list[int]  # 0 = Monday
    start: str
    end: str

    def covers(self, now: datetime) -> bool:
        """Return True if the window is open at the given local time."""
        start, end = time.fromisoformat(self.start), time.fromisoformat(self.end)
        clock = now.time()
        if start < end:
            return now.weekday() in self.days and start <= clock < end
        yesterday = (now - timedelta(days=1)).weekday()
        return (now.weekday() in self.days and clock >= start) or (yesterday in self.days and clock < end)


@dataclass
class Person:
    """Someone who may (or may not) open the door."""

    name: str
    id: str = field(default_factory=lambda: uuid4().hex)
    ha_person: str | None = None
    enabled: bool = True
    valid_from: str | None = None
    valid_until: str | None = None  # Last day, inclusive
    schedule: list[TimeWindow] = field(default_factory=list)  # Empty means always
    credentials: list[Credential] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Restore a person from storage."""
        return cls(
            **{
                **data,
                "schedule": [TimeWindow(**window) for window in data["schedule"]],
                "credentials": [Credential(**credential) for credential in data["credentials"]],
            }
        )

    def as_dict(self) -> dict[str, Any]:
        """Return the person for storage."""
        return asdict(self)

    def denied_because(self, now: datetime) -> str | None:
        """Return why the person may not enter at the given local time, None if they may."""
        if not self.enabled:
            return "disabled"
        if self.valid_from and now.date() < date.fromisoformat(self.valid_from):
            return "not_yet_valid"
        if self.valid_until and now.date() > date.fromisoformat(self.valid_until):
            return "expired"
        if self.schedule and not any(window.covers(now) for window in self.schedule):
            return "outside_schedule"
        return None


@dataclass
class Enrollment:
    """A running or just finished enrollment."""

    person_id: str
    method: str  # vision or finger
    label: str
    state: str = "running"  # running, done or failed
    hint: str | None = None
    step: int = 0
    steps: int = 0
    reason: str | None = None
    slot: int | None = None
    sensor_name: str | None = None
