"""Windows key taps via SendInput + hardware scan codes.

Uses main keyboard row (not numpad). Diablo IV binds skills to the
top digit row (Czech layout: digit 3 / š key above W–E), not VK_NUMPAD3.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

# US / QWERTY Set 1 scan codes (layout-independent physical keys)
SCAN_DIGIT_3 = 0x04  # top row "3" (same physical key as š on Czech)
SCAN_F = 0x21


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    )


class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = (("ki", KEYBDINPUT),)

    _anonymous_ = ("_input",)
    _fields_ = (
        ("type", wintypes.DWORD),
        ("_input", _INPUT),
    )


def _send_scancode(scan: int, *, key_up: bool = False) -> None:
    if sys.platform != "win32":
        raise RuntimeError("win_keys only works on Windows")
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if key_up else 0)
    extra = ctypes.pointer(ctypes.c_ulong(0))
    inp = INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(0, scan, flags, 0, extra))
    sent = ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    if sent != 1:
        raise OSError(f"SendInput failed for scan 0x{scan:02x}")


def tap_scancode(scan: int) -> None:
    _send_scancode(scan, key_up=False)
    _send_scancode(scan, key_up=True)


def tap_digit_row_3() -> None:
    """Top number-row 3 — never numpad 3."""
    tap_scancode(SCAN_DIGIT_3)


def tap_f() -> None:
    tap_scancode(SCAN_F)
