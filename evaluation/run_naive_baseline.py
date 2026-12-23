#!/usr/bin/env python3
"""Ablation: count every frame-level detection inside a +/-12 px ROI band.

This mirrors the common "detect + ROI presence" baseline and shows why
track-level one-shot deduplication is necessary.
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

import cv2
import torch
import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    cfg = yaml.safe_load((ROOT / "configs" / "highway_demo.yaml").read_text(encoding="utf-8"))
    line_y = float(cfg["lines"][0]["p1"][1])
    video = ROOT / "assets" / "demo" / "highway_demo.mp4"
    model = YOLO(str(ROOT / cfg["model"]))
    cap = cv2.VideoCapture(str(video))
    total_hits = 0
    per_track = Counter()
    processed = 0
    started = time.perf_counter()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        res = model.track(
            frame,
            persist=True,
            tracker=cfg["tracker"],
            classes=cfg["classes"],
            conf=cfg["conf"],
            iou=cfg["iou"],
            imgsz=cfg["imgsz"],
            device=(0 if torch.cuda.is_available() else "cpu"),
            verbose=False,
        )[0]
        boxes = res.boxes
        if boxes is not None and len(boxes) > 0 and boxes.id is not None:
            xyxy = boxes.xyxy.detach().cpu().numpy()
            ids = boxes.id.detach().cpu().numpy().astype(int)
            for box, tid in zip(xyxy, ids):
                anchor_y = float(box[3])
                if abs(anchor_y - line_y) <= 12.0:
                    total_hits += 1
                    per_track[int(tid)] += 1
        processed += 1
        if processed % 50 == 0:
            print(f"processed {processed} frames, naive hits={total_hits}", flush=True)
    cap.release()
    elapsed = time.perf_counter() - started
    noisy_tracks = {str(k): v for k, v in sorted(per_track.items(), key=lambda kv: (-kv[1], kv[0]))}
    out = {
        "description": "Naive per-frame ROI presence counting baseline (no track-level one-shot deduplication)",
        "roi_band_px": 12,
        "line_y": line_y,
        "video": str(video.relative_to(ROOT)),
        "processed_frames": processed,
        "elapsed_sec": round(elapsed, 1),
        "naive_count": total_hits,
        "unique_tracks_hitting_roi": len(per_track),
        "hits_per_track": noisy_tracks,
        "average_hits_per_unique_track": round(total_hits / max(len(per_track), 1), 2),
    }
    out_path = ROOT / "outputs" / "demo" / "naive_baseline.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "evaluation" / "naive_baseline_result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "hits_per_track"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
