"""Evade icon ROI + brightness heuristic (READY vs CD)."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

# Default ROI as fractions of Diablo *client* size.
# Estimated from dual-monitor ref (Diablo on right) + typical 1920×1080 HUD:
# evade diamond sits between HP globe and skill slot 1.
# ~ (895, 978)–(940, 1020) on 1080p → fractions below.
DEFAULT_ROI = {
    "left": 0.455,
    "top": 0.905,
    "width": 0.026,
    "height": 0.042,
}

# Ready icon in reference is bright (~mean 150–200+); CD is darkened.
# Threshold calibrated toward ready-ref brightness; tweakable in UI.
DEFAULT_THRESHOLD = 115.0


@dataclass
class RoiNorm:
    left: float
    top: float
    width: float
    height: float

    def clamp(self) -> "RoiNorm":
        return RoiNorm(
            left=max(0.0, min(0.95, self.left)),
            top=max(0.0, min(0.95, self.top)),
            width=max(0.008, min(0.2, self.width)),
            height=max(0.008, min(0.2, self.height)),
        )


@dataclass
class EvadeConfig:
    roi: RoiNorm
    threshold: float

    @staticmethod
    def defaults() -> "EvadeConfig":
        r = DEFAULT_ROI
        return EvadeConfig(
            roi=RoiNorm(r["left"], r["top"], r["width"], r["height"]),
            threshold=DEFAULT_THRESHOLD,
        )


def app_dir() -> Path:
    """Writable dir next to .exe when frozen; source dir otherwise."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def bundled_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


def config_path() -> Path:
    return app_dir() / "evade_config.json"


def _parse_config(data: dict) -> EvadeConfig:
    roi = data.get("roi", DEFAULT_ROI)
    return EvadeConfig(
        roi=RoiNorm(
            float(roi["left"]),
            float(roi["top"]),
            float(roi["width"]),
            float(roi["height"]),
        ).clamp(),
        threshold=float(data.get("threshold", DEFAULT_THRESHOLD)),
    )


def load_config() -> EvadeConfig:
    for path in (config_path(), bundled_dir() / "evade_config.json"):
        if not path.exists():
            continue
        try:
            return _parse_config(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return EvadeConfig.defaults()


def save_config(cfg: EvadeConfig) -> None:
    payload = {
        "roi": asdict(cfg.roi.clamp()),
        "threshold": float(cfg.threshold),
        "notes": (
            "ROI fractions are relative to Diablo IV client width/height. "
            "Evade sits left of skill 1, right of HP globe."
        ),
    }
    config_path().write_text(json.dumps(payload, indent=2), encoding="utf-8")


def roi_to_pixels(client_w: int, client_h: int, roi: RoiNorm) -> tuple[int, int, int, int]:
    """Return (x, y, w, h) in client-local pixels."""
    r = roi.clamp()
    x = int(r.left * client_w)
    y = int(r.top * client_h)
    w = max(8, int(r.width * client_w))
    h = max(8, int(r.height * client_h))
    x = min(x, max(0, client_w - w))
    y = min(y, max(0, client_h - h))
    return x, y, w, h


def mean_brightness(rgb_image) -> float:
    """Mean luminance of a PIL RGB image."""
    import numpy as np

    arr = np.asarray(rgb_image, dtype=np.float32)
    if arr.size == 0:
        return 0.0
    # Rec. 601 luma
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    return float(y.mean())


def is_evade_ready(rgb_image, threshold: float) -> tuple[bool, float]:
    bright = mean_brightness(rgb_image)
    return bright >= threshold, bright
