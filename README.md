# RoadCount-YOLO

**基于 Ultralytics YOLO 的道路车辆检测与双向越线计数系统**  
计算机视觉课程设计 · 在原开源项目之上完成的完整应用扩展

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Ultralytics" src="https://img.shields.io/badge/Ultralytics-8.3.235-FFD43B?style=flat-square">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask">
  <img alt="Tests" src="https://img.shields.io/badge/tests-13%20passed-3DE0C2?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/License-AGPL--3.0-blue?style=flat-square">
</p>

> 基础开源项目：[ultralytics/ultralytics](https://github.com/ultralytics/ultralytics)  
> 本项目仓库：[RoadCount-YOLO](https://github.com/04ie/RoadCount-YOLO)

![RoadCount-YOLO 运行封面](outputs/demo/poster.jpg)

## 项目简介

Ultralytics YOLO 能直接输出检测框、类别和跟踪 ID，但不会告诉你“哪辆车在什么时候越过了哪条线、方向是什么、某一类车有多少辆、结果如何交付”。**RoadCount-YOLO** 在这些通用能力之上，补齐了从“检测框”到“可核验交通数据”的最后一公里：

- 可配置的**有向计数线**（任意端点、支持多线、坐标随分辨率自动缩放）
- 基于**运动线段与计数线求交**的越线判定，而非“进入 ROI 就加一”
- **轨迹级去重**：同一 `track_id` 对同一条线最多计一次，回穿不重复计数
- **双向统计**（toward / away）、**分车型统计**（car / truck / bus / motorcycle）
- 带透视标定的**速度估计**（演示级近似值）
- 仪表盘式**实时叠加层**：顶栏指标、检测框、轨迹尾迹、计数线与方向提示
- 一次运行导出 **H.264 视频 + CSV + JSON + Markdown 报告 + PNG 统计图**
- **Flask Web 界面**：演示看板 + 上传视频实时分析
- 13 项 pytest 单元测试、人工真值评估脚本、逐帧 ROI 消融基线

## 效果预览

| Web 演示界面 | 运行叠加效果 |
|---|---|
| ![Web UI](docs/images/ui_overview.png) | ![Poster](outputs/demo/poster.jpg) |

演示视频：[`outputs/demo/counted.mp4`](outputs/demo/counted.mp4)  
实验报告：[`docs/experiment_report.pdf`](docs/experiment_report.pdf) · [`docs/experiment_report.docx`](docs/experiment_report.docx)

## 在原开源项目上的扩展

| 维度 | Ultralytics YOLO 原生 | RoadCount-YOLO 扩展 |
|---|---|---|
| 输出 | 检测框、类别、置信度、track ID | 越线事件、方向/车型汇总、速度、结构化报表 |
| 计数 | 无越线计数语义 | 有向线段求交 + 轨迹级去重 + 多线配置 |
| 可视化 | 通用框/标签/轨迹 | 道路场景仪表盘式叠加层、计数线、方向提示 |
| 交付物 | 图片/视频/标签 | H.264 视频、CSV、JSON、Markdown、统计图 |
| 交互 | CLI / Python API | CLI + Flask Web 上传分析 |
| 质量保障 | 框架自身测试 | 13 项项目测试 + 独立人工真值 + 消融实验 |

## 核心思路

计数线由有序端点 `p1 → p2` 定义。对轨迹锚点 `P` 定义：

```text
s(P) = (p2 - p1) × (P - p1)
```

若上一帧锚点 `A` 与当前帧锚点 `B` 满足 `s(A) * s(B) < 0`，且交点落在线段内（参数 `u ∈ [0, 1]`），则判定为一次穿越；符号变化方向决定 `positive_label`（toward）或 `negative_label`（away）。每条轨迹记录 `counted_lines`，对同一条线只触发一次事件。

![几何判定示意](docs/images/geometry.png)

## 运行结果

真实高速公路视频（Pexels #4261469，1280×720，25 FPS，21.52 s，538 帧）：

| 指标 | 人工真值 | 系统输出 |
|---|---:|---:|
| 总车流量 | 10 | **10** |
| 驶近 toward | 7 | **7** |
| 驶离 away | 3 | **3** |
| 小汽车 car | 8 | **8** |
| 卡车 truck | 2 | **2** |
| 公交车 / 摩托车 | 0 / 0 | **0 / 0** |

- 事件匹配：TP=10，FP=0，FN=0 → **Precision 1.00 / Recall 1.00 / F1 1.00**
- 计数准确率：**100%**，计数绝对误差 0
- 事件时间平均绝对误差：**0.073 s**（最大 0.18 s，0.8 s 匹配容差）
- 纯 CPU 处理：538 帧耗时 **117.06 s，4.6 FPS**
- 逐帧 ROI 消融基线（无轨迹去重）：**72 次命中**，相对真值重复累计 **7.2×**；轨迹级去重后恢复为 10

> 说明：人工真值由单人读帧标注，越线时间存在约 ±0.1 s 主观误差；测试仅包含一段白天固定机位视频，结论不代表复杂天气、夜间或拥堵场景下的泛化性能。

## 快速开始

### 1. 创建环境

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
python -m roadcount doctor
```

仓库已随附 `assets/demo/highway_demo.mp4` 与 `models/yolo11n.pt`。如克隆时缺失，可执行：

```bash
python scripts/download_assets.py
```

### 2. 命令行运行

```bash
python -m roadcount count \
  --source assets/demo/highway_demo.mp4 \
  --config configs/highway_demo.yaml \
  --output outputs/demo

python -m roadcount doctor
python -m roadcount count --help
```

输出目录 `outputs/demo/` 包含：

| 文件 | 说明 |
|---|---|
| `counted.mp4` | H.264 叠加计数视频（浏览器可直接播放） |
| `poster.jpg` | 封面帧 |
| `events.csv` | 逐车越线事件（UTF-8-SIG，Excel 可直接打开） |
| `result.json` | 汇总结果、事件、配置与性能元数据 |
| `report.md` | Markdown 运行报告 |
| `summary_chart.png` | 方向与车型统计图 |
| `evaluation.json` | 与人工真值匹配后的指标（运行评估脚本后生成） |

### 3. Web 界面

```bash
python app.py
# 打开 http://127.0.0.1:7860
```

页面支持查看预计算演示结果，也可以上传 40 秒以内的道路视频；可在表单中拖动计数线位置与置信度阈值，分析完成后页面无刷新更新视频、统计、事件表和下载链接。

### 4. 测试与评估

```bash
pytest -q                              # 13 passed
python evaluation/evaluate.py          # 与 evaluation/ground_truth.json 匹配
python evaluation/run_naive_baseline.py  # 运行逐帧 ROI 消融基线（纯 CPU 约 2 分钟）
```

## 配置说明

配置文件位于 [`configs/highway_demo.yaml`](configs/highway_demo.yaml)：

```yaml
reference_size: [1280, 720]   # 计数线坐标的参考分辨率
model: models/yolo11n.pt
tracker: bytetrack.yaml
imgsz: 960
conf: 0.25
iou: 0.50
classes: [2, 3, 5, 7]         # car, motorcycle, bus, truck
anchor: bottom_center         # 检测框底边中点（道路接触点）

lines:
  - id: main_cordon
    label: Highway cordon
    p1: [24, 455]
    p2: [1256, 455]
    positive_label: toward    # y 增大方向：驶近镜头
    negative_label: away      # y 减小方向：驶离镜头
```

计数线坐标会按实际视频分辨率自动缩放；`--line-y` 或 Web 表单可快速移动水平线。速度估计的 `speed` 段为透视近似标定，仅作演示参考。

## 项目结构

```text
RoadCount-YOLO/
├── app.py                     # Web 启动入口
├── configs/highway_demo.yaml  # 演示配置
├── roadcount/
│   ├── config.py              # YAML 配置与坐标缩放
│   ├── counter.py             # 几何求交 + 轨迹级去重 + 速度估计
│   ├── visualizer.py          # 视频叠加层绘制
│   ├── analytics.py           # 汇总、CSV/JSON/MD 与统计图
│   ├── pipeline.py            # 检测/追踪/写视频/转码流水线
│   ├── cli.py                 # 命令行入口
│   ├── web.py                 # Flask 后端
│   ├── templates/index.html   # Web 页面
│   └── static/style.css, app.js
├── assets/demo/               # 演示视频与来源说明
├── models/yolo11n.pt          # 预训练权重
├── outputs/demo/              # 演示结果
├── evaluation/
│   ├── ground_truth.json      # 人工真值（10 个事件）
│   ├── evaluate.py            # 事件匹配与指标计算
│   └── run_naive_baseline.py  # 逐帧 ROI 消融基线
├── tests/                     # 13 项 pytest 测试
├── scripts/                   # 下载素材、架构图、报告生成脚本
└── docs/                      # 实验报告、图片、PDF
```

## 实验报告

完整 16 页实验报告包含：任务与需求、相关技术、系统设计、环境配置、核心代码、测试、人工真值评估、消融实验、性能与局限性分析、参考文献与复现附录。

- [`docs/experiment_report.pdf`](docs/experiment_report.pdf)
- [`docs/experiment_report.docx`](docs/experiment_report.docx)

## 已知局限与后续方向

- 单段白天固定机位视频，样本量小；夜间、雨雪、拥堵、城市路口的泛化性尚未验证。
- COCO 通用类别对厢式货车、皮卡、大型 SUV 可能存在类别混淆。
- 单目线性透视速度标定较粗，速度数值仅作量级参考。
- 长时间遮挡可能造成 track ID 切换；可引入 ReID、更强跟踪器或轨迹融合。
- 性能优化方向：降低 `imgsz`、导出 ONNX/TensorRT、批量推理、接入 RTSP 与时间窗聚合。

## 开源协议与致谢

- 本项目使用 Ultralytics YOLO（AGPL-3.0），因此本项目同样以 **AGPL-3.0** 发布，见 [`LICENSE`](LICENSE) 与 [`NOTICE`](NOTICE)。
- 跟踪算法：ByteTrack（Zhang et al., ECCV 2022）。
- 演示视频："Cars On The Road" by Jozef Papp，Pexels Video ID 4261469，Pexels License；来源与署名见 [`assets/demo/SOURCE.txt`](assets/demo/SOURCE.txt)。
- 仅用于课程教学与研究演示。