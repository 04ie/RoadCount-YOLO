"""OpenCV drawing helpers for a clean, broadcast-style traffic overlay."""
from __future__ import annotations

import math
from collections import Counter
from typing import Iterable

import cv2
import numpy as np

from .config import LineConfig
from .counter import Detection


def _hex(rgb: str) -> tuple[int, int, int]:
    rgb = rgb.lstrip("#")
    r, g, b = (int(rgb[i : i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)  # OpenCV uses BGR


BG = _hex("#10151F")
PANEL = _hex("#182131")
WHITE = _hex("#F5F7FB")
MUTED = _hex("#AEB9CA")
ACCENT = _hex("#FFD43B")
LINE_COLOR = _hex("#FFD43B")
POSITIVE = _hex("#3DE0C2")
NEGATIVE = _hex("#FF9F43")

CLASS_COLORS = {
    "car": _hex("#21C7F7"),
    "truck": _hex("#FFB547"),
    "bus": _hex("#B58CFF"),
    "motorcycle": _hex("#FF6B8A"),
    "bicycle": _hex("#8BE28B"),
}


def _text(
    img: np.ndarray,
    text: str,
    org: tuple[int, int],
    scale: float,
    color: tuple[int, int, int],
    thickness: int = 1,
    *,
    shadow: bool = True,
) -> None:
    if shadow:
        cv2.putText(img, text, (org[0] + 1, org[1] + 1), cv2.FONT_HERSHEY_DUPLEX, scale, (0, 0, 0), thickness + 1, cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_DUPLEX, scale, color, thickness, cv2.LINE_AA)


def _pill(
    img: np.ndarray,
    text: str,
    x: int,
    y: int,
    scale: float,
    bg_color: tuple[int, int, int],
    fg_color: tuple[int, int, int] = WHITE,
    pad_x: int = 10,
    pad_y: int = 7,
    thickness: int = 1,
) -> tuple[int, int, int, int]:
    (tw, th), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, scale, thickness)
    x2, y2 = x + tw + 2 * pad_x, y + th + baseline + 2 * pad_y
    cv2.rectangle(img, (x, y), (x2, y2), bg_color, -1, cv2.LINE_AA)
    cv2.putText(
        img,
        text,
        (x + pad_x, y + pad_y + th),
        cv2.FONT_HERSHEY_DUPLEX,
        scale,
        fg_color,
        thickness,
        cv2.LINE_AA,
    )
    return x, y, x2, y2


def draw_overlay(
    frame: np.ndarray,
    detections: list[Detection],
    trails: dict[int, list[tuple[float, float, float]]],
    lines: list[LineConfig],
    state: dict,
    *,
    timestamp: float,
    frame_index: int,
    total_frames: int,
    header_height: int = 76,
    draw_trails: bool = True,
) -> np.ndarray:
    """Draw header, counting lines, trajectories and per-vehicle labels in place."""
    h, w = frame.shape[:2]
    s = min(w / 1280.0, h / 720.0)
    hh = int(header_height * s)

    # --- Trails (drawn on a transparent layer) --------------------------------
    if draw_trails and trails:
        layer = frame.copy()
        for tid, pts in trails.items():
            if len(pts) < 3:
                continue
            state_cls = state.get("track_classes", {}).get(tid, "car")
            color = CLASS_COLORS.get(state_cls, ACCENT)
            for i in range(1, len(pts)):
                x0, y0 = int(pts[i - 1][1]), int(pts[i - 1][2])
                x1, y1 = int(pts[i][1]), int(pts[i][2])
                thick = max(1, int((1 + 2 * i / len(pts)) * s))
                cv2.line(layer, (x0, y0), (x1, y1), color, thick, cv2.LINE_AA)
            cv2.circle(layer, (int(pts[-1][1]), int(pts[-1][2])), max(2, int(3 * s)), color, -1, cv2.LINE_AA)
        frame[:] = cv2.addWeighted(layer, 0.58, frame, 0.42, 0)

    # --- Counting lines --------------------------------------------------------
    for line in lines:
        p1 = (int(round(line.p1[0])), int(round(line.p1[1])))
        p2 = (int(round(line.p2[0])), int(round(line.p2[1])))
        cv2.line(frame, p1, p2, BG, max(5, int(8 * s)), cv2.LINE_AA)
        cv2.line(frame, p1, p2, LINE_COLOR, max(2, int(3 * s)), cv2.LINE_AA)
        cv2.circle(frame, p1, max(4, int(6 * s)), LINE_COLOR, -1, cv2.LINE_AA)
        cv2.circle(frame, p2, max(4, int(6 * s)), LINE_COLOR, -1, cv2.LINE_AA)

        mid_x = int((p1[0] + p2[0]) / 2)
        mid_y = p1[1]
        label = line.label or "Counting line"
        (tw, th), _ = cv2.getTextSize(label.upper(), cv2.FONT_HERSHEY_DUPLEX, 0.48 * s, 1)
        _pill(
            frame,
            label.upper(),
            mid_x - tw // 2 - int(10 * s),
            mid_y - th - int(22 * s),
            0.48 * s,
            BG,
            ACCENT,
            pad_x=int(9 * s),
            pad_y=int(5 * s),
        )
        # Direction hints at both ends of the cordon.
        _pill(
            frame,
            f"{line.negative_label.upper()}  ^",
            int(34 * s),
            mid_y - int(38 * s),
            0.43 * s,
            BG,
            NEGATIVE,
            pad_x=int(9 * s),
            pad_y=int(5 * s),
        )
        _pill(
            frame,
            f"{line.positive_label.upper()}  v",
            w - int(168 * s),
            mid_y + int(12 * s),
            0.43 * s,
            BG,
            POSITIVE,
            pad_x=int(9 * s),
            pad_y=int(5 * s),
        )

    # --- Bounding boxes and anchors -------------------------------------------
    for det in detections:
        color = CLASS_COLORS.get(det.class_name, ACCENT)
        x1, y1, x2, y2 = (int(round(v)) for v in det.bbox)
        cv2.rectangle(frame, (x1, y1), (x2, y2), BG, max(3, int(5 * s)), cv2.LINE_AA)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, max(1, int(2 * s)), cv2.LINE_AA)

        label = f"{det.class_name.upper()} #{det.track_id}  {det.confidence:.2f}"
        fs = max(0.38, 0.43 * s)
        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_DUPLEX, fs, 1)
        ty = y1 - th - baseline - int(8 * s)
        if ty < hh + 3:
            ty = y1 + int(3 * s)
        cv2.rectangle(frame, (x1, ty), (x1 + tw + int(10 * s), ty + th + baseline + int(8 * s)), color, -1, cv2.LINE_AA)
        cv2.putText(
            frame,
            label,
            (x1 + int(5 * s), ty + th + int(3 * s)),
            cv2.FONT_HERSHEY_DUPLEX,
            fs,
            BG,
            1,
            cv2.LINE_AA,
        )

        cx = int((x1 + x2) / 2)
        cv2.circle(frame, (cx, y2), max(3, int(4 * s)), BG, -1, cv2.LINE_AA)
        cv2.circle(frame, (cx, y2), max(2, int(2.5 * s)), color, -1, cv2.LINE_AA)

    # --- Header panel ----------------------------------------------------------
    panel = frame.copy()
    cv2.rectangle(panel, (0, 0), (w, hh), BG, -1)
    cv2.rectangle(panel, (0, hh - max(1, int(2 * s))), (w, hh), ACCENT, -1)
    frame[:] = cv2.addWeighted(panel, 0.93, frame, 0.07, 0)

    # Brand + total.
    _text(frame, "ROADCOUNT · YOLO", (int(24 * s), int(23 * s)), 0.43 * s, ACCENT, 1, shadow=False)
    total = int(state.get("total", 0))
    _text(frame, f"{total:02d}", (int(22 * s), int(64 * s)), 1.28 * s, WHITE, 2, shadow=False)
    _text(frame, "VEHICLES", (int(105 * s), int(61 * s)), 0.43 * s, MUTED, 1, shadow=False)

    # Direction chips.
    pos = int(state.get("positive_count", 0))
    neg = int(state.get("negative_count", 0))
    pos_label = str(state.get("positive_label", "toward")).upper()
    neg_label = str(state.get("negative_label", "away")).upper()

    x = int(250 * s)
    y = int(18 * s)
    _, _, x2, _ = _pill(frame, f"{pos_label}  v  {pos:02d}", x, y, 0.43 * s, PANEL, POSITIVE, pad_x=int(9 * s), pad_y=int(6 * s))
    _pill(frame, f"{neg_label}  ^  {neg:02d}", x2 + int(8 * s), y, 0.43 * s, PANEL, NEGATIVE, pad_x=int(9 * s), pad_y=int(6 * s))

    # Class breakdown.
    classes = state.get("classes", Counter())
    parts = [f"{name.upper()} {classes.get(name, 0):02d}" for name in ("car", "truck", "bus", "motorcycle")]
    _text(frame, "  ·  ".join(parts), (x, int(59 * s)), 0.40 * s, MUTED, 1, shadow=False)
    # Right-side clock / frame info.
    _text(frame, f"t = {timestamp:05.2f} s", (w - int(165 * s), int(27 * s)), 0.46 * s, WHITE, 1, shadow=False)
    _text(frame, f"FRAME {frame_index + 1:04d} / {total_frames:04d}", (w - int(215 * s), int(52 * s)), 0.38 * s, MUTED, 1, shadow=False)
    cv2.circle(frame, (w - int(24 * s), int(20 * s)), max(4, int(5 * s)), POSITIVE, -1, cv2.LINE_AA)

    return frame


def make_poster_title(frame: np.ndarray, title: str, subtitle: str) -> np.ndarray:
    """Optional helper for README/poster badges (currently unused by pipeline)."""
    out = frame.copy()
    h, w = out.shape[:2]
    cv2.rectangle(out, (0, h - 110), (w, h), BG, -1)
    cv2.putText(out, title, (32, h - 58), cv2.FONT_HERSHEY_DUPLEX, 0.9, WHITE, 2, cv2.LINE_AA)
    cv2.putText(out, subtitle, (32, h - 26), cv2.FONT_HERSHEY_DUPLEX, 0.5, MUTED, 1, cv2.LINE_AA)
    return out