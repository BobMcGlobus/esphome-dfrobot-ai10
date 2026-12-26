"""Simulated sensors for the access panel, connected through pseudo terminals.

They follow the behaviour seen on the real hardware as far as it is known. In
particular a RESET does not end a running continuous verify on the SEN0677.
"""

from __future__ import annotations

import os
import select
import struct
import threading
import time
import tty


class SerialSimulator:
    """Owns the sensor end of a pseudo terminal and runs in its own thread."""

    def __init__(self, link: str) -> None:
        self._link = link
        self._master, self._slave = os.openpty()
        tty.setraw(self._master)
        tty.setraw(self._slave)
        if os.path.islink(link):
            os.unlink(link)
        os.symlink(os.ttyname(self._slave), link)
        self._buffer = bytearray()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.lock = threading.RLock()

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._thread.join()
        os.close(self._master)
        os.close(self._slave)
        os.unlink(self._link)

    def _run(self) -> None:
        while not self._stop.is_set():
            readable, _, _ = select.select([self._master], [], [], 0.02)
            with self.lock:
                if readable:
                    self._buffer += os.read(self._master, 4096)
                    self.parse()
                self.tick()

    def write(self, data: bytes) -> None:
        os.write(self._master, data)

    def parse(self) -> None:
        raise NotImplementedError

    def tick(self) -> None:
        pass


RESET, VERIFY, ENROLL, DELETE, DELETE_ALL = 0x10, 0x12, 0x1D, 0x20, 0x21
USER_INFO, USER_IDS, SCAN_QR = 0x22, 0x24, 0x70
OK, REJECTED, UNKNOWN_USER, ALREADY_ENROLLED, TIMEOUT = 0x00, 0x01, 0x08, 0x0A, 0x0D


class VisionSensor(SerialSimulator):
    """DFRobot SEN0677."""

    def __init__(self, link: str) -> None:
        super().__init__(link)
        self.users: dict[int, tuple[str, bool]] = {}
        self.silent = False
        self.commands: list[int] = []
        self.verify: tuple[bool, float] | None = None
        self.enroll: tuple[str, bool, float] | None = None

    # What happens in front of the sensor

    def show(self, uid: int) -> bool:
        """Someone enrolled looks at the sensor. False if it is not scanning."""
        with self.lock:
            if self.verify is None:
                return False
            name, admin = self.users[uid]
            self._reply(VERIFY, OK, self._user_data(uid, name, admin))
            if not self.verify[0]:
                self.verify = None
            return True

    def show_stranger(self) -> bool:
        with self.lock:
            if self.verify is None:
                return False
            self._reply(VERIFY, UNKNOWN_USER)
            if not self.verify[0]:
                self.verify = None
            return True

    def show_qr(self, text: str) -> None:
        with self.lock:
            self._reply(SCAN_QR, OK, text.encode() + b"\x00")

    def position(self, state: int) -> None:
        with self.lock:
            self._packet(0x01, bytes([1]) + struct.pack(">8H", state, 10, 10, 90, 90, 0, 0, 0))

    def finish_enroll(self, uid: int | None, result: int = OK) -> None:
        with self.lock:
            assert self.enroll is not None, "nobody is being enrolled"
            name, admin, _ = self.enroll
            self.enroll = None
            if uid is None:
                self._reply(ENROLL, result)
                return
            self.users[uid] = (name, admin)
            self._reply(ENROLL, OK, struct.pack(">HB", uid, 0))

    # Protocol

    @staticmethod
    def _user_data(uid: int, name: str, admin: bool) -> bytes:
        return struct.pack(">H32sB", uid, name.encode(), admin)

    def _packet(self, message: int, payload: bytes) -> None:
        if self.silent:
            return
        body = struct.pack(">BH", message, len(payload)) + payload
        checksum = 0
        for byte in body:
            checksum ^= byte
        self.write(b"\xef\xaa" + body + bytes([checksum]))

    def _reply(self, command: int, result: int, data: bytes = b"") -> None:
        self._packet(0x00, bytes([command, result]) + data)

    def parse(self) -> None:
        while len(self._buffer) >= 6:
            if self._buffer[:2] != b"\xef\xaa":
                del self._buffer[0]
                continue
            length = struct.unpack(">H", self._buffer[3:5])[0]
            if len(self._buffer) < 6 + length:
                return
            command, data = self._buffer[2], bytes(self._buffer[5 : 5 + length])
            del self._buffer[: 6 + length]
            self.commands.append(command)
            if not self.silent:
                self._handle(command, data)

    def _handle(self, command: int, data: bytes) -> None:
        if command == RESET:
            self.enroll = None
            self._reply(RESET, OK)
        elif command == VERIFY:
            self.verify = (bool(data[0]), time.monotonic() + data[1])
        elif command == ENROLL:
            name = data[1:33].split(b"\x00")[0].decode()
            self.enroll = (name, bool(data[0]), time.monotonic() + data[34])
        elif command == DELETE:
            uid = struct.unpack(">H", data)[0]
            self._reply(DELETE, OK if self.users.pop(uid, None) else UNKNOWN_USER)
        elif command == DELETE_ALL:
            self.users.clear()
            self._reply(DELETE_ALL, OK)
        elif command == USER_IDS:
            ids = b"".join(struct.pack(">H", uid) for uid in self.users)
            self._reply(USER_IDS, OK, bytes([len(self.users)]) + ids)
        elif command == USER_INFO:
            uid = struct.unpack(">H", data)[0]
            if uid in self.users:
                self._reply(USER_INFO, OK, self._user_data(uid, *self.users[uid]))
            else:
                self._reply(USER_INFO, UNKNOWN_USER)

    def tick(self) -> None:
        now = time.monotonic()
        if self.verify is not None and now >= self.verify[1]:
            self.verify = None
            self._reply(VERIFY, TIMEOUT)
        if self.enroll is not None and now >= self.enroll[2]:
            self.enroll = None
            self._reply(ENROLL, TIMEOUT)


class FingerprintSensor(SerialSimulator):
    """Grow / R503. A finger is any string; the same string is the same finger."""

    CAPACITY = 200

    def __init__(self, link: str) -> None:
        super().__init__(link)
        self.finger: str | None = None
        self.templates: dict[int, str] = {}
        self.leds: list[tuple[int, ...]] = []
        self._buffers: dict[int, str] = {}

    def parse(self) -> None:
        while len(self._buffer) >= 9:
            if self._buffer[:2] != b"\xef\x01":
                del self._buffer[0]
                continue
            length = struct.unpack(">H", self._buffer[7:9])[0]
            if len(self._buffer) < 9 + length:
                return
            data = bytes(self._buffer[9 : 7 + length])
            del self._buffer[: 9 + length]
            self._ack(*self._handle(data[0], data[1:]))

    def _ack(self, code: int, data: bytes = b"") -> None:
        body = bytes([0x07]) + struct.pack(">H", len(data) + 3) + bytes([code]) + data
        self.write(b"\xef\x01\xff\xff\xff\xff" + body + struct.pack(">H", sum(body) & 0xFFFF))

    def _handle(self, command: int, data: bytes) -> tuple[int, bytes] | tuple[int]:
        if command == 0x0F:  # System parameters
            return 0, struct.pack(">HHHH", 0, 0, self.CAPACITY, 3) + bytes(8)
        if command == 0x01:  # Take an image
            return (0,) if self.finger else (0x02,)
        if command == 0x02:  # Extract features
            if self.finger is None or self.finger == "messy":
                return (0x06,)
            self._buffers[data[0]] = self.finger
            return (0,)
        if command == 0x04:  # Search
            for slot, finger in self.templates.items():
                if finger == self._buffers.get(1):
                    return 0, struct.pack(">HH", slot, 150)
            return 0x09, bytes(4)
        if command == 0x05:  # Combine the scans
            return (0,) if len(set(self._buffers.values())) == 1 else (0x0A,)
        if command == 0x06:  # Store
            self.templates[struct.unpack(">H", data[1:3])[0]] = self._buffers[1]
            return (0,)
        if command == 0x0C:  # Delete
            self.templates.pop(struct.unpack(">H", data[:2])[0], None)
            return (0,)
        if command == 0x1D:  # Count
            return 0, struct.pack(">H", len(self.templates))
        if command == 0x1F:  # Index table
            table = bytearray(32)
            for slot in self.templates:
                if slot // 256 == data[0]:
                    table[slot % 256 // 8] |= 1 << (slot % 8)
            return 0, bytes(table)
        if command == 0x35:
            self.leds.append(tuple(data))
        return (0,)
