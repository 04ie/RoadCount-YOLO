"""Command-line entry point for RoadCount-YOLO."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .config import AppConfig
from .pipeline import analyze_video


def _progress(done: int, total: int, fps: float) -> None:
    pct = 100.0 * done / max(total, 1)
    print(f"\r[RoadCount] {done:4d}/{total:<4d} frames ({pct:5.1f}%) | {fps:5.1f} FPS", end="", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="roadcount",
        description="RoadCount-YOLO — 基于 Ultralytics YOLO 的车辆检测与越线计数系统",
    )
    parser.add_argument("--version", action="version", version=f"RoadCount-YOLO {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_count = sub.add_parser("count", help="处理视频并生成计数视频、CSV/JSON 和报告")
    p_count.add_argument("--source", required=True, help="输入视频路径")
    p_count.add_argument("--config", default="configs/highway_demo.yaml", help="YAML 配置文件")
    p_count.add_argument("--output", default="outputs/demo", help="输出目录")
    p_count.add_argument("--model", default=None, help="覆盖配置中的模型权重路径")
    p_count.add_argument("--imgsz", type=int, default=None, help="覆盖推理分辨率")
    p_count.add_argument("--conf", type=float, default=None, help="覆盖置信度阈值")
    p_count.add_argument("--iou", type=float, default=None, help="覆盖 NMS IoU 阈值")
    p_count.add_argument("--line-y", type=float, default=None, help="覆盖计数线的参考 y 坐标（1280x720 参考系）")
    p_count.add_argument("--max-frames", type=int, default=None, help="仅处理前 N 帧，便于快速调试")

    sub.add_parser("doctor", help="检查 Python、依赖、GPU 与模型文件")
    return parser


def _doctor(config_path: str) -> int:
    import importlib.metadata as md
    import platform

    print(f"RoadCount-YOLO {__version__}")
    print(f"Python {sys.version.split()[0]} on {platform.platform()}")
    for pkg in ("ultralytics", "torch", "opencv-python", "flask", "numpy", "matplotlib"):
        try:
            print(f"  {pkg:<14} {md.version(pkg)}")
        except md.PackageNotFoundError:
            print(f"  {pkg:<14} MISSING")
    try:
        import torch

        print(f"  CUDA available: {torch.cuda.is_available()}")
    except Exception as exc:  # pragma: no cover - diagnostic path
        print(f"  CUDA check failed: {exc}")
    cfg = AppConfig.from_yaml(config_path)
    model = Path(cfg.model)
    print(f"  config: {config_path}")
    print(f"  model:  {model} ({'found' if model.exists() else 'missing'})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return _doctor(args.config if hasattr(args, "config") else "configs/highway_demo.yaml")

    config = AppConfig.from_yaml(args.config)
    if args.line_y is not None:
        config = config.with_line_y(args.line_y)

    print(f"[RoadCount] source : {args.source}")
    print(f"[RoadCount] config : {args.config}")
    print(f"[RoadCount] model  : {args.model or config.model}")
    try:
        summary = analyze_video(
            args.source,
            config,
            args.output,
            model_path=args.model,
            imgsz=args.imgsz,
            conf=args.conf,
            iou=args.iou,
            max_frames=args.max_frames,
            progress_callback=_progress if sys.stdout.isatty() else None,
        )
    except Exception as exc:
        print(f"\n[RoadCount] ERROR: {exc}", file=sys.stderr)
        return 1
    print()
    print(f"[RoadCount] done: {summary['total']} vehicles counted")
    print(f"  directions : {summary['by_direction']}")
    print(f"  classes    : {summary['by_class']}")
    print(f"  avg speed  : {summary.get('avg_speed_kmh')} km/h")
    print(f"  frames     : {summary['processed_frames']} in {summary['processing_sec']} s ({summary['processing_fps']} FPS)")
    print(f"  output dir : {Path(args.output).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())