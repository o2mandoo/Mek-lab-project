import csv
import json
import os
import sys
import time
from typing import Any, Dict, Optional


def load_json(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def get_threshold_value(thresholds: Dict[str, Any], key: str, fallback_key: str):
    value = thresholds.get(key)
    if value is None:
        value = thresholds.get(fallback_key)
    return value


def main() -> int:
    job_dir = None
    if "--job" in sys.argv:
        idx = sys.argv.index("--job")
        if idx + 1 < len(sys.argv):
            job_dir = sys.argv[idx + 1]
    if not job_dir:
        job_dir = os.getenv("OUT_DIR")
    if not job_dir:
        print("Usage: python3 scripts/log_experiment.py --job <job_dir>")
        return 1

    job_dir = os.path.abspath(job_dir)
    summary = load_json(os.path.join(job_dir, "summary.json")) or {}
    ops = load_json(os.path.join(job_dir, "operations.json")) or {}

    job_id = summary.get("job_id") or os.path.basename(job_dir)
    step_file = summary.get("step_file", "")
    step_name = os.path.basename(step_file) if step_file else ""
    mode = summary.get("mode") or ops.get("mode") or ""
    status = summary.get("status") or ops.get("result", {}).get("status") or ""

    llm = ops.get("llm", {}) if isinstance(ops.get("llm"), dict) else {}
    thresholds = ops.get("thresholds_used", {}) if isinstance(ops.get("thresholds_used"), dict) else {}

    defeature_time_ms = summary.get("defeature_time_ms")
    if defeature_time_ms is None:
        runtime_sec = summary.get("runtime_sec")
        if runtime_sec is not None:
            defeature_time_ms = int(round(float(runtime_sec) * 1000))

    row = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "job_id": job_id,
        "step_name": step_name,
        "mode": mode,
        "llm_used": bool(llm.get("used")),
        "llm_model": llm.get("model") or "",
        "llm_latency_ms": llm.get("latency_ms") or "",
        "llm_status": llm.get("status") or "",
        "candidate_count": len(ops.get("candidates", []) or []),
        "candidate_group_count": len(ops.get("candidate_groups", []) or []),
        "attempts_count": len(ops.get("attempts", []) or []),
        "defeature_time_ms": defeature_time_ms or "",
        "status": status,
        "thresholds_small_hole_mm": get_threshold_value(
            thresholds, "small_hole_max_diameter_mm", "remove_hole_max_diameter_mm"
        )
        or "",
        "thresholds_fillet_mm": get_threshold_value(
            thresholds, "small_fillet_max_radius_mm", "remove_fillet_max_radius_mm"
        )
        or "",
        "thresholds_chamfer_mm": get_threshold_value(
            thresholds, "small_chamfer_max_width_mm", "remove_chamfer_max_width_mm"
        )
        or "",
        "output_defeatured_step_exists": os.path.exists(
            os.path.join(job_dir, "defeatured.step")
        ),
    }

    artifacts_dir = os.path.abspath(os.path.join(job_dir, os.pardir))
    csv_path = os.path.join(artifacts_dir, "experiments.csv")
    fieldnames = list(row.keys())

    write_header = not os.path.exists(csv_path)
    with open(csv_path, "a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    print(f"[log_experiment] appended: {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
