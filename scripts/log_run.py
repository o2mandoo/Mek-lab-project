import hashlib
import json
import os
import sys
import time
from typing import Any, Dict, Optional

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from common.infrastructure.runs_logger import append_row


FIELDNAMES = [
    "timestamp",
    "job_id",
    "step_name",
    "mode",
    "llm_model",
    "thresholds_used_hash",
    "candidates_total",
    "attempts_total",
    "defeature_runtime_sec",
    "mesh_runtime_sec",
    "mesh_elements",
    "defeature_status",
    "mesh_status",
]


def load_json(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def hash_thresholds(thresholds: Dict[str, Any]) -> str:
    payload = json.dumps(thresholds, sort_keys=True, ensure_ascii=True)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def main() -> int:
    job_dir = None
    if "--job" in sys.argv:
        idx = sys.argv.index("--job")
        if idx + 1 < len(sys.argv):
            job_dir = sys.argv[idx + 1]
    if not job_dir:
        job_dir = os.getenv("OUT_DIR")
    if not job_dir:
        print("Usage: python3 scripts/log_run.py --job <job_dir>")
        return 1

    job_dir = os.path.abspath(job_dir)
    summary = load_json(os.path.join(job_dir, "summary.json")) or {}
    ops = load_json(os.path.join(job_dir, "operations.json")) or {}
    mesh_metrics = load_json(os.path.join(job_dir, "mesh_metrics.json")) or {}
    mesh_summary = load_json(os.path.join(job_dir, "mesh_summary.json")) or {}

    job_id = summary.get("job_id") or os.path.basename(job_dir)
    step_file = summary.get("step_file", "")
    step_name = os.path.basename(step_file) if step_file else ""
    mode = summary.get("mode") or ops.get("mode") or ""

    thresholds = ops.get("thresholds_used") if isinstance(ops.get("thresholds_used"), dict) else {}
    thresholds_hash = hash_thresholds(thresholds) if thresholds else ""

    llm = ops.get("llm") if isinstance(ops.get("llm"), dict) else {}
    llm_model = llm.get("model") or ""

    mesh_runtime = None
    mesh_elements = None
    mesh_status = mesh_summary.get("status") or mesh_metrics.get("status") or ""
    if mesh_metrics:
        mesh_runtime = mesh_metrics.get("mesh_time_sec")
        mesh_elements = mesh_metrics.get("mesh_elements")

    row = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "job_id": job_id,
        "step_name": step_name,
        "mode": mode,
        "llm_model": llm_model,
        "thresholds_used_hash": thresholds_hash,
        "candidates_total": len(ops.get("candidates", []) or []),
        "attempts_total": len(ops.get("attempts", []) or []),
        "defeature_runtime_sec": summary.get("runtime_sec") or "",
        "mesh_runtime_sec": mesh_runtime or "",
        "mesh_elements": mesh_elements or "",
        "defeature_status": summary.get("status") or ops.get("result", {}).get("status") or "",
        "mesh_status": mesh_status,
    }

    artifacts_dir = os.path.abspath(os.path.join(job_dir, os.pardir))
    csv_path = os.path.join(artifacts_dir, "runs.csv")
    append_row(csv_path, FIELDNAMES, row)
    print(f"[log_run] appended: {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
