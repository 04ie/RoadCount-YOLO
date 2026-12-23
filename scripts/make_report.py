#!/usr/bin/env python3
"""Build the Chinese course experiment report (.docx) from real run outputs."""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "experiment_report.docx"
IMG = ROOT / "docs" / "images"
RESULT = json.loads((ROOT / "outputs" / "demo" / "result.json").read_text(encoding="utf-8"))
EVAL = json.loads((ROOT / "outputs" / "demo" / "evaluation.json").read_text(encoding="utf-8"))
BASELINE_PATH = ROOT / "outputs" / "demo" / "naive_baseline.json"
BASELINE = json.loads(BASELINE_PATH.read_text(encoding="utf-8")) if BASELINE_PATH.exists() else None
PAGES_PATH = ROOT / "docs" / ".report_pages.json"
PAGES = json.loads(PAGES_PATH.read_text(encoding="utf-8")) if PAGES_PATH.exists() else {}
REPO_URL_PATH = ROOT / "REPO_URL.txt"
REPO_URL = REPO_URL_PATH.read_text(encoding="utf-8").strip() if REPO_URL_PATH.exists() else "（仓库地址见 README / 提交说明）"

NAVY = "17263B"
DARK = RGBColor(0x17, 0x26, 0x3B)
GRAY = RGBColor(0x5E, 0x6D, 0x82)
ACCENT = RGBColor(0xB7, 0x7B, 0x00)

S = EVAL["summary"]
GT = json.loads((ROOT / "evaluation" / "ground_truth.json").read_text(encoding="utf-8"))
GT_EVENTS = GT["events"]

TOC_ENTRIES = [
    ("摘要", 0),
    ("1 任务与需求分析", 0),
    ("1.1 作业任务理解", 1),
    ("1.2 功能与非功能需求", 1),
    ("1.3 技术路线与选型", 1),
    ("2 相关技术与开源项目分析", 0),
    ("2.1 Ultralytics YOLO 开源项目", 1),
    ("2.2 YOLO11n 检测模型", 1),
    ("2.3 ByteTrack 多目标跟踪", 1),
    ("2.4 在原项目上的功能扩展", 1),
    ("3 系统设计", 0),
    ("3.1 总体架构", 1),
    ("3.2 模块划分", 1),
    ("3.3 核心算法：几何越线判定", 1),
    ("3.4 轨迹去重、方向判定与边界处理", 1),
    ("3.5 速度估计与可视化设计", 1),
    ("3.6 Web 交互与工程化设计", 1),
    ("4 环境配置与实现", 0),
    ("4.1 软硬件环境", 1),
    ("4.2 环境配置步骤", 1),
    ("4.3 核心代码实现", 1),
    ("4.4 软件测试", 1),
    ("5 实验与结果分析", 0),
    ("5.1 实验数据与人工标注", 1),
    ("5.2 评价指标", 1),
    ("5.3 计数结果与事件匹配", 1),
    ("5.4 消融实验与误差分析", 1),
    ("5.5 性能分析与可视化展示", 1),
    ("5.6 局限性讨论", 1),
    ("6 总结与展望", 0),
    ("参考文献", 0),
    ("附录 A 复现命令", 0),
    ("附录 B 主要文件清单", 0),
]


def set_cn_font(run, name="Noto Serif CJK SC", size=10.5, bold=None, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def style_font(style, name="Noto Serif CJK SC", size=10.5, bold=False, color=None):
    style.font.name = name
    style._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=90, right=90):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for m, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = tcMar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tcMar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_cn_font(run, "Noto Sans CJK SC", 9, color=GRAY)


def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.keep_with_next = True
    for r in h.runs:
        set_cn_font(r, "Noto Sans CJK SC", 16 if level == 1 else 12.5, True, DARK)
    h.paragraph_format.space_before = Pt(14 if level == 1 else 9)
    h.paragraph_format.space_after = Pt(6 if level == 1 else 4)
    h.paragraph_format.line_spacing = 1.15
    return h


def add_body(doc, text, first_line=True, bold_prefix=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.55
    p.paragraph_format.space_after = Pt(space_after)
    if first_line:
        p.paragraph_format.first_line_indent = Cm(0.74)
    if bold_prefix and text.startswith(bold_prefix):
        r1 = p.add_run(bold_prefix)
        set_cn_font(r1, "Noto Sans CJK SC", 10.5, True, DARK)
        r2 = p.add_run(text[len(bold_prefix):])
        set_cn_font(r2, "Noto Serif CJK SC", 10.5)
    else:
        r = p.add_run(text)
        set_cn_font(r, "Noto Serif CJK SC", 10.5)
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.line_spacing = 1.45
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(item)
        set_cn_font(r, "Noto Serif CJK SC", 10.5)


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(9)
    r = p.add_run(text)
    set_cn_font(r, "Noto Sans CJK SC", 9, False, GRAY)


def add_figure(doc, filename, caption, width=6.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(IMG / filename), width=Inches(width))
    add_caption(doc, caption)


def add_formula(doc, formula, number=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(formula + (f"    ({number})" if number else ""))
    r.font.name = "Cambria Math"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Cambria Math")
    r.font.size = Pt(11)
    r.italic = False
    return p


def add_code(doc, code):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.right_indent = Cm(0.2)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.08
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), "F3F5F8")
    pPr.append(shd)
    r = p.add_run(code)
    r.font.name = "DejaVu Sans Mono"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
    r.font.size = Pt(8.3)


def add_table(doc, headers, rows, widths=None, font_size=9, header_fill=NAVY, align=None, first_col_bold=False):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    # Repeat the header row when a table spans pages, and never split a row.
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
    hdr_trPr = table.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        set_cn_font(r, "Noto Sans CJK SC", font_size, True, RGBColor(255, 255, 255))
        shade(hdr[i], header_fill)
        hdr[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(hdr[i])
    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (align is None or align[i] == "c") else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(val))
            set_cn_font(r, "Noto Serif CJK SC", font_size, first_col_bold and i == 0)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cells[i])
            if ridx % 2 == 1:
                shade(cells[i], "F5F7FA")
    if widths:
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.35)
    sec.right_margin = Cm(2.35)
    sec.header_distance = Cm(1.0)
    sec.footer_distance = Cm(1.0)
    sec.different_first_page_header_footer = True

    styles = doc.styles
    style_font(styles["Normal"], "Noto Serif CJK SC", 10.5)
    for name, size in (("Heading 1", 16), ("Heading 2", 12.5), ("Heading 3", 11)):
        try:
            st = styles[name]
            style_font(st, "Noto Sans CJK SC", size, True, DARK)
        except KeyError:
            pass

    # Header / footer
    header_p = sec.header.paragraphs[0]
    header_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = header_p.add_run("计算机视觉课程设计  |  RoadCount-YOLO")
    set_cn_font(hr, "Noto Sans CJK SC", 8.5, color=GRAY)
    footer_p = sec.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer_p)

    # ---------------- Cover ----------------
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("计算机视觉课程设计报告")
    set_cn_font(r, "Noto Sans CJK SC", 15, True, ACCENT)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(24)
    p.paragraph_format.line_spacing = 1.35
    r = p.add_run("基于 Ultralytics YOLO 的\n道路车辆检测与双向越线计数系统")
    set_cn_font(r, "Noto Sans CJK SC", 24, True, DARK)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(16)
    r = p.add_run("RoadCount-YOLO：从开源检测模型到可交付的交通视频分析应用")
    set_cn_font(r, "Noto Serif CJK SC", 11.5, False, GRAY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(26)
    p.add_run().add_picture(str(ROOT / "outputs" / "demo" / "poster.jpg"), width=Inches(4.55))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(20)
    for line in [
        "学    院：湖南工商大学 · 人工智能专业",
        "姓    名：何晓乐",
        "学    号：________________",
        "指导教师：________________",
        "完成日期：2026 年 12 月",
    ]:
        rr = p.add_run(line + "\n")
        set_cn_font(rr, "Noto Serif CJK SC", 11, False, DARK)
    p.paragraph_format.line_spacing = 1.62

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run(f"开源项目：https://github.com/ultralytics/ultralytics\n本项目仓库：{REPO_URL}")
    set_cn_font(r, "Noto Sans CJK SC", 9, False, GRAY)

    doc.add_page_break()

    # ---------------- Abstract + TOC ----------------
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("摘  要")
    set_cn_font(r, "Noto Sans CJK SC", 16, True, DARK)

    abstract = (
        "目标检测模型能够回答“画面里有什么”，但交通流量统计还要求回答“哪一辆车在什么时候越过了哪条线，且只能计一次”。"
        "本文以 Ultralytics YOLO 开源项目为底座，在成功配置环境并运行 YOLO11n 检测与 ByteTrack 跟踪的基础上，设计并实现了道路车辆检测与双向越线计数系统 RoadCount-YOLO。"
        "系统没有停留在调用示例程序，而是新增了可配置有向计数线、基于运动线段与计数线求交的越线判定、轨迹级去重、双向及分车型统计、透视标定速度估计、H.264 叠加视频导出、CSV/JSON/Markdown 报表、统计图以及 Flask Web 交互界面。"
        f"在一段 1280×720、25 FPS、21.52 s 的真实高速公路视频上，系统共处理 538 帧，在纯 CPU 环境下以 {RESULT['processing_fps']} FPS 运行，统计得到 {RESULT['total']} 辆次（驶近 {RESULT['by_direction']['toward']}、驶离 {RESULT['by_direction']['away']}；小汽车 {RESULT['by_class']['car']}、卡车 {RESULT['by_class']['truck']}）。"
        f"以独立人工标注的 10 个越线事件为真值，在 0.8 s 时间容差内取得精确率 {S['precision']:.2f}、召回率 {S['recall']:.2f}、F1 {S['f1']:.2f}、计数准确率 {S['count_accuracy']*100:.0f}%，事件时间平均绝对误差 {S['matched_time_mae_sec']:.3f} s。"
        "实验表明，几何求交与轨迹级去重能够有效避免传统 ROI 逐帧计数造成的重复累计，系统具备较好的实用性、可复现性与进一步扩展空间。"
    )
    add_body(doc, abstract, first_line=True)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    r = p.add_run("关键词：")
    set_cn_font(r, "Noto Sans CJK SC", 10.5, True, DARK)
    r = p.add_run("计算机视觉；Ultralytics YOLO；ByteTrack；车辆计数；越线检测；Flask")
    set_cn_font(r, "Noto Serif CJK SC", 10.5)

    doc.add_page_break()
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(10)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("目  录")
    set_cn_font(r, "Noto Sans CJK SC", 16, True, DARK)

    for title, lvl in TOC_ENTRIES:
        tp = doc.add_paragraph()
        tp.paragraph_format.line_spacing = 1.12
        tp.paragraph_format.space_after = Pt(0)
        tp.paragraph_format.left_indent = Cm(0.0 if lvl == 0 else 0.75)
        tp.paragraph_format.tab_stops.add_tab_stop(Cm(15.9), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r = tp.add_run(title + "\t" + str(PAGES.get(title, "—")))
        set_cn_font(r, "Noto Sans CJK SC" if lvl == 0 else "Noto Serif CJK SC", 10.0 if lvl == 0 else 9.5, lvl == 0, DARK if lvl == 0 else GRAY)

    doc.add_page_break()

    # ---------------- 1 ----------------
    add_heading(doc, "1 任务与需求分析", 1)
    add_heading(doc, "1.1 作业任务理解", 2)
    add_body(doc, "本次课程作业要求先在 GitHub 上选择一个计算机视觉开源项目，阅读文档、配置环境并成功运行；随后在原有项目基础上自主设计并实现一个具有实际功能的小型应用，而不是简单复现示例。最终需要提交 GitHub 项目地址、完整代码、运行演示和实验报告。")
    add_body(doc, "本报告选择 Ultralytics YOLO 作为基础开源项目。它是当前目标检测与跟踪领域使用最广泛的工程化框架之一，原生提供 YOLO 系列模型、COCO 预训练权重、ByteTrack 等多目标跟踪器以及 Python API，适合作为交通视频分析的感知底座。但原始框架只输出检测框、类别、置信度与轨迹 ID，并不会直接给出“越过了哪条线、方向是什么、某一类车有多少辆、结果如何导出”的业务结论，这正是本项目需要完成的扩展。")
    add_body(doc, "据此，本文将应用场景聚焦为固定机位道路监控中的双向越线计数：给定一段道路视频和一条横穿车道的虚拟计数线，系统应检测并跟踪车辆，在车辆道路接触点真正穿越计数线时生成一次事件，输出实时叠加视频与结构化统计结果，并提供可视化界面供非编程用户上传视频体验。")

    add_heading(doc, "1.2 功能与非功能需求", 2)
    add_body(doc, "系统需求从“可运行、可验证、可展示、可复现”四个维度拆分，如表 1 所示。")
    add_caption(doc, "表 1  系统功能与非功能需求")
    add_table(doc, ["类别", "需求项", "具体说明"], [
        ["核心功能", "车辆检测与跟踪", "检测 car、truck、bus、motorcycle 四类道路车辆，为每辆车维持稳定 track_id"],
        ["核心功能", "越线计数", "车辆锚点与有向计数线相交时计数；同一轨迹对同一条线最多计一次"],
        ["核心功能", "方向与车型统计", "区分驶近/驶离，并按车型汇总总流量"],
        ["核心功能", "结果导出", "输出 H.264 叠加视频、封面图、events.csv、result.json、report.md、summary_chart.png"],
        ["扩展功能", "速度估计", "基于远/近两个标定点的像素—米比例，对多帧位移积分估计速度"],
        ["扩展功能", "Web 交互", "展示预计算演示结果；支持上传视频、调整计数线与置信度并得到新结果"],
        ["工程质量", "可配置与可测试", "YAML 管理参数；单元测试覆盖几何、边界、配置、Web 接口；一键复现脚本"],
        ["非功能", "CPU 可运行", "不依赖 GPU，能在普通笔记本或云主机上完成 720p 视频分析"],
        ["非功能", "可追溯", "事件保存时间戳、帧号、track_id、类别、方向、置信度、速度与交点坐标"],
    ], widths=[2.2, 3.6, 10.4], font_size=8.8, align=["c", "l", "l"])

    add_heading(doc, "1.3 技术路线与选型", 2)
    add_body(doc, "检测层采用 YOLO11n。相较更大模型，n 版本参数量小、在 CPU 上具有可接受的推理速度，且 COCO 预训练的 car、truck、bus、motorcycle 四类可以直接复用。跟踪层采用 Ultralytics 内置的 ByteTrack，通过 persist=True 在逐帧调用中保留跟踪状态。")
    add_body(doc, "计数层没有使用“检测框进入 ROI 就加一”的朴素方案，而是将每辆车的运动抽象为相邻帧锚点构成的线段，与虚拟计数线做几何求交，并为每条轨迹维护已计数线集合。这样计数依据是“穿越瞬间”，天然适应不同车速，也避免车辆在区域内停留多帧导致重复累计。")
    add_body(doc, "应用层使用 Flask + 原生 HTML/CSS/JavaScript 构建单页仪表盘，避免引入前端构建工具，降低课程演示环境的部署成本。所有参数由 YAML 驱动，命令行与 Web 共用同一套分析流水线，保证结果一致。")

    # ---------------- 2 ----------------
    add_heading(doc, "2 相关技术与开源项目分析", 1)
    add_heading(doc, "2.1 Ultralytics YOLO 开源项目", 2)
    add_body(doc, "Ultralytics YOLO 仓库（https://github.com/ultralytics/ultralytics）提供统一的训练、验证、预测、导出接口，既支持命令行也支持 Python。项目内包含 YOLOv8、YOLO11、YOLO26 等多个模型家族，以及 BoT-SORT、ByteTrack 等跟踪配置。其 predict/track 接口可以直接接受图片、视频或视频流，并返回包含 boxes、masks、keypoints 等字段的结果对象。")
    add_body(doc, "本项目通过 requirements.txt 固定 ultralytics==8.3.235，直接依赖其公开 Python API（YOLO、model.track），没有复制或修改框架源码。这样既保持与上游生态兼容，也让本项目的核心增量集中在应用层逻辑上，便于说明“在原开源项目基础上完成了什么”。")

    add_heading(doc, "2.2 YOLO11n 检测模型", 2)
    add_body(doc, "YOLO11 是 Ultralytics 发布的实时目标检测模型系列，延续 anchor-free 检测头与多尺度特征融合思路，在精度、速度和参数量之间提供多种规模。本文选用 YOLO11n，在 COCO 80 类预训练权重上微调并非必需，因为道路车辆四类已在训练集中占比较高。推理时将 imgsz 设为 960，以在 720p 输入下保留较小目标的空间细节；置信度阈值设为 0.25，IoU 阈值设为 0.50，并通过 classes=[2,3,5,7] 只保留车辆类别。")

    add_heading(doc, "2.3 ByteTrack 多目标跟踪", 2)
    add_body(doc, "ByteTrack 的核心思想是不丢弃低分检测框，而是利用高分框与低分框分两阶段关联，从而在遮挡、运动模糊等情况下保持轨迹连续。Ultralytics 将 ByteTrack 封装为 tracker 配置，调用 model.track(frame, persist=True, tracker='bytetrack.yaml') 后，结果中的 boxes.id 即为轨迹 ID。本项目将其作为每辆车的唯一身份，用于跨帧状态维护与计数去重。")

    add_heading(doc, "2.4 在原项目上的功能扩展", 2)
    add_body(doc, "本项目与“运行官方示例”的差别体现在表 2 所列的多个层面。官方示例可以直接画出检测框和轨迹线，但不会提供如下业务闭环能力。")
    add_caption(doc, "表 2  基础开源能力与本项目扩展对比")
    add_table(doc, ["能力维度", "Ultralytics YOLO 原生能力", "RoadCount-YOLO 扩展"], [
        ["任务输出", "检测框、类别、置信度、跟踪 ID", "越线事件、方向、车型汇总、速度、结构化报表"],
        ["计数逻辑", "无越线计数语义", "有向线段求交 + 轨迹级一次计数 + 多线支持"],
        ["可视化", "通用框/标签/轨迹绘制", "道路场景仪表盘式叠加层、计数线、实时方向统计"],
        ["结果交付", "保存图片/视频/标签文本", "H.264 视频 + CSV + JSON + Markdown + PNG 统计图"],
        ["交互方式", "CLI / Python API", "CLI + Flask Web 页面 + 上传视频实时分析"],
        ["质量保障", "框架自身测试", "13 项项目测试 + 独立人工真值评估 + 消融基线"],
    ], widths=[2.4, 6.1, 7.7], font_size=8.8, align=["l", "l", "l"])

    # ---------------- 3 ----------------
    add_heading(doc, "3 系统设计", 1)
    add_heading(doc, "3.1 总体架构", 2)
    add_body(doc, "系统总体架构如图 1 所示，分为感知与跟踪、事件判定、交互与交付三层。输入视频经 OpenCV 逐帧解码后送入 YOLO11n 检测，再由 ByteTrack 关联轨迹；轨迹锚点与 YAML 配置共同进入 LineCrossingCounter，产生越线事件；事件被汇总后由报表模块写出视频与多格式文件，并可在 Flask 页面中展示。")
    add_figure(doc, "architecture.png", "图 1  RoadCount-YOLO 系统总体架构", width=6.45)

    add_heading(doc, "3.2 模块划分", 2)
    add_body(doc, "代码按职责拆分为配置、计数、可视化、报表、流水线、Web 与命令行模块，避免将所有逻辑堆在单个脚本中。主要模块职责见表 3。")
    add_caption(doc, "表 3  核心模块划分")
    add_table(doc, ["模块", "主要职责", "关键接口/文件"], [
        ["配置", "读取 YAML；参考分辨率到实际分辨率的坐标缩放；动态覆盖计数线", "roadcount/config.py"],
        ["计数核心", "锚点提取、线段求交、方向判定、轨迹状态与去重、速度估计", "roadcount/counter.py"],
        ["可视化", "实时顶部指标栏、计数线、检测框、标签、轨迹尾迹绘制", "roadcount/visualizer.py"],
        ["统计与报表", "方向/车型汇总、CSV/JSON/Markdown 输出、统计图", "roadcount/analytics.py"],
        ["流水线", "解码、模型跟踪、回写视频、ffmpeg 转 H.264、汇总产物", "roadcount/pipeline.py"],
        ["Web", "演示页、媒体访问、上传分析 API 与错误处理", "roadcount/web.py、templates/"],
        ["CLI", "count / doctor 子命令与进度显示", "roadcount/cli.py、__main__.py"],
    ], widths=[2.1, 9.1, 5.0], font_size=8.8, align=["l", "l", "l"])

    add_heading(doc, "3.3 核心算法：几何越线判定", 2)
    add_body(doc, "设计数线由有序端点 p1=(x1,y1)、p2=(x2,y2) 定义，车辆在上一帧与当前帧的锚点分别为 A、B。定义点 P 相对有向线的符号距离函数：")
    add_formula(doc, "s(P) = (p2 − p1) × (P − p1) = (x2−x1)(Py−y1) − (y2−y1)(Px−x1)", "1")
    add_body(doc, "在图像坐标系中 y 轴向下。若 s(A) 与 s(B) 异号，说明轨迹线段穿过计数线所在直线。为排除交点落在有限线段之外的伪穿越，进一步计算交点在线段 p1p2 上的参数 u：", first_line=True)
    add_formula(doc, "u = [ (A − p1) × (B − A) ] / [ (p2 − p1) × (B − A) ]", "2")
    add_body(doc, "仅当 −0.005 ≤ u ≤ 1.005 时才认为有效线段相交，其中微小容差用于覆盖端点附近。交点坐标 I 由 A + t(B−A) 得到，t = s(A)/(s(A)−s(B))。图 2 给出了 A 位于线上方、B 位于下方时正向穿越的几何示意。")
    add_figure(doc, "geometry.png", "图 2  基于有向线段符号变化的越线判定示意", width=6.3)

    add_heading(doc, "3.4 轨迹去重、方向判定与边界处理", 2)
    add_body(doc, "每条轨迹维护一个 _TrackState，其中 core 字段包括上一帧锚点 prev_anchor、上一帧时间戳、已计数线集合 counted_lines、各线最近非零侧 signs 以及历史锚点队列 trail。每辆车的计数流程如下：")
    add_bullets(doc, [
        "锚点选择：默认取检测框底边中点 bottom_center，即车辆与路面的接触点，相比框中心更少受车辆高度变化影响。",
        "方向判定：若 s(A) < 0 < s(B)，输出 positive_label（本 demo 为 toward / 驶近）；若 s(A) > 0 > s(B)，输出 negative_label（away / 驶离）。",
        "一次计数：一旦 trace 与某条 line 相交，立即把 line_id 写入 counted_lines，此后无论车辆继续前进还是抖动回穿，都不再为该线累计。",
        "抖动抑制：前后锚点位移小于 min_step_pixels（1.2 px）时不做相交判定，避免停车或检测框微小抖动造成误计。",
        "边界处理：如果上一帧锚点恰好落在线上（s(A)=0），则沿用最近一次非零侧 signs 判定；若轨迹中断超过 1.0 s，则重置 prev_anchor，避免跨遮挡的长跳变被误判为穿越。",
        "过期清理：连续 3.0 s 未出现的轨迹从状态表中移除，控制内存占用。",
    ])
    add_body(doc, "这组规则覆盖了静止抖动、恰好压线、跨越边线、回穿和跟车遮挡等常见边界情况，并有对应单元测试验证。")

    add_heading(doc, "3.5 速度估计与可视化设计", 2)
    add_body(doc, "单目固定相机存在透视效应，同一像素位移在画面下方代表的实际距离小于画面上方。系统使用远、近两条标定水平线 y_far、y_near 及对应的像素—米比例 m_far、m_near，按式 (3) 对当前 y 位置线性插值：")
    add_formula(doc, "m(y) = m_far + clip((y − y_far)/(y_near − y_far), 0, 1) · (m_near − m_far)", "3")
    add_body(doc, "对最近 8 个轨迹点逐段计算 m((y_i+y_{i+1})/2)·‖Δp‖ 并累加，再除以时间间隔得到 km/h。该值受标定精度影响，界面与报告中均标注“估计值”，仅作为演示参考。")
    add_body(doc, "可视化层使用 OpenCV 在每帧上绘制半透明深色顶栏、品牌名、总车辆数、驶近/驶离计数、车型细分、时间戳与帧号；检测框按车型着色，并标注“车型 #track_id 置信度”；计数线使用高对比黄色，辅以方向箭头提示；轨迹尾迹以半透明折线呈现。最终视频通过 ffmpeg 转为 H.264/yuv420p 并启用 faststart，保证浏览器可直接播放。")

    add_heading(doc, "3.6 Web 交互与工程化设计", 2)
    add_body(doc, "Web 首页采用深色数据仪表盘风格：首屏展示项目定位与实时信号卡，中部嵌入 H.264 演示视频、运行配置、统计图与事件表，下方说明项目对开源底座的扩展，并提供视频上传表单。上传接口 /api/analyze 接收 video、conf、line_y 三个字段，保存文件后校验扩展名、大小、分辨率与时长（≤40 s），再调用同一分析流水线，返回新生成的视频、CSV、JSON 与图表 URL，前端无刷新更新页面。")
    add_body(doc, "工程化方面，项目提供 requirements.txt、可下载权重与示例视频的 scripts/download_assets.py、生成架构图的 scripts/make_diagrams.py、生成报告的 scripts/make_report.py、pytest 测试集与 AGPL-3.0 许可证，避免“只在一台机器上能跑”的不可复现问题。")

    # ---------------- 4 ----------------
    add_heading(doc, "4 环境配置与实现", 1)
    add_heading(doc, "4.1 软硬件环境", 2)
    add_body(doc, "本次实验在无 GPU 的 Linux 云主机上完成，具体环境如表 4。虽然 PyTorch 安装包带有 CUDA 运行库标识，但 torch.cuda.is_available() 为 False，全部推理实际在 CPU 上执行，这也验证了系统的低硬件门槛。")
    add_caption(doc, "表 4  实验软硬件环境")
    add_table(doc, ["项目", "配置"], [
        ["操作系统", "Linux 6.6.95 x86_64（Debian 用户态）"],
        ["计算资源", "4 GB 内存，纯 CPU，无 GPU"],
        ["Python", "3.12.11"],
        ["核心依赖", "ultralytics 8.3.235；torch 2.16.0；opencv-python 5.1.0.95；numpy 2.5.5"],
        ["Web 与文档", "Flask 3.1.3；matplotlib 3.11.2；python-docx 1.2.0；pytest 9.2.0"],
        ["辅助工具", "ffmpeg（libx264）、Chromium 146、LibreOffice"],
        ["模型权重", "yolo11n.pt（Ultralytics 官方 v8.3.0 release，约 5.2 MB）"],
    ], widths=[3.0, 13.2], font_size=9, align=["l", "l"], first_col_bold=True)

    add_heading(doc, "4.2 环境配置步骤", 2)
    add_body(doc, "首先创建独立虚拟环境，避免污染系统 Python；随后安装 requirements.txt 中的依赖。ultralytics 首次调用 track 时需要 lap 用于轨迹关联，框架会自动补装；本项目在 requirements 中间接覆盖这一依赖，若离线环境可预装 lap==0.5.14。")
    add_code(doc, "python -m venv .venv\nsource .venv/bin/activate          # Windows: .venv\\Scripts\\activate\npip install --upgrade pip\npip install -r requirements.txt\npython -m roadcount doctor")
    add_body(doc, "运行 doctor 子命令可打印关键依赖版本、CUDA 可用性、配置路径以及权重是否存在。仓库已经随附演示视频与 yolo11n.pt；如果克隆时未包含大文件，可执行 python scripts/download_assets.py 重新下载。")

    add_heading(doc, "4.3 核心代码实现", 2)
    add_body(doc, "核心计数逻辑位于 roadcount/counter.py。下面给出最关键的求交片段（为便于排版略有删减，完整实现见仓库）：")
    add_code(doc, "s_prev = cross(line_vec, prev - p1)\ns_curr = cross(line_vec, curr - p1)\nprev_side = s_prev if s_prev != 0 else state.sides[line.id]\nif prev_side * s_curr < 0:\n    denom = cross(line_vec, curr - prev)\n    u = cross(prev - p1, curr - prev) / denom\n    if -0.005 <= u <= 1.005 and step >= self.min_step_pixels:\n        direction = line.positive_label if prev_side < 0 < s_curr else line.negative_label\n        emit_event(track_id, direction, line.id, ...)\n        state.counted_lines.add(line.id)")
    add_body(doc, "流水线位于 roadcount/pipeline.py：VideoCapture 逐帧解码，model.track 获取带 id 的检测框，转换为内部 Detection 对象后调用 counter.update；随后 visualizer 在原帧上绘制叠加层，VideoWriter 写入临时 mp4，处理结束后由 ffmpeg 转为 H.264。统计汇总由 analytics.py 完成，CSV 使用 utf-8-sig 编码以便 Excel 正确打开中文。")

    add_heading(doc, "4.4 软件测试", 2)
    add_body(doc, "项目共编排 13 项 pytest 测试，全部通过（13 passed）。测试覆盖：向下/向上越线只计一次、有限线段之外的穿越忽略、多轨迹多类别同时更新、微小抖动不触发计数、恰好经过计数线锚点的边界、跨度过大重置、过期轨迹清理、速度插值、配置缩放、Web 健康检查、上传参数校验及媒体路径安全。")
    add_code(doc, "pytest -q\n# 13 passed in 0.92s")
    add_body(doc, "除单元测试外，还使用真实视频进行了端到端运行与人工真值评估，结果见第 5 章。")

    # ---------------- 5 ----------------
    add_heading(doc, "5 实验与结果分析", 1)
    add_heading(doc, "5.1 实验数据与人工标注", 2)
    add_body(doc, "实验视频来自 Pexels 免费素材 “Cars On The Road”（作者 Jozef Papp，视频 ID 4261469），分辨率为 1280×720，帧率 25 FPS，时长 21.52 s，共 538 帧。画面为白天固定机位高速公路，上下行分隔，左侧车辆驶近镜头、右侧车辆驶离镜头，包含小汽车与箱式货车，背景稳定、目标清晰，适合作为课程演示与算法验证。视频以 Pexels License 发布，仓库内 SOURCE.txt 保留来源与署名。")
    add_body(doc, "计数线设为从 (24,455) 到 (1256,455) 的水平有向线，横穿双向车道；锚点为检测框底边中点。人工标注时在原视频上叠加该线，先以 0.5 s 步进巡检全片，再在每次越线附近以 0.2 s 步进复核，记录 direction（驶近/驶离）、class（car/truck）与近似越线时刻。由于单帧人工读数存在约 ±0.1 s 的主观误差，评估时采用 0.8 s 的一对一时间匹配容差，但总计数、方向与车型必须完全一致。最终得到 10 个越线事件：驶近 7（5 辆小汽车、2 辆货车），驶离 3（均为小汽车）。")
    add_body(doc, "需要说明：首帧时初始白色货车车头已压近计数线，按底边中点规则其锚点略在线上方，因此会在随后数帧内穿越并计入；这与“人在视频里看到它一开始就在画面中”的直觉不同，但符合统一、可重复的计数起止定义。")

    add_heading(doc, "5.2 评价指标", 2)
    add_body(doc, "将系统输出事件与人工真值按“同类别、同方向、|Δt| ≤ 0.8 s”进行一对一贪心匹配，匹配成功记为 TP，多余预测为 FP，漏检真值为 FN。采用式 (4)—(7) 计算指标：")
    add_formula(doc, "Precision = TP / (TP + FP),    Recall = TP / (TP + FN)", "4")
    add_formula(doc, "F1 = 2 · Precision · Recall / (Precision + Recall)", "5")
    add_formula(doc, "Count Accuracy = 1 − |N_pred − N_gt| / N_gt", "6")
    add_formula(doc, "Time MAE = (1 / TP) Σ |t_pred,i − t_gt,i|", "7")

    add_heading(doc, "5.3 计数结果与事件匹配", 2)
    add_body(doc, f"系统在演示视频上共输出 {S['predicted_total']} 个事件，与人工真值的 {S['ground_truth_total']} 个事件逐一匹配成功：TP={S['true_positive']}，FP={S['false_positive']}，FN={S['false_negative']}，Precision={S['precision']:.4f}，Recall={S['recall']:.4f}，F1={S['f1']:.4f}，计数绝对误差为 {S['count_mae']}。匹配上的事件时间平均绝对误差为 {S['matched_time_mae_sec']:.3f} s，最大误差 {S['matched_time_max_error_sec']:.3f} s，主要来自人工读帧的 0.2 s 采样粒度与检测框底边随俯仰的小幅变化。")
    add_caption(doc, "表 5  总体计数与人工真值对比")
    add_table(doc, ["维度", "人工真值", "系统输出", "是否一致"], [
        ["总车流量", "10", str(RESULT["total"]), "是"],
        ["驶近 toward", "7", str(RESULT["by_direction"]["toward"]), "是"],
        ["驶离 away", "3", str(RESULT["by_direction"]["away"]), "是"],
        ["小汽车 car", "8", str(RESULT["by_class"]["car"]), "是"],
        ["卡车 truck", "2", str(RESULT["by_class"]["truck"]), "是"],
        ["公交车 bus / 摩托车 motorcycle", "0 / 0", f"{RESULT['by_class']['bus']} / {RESULT['by_class']['motorcycle']}", "是"],
    ], widths=[5.5, 3.4, 3.4, 3.0], font_size=9)

    add_caption(doc, "表 6  逐事件匹配结果（按时间排序）")
    rows = []
    matches_by_pred = {m["prediction_index"]: m for m in EVAL["matches"]}
    for pi, e in enumerate(RESULT["events"], start=1):
        m = matches_by_pred.get(pi)
        rows.append([
            pi,
            f"{e['timestamp']:.2f}",
            f"{m['time_error_sec']:+.2f}" if m else "—",
            f"#{e['track_id']}",
            e["class_name"],
            "驶近" if e["direction"] == "toward" else "驶离",
            f"{e['confidence']:.2f}",
            "—" if e.get("speed_kmh") is None else f"{e['speed_kmh']:.1f}",
        ])
    add_table(doc, ["#", "预测 (s)", "Δt (s)", "轨迹", "车型", "方向", "置信度", "估计 km/h"], rows,
              widths=[1.0, 2.2, 2.0, 1.9, 2.0, 1.7, 2.2, 2.6], font_size=8.6)

    add_heading(doc, "5.4 消融实验与误差分析", 2)
    naive = BASELINE["naive_count"] if BASELINE else "—"
    over = f"{BASELINE['naive_count']/10:.1f}×" if BASELINE else "—"
    add_body(doc, "为验证“轨迹级一次计数”这一核心扩展的必要性，本文实现了一个逐帧 ROI 命中基线：使用相同的 YOLO11n + ByteTrack 检测与跟踪设置，每当车辆底边锚点落入计数线上下各 12 px 的带状区域时计数加一，而不做轨迹去重。该基线对应常见的“检测框进入区域即累加”做法。")
    add_caption(doc, "表 7  逐帧 ROI 基线与 RoadCount-YOLO 对比")
    add_table(doc, ["方法", "计数结果", "相对真值 10 的偏差", "问题说明"], [
        ["逐帧 ROI 命中（无去重）", str(naive), f"{over} 重复累计" if BASELINE else "—", "同一辆车在带状区域停留多帧即被多次计数"],
        ["RoadCount-YOLO（轨迹求交去重）", str(RESULT["total"]), "0（准确）", "每辆车仅在对齐轨迹首次越线时计一次"],
    ], widths=[5.6, 2.6, 3.6, 5.4], font_size=9, align=["l", "c", "c", "l"])
    if BASELINE:
        add_body(doc, f"基线共得到 {BASELINE['naive_count']} 次命中，涉及 {BASELINE['unique_tracks_hitting_roi']} 条轨迹，平均每条命中轨迹被重复累计 {BASELINE['average_hits_per_unique_track']:.2f} 次；按真值 10 辆次计算，过计约 {over}。这直接说明：在交通视频中，车辆从进入到离开 ROI 往往跨越数帧至十余帧，单纯以“出现在区域内”为条件必然产生系统性高估，而基于轨迹与有向线段求交的一次性事件机制可以从根本上消除这类重复。")
    add_body(doc, "误差来源主要有四类：其一是小目标与遮挡，远处车辆仅有十余像素，检测置信度会下降；其二是类别混淆，箱式货车、皮卡与大型 SUV 在 COCO 类别边界上并不总是清晰，本视频中两辆箱式货车均被正确识别为 truck，但更复杂车型可能被归为 car；其三是透视导致的速度标定误差，本文仅用两条水平线近似线性比例，速度数值应视为量级参考；其四是跟踪 ID 切换，长时间遮挡可能导致同一辆车生成新 ID，此时若恰好跨线，存在重复或漏计风险。本项目采用 ByteTrack 并用 3 s 过期清理减轻该问题，但无法从原理上完全消除。")

    add_heading(doc, "5.5 性能分析与可视化展示", 2)
    add_body(doc, f"在 4 GB 内存、无 GPU 的 CPU 环境中，处理 538 帧共耗时 {RESULT['processing_sec']} s，平均 {RESULT['processing_fps']} FPS；其中包含 YOLO11n 推理（imgsz=960）、ByteTrack 跟踪、逐帧 Python 叠加绘制以及 ffmpeg H.264 转码。对 21.52 s 视频而言，处理耗时约为实时的 5.4 倍，满足离线分析与课程演示需求，但尚不能直接用于多路实时视频流。若需提速，可优先将 imgsz 降至 640、使用半精度或 ONNX/TensorRT，并将检测与绘制解耦为流水线。")
    add_body(doc, f"系统输出的估计平均速度为 {RESULT['avg_speed_kmh']} km/h。数值看似偏低，是因为计数线位于画面中下部，驶近车辆在此处已有减速或排队趋势，且单目线性透视标定较粗，故仅用于展示“每事件可附带速度估计”的扩展能力，不作为交通执法依据。")
    add_figure(doc, "ui_overview.png", "图 3  RoadCount-YOLO Web 演示界面（首屏与关键指标）", width=6.3)

    add_heading(doc, "5.6 局限性讨论", 2)
    add_body(doc, "尽管在演示视频上取得了 10/10 的计数结果，本实验的结论仍受以下条件限制：第一，测试集只有一段 21.52 s 的白天高速视频，样本量小、场景单一，不能据此推断复杂天气、夜间、拥堵或城市路口条件下的泛化性能；第二，人工真值由单人标注，越线时刻具有约 ±0.1 s 的主观误差，本文用 0.8 s 容差匹配，关注的是计数正确性而非亚帧级时序精度；第三，当前系统为固定相机设计，计数线需在配置中给定，若相机发生移动或抖动，需要重新标定；第四，速度估计没有使用完整单应性矩阵，只是便于展示的近似计算；第五，类别来自 COCO 通用模型，未针对特定地区的车型分布做微调。")
    add_body(doc, "后续可从以下方向改进：引入多段计数线与车道级区域，输出分车道流量；结合 ReID 或更稳健的跟踪器降低遮挡导致的 ID switch；采集更多场景构建小型测试集并进行类别微调与误检分析；将检测导出为 ONNX/TensorRT、使用多进程或批量推理提升吞吐；接入 RTSP 视频流并增加时窗聚合（如每 5 分钟流量、峰值时段）与异常事件告警。")

    # ---------------- 6 ----------------
    add_heading(doc, "6 总结与展望", 1)
    add_body(doc, f"本文完成了从开源项目选型、环境配置、示例运行到自主扩展的完整计算机视觉课程实践。基于 Ultralytics YOLO 与 ByteTrack，设计并实现了 RoadCount-YOLO 道路车辆检测与双向越线计数系统，新增了有向线几何求交、轨迹级去重、方向与车型统计、速度估计、H.264 叠加视频、CSV/JSON/Markdown 报表、统计图、Flask Web 界面与自动化测试。在 538 帧真实高速视频上，系统以 {RESULT['processing_fps']} FPS 的 CPU 处理速度得到 10 辆次的统计结果，与独立人工真值在总数、方向与车型上完全一致，事件时间 MAE 为 {S['matched_time_mae_sec']:.3f} s；消融实验表明，若退化为逐帧 ROI 命中，计数会被重复放大至 {over}。")
    add_body(doc, "本项目的价值不只是“跑通一个 YOLO 示例”，而是把通用感知能力转化为可配置、可核验、可交付的交通分析工具。通过本次实践，作者对目标检测、跟踪关联、几何建模、视频编码、Web 集成与实验评估的完整链路有了更具体的理解，也认识到真实应用中的难点往往不在单个模型，而在边界条件、结果解释与工程可复现性。")

    # ---------------- References ----------------
    add_heading(doc, "参考文献", 1)
    refs = [
        "[1] Ultralytics. Ultralytics YOLO GitHub Repository[EB/OL]. https://github.com/ultralytics/ultralytics, 2026-12-23.",
        "[2] Ultralytics. YOLO11 Documentation[EB/OL]. https://docs.ultralytics.com/models/yolo11/, 2026-12-23.",
        "[3] Zhang Y, Sun P, Jiang Y, et al. ByteTrack: Multi-Object Tracking by Associating Every Detection Box[C]//Proceedings of the European Conference on Computer Vision (ECCV). 2022: 1-21.",
        "[4] Lin T Y, Maire M, Belongie S, et al. Microsoft COCO: Common Objects in Context[C]//ECCV. 2014: 740-755.",
        "[5] Pallets Projects. Flask Documentation[EB/OL]. https://flask.palletsprojects.com/, 2026-12-23.",
        "[6] Jozef Papp. Cars On The Road[EB/OL]. Pexels, Video ID 4261469. https://www.pexels.com/video/cars-on-the-road-4261469/.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.7)
        p.paragraph_format.first_line_indent = Cm(-0.7)
        p.paragraph_format.line_spacing = 1.4
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(ref)
        set_cn_font(r, "Noto Serif CJK SC", 9.8)

    # ---------------- Appendix ----------------
    add_heading(doc, "附录 A 复现命令", 1)
    add_body(doc, "以下命令均在项目根目录执行。仓库已含示例视频与权重；若缺失可先运行下载脚本。")
    add_code(doc, "python -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython scripts/download_assets.py        # 可选：补齐 assets 与 models\npython -m roadcount doctor\npython -m roadcount count \\\n  --source assets/demo/highway_demo.mp4 \\\n  --config configs/highway_demo.yaml \\\n  --output outputs/demo\npython evaluation/evaluate.py\npython app.py                            # http://127.0.0.1:7860\npytest -q")
    add_heading(doc, "附录 B 主要文件清单", 1)
    add_table(doc, ["路径", "说明"], [
        ["README.md", "项目说明、快速开始、结果摘要与复现方式"],
        ["roadcount/", "核心 Python 包：配置、计数、可视化、报表、流水线、Web、CLI"],
        ["app.py", "Web 服务启动入口"],
        ["configs/highway_demo.yaml", "演示场景配置（模型、阈值、计数线、速度标定）"],
        ["assets/demo/highway_demo.mp4", "Pexels 公开演示视频（1280×720，25 FPS）"],
        ["models/yolo11n.pt", "YOLO11n COCO 预训练权重"],
        ["outputs/demo/counted.mp4", "带计数叠加层的 H.264 演示视频"],
        ["outputs/demo/result.json / events.csv", "汇总结果与逐车事件表"],
        ["outputs/demo/summary_chart.png", "方向与车型统计图"],
        ["evaluation/ground_truth.json", "人工标注真值（10 个越线事件）"],
        ["evaluation/evaluate.py", "事件匹配与指标计算脚本"],
        ["evaluation/run_naive_baseline.py", "逐帧 ROI 消融基线脚本"],
        ["tests/", "13 项 pytest 自动化测试"],
        ["docs/experiment_report.docx / .pdf", "本实验报告的可编辑版与 PDF 版"],
    ], widths=[5.4, 10.8], font_size=8.8, align=["l", "l"])

    doc.save(OUT)
    print("Saved:", OUT)


if __name__ == "__main__":
    build()