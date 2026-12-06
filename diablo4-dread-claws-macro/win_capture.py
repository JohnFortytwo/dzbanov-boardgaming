"""Capture a region from the Diablo IV client window (Windows)."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass

user_names = (
    "Diablo IV",
    "DiabloIV",
)


@dataclass
class ClientRect:
    left: int
    top: int
    width: int
    height: int
    hwnd: int
    source: str  # "window" | "monitor_fallback"


class RECT(ctypes.Structure):
    _fields_ = (
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    )


class POINT(ctypes.Structure):
    _fields_ = (("x", wintypes.LONG), ("y", wintypes.LONG))


def find_diablo_client() -> ClientRect | None:
    """Find Diablo IV window client area in screen coords."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    hwnd = 0
    for title in user_names:
        hwnd = user32.FindWindowW(None, title)
        if hwnd:
            break
    if not hwnd:
        # Enumerate windows for partial title match
        matches: list[int] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def _enum(h, _lp):
            if not user32.IsWindowVisible(h):
                return True
            buf = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(h, buf, 512)
            t = buf.value.lower()
            if "diablo" in t and "iv" in t:
                matches.append(h)
            return True

        user32.EnumWindows(_enum, 0)
        if matches:
            hwnd = matches[0]
    if not hwnd:
        return None

    rect = RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    pt = POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    w = int(rect.right - rect.left)
    h = int(rect.bottom - rect.top)
    if w < 100 or h < 100:
        return None
    return ClientRect(left=int(pt.x), top=int(pt.y), width=w, height=h, hwnd=int(hwnd), source="window")


def fallback_right_monitor() -> ClientRect | None:
    """If Diablo window not found: use the rightmost display as game monitor."""
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    monitors: list[tuple[int, int, int, int]] = []

    class MONITORINFO(ctypes.Structure):
        _fields_ = (
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", RECT),
            ("rcWork", RECT),
            ("dwFlags", wintypes.DWORD),
        )

    @ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(RECT),
        wintypes.LPARAM,
    )
    def _mon(hmon, _hdc, _lprect, _lp):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        r = info.rcMonitor
        monitors.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
        return True

    user32.EnumDisplayMonitors(0, 0, _mon, 0)
    if not monitors:
        # Primary virtual screen
        w = user32.GetSystemMetrics(0)
        h = user32.GetSystemMetrics(1)
        return ClientRect(0, 0, w, h, 0, "monitor_fallback")
    monitors.sort(key=lambda m: m[0])  # leftmost → rightmost
    left, top, w, h = monitors[-1]
    return ClientRect(left, top, w, h, 0, "monitor_fallback")


def resolve_capture_target() -> ClientRect:
    return find_diablo_client() or fallback_right_monitor() or ClientRect(0, 0, 1920, 1080, 0, "monitor_fallback")


def grab_region_rgb(abs_left: int, abs_top: int, width: int, height: int):
    """Return PIL Image RGB of a screen rectangle, or None."""
    try:
        from PIL import ImageGrab
    except ImportError:
        return None
    box = (abs_left, abs_top, abs_left + width, abs_top + height)
    try:
        img = ImageGrab.grab(bbox=box, all_screens=True)
        return img.convert("RGB")
    except Exception:
        try:
            img = ImageGrab.grab(bbox=box)
            return img.convert("RGB")
        except Exception:
            return None
