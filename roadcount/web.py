"""Flask web demo for RoadCount-YOLO (precomputed demo + live upload)."""
from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path

import cv2
from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .config import AppConfig
from .pipeline import analyze_video

BASE_DIR = Path(__file__).resolve().parent.parent
ALLOWED_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
JOB_RE = re.compile(r"^(demo|web_[0-9a-f]{8,16})$")


def _read_repo_url() -> str | None:
    env_url = os.environ.get("ROADCOUNT_REPO_URL", "").strip()
    if env_url:
        return env_url
    marker = BASE_DIR / "REPO_URL.txt"
    if marker.exists():
        value = marker.read_text(encoding="utf-8").strip()
        if value.startswith("https://github.com/"):
            return value
    return None


def create_app(
    *,
    outputs_root: str | Path | None = None,
    config_path: str | Path | None = None,
    model_path: str | Path | None = None,
) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config["MAX_CONTENT_LENGTH"] = 120 * 1024 * 1024
    outputs_root = Path(outputs_root or BASE_DIR / "outputs").resolve()
    outputs_root.mkdir(parents=True, exist_ok=True)
    cfg_path = Path(config_path or BASE_DIR / "configs" / "highway_demo.yaml").resolve()
    mdl_path = Path(model_path or BASE_DIR / "models" / "yolo11n.pt").resolve()

    def load_demo() -> dict:
        demo_dir = outputs_root / "demo"
        result_path = demo_dir / "result.json"
        if result_path.exists():
            try:
                data = json.loads(result_path.read_text(encoding="utf-8"))
                data["_has_demo"] = True
                return data
            except Exception:
                pass
        return {
            "total": 0,
            "by_direction": {"toward": 0, "away": 0},
            "by_class": {"car": 0, "truck": 0, "bus": 0, "motorcycle": 0},
            "avg_speed_kmh": None,
            "events": [],
            "duration_sec": 0,
            "processed_frames": 0,
            "processing_fps": 0,
            "model_name": "yolo11n.pt",
            "device": "CPU",
            "_has_demo": False,
        }

    @app.get("/")
    def index():
        summary = load_demo()
        return render_template(
            "index.html",
            summary=summary,
            repo_url=_read_repo_url(),
            has_demo=(outputs_root / "demo" / "counted.mp4").exists(),
        )

    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True, "service": "RoadCount-YOLO"})

    @app.get("/media/<job>/<path:filename>")
    def media(job: str, filename: str):
        if not JOB_RE.match(job):
            abort(404)
        job_dir = outputs_root / job
        if not job_dir.is_dir():
            abort(404)
        return send_from_directory(job_dir, filename, conditional=True)

    @app.post("/api/analyze")
    def api_analyze():
        if "video" not in request.files:
            return jsonify({"ok": False, "error": "没有收到视频文件。"}), 400
        upload = request.files["video"]
        ext = Path(upload.filename or "").suffix.lower()
        if ext not in ALLOWED_EXT:
            return jsonify({"ok": False, "error": "仅支持 mp4 / mov / avi / mkv / webm 视频。"}), 400

        try:
            conf = min(0.80, max(0.10, float(request.form.get("conf", 0.25))))
            line_y = min(680.0, max(120.0, float(request.form.get("line_y", 455))))
        except ValueError:
            return jsonify({"ok": False, "error": "置信度或计数线参数格式错误。"}), 400

        job_id = f"web_{uuid.uuid4().hex[:10]}"
        job_dir = outputs_root / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        input_path = job_dir / f"input{ext}"
        upload.save(input_path)

        cap = cv2.VideoCapture(str(input_path))
        if not cap.isOpened():
            cap.release()
            return jsonify({"ok": False, "error": "视频无法解码，请换一个 MP4 文件。"}), 400
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        duration = frames / fps if frames else 0
        cap.release()
        if duration > 40:
            return jsonify({"ok": False, "error": "为保证 CPU 演示流畅，请上传 40 秒以内的视频。"}), 400
        if width < 320 or height < 180:
            return jsonify({"ok": False, "error": "视频分辨率过低，至少需要 320×180。"}), 400

        try:
            config = AppConfig.from_yaml(cfg_path).with_line_y(line_y)
            summary = analyze_video(
                input_path,
                config,
                job_dir,
                model_path=mdl_path,
                conf=conf,
            )
        except Exception as exc:
            app.logger.exception("Analysis failed")
            return jsonify({"ok": False, "error": f"分析失败：{exc}"}), 500

        summary["job_id"] = job_id
        summary["_has_demo"] = True
        files = {}
        for name in ("counted.mp4", "poster.jpg", "events.csv", "result.json", "report.md", "summary_chart.png"):
            if (job_dir / name).exists():
                files[name] = f"/media/{job_id}/{name}"
        summary["files"] = files
        return jsonify({"ok": True, "summary": summary})

    @app.errorhandler(413)
    def too_large(_):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "文件超过 120 MB 限制，请压缩或裁剪后重试。"}), 413
        return "File too large", 413

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "7860")), debug=False)