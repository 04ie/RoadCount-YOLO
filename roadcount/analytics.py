"""Aggregate crossing events into JSON-serializable summaries and reports."""
from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .config import LineConfig
from .counter import CrossingEvent


CLASS_LABELS_ZH = {
    "car": "小汽车",
    "motorcycle": "摩托车",
    "bus": "公交车",
    "truck": "卡车",
}
DIRECTION_LABELS_ZH = {"toward": "驶近", "away": "驶离", "positive": "正向", "negative": "反向"}


@dataclass
class Summary:
    total: int
    by_direction: dict[str, int]
    by_class: dict[str, int]
    by_line: dict[str, int]
    avg_speed_kmh: float | None
    events: list[dict]


def summarize(
    events: Iterable[CrossingEvent],
    lines: list[LineConfig],
    *,
    meta: dict | None = None,
) -> dict:
    event_list = list(events)
    by_direction = Counter(e.direction for e in event_list)
    by_class = Counter(e.class_name for e in event_list)
    by_line = Counter(e.line_id for e in event_list)
    speeds = [e.speed_kmh for e in event_list if e.speed_kmh is not None]
    event_dicts = [e.as_dict() for e in event_list]

    directions: dict[str, int] = {}
    for line in lines:
        for label in (line.positive_label, line.negative_label):
            if label not in directions:
                directions[label] = int(by_direction.get(label, 0))
    # Include any custom labels emitted by the counter.
    for label, count in by_direction.items():
        directions.setdefault(label, int(count))

    data = {
        "schema_version": "1.0",
        "project": "RoadCount-YOLO",
        "total": len(event_list),
        "by_direction": directions,
        "by_class": {name: int(by_class.get(name, 0)) for name in ("car", "truck", "bus", "motorcycle")},
        "by_line": {line.id: int(by_line.get(line.id, 0)) for line in lines},
        "avg_speed_kmh": round(sum(speeds) / len(speeds), 1) if speeds else None,
        "events": event_dicts,
    }
    if meta:
        data.update(meta)
    return data


CSV_FIELDS = [
    "event_index",
    "time_sec",
    "frame",
    "track_id",
    "line_id",
    "class_name",
    "direction",
    "confidence",
    "x",
    "y",
    "speed_kmh",
]


def write_events_csv(path: str | Path, summary: dict) -> Path:
    path = Path(path)
    events = summary.get("events", [])
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for i, event in enumerate(events, start=1):
            writer.writerow(
                {
                    "event_index": i,
                    "time_sec": f"{event['timestamp']:.3f}",
                    "frame": event["frame_index"],
                    "track_id": event["track_id"],
                    "line_id": event["line_id"],
                    "class_name": event["class_name"],
                    "direction": event["direction"],
                    "confidence": f"{event['confidence']:.4f}",
                    "x": f"{event['x']:.1f}",
                    "y": f"{event['y']:.1f}",
                    "speed_kmh": "" if event.get("speed_kmh") is None else f"{event['speed_kmh']:.1f}",
                }
            )
    return path


def write_json(path: str | Path, data: dict) -> Path:
    path = Path(path)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_markdown_report(path: str | Path, summary: dict) -> Path:
    path = Path(path)
    lines = [
        "# RoadCount-YOLO 运行报告",
        "",
        f"- 输入视频：`{summary.get('source_name', '-')}`",
        f"- 模型：`{summary.get('model_name', '-')}`",
        f"- 计数线：`{summary.get('line_description', '-')}`",
        f"- 处理帧数：{summary.get('processed_frames', 0)} / {summary.get('total_source_frames', 0)}",
        f"- 视频时长：{summary.get('duration_sec', 0):.2f} s",
        f"- 处理速度：{summary.get('processing_fps', 0):.1f} FPS",
        f"- 设备：{summary.get('device', '-')}",
        "",
        "## 统计结果",
        "",
        f"**总计：{summary.get('total', 0)} 辆次**",
        "",
        "| 方向 | 数量 |",
        "|---|---:|",
    ]
    for key, value in summary.get("by_direction", {}).items():
        lines.append(f"| {DIRECTION_LABELS_ZH.get(key, key)} (`{key}`) | {value} |")

    lines += ["", "| 车型 | 数量 |", "|---|---:|"]
    for key, value in summary.get("by_class", {}).items():
        lines.append(f"| {CLASS_LABELS_ZH.get(key, key)} (`{key}`) | {value} |")

    if summary.get("avg_speed_kmh") is not None:
        lines.append("")
        lines.append(f"估计平均速度：**{summary['avg_speed_kmh']} km/h**（透视标定近似值，仅作演示参考）。")

    lines += [
        "",
        "## 逐车事件记录",
        "",
        "| 序号 | 时间 (s) | 轨迹 ID | 车型 | 方向 | 置信度 | 估计速度 (km/h) |",
        "|---:|---:|---:|---|---|---:|---:|",
    ]
    for i, event in enumerate(summary.get("events", []), start=1):
        speed = "-" if event.get("speed_kmh") is None else f"{event['speed_kmh']:.1f}"
        lines.append(
            f"| {i} | {event['timestamp']:.2f} | {event['track_id']} | "
            f"{CLASS_LABELS_ZH.get(event['class_name'], event['class_name'])} | "
            f"{DIRECTION_LABELS_ZH.get(event['direction'], event['direction'])} | "
            f"{event['confidence']:.2f} | {speed} |"
        )

    lines += [
        "",
        "## 说明",
        "",
        "- 计数事件只在车辆轨迹与计数线几何相交时触发；同一轨迹对同一条线最多计一次。",
        "- 车型由 COCO 预训练模型给出，卡车与厢式货车、公交车与大型客车之间可能存在类别混淆。",
        "- 视频中的车辆若在首帧之前已越过计数线，或在末帧之前仍未越线，则不计入本次统计。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path

def make_summary_chart(summary: dict, path: str | Path) -> Path:
    """Render a compact dashboard figure (English labels avoid font dependency)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    path = Path(path)
    bg = "#10151F"
    panel = "#182131"
    text = "#F5F7FB"
    muted = "#AEB9CA"
    accent = "#FFD43B"
    pos = "#3DE0C2"
    neg = "#FF9F43"
    class_colors = {
        "car": "#21C7F7",
        "truck": "#FFB547",
        "bus": "#B58CFF",
        "motorcycle": "#FF6B8A",
    }

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.2), gridspec_kw={"width_ratios": [1.0, 1.25, 1.15]})
    fig.patch.set_facecolor(bg)

    # 1) KPI card.
    ax = axes[0]
    ax.set_facecolor(bg)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.03, 0.09), 0.94, 0.82, boxstyle="round,pad=0.02,rounding_size=0.05", facecolor=panel, edgecolor="none", transform=ax.transAxes))
    ax.text(0.12, 0.78, "TOTAL CROSSINGS", color=accent, fontsize=11, fontweight="bold", transform=ax.transAxes)
    ax.text(0.12, 0.39, f"{summary['total']:02d}", color=text, fontsize=64, fontweight="bold", transform=ax.transAxes)
    ax.text(0.46, 0.45, "vehicles", color=muted, fontsize=14, transform=ax.transAxes)
    ax.plot([0.12, 0.88], [0.30, 0.30], color="#344055", lw=1.2, transform=ax.transAxes)
    avg = summary.get("avg_speed_kmh")
    if avg is not None:
        ax.text(0.12, 0.17, f"Estimated avg. speed  {avg:.0f} km/h", color=muted, fontsize=10.5, transform=ax.transAxes)

    # 2) Direction bars.
    ax = axes[1]
    ax.set_facecolor(panel)
    dirs = summary["by_direction"]
    labels = list(dirs.keys())
    vals = [dirs[k] for k in labels]
    colors = [pos if k == "toward" else neg for k in labels]
    bars = ax.barh(labels, vals, color=colors, height=0.48)
    ax.set_title("Direction breakdown", color=text, fontsize=13, fontweight="bold", loc="left", pad=12)
    ax.set_xlim(0, max(vals + [1]) * 1.25)
    ax.tick_params(colors=muted, labelsize=10)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.grid(axis="x", color="#2A3546", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_width() + max(vals + [1]) * 0.03, bar.get_y() + bar.get_height() / 2, str(val), va="center", color=text, fontsize=12, fontweight="bold")

    # 3) Class bars.
    ax = axes[2]
    ax.set_facecolor(panel)
    classes = summary["by_class"]
    labels = list(classes.keys())
    vals = [classes[k] for k in labels]
    bars = ax.barh(labels, vals, color=[class_colors.get(k, muted) for k in labels], height=0.52)
    ax.invert_yaxis()
    ax.set_title("Class breakdown", color=text, fontsize=13, fontweight="bold", loc="left", pad=12)
    ax.set_xlim(0, max(vals + [1]) * 1.25)
    ax.tick_params(colors=muted, labelsize=10)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.grid(axis="x", color="#2A3546", linewidth=0.8, alpha=0.8)
    ax.set_axisbelow(True)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_width() + max(vals + [1]) * 0.03, bar.get_y() + bar.get_height() / 2, str(val), va="center", color=text, fontsize=12, fontweight="bold")

    fig.subplots_adjust(left=0.04, right=0.98, top=0.84, bottom=0.12, wspace=0.32)
    fig.savefig(path, dpi=180, facecolor=bg, bbox_inches="tight")
    plt.close(fig)
    return path
