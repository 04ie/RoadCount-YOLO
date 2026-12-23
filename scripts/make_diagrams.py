#!/usr/bin/env python3
"""Generate the architecture and line-crossing figures used in the report."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
OUT.mkdir(parents=True, exist_ok=True)

REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(BOLD if bold else REG, size=size)


def text(draw: ImageDraw.ImageDraw, xy, s: str, size=24, color="#172033", bold=False, anchor="la"):
    draw.text(xy, s, font=font(size, bold), fill=color, anchor=anchor)


def round_box(draw, box, fill="#FFFFFF", outline="#D7DFEA", radius=20, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def arrow(draw, start, end, color="#5A6B82", width=4, head=14):
    x1, y1 = start
    x2, y2 = end
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2 - head * math.cos(ang - math.pi / 7), y2 - head * math.sin(ang - math.pi / 7))
    p2 = (x2 - head * math.cos(ang + math.pi / 7), y2 - head * math.sin(ang + math.pi / 7))
    draw.polygon([(x2, y2), p1, p2], fill=color)


def make_architecture():
    W, H = 1860, 1040
    img = Image.new("RGB", (W, H), "#F5F7FB")
    d = ImageDraw.Draw(img)
    # Header
    d.rectangle((0, 0, W, 132), fill="#101827")
    d.rectangle((0, 128, W, 132), fill="#FFD43B")
    text(d, (56, 30), "RoadCount-YOLO 系统架构", 46, "#FFFFFF", True)
    text(d, (58, 88), "Ultralytics YOLO 检测/跟踪底座  +  几何越线分析  +  报表与 Web 交互", 22, "#B8C4D6")

    # Row 1: perception pipeline
    text(d, (56, 158), "01  感知与跟踪", 24, "#66758A", True)
    boxes = [
        ((56, 200, 330, 342), "输入视频", ["MP4 / MOV / 固定机位", "1280×720 · 25 FPS"], "#FFFFFF", "#D7DFEA"),
        ((390, 200, 710, 342), "视频解码与坐标缩放", ["OpenCV 逐帧读取", "计数线自适应分辨率"], "#FFFFFF", "#D7DFEA"),
        ((770, 200, 1120, 342), "YOLO11n 目标检测", ["car / truck / bus / motorcycle", "COCO 预训练 · imgsz=960"], "#FFF9E6", "#E3B62E"),
        ((1180, 200, 1530, 342), "ByteTrack 跟踪", ["persist=True", "维持稳定的 track_id"], "#EDF8FF", "#7CC4EC"),
    ]
    for box, title, lines, fill, outline in boxes:
        round_box(d, box, fill=fill, outline=outline)
        x1, y1, x2, y2 = box
        text(d, ((x1 + x2) / 2, y1 + 28), title, 26, "#142034", True, "ma")
        for i, line in enumerate(lines):
            text(d, ((x1 + x2) / 2, y1 + 72 + i * 30), line, 18, "#5C6B80", False, "ma")
    arrow(d, (334, 271), (384, 271))
    arrow(d, (714, 271), (764, 271))
    arrow(d, (1124, 271), (1174, 271))

    # Config box + history
    text(d, (56, 408), "02  事件判定", 24, "#66758A", True)
    round_box(d, (56, 452, 360, 650), fill="#FFFFFF", outline="#D7DFEA")
    text(d, (208, 482), "YAML 配置", 26, "#142034", True, "ma")
    for i, line in enumerate(["参考尺寸与计数线端点", "方向标签：toward / away", "conf · iou · imgsz · 速度标定"]):
        text(d, (84, 528 + i * 32), "•  " + line, 18, "#5C6B80")
    arrow(d, (364, 550), (492, 550))

    round_box(d, (398, 468, 600, 636), fill="#F3F7FC", outline="#CAD5E4")
    text(d, (499, 495), "轨迹状态", 24, "#142034", True, "ma")
    for i, line in enumerate(["上一帧锚点", "历史点队列", "已计数线集合"]):
        text(d, (499, 540 + i * 29), line, 18, "#5C6B80", False, "ma")
    arrow(d, (604, 550), (646, 550))

    # Core counter (highlighted)
    round_box(d, (650, 430, 1230, 690), fill="#101827", outline="#FFD43B", width=4)
    text(d, (940, 462), "LineCrossingCounter", 32, "#FFD43B", True, "ma")
    text(d, (940, 504), "几何越线判定核心", 20, "#B8C4D6", False, "ma")
    items = [
        "① 锚点：bottom_center（道路接触点）",
        "② 线段求交：s(P) = (p2 - p1) × (P - p1)",
        "③ 方向：符号变化决定 toward / away",
        "④ 去重：每 track / line 最多计一次",
        "⑤ 速度：透视标定 + 多帧位移平滑",
    ]
    for i, line in enumerate(items):
        text(d, (690, 542 + i * 28), line, 19, "#F2F6FC")

    # ByteTrack down arrow to core
    arrow(d, (1355, 346), (1335, 430), color="#2E86C8", width=4)
    text(d, (1370, 372), "检测框 + track_id", 18, "#2E86C8")

    # Outputs
    round_box(d, (1300, 430, 1804, 690), fill="#F7FCFA", outline="#8FD5C7", width=3)
    text(d, (1552, 462), "结果与交付物", 28, "#0F6F67", True, "ma")
    outs = ["counted.mp4（H.264 叠加视频）", "events.csv（逐车事件表）", "result.json（汇总结果）", "report.md + summary_chart.png", "poster.jpg（封面帧）"]
    for i, line in enumerate(outs):
        text(d, (1330, 515 + i * 30), "✓  " + line, 18, "#30534E")
    arrow(d, (1234, 560), (1296, 560), color="#0F9D8D", width=4)

    # Bottom layer
    round_box(d, (56, 760, 1804, 952), fill="#FFFFFF", outline="#D7DFEA")
    text(d, (88, 790), "03  交互、复现与验收", 24, "#66758A", True)
    chips = [
        (88, "CLI 一行运行"),
        (352, "Flask Web 上传分析"),
        (686, "13 项单元测试"),
        (936, "人工真值评估"),
        (1188, "实验报告 / 演示视频"),
        (1514, "GitHub 版本管理"),
    ]
    for x, label in chips:
        round_box(d, (x, 842, x + 236, 902), fill="#F3F6FA", outline="#D7DFEA", radius=14)
        text(d, (x + 118, 858), label, 18, "#243247", True, "ma")
    # arrows from outputs to bottom layer
    arrow(d, (1552, 694), (1552, 756), color="#63748A")
    arrow(d, (940, 694), (940, 756), color="#63748A")

    text(d, (56, 994), "RoadCount-YOLO · Computer Vision Course Project", 18, "#7D8A9D")
    img.save(OUT / "architecture.png", quality=95)


def make_geometry():
    W, H = 1680, 940
    img = Image.new("RGB", (W, H), "#F5F7FB")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 132), fill="#101827")
    d.rectangle((0, 128, W, 132), fill="#FFD43B")
    text(d, (44, 26), "基于线段求交的越线判定", 40, "#FFFFFF", True)
    text(d, (46, 82), "计数发生在轨迹运动线段与计数线相交的瞬间，而不是“出现在 ROI 内”的每一帧", 20, "#B8C4D6")

    # Plane
    round_box(d, (48, 162, 1050, 876), fill="#FFFFFF", outline="#D7DFEA")
    d.rectangle((80, 194, 1018, 838), fill="#F8FAFD")
    for x in range(100, 1010, 50):
        d.line((x, 200, x, 834), fill="#ECF0F6", width=1)
    for y in range(200, 835, 50):
        d.line((90, y, 1010, y), fill="#ECF0F6", width=1)
    arrow(d, (104, 790), (994, 790), "#A7B2C2", 2, 10)
    arrow(d, (104, 790), (104, 220), "#A7B2C2", 2, 10)
    text(d, (958, 806), "x", 20, "#7E8B9E")
    text(d, (84, 222), "y", 20, "#7E8B9E")

    # counting line
    p1, p2 = (180, 500), (940, 500)
    d.line((p1, p2), fill="#E8B400", width=10)
    d.line((p1, p2), fill="#FFD43B", width=4)
    d.ellipse((p1[0] - 9, p1[1] - 9, p1[0] + 9, p1[1] + 9), fill="#101827")
    d.ellipse((p2[0] - 9, p2[1] - 9, p2[0] + 9, p2[1] + 9), fill="#101827")
    text(d, (180, 528), "p1 (x1, y1)", 19, "#6A5400")
    text(d, (790, 528), "p2 (x2, y2)", 19, "#6A5400")
    text(d, (326, 450), "有向计数线 L", 24, "#8A6A00", True)
    arrow(d, (760, 500), (850, 500), "#8A6A00", 4, 12)

    # points A above, B below, intersection I
    A = (430, 330)
    B = (660, 700)
    t = (500 - A[1]) / (B[1] - A[1])
    I = (A[0] + t * (B[0] - A[0]), 500)
    d.line((A, B), fill="#4D6EA8", width=5)
    d.ellipse((A[0] - 13, A[1] - 13, A[0] + 13, A[1] + 13), fill="#21A7D8")
    d.ellipse((B[0] - 13, B[1] - 13, B[0] + 13, B[1] + 13), fill="#21A7D8")
    d.ellipse((I[0] - 12, I[1] - 12, I[0] + 12, I[1] + 12), fill="#FFD43B", outline="#101827", width=3)
    text(d, (210, 300), "A：上一帧锚点", 22, "#18263B", True)
    text(d, (690, 672), "B：当前帧锚点", 22, "#18263B", True)
    text(d, (I[0] + 26, I[1] - 56), "I：交点", 22, "#8A6A00", True)
    text(d, (450, 408), "s(A) < 0", 24, "#176B87", True)
    text(d, (610, 585), "s(B) > 0", 24, "#176B87", True)
    arrow(d, (612, 625), (638, 676), "#4D6EA8", 4, 12)

    # formula box
    round_box(d, (640, 206, 992, 334), fill="#101827", outline="#101827", radius=14)
    text(d, (666, 224), "s(P) = (p2 - p1) × (P - p1)", 22, "#FFD43B", True)
    text(d, (666, 266), "s(A) * s(B) < 0  =>  发生穿越", 20, "#EAF1FB")
    text(d, (666, 298), "u ∈ [0, 1] 保证交点落在线段内", 17, "#9FB0C8")

    # Right cards
    round_box(d, (1090, 162, 1632, 430), fill="#FFFFFF", outline="#D7DFEA")
    text(d, (1122, 188), "方向判定", 27, "#142034", True)
    text(d, (1122, 240), "s(A) < 0 < s(B)", 24, "#0F907F", True)
    text(d, (1122, 282), "→  positive_label（如 toward）", 21, "#43536A")
    text(d, (1122, 326), "s(A) > 0 > s(B)", 24, "#C56B00", True)
    text(d, (1122, 368), "→  negative_label（如 away）", 21, "#43536A")

    round_box(d, (1090, 460, 1632, 690), fill="#FFFFFF", outline="#D7DFEA")
    text(d, (1122, 486), "去重状态机", 27, "#142034", True)
    states = [
        (1122, 116, "未计数", "#EDF1F7", "#C9D3E2"),
        (1280, 146, "counted=True", "#DDF7F1", "#36A997"),
        (1470, 112, "不再重复", "#EDF7FF", "#75B8E6"),
    ]
    for x, w, label, fill, line in states:
        round_box(d, (x, 542, x + w, 610), fill=fill, outline=line, radius=14)
        text(d, (x + w / 2, 562), label, 17, "#1E2B3D", True, "ma")
    arrow(d, (1640, 576) if False else (1240, 576), (1278, 576), "#6D7C90", 3, 9)
    arrow(d, (1428, 576), (1468, 576), "#6D7C90", 3, 9)
    text(d, (1122, 640), "越线时写入事件，并记录 line_id；同一轨迹回穿不再计数。", 17, "#647389")

    round_box(d, (1090, 720, 1632, 876), fill="#FFF9E6", outline="#E4C35A")
    text(d, (1122, 744), "为什么不用 ROI 帧计数？", 23, "#6C5200", True)
    text(d, (1122, 786), "车辆在区域内停留 N 帧会被重复计 N 次；", 18, "#5B4B1E")
    text(d, (1122, 818), "轨迹求交天然做到“一辆车、一次计数”。", 18, "#5B4B1E")

    text(d, (48, 902), "RoadCount-YOLO · 几何判定示意（图像坐标系 y 轴向下）", 17, "#7D8A9D")
    img.save(OUT / "geometry.png", quality=95)


if __name__ == "__main__":
    make_architecture()
    make_geometry()
    print("Saved:", OUT / "architecture.png", OUT / "geometry.png")
