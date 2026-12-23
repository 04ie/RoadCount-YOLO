"""Geometry-based line-crossing counter with track-level deduplication.

The important design choice is to count the *intersection of the motion segment
with the counting line*, rather than checking whether a detected box overlaps an
ROI.  Each track can contribute at most one event per line, so a vehicle that
stays in an ROI for 20 frames is still counted once.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable

from .config import LineConfig, SpeedConfig


def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


@dataclass
class Detection:
    track_id: int
    class_id: int
    class_name: str
    bbox: tuple[float, float, float, float]
    confidence: float

    def anchor(self, mode: str = "bottom_center") -> tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        if mode == "center":
            return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
        # Road-contact point: more stable than bbox centre when box height changes.
        return ((x1 + x2) / 2.0, y2)


@dataclass
class CrossingEvent:
    track_id: int
    class_name: str
    line_id: str
    direction: str
    timestamp: float
    frame_index: int
    x: float
    y: float
    confidence: float
    speed_kmh: float | None = None
    to_dict: bool = field(default=False, repr=False)

    def as_dict(self) -> dict:
        return {
            "track_id": int(self.track_id),
            "class_name": self.class_name,
            "line_id": self.line_id,
            "direction": self.direction,
            "timestamp": round(float(self.timestamp), 3),
            "frame_index": int(self.frame_index),
            "x": round(float(self.x), 1),
            "y": round(float(self.y), 1),
            "confidence": round(float(self.confidence), 4),
            "speed_kmh": None if self.speed_kmh is None else round(float(self.speed_kmh), 1),
        }


@dataclass
class _TrackState:
    prev_anchor: tuple[float, float]
    prev_timestamp: float
    class_name: str
    confidence: float
    counted_lines: set[str] = field(default_factory=set)
    sides: dict[str, float] = field(default_factory=dict)
    trail: deque[tuple[float, float, float]] = field(default_factory=lambda: deque(maxlen=30))


class LineCrossingCounter:
    """Count unique vehicle tracks crossing arbitrary line segments."""

    def __init__(
        self,
        lines: Iterable[LineConfig],
        *,
        anchor: str = "bottom_center",
        min_step_pixels: float = 1.2,
        stale_seconds: float = 3.0,
        max_gap_seconds: float = 1.0,
        speed: SpeedConfig | None = None,
        trail_length: int = 18,
    ) -> None:
        self.lines = list(lines)
        if not self.lines:
            raise ValueError("At least one line is required.")
        self.anchor_mode = anchor
        self.min_step_pixels = float(min_step_pixels)
        self.stale_seconds = float(stale_seconds)
        self.max_gap_seconds = float(max_gap_seconds)
        self.speed = speed or SpeedConfig(enabled=False)
        self.trail_length = max(2, int(trail_length))
        self._tracks: dict[int, _TrackState] = {}
        self.events: list[CrossingEvent] = []

    @property
    def tracks(self) -> dict[int, _TrackState]:
        return self._tracks

    def reset(self) -> None:
        self._tracks.clear()
        self.events.clear()

    def _purge(self, timestamp: float) -> None:
        expired = [
            tid
            for tid, st in self._tracks.items()
            if timestamp - st.prev_timestamp > self.stale_seconds
        ]
        for tid in expired:
            del self._tracks[tid]

    def _estimate_speed_kmh(
        self, trail: deque[tuple[float, float, float]], current_t: float, current_x: float, current_y: float
    ) -> float | None:
        if not self.speed.enabled:
            return None
        points = list(trail)[-self.speed.smoothing_frames :]
        points.append((current_t, current_x, current_y))
        if len(points) < 3:
            return None
        duration = points[-1][0] - points[0][0]
        if duration < 0.12:
            return None
        distance_m = 0.0
        for (t0, x0, y0), (t1, x1, y1) in zip(points[:-1], points[1:]):
            if t1 - t0 > 0.5:
                return None
            mpp = self.speed.meters_per_pixel((y0 + y1) / 2.0)
            distance_m += math.hypot(x1 - x0, y1 - y0) * mpp
        kmh = distance_m / duration * 3.6
        if kmh < self.speed.min_kmh or kmh > self.speed.max_kmh or not math.isfinite(kmh):
            return None
        return kmh

    def update(self, detections: Iterable[Detection], timestamp: float, frame_index: int) -> list[CrossingEvent]:
        """Update all tracks with one frame and return newly emitted events."""
        self._purge(timestamp)
        new_events: list[CrossingEvent] = []

        for det in detections:
            anchor = det.anchor(self.anchor_mode)
            state = self._tracks.get(det.track_id)
            if state is None:
                state = _TrackState(
                    prev_anchor=anchor,
                    prev_timestamp=timestamp,
                    class_name=det.class_name,
                    confidence=det.confidence,
                )
                for line in self.lines:
                    ax, ay = line.p1
                    bx, by = line.p2
                    state.sides[line.id] = _cross(bx - ax, by - ay, anchor[0] - ax, anchor[1] - ay)
                state.trail = deque(maxlen=max(30, self.trail_length))
                state.trail.append((timestamp, anchor[0], anchor[1]))
                self._tracks[det.track_id] = state
                continue

            # Predicted boxes are matched frame-to-frame.  Ignore a crossing over
            # a long missing gap, where the straight segment is not trustworthy.
            dt = timestamp - state.prev_timestamp
            if dt <= 0 or dt > self.max_gap_seconds:
                state.prev_anchor = anchor
                state.prev_timestamp = timestamp
                state.class_name = det.class_name
                state.confidence = det.confidence
                for line in self.lines:
                    ax, ay = line.p1
                    bx, by = line.p2
                    state.sides[line.id] = _cross(bx - ax, by - ay, anchor[0] - ax, anchor[1] - ay)
                state.trail.append((timestamp, anchor[0], anchor[1]))
                continue

            px, py = state.prev_anchor
            cx, cy = anchor
            step = math.hypot(cx - px, cy - py)

            if step >= self.min_step_pixels:
                for line in self.lines:
                    if line.id in state.counted_lines:
                        continue
                    ax, ay = line.p1
                    bx, by = line.p2
                    lx, ly = bx - ax, by - ay
                    s_prev = _cross(lx, ly, px - ax, py - ay)
                    s_curr = _cross(lx, ly, cx - ax, cy - ay)
                    # If the previous anchor lies exactly on the line, remember
                    # the side from the last non-zero sample instead of losing
                    # the crossing forever.
                    prev_side = s_prev if s_prev != 0 else state.sides.get(line.id, 0.0)
                    if prev_side == 0 or s_curr == 0 or prev_side * s_curr > 0:
                        continue

                    dx, dy = cx - px, cy - py
                    denom = _cross(lx, ly, dx, dy)
                    if abs(denom) < 1e-9:
                        continue
                    # Parameter along the finite line segment p1 -> p2.
                    u = _cross(px - ax, py - ay, dx, dy) / denom
                    if not (-0.005 <= u <= 1.005):
                        continue

                    # Intersection point and crossing direction.
                    if s_prev == 0:
                        t = 0.0
                    else:
                        t = s_prev / (s_prev - s_curr)
                    ix, iy = px + t * dx, py + t * dy
                    direction = line.positive_label if prev_side < 0 < s_curr else line.negative_label
                    speed = self._estimate_speed_kmh(state.trail, timestamp, cx, cy)

                    event = CrossingEvent(
                        track_id=det.track_id,
                        class_name=det.class_name,
                        line_id=line.id,
                        direction=direction,
                        timestamp=timestamp,
                        frame_index=frame_index,
                        x=ix,
                        y=iy,
                        confidence=det.confidence,
                        speed_kmh=speed,
                    )
                    state.counted_lines.add(line.id)
                    self.events.append(event)
                    new_events.append(event)

                # Update the last known non-zero side for every line.
                for line in self.lines:
                    ax, ay = line.p1
                    bx, by = line.p2
                    s_now = _cross(bx - ax, by - ay, cx - ax, cy - ay)
                    if s_now != 0:
                        state.sides[line.id] = s_now

            state.prev_anchor = anchor
            state.prev_timestamp = timestamp
            state.class_name = det.class_name
            state.confidence = max(state.confidence, det.confidence)
            state.trail.append((timestamp, cx, cy))

        return new_events

    def recent_trails(self, max_points: int | None = None) -> dict[int, list[tuple[float, float, float]]]:
        n = self.trail_length if max_points is None else max_points
        return {tid: list(st.trail)[-n:] for tid, st in self._tracks.items()}