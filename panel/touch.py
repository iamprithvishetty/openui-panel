"""Touch input from a DSI panel.

The panel is capacitive, so the device needs no keyboard: a tap starts a
listen, and a tap on a row selects it. Reading evdev directly keeps the
device free of extra packages.
"""
from __future__ import annotations

import glob
import os
import select
import struct
import time
from dataclasses import dataclass

EV_SYN, EV_KEY, EV_ABS = 0x00, 0x01, 0x03
ABS_X, ABS_Y = 0x00, 0x01
BTN_TOUCH = 0x14A
_EVENT = struct.Struct("llHHi")  # time, usec, type, code, value


@dataclass
class Tap:
    x: int
    y: int
    at: float


def find_touch_device() -> str | None:
    """Pick the first evdev node that reports absolute X and Y."""
    for path in sorted(glob.glob("/dev/input/event*")):
        try:
            import fcntl
            buf = bytearray(8)
            with open(path, "rb") as fh:
                fcntl.ioctl(fh, 0x80084502, buf, True)  # EVIOCGBIT(EV_ABS)
            bits = int.from_bytes(buf, "little")
            if bits & (1 << ABS_X) and bits & (1 << ABS_Y):
                return path
        except Exception:
            continue
    return os.environ.get("TOUCH_DEVICE")


class TouchReader:
    def __init__(self, device: str | None = None):
        self.device = device or find_touch_device()
        self.fd = os.open(self.device, os.O_RDONLY | os.O_NONBLOCK) if self.device else None
        self.x = self.y = 0
        self.down = False

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def wait_for_tap(self, timeout: float = 30.0) -> Tap | None:
        """Block until a touch down/up pair, or return None on timeout."""
        if self.fd is None:
            time.sleep(min(timeout, 0.5))
            return None
        deadline = time.time() + timeout
        while time.time() < deadline:
            ready, _, _ = select.select([self.fd], [], [], max(0.0, deadline - time.time()))
            if not ready:
                return None
            try:
                data = os.read(self.fd, _EVENT.size * 64)
            except BlockingIOError:
                continue
            for off in range(0, len(data) - _EVENT.size + 1, _EVENT.size):
                _, _, etype, code, value = _EVENT.unpack_from(data, off)
                if etype == EV_ABS and code == ABS_X:
                    self.x = value
                elif etype == EV_ABS and code == ABS_Y:
                    self.y = value
                elif etype == EV_KEY and code == BTN_TOUCH:
                    if value == 1:
                        self.down = True
                    elif self.down:
                        self.down = False
                        return Tap(self.x, self.y, time.time())
        return None


def tap_to_cell(tap: Tap, width: int, height: int, cols: int, rows: int) -> tuple[int, int]:
    """Map a panel coordinate to a character cell."""
    cw = max(1, width // cols)
    ch = max(1, height // rows)
    return min(cols - 1, tap.x // cw), min(rows - 1, tap.y // ch)
