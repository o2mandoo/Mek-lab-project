import hashlib
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from common.infrastructure.runs_logger import append_row


RUNS_FIELDS = [
    "timestamp",
    "job_id",
    "step_file",
    "model",
    "llm_latency_ms",
    "freecad_runtime_ms",
    "candidates_count",
    "attempts_count",
    "status",
    "rules_json",
    "mesh_size_mm",
    "thresholds_used_hash",
    "human_defeaturing_ok",
    "human_over_defeature",
    "human_geometry_broken",
    "human_mesh_time_improved",
    "human_notes",
]


def load_json(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def ensure_labels_template(path: str, job_id: str) -> Dict[str, Any]:
    if os.path.exists(path):
        data = load_json(path)
        return data if isinstance(data, dict) else {}
    template = {
        "job_id": job_id,
        "human": {
            "defeaturing_ok": None,
            "over_defeature": None,
            "geometry_broken": None,
            "mesh_time_improved": None,
            "notes": "",
        },
        "feature_labels": {
            "hole_small": {
                "expected_count": None,
                "removed_count": None,
                "missed_count": None,
            },
            "fillet": {"expected": None, "removed": None},
            "chamfer": {"expected": None, "removed": None},
            "slot": {"expected": None, "removed": None},
            "pocket": {"expected": None, "removed": None},
        },
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(template, handle, ensure_ascii=True, indent=2)
        handle.write("\n")
    return template


def normalize_selected_groups(ops: Dict[str, Any]) -> List[Dict[str, Any]]:
    selected = ops.get("selected_groups")
    if isinstance(selected, list) and selected:
        return [
            {
                "group_id": group.get("group_id", ""),
                "candidate_refs": group.get("candidate_refs", []),
                "type": group.get("type", ""),
                "reason": group.get("reason", ""),
            }
            for group in selected
            if isinstance(group, dict)
        ]

    candidate_groups = ops.get("candidate_groups")
    normalized: List[Dict[str, Any]] = []
    if isinstance(candidate_groups, list):
        for index, group in enumerate(candidate_groups, start=1):
            if not isinstance(group, dict):
                continue
            refs = group.get("refs") or group.get("faces") or []
            group_id = group.get("group_id") or f"rule_group_{index}"
            normalized.append(
                {
                    "group_id": group_id,
                    "candidate_refs": refs,
                    "type": group.get("type", ""),
                    "reason": "rule_based",
                }
            )
    return normalized


def build_dataset_record(
    job_dir: str,
    summary: Dict[str, Any],
    ops: Dict[str, Any],
    before_metrics: Dict[str, Any],
    labels: Dict[str, Any],
) -> Dict[str, Any]:
    preserve_rules = {
        "preserve_hole_min_diameter_mm": ops.get("thresholds_used", {}).get(
            "preserve_hole_min_diameter_mm"
        ),
        "preserve_large_planar_faces_top_n": ops.get("thresholds_used", {}).get(
            "preserve_large_planar_faces_top_n"
        ),
    }
    input_payload = {
        "objective": (
            "Remove small geometric details relative to mesh_size_mm to reduce meshing time."
        ),
        "shape_summary": ops.get("shape_summary", {}),
        "candidates": ops.get("candidates", []),
        "preserve_rules": preserve_rules,
    }
    target_payload = {
        "thresholds_used": ops.get("thresholds_used", {}),
        "selected_groups": normalize_selected_groups(ops),
        "label": labels,
    }
    meta = {
        "job_id": summary.get("job_id") or os.path.basename(job_dir),
        "step_file": summary.get("step_file", ""),
        "mode": summary.get("mode", ""),
        "llm": ops.get("llm", {}),
        "status": summary.get("status", ""),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    return {"input": input_payload, "target": target_payload, "meta": meta}


def append_jsonl(path: str, record: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=True))
        handle.write("\n")


def hash_thresholds(thresholds: Dict[str, Any]) -> str:
    payload = json.dumps(thresholds, sort_keys=True, ensure_ascii=True)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def build_runs_row(
    summary: Dict[str, Any],
    ops: Dict[str, Any],
    labels: Dict[str, Any],
) -> Dict[str, Any]:
    timestamp = summary.get("started_at") or time.strftime("%Y-%m-%dT%H:%M:%S")
    llm = ops.get("llm") if isinstance(ops.get("llm"), dict) else {}
    thresholds = (
        ops.get("thresholds_used")
        if isinstance(ops.get("thresholds_used"), dict)
        else {}
    )
    human = labels.get("human") if isinstance(labels, dict) else {}
    return {
        "timestamp": timestamp,
        "job_id": summary.get("job_id") or "",
        "step_file": summary.get("step_file") or "",
        "model": llm.get("model") or "",
        "llm_latency_ms": llm.get("latency_ms") or "",
        "freecad_runtime_ms": summary.get("defeature_time_ms")
        or summary.get("DEFEATURE_TIME_MS")
        or "",
        "candidates_count": len(ops.get("candidates", []) or []),
        "attempts_count": len(ops.get("attempts", []) or []),
        "status": summary.get("status") or ops.get("result", {}).get("status") or "",
        "rules_json": summary.get("rules_json") or "",
        "mesh_size_mm": ops.get("rules", {}).get("mesh_size_mm") or "",
        "thresholds_used_hash": hash_thresholds(thresholds) if thresholds else "",
        "human_defeaturing_ok": human.get("defeaturing_ok", ""),
        "human_over_defeature": human.get("over_defeature", ""),
        "human_geometry_broken": human.get("geometry_broken", ""),
        "human_mesh_time_improved": human.get("mesh_time_improved", ""),
        "human_notes": human.get("notes", ""),
    }


def append_runs_csv(
    path: str,
    summary: Dict[str, Any],
    ops: Dict[str, Any],
    labels: Dict[str, Any],
) -> None:
    row = build_runs_row(summary, ops, labels)
    append_row(path, RUNS_FIELDS, row)


def main() -> int:
    job_dir = None
    if "--job" in sys.argv:
        idx = sys.argv.index("--job")
        if idx + 1 < len(sys.argv):
            job_dir = sys.argv[idx + 1]
    if not job_dir:
        job_dir = os.getenv("JOB_DIR") or os.getenv("OUT_DIR")
    if not job_dir:
        print("JOB_DIR or --job is required")
        return 1

    job_dir = os.path.abspath(job_dir)
    summary = load_json(os.path.join(job_dir, "summary.json")) or {}
    ops = load_json(os.path.join(job_dir, "operations.json")) or {}
    before_metrics = load_json(os.path.join(job_dir, "before_metrics.json")) or {}
    job_id = summary.get("job_id") or os.path.basename(job_dir)
    labels_path = os.path.join(job_dir, "labels.json")
    labels = ensure_labels_template(labels_path, job_id)

    record = build_dataset_record(job_dir, summary, ops, before_metrics, labels)
    jsonl_path = os.path.join(ROOT_DIR, "datasets", "defeature_train.jsonl")
    append_jsonl(jsonl_path, record)

    runs_path = os.path.join(ROOT_DIR, "reports", "runs.csv")
    append_runs_csv(runs_path, summary, ops, labels)

    print(f"[dataset_append] jsonl: {jsonl_path}")
    print(f"[dataset_append] runs: {runs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
