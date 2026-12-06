#!/usr/bin/env python3
"""
Diablo IV — Dread Claws Warlock macro (v1.1.2).

Toggle: `;` or `` ` `` (same physical key Czech/EN)
While running:
  - spam skill via physical top-row 3 / š (scan 0x04)
  - intercept 4 / č → if evade READY send Space, else send skill 4/č
No F / hold-position.
Overlay shows live evade ROI preview + READY/CD + key log.
"""

from __future__ import annotations

import random
import threading
import time
import tkinter as tk
from collections import deque
from tkinter import font as tkfont

from pynput import keyboard
from pynput.keyboard import KeyCode

from evade_detect import (
    EvadeConfig,
    RoiNorm,
    is_evade_ready,
    load_config,
    roi_to_pixels,
    save_config,
)
from win_capture import grab_region_rgb, resolve_capture_target
from win_keys import (
    VK_4,
    VK_OEM_1,
    VK_OEM_3,
    tap_skill_3,
    tap_skill_4,
    tap_space,
)

MIN_INTERVAL_S = 0.100
MAX_INTERVAL_S = 0.250
TOGGLE_DEBOUNCE_S = 0.40
PREVIEW_MS = 200
LOG_MAX = 12

BG = "#140a08"
BG_PANEL = "#1c0f0c"
FG = "#e8d5b5"
FG_DIM = "#9a7b5a"
ACCENT_RUN = "#c43c1a"
ACCENT_STOP = "#5a7a3a"
BORDER = "#6b2a18"
GLOW = "#8b1a0a"
READY_FG = "#1a3d12"
READY_BG = "#3d8f2e"
CD_FG = "#3d1010"
CD_BG = "#a03028"
DEBUG_BG = "#0a0605"


def _vk(key) -> int | None:
    if isinstance(key, KeyCode) and key.vk is not None:
        return int(key.vk)
    return None


def _is_toggle_key(key) -> bool:
    """`;` or `` ` `` — Czech vs EN often same physical key."""
    if not isinstance(key, KeyCode):
        return False
    if key.char in (";", "`"):
        return True
    vk = _vk(key)
    return vk in (VK_OEM_1, VK_OEM_3)


def _is_skill4_key(key) -> bool:
    """Top-row 4 / Czech č."""
    if not isinstance(key, KeyCode):
        return False
    if key.char in ("4", "č", "Č"):
        return True
    return _vk(key) == VK_4


class MacroEngine:
    def __init__(self, cfg: EvadeConfig, on_log=None, on_state=None) -> None:
        self.cfg = cfg
        self._running = False
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        self._on_log = on_log
        self._on_state = on_state
        self._last_bright = 0.0
        self._last_ready: bool | None = None

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    def log(self, msg: str) -> None:
        if self._on_log:
            try:
                self._on_log(msg)
            except Exception:
                pass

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
            self._stop.clear()
            self._running = True
            self._worker = threading.Thread(target=self._loop, name="spam-3", daemon=True)
            self._worker.start()
        self.log("START — spam 3/š")
        if self._on_state:
            self._on_state(True)

    def stop(self) -> None:
        with self._lock:
            if not self._running:
                return
            self._running = False
            self._stop.set()
            worker = self._worker
            self._worker = None
        if worker and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=1.5)
        self.log("STOP")
        if self._on_state:
            self._on_state(False)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                tap_skill_3()
            except Exception:
                pass
            if self._stop.wait(random.uniform(MIN_INTERVAL_S, MAX_INTERVAL_S)):
                break

    def sample_evade(self) -> tuple[bool | None, float, object | None, str]:
        """Return (ready, brightness, pil_crop, source_label)."""
        target = resolve_capture_target()
        x, y, w, h = roi_to_pixels(target.width, target.height, self.cfg.roi)
        img = grab_region_rgb(target.left + x, target.top + y, w, h)
        if img is None:
            return None, 0.0, None, target.source
        ready, bright = is_evade_ready(img, self.cfg.threshold)
        self._last_bright = bright
        self._last_ready = ready
        return ready, bright, img, target.source

    def handle_skill4_intercept(self) -> None:
        """Called when player presses 4/č while macro running (key suppressed)."""
        ready, bright, _img, src = self.sample_evade()
        if ready is None:
            # Capture failed — fall back to skill
            try:
                tap_skill_4()
                self.log(f"4/č → skill (no capture/{src}) bright=?")
            except Exception:
                self.log("4/č → skill FAILED")
            return
        if ready:
            try:
                tap_space()
                self.log(f"4/č → SPACE evade READY ({bright:.0f}) [{src}]")
            except Exception:
                self.log("SPACE FAILED")
        else:
            try:
                tap_skill_4()
                self.log(f"4/č → skill CD ({bright:.0f}) [{src}]")
            except Exception:
                self.log("skill4 FAILED")


class OverlayApp:
    def __init__(self) -> None:
        self.cfg = load_config()
        self._last_toggle = 0.0
        self._toggle_pending = False
        self._log: deque[str] = deque(maxlen=LOG_MAX)
        self._preview_imgtk = None
        self._zoom = 3
        self._last_client = (2560, 1080)

        self.engine = MacroEngine(self.cfg, on_log=self._queue_log, on_state=self._on_engine_state)

        self.root = tk.Tk()
        self.root.title("D4 · Dread Claws")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.geometry("+40+60")

        self._build_ui()
        self._listener = keyboard.Listener(
            on_press=self._on_press,
            win32_event_filter=self._win32_filter,
        )
        self._listener.start()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(PREVIEW_MS, self._preview_tick)

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BORDER, padx=2, pady=2)
        outer.pack(fill="both", expand=True)
        panel = tk.Frame(outer, bg=BG_PANEL, padx=12, pady=10)
        panel.pack(fill="both", expand=True)

        title_font = tkfont.Font(family="Segoe UI", size=11, weight="bold")
        body = tkfont.Font(family="Segoe UI", size=9)
        mono = tkfont.Font(family="Consolas", size=8)
        btn_font = tkfont.Font(family="Segoe UI", size=11, weight="bold")

        tk.Label(panel, text="DREAD CLAWS", fg=ACCENT_RUN, bg=BG_PANEL, font=title_font).pack(anchor="w")
        tk.Label(
            panel,
            text="Warlock · spam 3/š · 4/č→evade/skill",
            fg=FG_DIM,
            bg=BG_PANEL,
            font=body,
        ).pack(anchor="w", pady=(0, 6))

        self.status_var = tk.StringVar(value="ZASTAVENO")
        self.status_label = tk.Label(
            panel,
            textvariable=self.status_var,
            fg=FG_DIM,
            bg=BG,
            font=btn_font,
            width=22,
            pady=5,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.status_label.pack(fill="x", pady=(0, 6))

        self.toggle_btn = tk.Button(
            panel,
            text="SPUSTIT  (; / `)",
            command=self._button_toggle,
            bg=ACCENT_STOP,
            fg=FG,
            activebackground="#6e9448",
            activeforeground=FG,
            font=btn_font,
            relief="flat",
            pady=6,
            cursor="hand2",
        )
        self.toggle_btn.pack(fill="x", pady=(0, 8))

        # Live calibration (works while STOPPED too)
        tk.Label(
            panel,
            text="Kalibrace evade (živě i když ZASTAVENO)",
            fg=FG_DIM,
            bg=BG_PANEL,
            font=body,
        ).pack(anchor="w")

        zoom_row = tk.Frame(panel, bg=BG_PANEL)
        zoom_row.pack(fill="x", pady=(2, 2))
        tk.Label(zoom_row, text="Zoom náhledu", fg=FG_DIM, bg=BG_PANEL, font=body).pack(side="left")
        self.zoom_var = tk.IntVar(value=self._zoom)
        for z in (2, 3, 4):
            tk.Radiobutton(
                zoom_row,
                text=f"{z}×",
                variable=self.zoom_var,
                value=z,
                command=self._on_zoom,
                bg=BG_PANEL,
                fg=FG,
                selectcolor=BG,
                activebackground=BG_PANEL,
                activeforeground=FG,
                highlightthickness=0,
            ).pack(side="right", padx=2)

        self.preview_label = tk.Label(panel, bg="#000000")
        self.preview_label.pack(pady=(2, 4))

        # Big READY / CD debug panel
        self.evade_var = tk.StringVar(value="—")
        self.evade_label = tk.Label(
            panel,
            textvariable=self.evade_var,
            fg=FG,
            bg=DEBUG_BG,
            font=tkfont.Font(family="Segoe UI", size=16, weight="bold"),
            pady=8,
            width=22,
        )
        self.evade_label.pack(fill="x", pady=(2, 2))

        self.compare_var = tk.StringVar(value="jas Y=—  práh=—")
        self.compare_label = tk.Label(
            panel,
            textvariable=self.compare_var,
            fg=FG,
            bg=BG_PANEL,
            font=tkfont.Font(family="Consolas", size=10, weight="bold"),
        )
        self.compare_label.pack(anchor="w")

        self.meta_var = tk.StringVar(value="capture: —")
        tk.Label(panel, textvariable=self.meta_var, fg=FG_DIM, bg=BG_PANEL, font=mono).pack(anchor="w")

        # Threshold
        thr_row = tk.Frame(panel, bg=BG_PANEL)
        thr_row.pack(fill="x", pady=(6, 2))
        tk.Label(thr_row, text="Práh jasu (jádro ikony)", fg=FG_DIM, bg=BG_PANEL, font=body).pack(side="left")
        self.thr_var = tk.DoubleVar(value=self.cfg.threshold)
        self.thr_label = tk.Label(thr_row, text=f"{self.cfg.threshold:.0f}", fg=FG, bg=BG_PANEL, font=mono, width=4)
        self.thr_label.pack(side="right")
        tk.Scale(
            panel,
            from_=40,
            to=200,
            orient="horizontal",
            variable=self.thr_var,
            command=self._on_thr,
            bg=BG_PANEL,
            fg=FG_DIM,
            highlightthickness=0,
            troughcolor=BG,
            length=220,
            showvalue=0,
        ).pack(fill="x")

        # ROI nudge + size (1px arrows, 2px size — relative to last known client)
        nudge = tk.Frame(panel, bg=BG_PANEL)
        nudge.pack(fill="x", pady=(4, 2))
        tk.Label(nudge, text="ROI posun / velikost (1 px)", fg=FG_DIM, bg=BG_PANEL, font=body).pack(side="left")
        for text, cmd in (
            ("＋", lambda: self._nudge_size(+2)),
            ("－", lambda: self._nudge_size(-2)),
            ("←", lambda: self._nudge_roi(-1, 0)),
            ("→", lambda: self._nudge_roi(+1, 0)),
            ("↑", lambda: self._nudge_roi(0, -1)),
            ("↓", lambda: self._nudge_roi(0, +1)),
        ):
            tk.Button(
                nudge,
                text=text,
                command=cmd,
                bg=BG,
                fg=FG,
                relief="flat",
                width=3,
                cursor="hand2",
            ).pack(side="right", padx=1)

        tk.Button(
            panel,
            text="Uložit práh/ROI",
            command=self._save_cfg,
            bg=BG,
            fg=FG_DIM,
            relief="flat",
            cursor="hand2",
        ).pack(anchor="e", pady=(2, 6))

        tk.Label(panel, text="Poslední klávesy", fg=FG_DIM, bg=BG_PANEL, font=body).pack(anchor="w")
        self.log_var = tk.StringVar(value="(zatím nic)")
        tk.Label(
            panel,
            textvariable=self.log_var,
            fg=FG,
            bg=BG,
            font=mono,
            justify="left",
            anchor="nw",
            width=36,
            height=6,
        ).pack(fill="x")

        tip = (
            "Toggle: ; nebo `\n"
            "Běh: spam 3/š\n"
            "4/č: evade READY→Space, CD→skill"
        )
        tk.Label(panel, text=tip, fg=FG_DIM, bg=BG_PANEL, font=body, justify="left").pack(anchor="w", pady=(8, 0))

    def _on_thr(self, _v=None) -> None:
        self.cfg.threshold = float(self.thr_var.get())
        self.thr_label.configure(text=f"{self.cfg.threshold:.0f}")

    def _on_zoom(self) -> None:
        self._zoom = int(self.zoom_var.get())

    def _nudge_roi(self, dx_px: int, dy_px: int) -> None:
        """Move ROI by whole client pixels (default arrows = 1 px)."""
        cw, ch = self._last_client
        r = self.cfg.roi
        self.cfg.roi = RoiNorm(
            r.left + dx_px / max(1, cw),
            r.top + dy_px / max(1, ch),
            r.width,
            r.height,
        ).clamp()

    def _nudge_size(self, dside_px: int) -> None:
        """Grow/shrink square side by whole pixels (default +/- = 2 px)."""
        r = self.cfg.roi
        cw, ch = self._last_client
        side = max(16, int(round(r.height * max(1, ch))) + int(dside_px))
        nh = side / max(1, ch)
        nw = side / max(1, cw)
        self.cfg.roi = RoiNorm(r.left, r.top, nw, nh).clamp()

    def _save_cfg(self) -> None:
        self.cfg.threshold = float(self.thr_var.get())
        cw, ch = self._last_client
        save_config(self.cfg, client_w=cw, client_h=ch)
        self._queue_log("config uložen (čtverec ROI)")

    def _queue_log(self, msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self._log.appendleft(f"{ts} {msg}")
        try:
            self.root.after(0, self._flush_log)
        except Exception:
            pass

    def _flush_log(self) -> None:
        self.log_var.set("\n".join(self._log) if self._log else "(zatím nic)")

    def _on_engine_state(self, running: bool) -> None:
        def apply() -> None:
            if running:
                self.status_var.set("BĚŽÍ")
                self.status_label.configure(fg=ACCENT_RUN, highlightbackground=ACCENT_RUN)
                self.toggle_btn.configure(text="ZASTAVIT  (; / `)", bg=ACCENT_RUN, activebackground=GLOW)
            else:
                self.status_var.set("ZASTAVENO")
                self.status_label.configure(fg=FG_DIM, highlightbackground=BORDER)
                self.toggle_btn.configure(text="SPUSTIT  (; / `)", bg=ACCENT_STOP, activebackground="#6e9448")

        try:
            self.root.after(0, apply)
        except Exception:
            pass

    def _win32_filter(self, msg, data):
        """Suppress physical 4 while macro runs so we can choose Space vs skill."""
        # WM_KEYDOWN=0x0100, WM_SYSKEYDOWN=0x0104
        try:
            if msg in (0x0100, 0x0104) and self.engine.running and int(data.vkCode) == VK_4:
                self._listener.suppress_event()
        except Exception:
            pass
        return True

    def _on_press(self, key) -> None:
        if _is_toggle_key(key):
            now = time.monotonic()
            if now - self._last_toggle < TOGGLE_DEBOUNCE_S or self._toggle_pending:
                return
            self._last_toggle = now
            self._toggle_pending = True
            try:
                self.root.after(40, self._hotkey_apply)
            except Exception:
                self._toggle_pending = False
            return

        if self.engine.running and _is_skill4_key(key):
            # Handled on listener thread; capture+inject quickly
            try:
                self.engine.handle_skill4_intercept()
            except Exception:
                pass

    def _hotkey_apply(self) -> None:
        self._toggle_pending = False
        self.engine.toggle()

    def _button_toggle(self) -> None:
        now = time.monotonic()
        if now - self._last_toggle < TOGGLE_DEBOUNCE_S:
            return
        self._last_toggle = now
        self.engine.toggle()

    def _preview_tick(self) -> None:
        try:
            from evade_detect import CORE_RADIUS_FRAC
            from PIL import ImageDraw, ImageTk

            ready, bright, img, src = self.engine.sample_evade()
            target = resolve_capture_target()
            self._last_client = (target.width, target.height)
            x, y, w, h = roi_to_pixels(target.width, target.height, self.cfg.roi)
            thr = float(self.cfg.threshold)
            self.meta_var.set(
                f"{src} client {target.width}x{target.height}  "
                f"ROI {x},{y} {w}x{h} (1:1)  zoom {self._zoom}×"
            )

            if ready is None:
                self.evade_var.set("?  NENÍ CAPTURE")
                self.evade_label.configure(fg=FG_DIM, bg=DEBUG_BG)
                self.compare_var.set(f"jas Y=?   práh={thr:.0f}   (jádro kruhu)")
            elif ready:
                self.evade_var.set("READY")
                self.evade_label.configure(fg="#e8ffe0", bg=READY_BG)
                self.compare_var.set(f"jas Y={bright:.0f}  ≥  práh={thr:.0f}   (jádro)")
            else:
                self.evade_var.set("CD")
                self.evade_label.configure(fg="#ffe8e0", bg=CD_BG)
                self.compare_var.set(f"jas Y={bright:.0f}  <  práh={thr:.0f}   (jádro)")

            if img is not None:
                z = max(2, min(4, int(self._zoom)))
                show = img.resize((img.width * z, img.height * z), resample=0)  # nearest
                draw = ImageDraw.Draw(show)
                cx, cy = show.width // 2, show.height // 2
                # Crosshair
                draw.line((cx, 0, cx, show.height), fill=(255, 220, 80), width=1)
                draw.line((0, cy, show.width, cy), fill=(255, 220, 80), width=1)
                # Sample core circle (same region used for luma)
                rad = int(CORE_RADIUS_FRAC * min(img.width, img.height) * z)
                draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=(80, 220, 255), width=2)
                self._preview_imgtk = ImageTk.PhotoImage(show)
                self.preview_label.configure(image=self._preview_imgtk)
        except Exception:
            self.evade_var.set("CHYBA")
            self.evade_label.configure(fg=FG, bg=CD_BG)
        finally:
            try:
                self.root.after(PREVIEW_MS, self._preview_tick)
            except Exception:
                pass

    def _on_close(self) -> None:
        self.engine.stop()
        try:
            self._listener.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    OverlayApp().run()


if __name__ == "__main__":
    main()
