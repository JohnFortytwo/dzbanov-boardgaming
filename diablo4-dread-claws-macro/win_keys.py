"""Windows key taps via SendInput (main keyboard VKs / scan codes)."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
MAPVK_VK_TO_VSC = 0

# Main row — NOT numpad
VK_3 = 0x33
VK_4 = 0x34
VK_SPACE = 0x20
VK_OEM_1 = 0xBA  # ;:
VK_OEM_3 = 0xC0  # `~

# Physical scan codes (Set 1) — layout-independent for Diablo
SCAN_3_SH = 0x04  # top-row 3 / Czech š
SCAN_4_C = 0x05  # top-row 4 / Czech č
SCAN_SPACE = 0x39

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


def _require_win() -> None:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")


def _send(vk: int = 0, scan: int = 0, flags: int = 0) -> None:
    _require_win()
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KEYBDINPUT(
        wVk=vk,
        wScan=scan,
        dwFlags=flags,
        time=0,
        dwExtraInfo=0,
    )
    sent = ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    if sent != 1:
        raise OSError(f"SendInput failed vk={vk:#x} scan={scan:#x}")


def tap_vk(vk: int) -> None:
    scan = ctypes.windll.user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
    _send(vk=vk, scan=scan, flags=0)
    _send(vk=vk, scan=scan, flags=KEYEVENTF_KEYUP)


def tap_scancode(scan: int) -> None:
    """Physical key tap — best for Czech/EN Diablo binds."""
    _send(vk=0, scan=scan, flags=KEYEVENTF_SCANCODE)
    _send(vk=0, scan=scan, flags=KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP)


def tap_skill_3() -> None:
    """Top-row 3 / Czech š — same physical key (scan 0x04)."""
    tap_scancode(SCAN_3_SH)


def tap_skill_4() -> None:
    """Top-row 4 / Czech č — same physical key (scan 0x05)."""
    tap_scancode(SCAN_4_C)


def tap_space() -> None:
    tap_scancode(SCAN_SPACE)
