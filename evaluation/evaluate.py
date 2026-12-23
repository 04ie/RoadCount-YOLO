#!/usr/bin/env python3
"""Match predicted crossing events to manually annotated ground truth."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def evaluate(gt: dict, pred: dict, tolerance: float = 0.8) -> dict:
    gt_events = list(gt["events"])
    pred_events = list(pred.get("events", []))
    candidates = []
    for pi, pe in enumerate(pred_events):
        for gi, ge in enumerate(gt_events):
            if pe["class_name"] != ge["class_name"] or pe["direction"] != ge["direction"]:
                continue
            dt = abs(float(pe["timestamp"]) - float(ge["time"]))
            if dt <= tolerance:
                candidates.append((dt, pi, gi))
    candidates.sort()
    used_p, used_g, matches = set(), set(), []
    for dt, pi, gi in candidates:
        if pi in used_p or gi in used_g:
            continue
        used_p.add(pi)
        used_g.add(gi)
        pe, ge = pred_events[pi], gt_events[gi]
        matches.append({
            "ground_truth_index": gi + 1,
            "prediction_index": pi + 1,
            "time_error_sec": round(float(pe["timestamp"]) - float(ge["time"]), 3),
            "abs_time_error_sec": round(dt, 3),
            "track_id": pe["track_id"],
            "class_name": pe["class_name"],
            "direction": pe["direction"],
        })
    tp = len(matches)
    fp = len(pred_events) - tp
    fn = len(gt_events) - tp
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    abs_errors = [m["abs_time_error_sec"] for m in matches]
    unmatched_pred = [pred_events[i] for i in range(len(pred_events)) if i not in used_p]
    unmatched_gt = [gt_events[i] for i in range(len(gt_events)) if i not in used_g]
    return {
        "protocol": {
            "match_rule": "one-to-one greedy matching with identical class and direction, |dt| <= tolerance",
            "tolerance_sec": tolerance,
        },
        "summary": {
            "ground_truth_total": len(gt_events),
            "predicted_total": len(pred_events),
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "count_accuracy": round(1.0 - abs(len(pred_events) - len(gt_events)) / max(len(gt_events), 1), 4),
            "count_mae": abs(len(pred_events) - len(gt_events)),
            "matched_time_mae_sec": round(sum(abs_errors) / len(abs_errors), 3) if abs_errors else None,
            "matched_time_max_error_sec": round(max(abs_errors), 3) if abs_errors else None,
        },
        "ground_truth_by_direction": dict(Counter(e["direction"] for e in gt_events)),
        "predicted_by_direction": dict(pred.get("by_direction", {})),
        "ground_truth_by_class": dict(Counter(e["class_name"] for e in gt_events)),
        "predicted_by_class": dict(pred.get("by_class", {})),
        "matches": matches,
        "unmatched_predictions": unmatched_pred,
        "unmatched_ground_truth": unmatched_gt,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ground-truth", default=str(ROOT / "evaluation" / "ground_truth.json"))
    ap.add_argument("--prediction", default=str(ROOT / "outputs" / "demo" / "result.json"))
    ap.add_argument("--output", default=str(ROOT / "outputs" / "demo" / "evaluation.json"))
    ap.add_argument("--tolerance", type=float, default=0.8)
    args = ap.parse_args()
    gt = json.loads(Path(args.ground_truth).read_text(encoding="utf-8"))
    pred = json.loads(Path(args.prediction).read_text(encoding="utf-8"))
    report = evaluate(gt, pred, args.tolerance)
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print("matches:")
    for m in report["matches"]:
        print(f"  GT#{m['ground_truth_index']:02d} <-> P#{m['prediction_index']:02d}  {m['class_name']:<5} {m['direction']:<6} track={m['track_id']:<3} dt={m['time_error_sec']:+.3f}s")
    if report["unmatched_predictions"] or report["unmatched_ground_truth"]:
        print("unmatched predictions:", report["unmatched_predictions"])
        print("unmatched ground truth:", report["unmatched_ground_truth"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
