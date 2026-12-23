"""Launch the RoadCount-YOLO web demo:  python app.py"""
from __future__ import annotations

import argparse
import os

from roadcount.web import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="RoadCount-YOLO Web UI")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "7860")))
    args = parser.parse_args()
    app = create_app()
    print(f"[RoadCount] Web UI: http://127.0.0.1:{args.port}")
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
