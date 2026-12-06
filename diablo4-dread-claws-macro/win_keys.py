"""Windows key taps via SendInput.

Uses main-keyboard virtual keys (VK_3 / VK_F), never numpad.
Diablo binds skills to the top digit row (Czech: digit 3 / š above W–E).
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
MAPVK_VK_TO_VSC = 0

# Main keyboard — NOT VK_NUMPAD3 (0x63)
VK_3 = 0x33
VK_F = 0x46

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = (
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    )


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    )


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    )


class INPUT_UNION(ctypes.Union):
    _fields_ = (
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    )


class INPUT(ctypes.Structure):
    _fields_ = (
        ("type", wintypes.DWORD),
        ("union", INPUT_UNION),
    )


def _send_vk(vk: int, *, key_up: bool = False) -> None:
    if sys.platform != "win32":
        raise RuntimeError("win_keys only works on Windows")
    user32 = ctypes.windll.user32
    scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
    flags = KEYEVENTF_KEYUP if key_up else 0
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KEYBDINPUT(
        wVk=vk,
        wScan=scan,
        dwFlags=flags,
        time=0,
        dwExtraInfo=0,
    )
    sent = user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    if sent != 1:
        raise OSError(f"SendInput failed for vk=0x{vk:02x}")


def tap_vk(vk: int) -> None:
    _send_vk(vk, key_up=False)
    _send_vk(vk, key_up=True)


def tap_digit_row_3() -> None:
    """Top number-row 3 — never numpad 3."""
    tap_vk(VK_3)


def tap_f() -> None:
    tap_vk(VK_F)
