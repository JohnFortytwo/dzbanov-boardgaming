#!/usr/bin/env python3
"""
Diablo IV — Dread Claws Warlock macro.

Toggle (semicolon `;` or overlay button):
  start → press F once, then spam top-row 3 every 100–250 ms (random jitter)
  stop  → (1) halt 3, (2) press F once, (3) end

Windows-only global hotkey + always-on-top overlay.
Closing the window stops the macro cleanly.
"""

from __future__ import annotations

import random
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

from pynput import keyboard
from pynput.keyboard import KeyCode

from win_keys import tap_digit_row_3, tap_f

# --- timing ---
MIN_INTERVAL_S = 0.100
MAX_INTERVAL_S = 0.250
# Ignore duplicate ; events (press/release / repeat) that would start then instantly stop.
TOGGLE_DEBOUNCE_S = 0.40
# Let physical ; (and Shift on Czech layouts) release before we inject F/3.
HOTKEY_SETTLE_MS = 50

# Diablo-inspired palette (hellish / gothic — not purple SaaS)
BG = "#140a08"
BG_PANEL = "#1c0f0c"
FG = "#e8d5b5"
FG_DIM = "#9a7b5a"
ACCENT_RUN = "#c43c1a"
ACCENT_STOP = "#5a7a3a"
BORDER = "#6b2a18"
GLOW = "#8b1a0a"

# OEM_1 is the ;: key on US and many layouts (incl. Czech programmers).
VK_OEM_1 = 0xBA


class MacroEngine:
    """Thread-safe macro: F on start; halt-3 then F on stop; spam digit-row 3 while running."""

    def __init__(self) -> None:
        self._running = False
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._on_state_change = None  # optional callback(bool)

    def set_state_callback(self, cb) -> None:
        self._on_state_change = cb

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    def toggle(self) -> bool:
        if self.running:
            self.stop()
            return False
        self.start()
        return True

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._stop_event.clear()
            self._running = True

        try:
            # Hold-position is a toggle in-game — press F once, do not hold.
            tap_f()
            worker = threading.Thread(target=self._loop, name="macro-3", daemon=True)
            with self._lock:
                if not self._running:
                    return
                self._worker = worker
            worker.start()
        except Exception:
            with self._lock:
                self._running = False
                self._stop_event.set()
                self._worker = None
            self._notify(False)
            return

        self._notify(True)

    def stop(self) -> None:
        with self._lock:
            if not self._running:
                return
            self._running = False
            self._stop_event.set()
            worker = self._worker
            self._worker = None

        # (1) Stop sending 3 first.
        if worker is not None and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=1.5)

        # (2) Press F once (hold-position off).
        try:
            tap_f()
        except Exception:
            pass

        # (3) End / notify stopped.
        self._notify(False)

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            # Top number-row 3 (VK_3) — never VK_NUMPAD3.
            try:
                tap_digit_row_3()
            except Exception:
                pass
            delay = random.uniform(MIN_INTERVAL_S, MAX_INTERVAL_S)
            if self._stop_event.wait(delay):
                break

    def _notify(self, running: bool) -> None:
        cb = self._on_state_change
        if cb is not None:
            try:
                cb(running)
            except Exception:
                pass


def _is_semicolon_key(key) -> bool:
    if not isinstance(key, KeyCode):
        return False
    if key.char == ";":
        return True
    if key.vk == VK_OEM_1:
        return True
    return False


class OverlayApp:
    """Always-on-top Diablo-inspired overlay with toggle button."""

    def __init__(self) -> None:
        self.engine = MacroEngine()
        self._last_toggle_mono = 0.0
        self._toggle_pending = False

        self.root = tk.Tk()
        self.root.title("D4 · Dread Claws")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.geometry("+40+80")

        self._build_ui()
        self.engine.set_state_callback(self._on_engine_state)

        # Press-only listener (not release) + debounce — avoids start→instant-stop.
        self._hotkey_listener = keyboard.Listener(on_press=self._on_key_press)
        self._hotkey_listener.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BORDER, padx=2, pady=2)
        outer.pack(fill="both", expand=True)

        panel = tk.Frame(outer, bg=BG_PANEL, padx=14, pady=12)
        panel.pack(fill="both", expand=True)

        title_font = tkfont.Font(family="Segoe UI", size=11, weight="bold")
        body_font = tkfont.Font(family="Segoe UI", size=9)
        btn_font = tkfont.Font(family="Segoe UI", size=12, weight="bold")

        tk.Label(
            panel,
            text="DREAD CLAWS",
            fg=ACCENT_RUN,
            bg=BG_PANEL,
            font=title_font,
        ).pack(anchor="w")

        tk.Label(
            panel,
            text="Warlock macro · Diablo IV",
            fg=FG_DIM,
            bg=BG_PANEL,
            font=body_font,
        ).pack(anchor="w", pady=(0, 8))

        self.status_var = tk.StringVar(value="ZASTAVENO")
        self.status_label = tk.Label(
            panel,
            textvariable=self.status_var,
            fg=FG_DIM,
            bg=BG,
            font=btn_font,
            width=16,
            pady=6,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=BORDER,
        )
        self.status_label.pack(fill="x", pady=(0, 10))

        self.toggle_btn = tk.Button(
            panel,
            text="SPUSTIT  (;)",
            command=self._button_toggle,
            bg=ACCENT_STOP,
            fg=FG,
            activebackground="#6e9448",
            activeforeground=FG,
            font=btn_font,
            relief="flat",
            padx=10,
            pady=8,
            cursor="hand2",
            borderwidth=0,
            highlightthickness=0,
        )
        self.toggle_btn.pack(fill="x")

        tip = tk.Label(
            panel,
            text="Start: F → spam 3 (horní řada)\nStop: halt 3 → F → end\nHotkey: ;  (globální)",
            fg=FG_DIM,
            bg=BG_PANEL,
            font=body_font,
            justify="left",
        )
        tip.pack(anchor="w", pady=(10, 0))

    def _on_key_press(self, key) -> None:
        if not _is_semicolon_key(key):
            return
        now = time.monotonic()
        if now - self._last_toggle_mono < TOGGLE_DEBOUNCE_S:
            return
        if self._toggle_pending:
            return
        self._last_toggle_mono = now
        self._toggle_pending = True
        # Hop to Tk; settle so ; / Shift are released before injecting keys.
        try:
            self.root.after(HOTKEY_SETTLE_MS, self._hotkey_toggle_apply)
        except Exception:
            self._toggle_pending = False

    def _hotkey_toggle_apply(self) -> None:
        self._toggle_pending = False
        self.engine.toggle()

    def _button_toggle(self) -> None:
        now = time.monotonic()
        if now - self._last_toggle_mono < TOGGLE_DEBOUNCE_S:
            return
        self._last_toggle_mono = now
        self.engine.toggle()

    def _on_engine_state(self, running: bool) -> None:
        def apply() -> None:
            if running:
                self.status_var.set("BĚŽÍ")
                self.status_label.configure(fg=ACCENT_RUN, highlightbackground=ACCENT_RUN)
                self.toggle_btn.configure(text="ZASTAVIT  (;)", bg=ACCENT_RUN, activebackground=GLOW)
            else:
                self.status_var.set("ZASTAVENO")
                self.status_label.configure(fg=FG_DIM, highlightbackground=BORDER)
                self.toggle_btn.configure(text="SPUSTIT  (;)", bg=ACCENT_STOP, activebackground="#6e9448")

        try:
            self.root.after(0, apply)
        except Exception:
            pass

    def _on_close(self) -> None:
        self.engine.stop()
        try:
            self._hotkey_listener.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    OverlayApp().run()


if __name__ == "__main__":
    main()
