#!/usr/bin/env python3
"""Download the demo traffic video and YOLO11n weights if they are missing."""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = {
    ROOT / "assets" / "demo" / "highway_demo.mp4": "https://videos.pexels.com/video-files/4261469/4261469-hd_1280_720_25fps.mp4",
    ROOT / "models" / "yolo11n.pt": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
}


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"[download] {url}\n        -> {dest}")
    req = urllib.request.Request(url, headers={"User-Agent": "RoadCount-YOLO/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)
    print(f"[ok] {dest.stat().st_size / 1024 / 1024:.1f} MB")


def main() -> int:
    for dest, url in ASSETS.items():
        if dest.exists() and dest.stat().st_size > 1024 * 100:
            print(f"[skip] already exists: {dest}")
            continue
        try:
            download(url, dest)
        except Exception as exc:
            print(f"[error] {url}: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())