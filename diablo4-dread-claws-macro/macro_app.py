#!/usr/bin/env python3
"""
Diablo IV — Dread Claws Warlock macro.

Toggle (semicolon `;` or overlay button):
  start → press F once, then spam 3 every 100–250 ms (random jitter)
  stop  → press F once (hold-position off), then halt 3

Windows-only global hotkey + always-on-top overlay.
Closing the window stops the macro cleanly.
"""

from __future__ import annotations

import random
import threading
import tkinter as tk
from tkinter import font as tkfont

from pynput import keyboard

from win_keys import tap_digit_row_3, tap_f

# --- timing ---
MIN_INTERVAL_S = 0.100
MAX_INTERVAL_S = 0.250

# Diablo-inspired palette (hellish / gothic — not purple SaaS)
BG = "#140a08"
BG_PANEL = "#1c0f0c"
FG = "#e8d5b5"
FG_DIM = "#9a7b5a"
ACCENT_RUN = "#c43c1a"
ACCENT_STOP = "#5a7a3a"
BORDER = "#6b2a18"
GLOW = "#8b1a0a"


class MacroEngine:
    """Thread-safe macro: F once on start/stop; spam digit-row 3 while running."""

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
            self._running = True
            self._stop_event.clear()
            # Hold-position is a toggle in-game — press F once, do not hold.
            tap_f()
            self._worker = threading.Thread(target=self._loop, name="macro-3", daemon=True)
            self._worker.start()
        self._notify(True)

    def stop(self) -> None:
        with self._lock:
            if not self._running:
                return
            self._running = False
            # Hold-position toggle off — F once first, then halt 3 spam.
            tap_f()
            self._stop_event.set()
            worker = self._worker
        if worker is not None and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=1.0)
        self._notify(False)

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            # Top number-row 3 (scan 0x04) — never VK_NUMPAD3.
            tap_digit_row_3()
            delay = random.uniform(MIN_INTERVAL_S, MAX_INTERVAL_S)
            # Wake early if stopped mid-wait
            if self._stop_event.wait(delay):
                break

    def _notify(self, running: bool) -> None:
        cb = self._on_state_change
        if cb is not None:
            try:
                cb(running)
            except Exception:
                pass


class OverlayApp:
    """Always-on-top Diablo-inspired overlay with toggle button."""

    def __init__(self) -> None:
        self.engine = MacroEngine()
        self.root = tk.Tk()
        self.root.title("D4 · Dread Claws")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        # Compact overlay; keep it out of the way of the action bar
        self.root.geometry("+40+80")

        self._build_ui()
        self.engine.set_state_callback(self._on_engine_state)

        self._hotkey_listener = keyboard.GlobalHotKeys({";": self._hotkey_toggle})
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
            command=self._ui_toggle,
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
            text="Start: F jednou → spam 3 (horní řada)\nStop: F jednou → stop 3\nHotkey: ;  (globální)",
            fg=FG_DIM,
            bg=BG_PANEL,
            font=body_font,
            justify="left",
        )
        tip.pack(anchor="w", pady=(10, 0))

    def _hotkey_toggle(self) -> None:
        # Hotkey fires on listener thread — hop to Tk
        self.root.after(0, self._ui_toggle)

    def _ui_toggle(self) -> None:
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
