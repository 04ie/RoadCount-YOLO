"""End-to-end video analytics pipeline built on the Ultralytics YOLO API."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from .analytics import make_summary_chart, summarize, write_events_csv, write_json, write_markdown_report
from .config import AppConfig
from .counter import Detection, LineCrossingCounter
from .visualizer import draw_overlay


def _resolve_device(requested: str):
    import torch

    if requested == "auto":
        return 0 if torch.cuda.is_available() else "cpu"
    if requested.isdigit():
        return int(requested)
    return requested


def _encode_h264(raw_path: Path, final_path: Path, crf: int = 23, preset: str = "medium") -> None:
    """Transcode OpenCV's mp4v output to browser-friendly H.264."""
    tmp = final_path.with_suffix(".encoding.mp4")
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(raw_path),
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(tmp),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not tmp.exists():
        raise RuntimeError(f"H.264 encoding failed: {proc.stderr[-800:]}")
    os.replace(tmp, final_path)


def analyze_video(
    source: str | Path,
    config: AppConfig,
    output_dir: str | Path,
    *,
    model_path: str | Path | None = None,
    imgsz: int | None = None,
    conf: float | None = None,
    iou: float | None = None,
    max_frames: int | None = None,
    progress_callback: Callable[[int, int, float], None] | None = None,
) -> dict:
    """Run detection, tracking, crossing analytics and export every deliverable.

    Returns the summary dictionary, which is also written to ``result.json``.
    """
    from ultralytics import YOLO

    source = Path(source)
    if not source.exists():
        raise FileNotFoundError(f"Input video not found: {source}")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot decode video: {source}")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_source_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    limit_frames = total_source_frames if max_frames is None else min(total_source_frames, int(max_frames))
    if limit_frames <= 0:
        # Some streams do not report frame counts; fall back to stream-until-EOF.
        limit_frames = 10**9

    model_file = str(model_path or config.model)
    if not Path(model_file).exists():
        raise FileNotFoundError(
            f"Model weight not found: {model_file}. Run `python scripts/download_assets.py` first."
        )
    model = YOLO(model_file)
    device_arg = _resolve_device(config.device)
    use_imgsz = int(imgsz or config.imgsz)
    use_conf = float(conf if conf is not None else config.conf)
    use_iou = float(iou if iou is not None else config.iou)

    lines = config.scaled_lines(width, height)
    speed_cfg = config.scaled_speed(config.reference_size[1], height)
    counter = LineCrossingCounter(
        lines,
        anchor=config.anchor,
        min_step_pixels=config.min_step_pixels,
        stale_seconds=config.stale_seconds,
        speed=speed_cfg,
        trail_length=config.trail_length,
    )

    raw_video = output_dir / "_counted_raw.mp4"
    final_video = output_dir / "counted.mp4"
    writer = cv2.VideoWriter(str(raw_video), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        cap.release()
        raise RuntimeError("Could not open OpenCV VideoWriter.")

    directions: Counter = Counter()
    classes: Counter = Counter()
    total_seen_in_video = 0
    processed = 0
    poster: np.ndarray | None = None
    started = time.perf_counter()

    positive_labels = {line.positive_label for line in lines}
    negative_labels = {line.negative_label for line in lines}
    primary_line = lines[0]

    try:
        while processed < limit_frames:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            timestamp = processed / fps
            result = model.track(
                frame,
                persist=True,
                tracker=config.tracker,
                classes=config.classes,
                conf=use_conf,
                iou=use_iou,
                imgsz=use_imgsz,
                device=device_arg,
                verbose=False,
            )[0]

            detections: list[Detection] = []
            boxes = result.boxes
            if boxes is not None and len(boxes) > 0 and boxes.id is not None:
                xyxy = boxes.xyxy.detach().cpu().numpy()
                ids = boxes.id.detach().cpu().numpy().astype(int)
                clss = boxes.cls.detach().cpu().numpy().astype(int)
                confs = boxes.conf.detach().cpu().numpy()
                for box, tid, cls_id, score in zip(xyxy, ids, clss, confs):
                    detections.append(
                        Detection(
                            track_id=int(tid),
                            class_id=int(cls_id),
                            class_name=str(model.names[int(cls_id)]),
                            bbox=tuple(float(v) for v in box),
                            confidence=float(score),
                        )
                    )

            new_events = counter.update(detections, timestamp, processed)
            for event in new_events:
                directions[event.direction] += 1
                classes[event.class_name] += 1
                total_seen_in_video += 1
            total_seen_in_video = len(counter.events)

            state = {
                "total": len(counter.events),
                "directions": directions,
                "classes": classes,
                "positive_count": sum(v for k, v in directions.items() if k in positive_labels),
                "negative_count": sum(v for k, v in directions.items() if k in negative_labels),
                "positive_label": primary_line.positive_label,
                "negative_label": primary_line.negative_label,
                "track_classes": {d.track_id: d.class_name for d in detections},
            }
            annotated = draw_overlay(
                frame,
                detections,
                counter.recent_trails(),
                lines,
                state,
                timestamp=timestamp,
                frame_index=processed,
                total_frames=min(total_source_frames, limit_frames) if total_source_frames else processed + 1,
                header_height=int(config.output.get("header_height", 76)),
                draw_trails=config.draw_trails,
            )
            writer.write(annotated)
            poster_at = float(config.output.get("poster_at_sec", 0) or 0)
            if poster is None:
                poster = annotated.copy()
            if poster_at > 0:
                if abs(timestamp - poster_at) <= 0.5 / fps:
                    poster = annotated.copy()
            elif new_events:
                poster = annotated.copy()

            processed += 1
            if progress_callback and (processed == 1 or processed % 5 == 0):
                elapsed = max(time.perf_counter() - started, 1e-6)
                progress_callback(processed, min(limit_frames, total_source_frames or limit_frames), processed / elapsed)
    finally:
        writer.release()
        cap.release()

    if processed == 0:
        raise RuntimeError("No frames were decoded from the input video.")

    elapsed = time.perf_counter() - started
    _encode_h264(
        raw_video,
        final_video,
        crf=int(config.output.get("crf", 23)),
        preset=str(config.output.get("preset", "medium")),
    )
    raw_video.unlink(missing_ok=True)
    if poster is not None:
        cv2.imwrite(str(output_dir / "poster.jpg"), poster, [cv2.IMWRITE_JPEG_QUALITY, 94])

    line_description = "; ".join(
        f"{line.id}: ({line.p1[0]:.0f},{line.p1[1]:.0f})→({line.p2[0]:.0f},{line.p2[1]:.0f}), "
        f"{line.positive_label}/{line.negative_label}"
        for line in lines
    )
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_name": source.name,
        "source_width": width,
        "source_height": height,
        "source_fps": round(float(fps), 2),
        "model_name": Path(model_file).name,
        "model_family": "Ultralytics YOLO",
        "device": str(model.device),
        "imgsz": use_imgsz,
        "conf": use_conf,
        "iou": use_iou,
        "tracker": config.tracker,
        "duration_sec": round(processed / fps, 2),
        "processed_frames": processed,
        "total_source_frames": total_source_frames,
        "processing_sec": round(elapsed, 2),
        "processing_fps": round(processed / elapsed, 2),
        "line_description": line_description,
        "lines": [
            {
                "id": line.id,
                "label": line.label,
                "p1": [round(line.p1[0], 1), round(line.p1[1], 1)],
                "p2": [round(line.p2[0], 1), round(line.p2[1], 1)],
                "positive_label": line.positive_label,
                "negative_label": line.negative_label,
            }
            for line in lines
        ],
    }
    summary = summarize(counter.events, lines, meta=meta)
    write_json(output_dir / "result.json", summary)
    write_events_csv(output_dir / "events.csv", summary)
    write_markdown_report(output_dir / "report.md", summary)
    make_summary_chart(summary, output_dir / "summary_chart.png")
    return summary


def output_manifest(output_dir: str | Path) -> dict[str, str]:
    """Small helper used by CLI and tests to verify expected deliverables."""
    output_dir = Path(output_dir)
    wanted = ["counted.mp4", "poster.jpg", "result.json", "events.csv", "report.md", "summary_chart.png"]
    return {name: str(output_dir / name) for name in wanted if (output_dir / name).exists()}