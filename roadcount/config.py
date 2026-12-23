"""Typed configuration loading and coordinate scaling."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class LineConfig:
    id: str
    p1: tuple[float, float]
    p2: tuple[float, float]
    label: str = ""
    positive_label: str = "positive"
    negative_label: str = "negative"


@dataclass
class SpeedConfig:
    enabled: bool = False
    y_far: float = 250.0
    y_near: float = 650.0
    m_per_px_far: float = 0.07
    m_per_px_near: float = 0.018
    min_kmh: float = 3.0
    max_kmh: float = 160.0
    smoothing_frames: int = 8

    def meters_per_pixel(self, y: float) -> float:
        lo, hi = self.y_far, self.y_near
        if hi == lo:
            return self.m_per_px_far
        t = max(0.0, min(1.0, (y - lo) / (hi - lo)))
        return self.m_per_px_far + t * (self.m_per_px_near - self.m_per_px_far)


@dataclass
class AppConfig:
    project: str = "RoadCount-YOLO"
    experiment: str = "demo"
    reference_size: tuple[int, int] = (1280, 720)
    model: str = "models/yolo11n.pt"
    tracker: str = "bytetrack.yaml"
    imgsz: int = 960
    conf: float = 0.25
    iou: float = 0.50
    classes: list[int] = field(default_factory=lambda: [2, 3, 5, 7])
    device: str = "auto"
    anchor: str = "bottom_center"
    min_step_pixels: float = 1.2
    stale_seconds: float = 3.0
    trail_length: int = 18
    draw_trails: bool = True
    lines: list[LineConfig] = field(default_factory=list)
    speed: SpeedConfig = field(default_factory=SpeedConfig)
    output: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "AppConfig":
        path = Path(path)
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        lines = []
        for raw in data.get("lines", []):
            lines.append(
                LineConfig(
                    id=str(raw.get("id", f"line_{len(lines) + 1}")),
                    p1=(float(raw["p1"][0]), float(raw["p1"][1])),
                    p2=(float(raw["p2"][0]), float(raw["p2"][1])),
                    label=str(raw.get("label", "")),
                    positive_label=str(raw.get("positive_label", "positive")),
                    negative_label=str(raw.get("negative_label", "negative")),
                )
            )
        if not lines:
            raise ValueError("Configuration must define at least one counting line.")
        speed = SpeedConfig(**{k: v for k, v in (data.get("speed") or {}).items() if k in SpeedConfig.__dataclass_fields__})
        kwargs = {
            key: data[key]
            for key in (
                "project",
                "experiment",
                "model",
                "tracker",
                "imgsz",
                "conf",
                "iou",
                "classes",
                "device",
                "anchor",
                "min_step_pixels",
                "stale_seconds",
                "trail_length",
                "draw_trails",
            )
            if key in data
        }
        if "reference_size" in data:
            kwargs["reference_size"] = (int(data["reference_size"][0]), int(data["reference_size"][1]))
        return cls(**kwargs, lines=lines, speed=speed, output=data.get("output") or {})

    def scaled_lines(self, width: int, height: int) -> list[LineConfig]:
        """Scale lines from the reference frame to an arbitrary video resolution."""
        rw, rh = self.reference_size
        sx, sy = width / rw, height / rh
        return [
            LineConfig(
                id=line.id,
                p1=(line.p1[0] * sx, line.p1[1] * sy),
                p2=(line.p2[0] * sx, line.p2[1] * sy),
                label=line.label,
                positive_label=line.positive_label,
                negative_label=line.negative_label,
            )
            for line in self.lines
        ]

    def scaled_speed(self, reference_height: int = 720, height: int = 720) -> SpeedConfig:
        sy = height / reference_height
        return SpeedConfig(
            enabled=self.speed.enabled,
            y_far=self.speed.y_far * sy,
            y_near=self.speed.y_near * sy,
            m_per_px_far=self.speed.m_per_px_far / sy,
            m_per_px_near=self.speed.m_per_px_near / sy,
            min_kmh=self.speed.min_kmh,
            max_kmh=self.speed.max_kmh,
            smoothing_frames=self.speed.smoothing_frames,
        )

    def with_line_y(self, y: float) -> "AppConfig":
        """Return a copy with every horizontal line shifted to reference y."""
        new_lines = []
        for line in self.lines:
            new_lines.append(
                LineConfig(
                    id=line.id,
                    p1=(line.p1[0], float(y)),
                    p2=(line.p2[0], float(y)),
                    label=line.label,
                    positive_label=line.positive_label,
                    negative_label=line.negative_label,
                )
            )
        return AppConfig(**{**self.__dict__, "lines": new_lines})
