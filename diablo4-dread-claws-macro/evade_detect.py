"""Evade icon ROI + brightness heuristic (READY vs CD)."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

# Default ROI as fractions of Diablo *client* size (works on 16:9 and ultrawide).
# Jan's calibrated ultrawide spot: client 2560×1080 → ROI 1539,891 · 48×48 · práh 60.
# left=1539/2560, top=891/1080, height=48/1080, width=48/2560 (square via height).
DEFAULT_ROI = {
    "left": 1539 / 2560,
    "top": 891 / 1080,
    "width": 48 / 2560,
    "height": 48 / 1080,
}

# With center-core sampling, ready boot is bright; CD is dark. Tweaked in UI.
DEFAULT_THRESHOLD = 60.0
CORE_RADIUS_FRAC = 0.38  # sample only brighter core inside circular icon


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
            width=max(0.006, min(0.2, self.width)),
            height=max(0.012, min(0.2, self.height)),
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


def save_config(cfg: EvadeConfig, client_w: int | None = None, client_h: int | None = None) -> None:
    roi = cfg.roi.clamp()
    # Keep width fraction consistent with square pixel side when client size known.
    if client_w and client_h and client_w > 0 and client_h > 0:
        side = max(16, int(round(roi.height * client_h)))
        roi = RoiNorm(roi.left, roi.top, side / client_w, side / client_h).clamp()
        cfg.roi = roi
    payload = {
        "roi": asdict(roi),
        "threshold": float(cfg.threshold),
        "notes": (
            "ROI fractions relative to Diablo IV client. "
            "Capture is forced 1:1 square (height drives side). "
            "Brightness = mean luma of center circle (not full dark frame)."
        ),
    }
    config_path().write_text(json.dumps(payload, indent=2), encoding="utf-8")


def roi_to_pixels(client_w: int, client_h: int, roi: RoiNorm) -> tuple[int, int, int, int]:
    """Return square (x, y, side, side) in client-local pixels.

    Height fraction sets the side length so the crop stays square on ultrawide
    (equal w/h pixels for the circular evade icon).
    """
    r = roi.clamp()
    side = max(16, int(round(r.height * client_h)))
    x = int(round(r.left * client_w))
    y = int(round(r.top * client_h))
    x = min(max(0, x), max(0, client_w - side))
    y = min(max(0, y), max(0, client_h - side))
    return x, y, side, side


def mean_brightness(rgb_image) -> float:
    """Mean Rec.601 luminance of full image (legacy helper)."""
    import numpy as np

    arr = np.asarray(rgb_image, dtype=np.float32)
    if arr.size == 0:
        return 0.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    return float(y.mean())


def core_brightness(rgb_image, radius_frac: float = CORE_RADIUS_FRAC) -> float:
    """Mean luma inside a center circle — ignores dark ornate frame."""
    import numpy as np

    arr = np.asarray(rgb_image, dtype=np.float32)
    if arr.size == 0:
        return 0.0
    h, w = arr.shape[:2]
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    rad = max(2.0, radius_frac * min(h, w))
    yy, xx = np.ogrid[:h, :w]
    mask = (xx - cx) ** 2 + (yy - cy) ** 2 <= rad**2
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    y = 0.299 * r + 0.587 * g + 0.114 * b
    vals = y[mask]
    if vals.size == 0:
        return float(y.mean())
    return float(vals.mean())


def is_evade_ready(rgb_image, threshold: float) -> tuple[bool, float]:
    bright = core_brightness(rgb_image)
    return bright >= threshold, bright
