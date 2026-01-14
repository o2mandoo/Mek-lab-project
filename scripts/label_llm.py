import argparse
import json
import os
import sys
import time
from typing import Any, Dict, Optional

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
for path in (ROOT_DIR, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from defeature.infrastructure.llm_client_ollama import (
    call_ollama,
    parse_float,
    parse_int,
    parse_timeout,
)
from scripts.dataset_append import ensure_labels_template, load_json


def clamp_len(items, limit: int) -> Dict[str, Any]:
    if not isinstance(items, list):
        return {"items": [], "total": 0, "truncated": False}
    trimmed = items[:limit]
    return {"items": trimmed, "total": len(items), "truncated": len(trimmed) < len(items)}


def build_prompt(
    summary: Dict[str, Any],
    ops: Dict[str, Any],
    before_metrics: Dict[str, Any],
) -> str:
    candidates = clamp_len(ops.get("candidates", []), 80)
    selected_groups = clamp_len(ops.get("selected_groups", []), 80)
    thresholds = ops.get("thresholds_used", {})
    preserve_rules = {
        "preserve_hole_min_diameter_mm": thresholds.get("preserve_hole_min_diameter_mm"),
        "preserve_large_planar_faces_top_n": thresholds.get(
            "preserve_large_planar_faces_top_n"
        ),
    }
    payload = {
        "objective": (
            "Label defeaturing outcomes for training: which small features should be removed."
        ),
        "job_id": summary.get("job_id"),
        "step_file": summary.get("step_file"),
        "shape_summary": ops.get("shape_summary", {}),
        "before_metrics": before_metrics,
        "thresholds_used": thresholds,
        "preserve_rules": preserve_rules,
        "candidates": candidates["items"],
        "candidates_total": candidates["total"],
        "candidates_truncated": candidates["truncated"],
        "selected_groups": selected_groups["items"],
        "selected_groups_total": selected_groups["total"],
        "selected_groups_truncated": selected_groups["truncated"],
    }
    schema = {
        "job_id": "20260115_000000",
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

    return (
        "You are a CAD defeaturing labeling assistant.\n"
        "Return JSON only. No markdown. No commentary.\n"
        "Use null for unknown values. Do not add extra keys.\n\n"
        "Context JSON:\n"
        f"{json.dumps(payload, ensure_ascii=True)}\n\n"
        "Return JSON in this schema (JSON only):\n"
        f"{json.dumps(schema, ensure_ascii=True)}"
    )


def coerce_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if value == 1:
            return True
        if value == 0:
            return False
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "y"}:
            return True
        if lowered in {"false", "no", "n"}:
            return False
    return None


def coerce_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(value.strip()))
        except ValueError:
            return None
    return None


def labels_template(job_id: str) -> Dict[str, Any]:
    return {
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


def normalize_labels(data: Dict[str, Any], job_id: str) -> Dict[str, Any]:
    labels = labels_template(job_id)

    human = data.get("human") if isinstance(data.get("human"), dict) else {}
    labels["human"]["defeaturing_ok"] = coerce_bool(human.get("defeaturing_ok"))
    labels["human"]["over_defeature"] = coerce_bool(human.get("over_defeature"))
    labels["human"]["geometry_broken"] = coerce_bool(human.get("geometry_broken"))
    labels["human"]["mesh_time_improved"] = coerce_bool(
        human.get("mesh_time_improved")
    )
    notes = human.get("notes")
    labels["human"]["notes"] = notes if isinstance(notes, str) else ""

    feature_labels = (
        data.get("feature_labels")
        if isinstance(data.get("feature_labels"), dict)
        else {}
    )
    hole = feature_labels.get("hole_small", {})
    labels["feature_labels"]["hole_small"]["expected_count"] = coerce_int(
        hole.get("expected_count")
    )
    labels["feature_labels"]["hole_small"]["removed_count"] = coerce_int(
        hole.get("removed_count")
    )
    labels["feature_labels"]["hole_small"]["missed_count"] = coerce_int(
        hole.get("missed_count")
    )

    for key in ("fillet", "chamfer", "slot", "pocket"):
        section = feature_labels.get(key, {})
        labels["feature_labels"][key]["expected"] = coerce_int(section.get("expected"))
        labels["feature_labels"][key]["removed"] = coerce_int(section.get("removed"))

    return labels


def parse_labels_json(text: str, job_id: str) -> Dict[str, Any]:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("labels JSON must be an object")
    allowed = {"job_id", "human", "feature_labels"}
    extra = [key for key in data.keys() if key not in allowed]
    if extra:
        raise ValueError(f"unexpected keys: {', '.join(sorted(extra))}")
    return normalize_labels(data, job_id)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate labels.json using Ollama.")
    parser.add_argument("--job", required=True, help="job directory")
    parser.add_argument(
        "--out",
        default="",
        help="output labels path (default: <job>/labels.json)",
    )
    args = parser.parse_args()

    job_dir = os.path.abspath(args.job)
    if not os.path.isdir(job_dir):
        print(f"Job directory not found: {job_dir}")
        return 1

    summary = load_json(os.path.join(job_dir, "summary.json")) or {}
    ops = load_json(os.path.join(job_dir, "operations.json")) or {}
    before_metrics = load_json(os.path.join(job_dir, "before_metrics.json")) or {}
    job_id = summary.get("job_id") or os.path.basename(job_dir)
    labels_path = args.out or os.path.join(job_dir, "labels.json")

    model = os.getenv("LLM_MODEL") or "gpt-oss:20b"
    url = os.getenv("LLM_URL") or "http://localhost:11434"
    timeout = parse_timeout(os.getenv("LLM_TIMEOUT_SEC"), 120.0)
    temperature = parse_float(os.getenv("LLM_TEMPERATURE"), 0.0)
    seed = parse_int(os.getenv("LLM_SEED"), 42)

    prompt = build_prompt(summary, ops, before_metrics)
    started = time.time()
    try:
        response = call_ollama(
            prompt,
            model=model,
            url=url,
            timeout_sec=timeout,
            temperature=temperature,
            seed=seed,
        )
        labels = parse_labels_json(response.strip(), job_id)
        elapsed_ms = int((time.time() - started) * 1000)
        labels["human"]["notes"] = (
            labels["human"].get("notes", "")
            + f" [llm_teacher:{model} latency_ms={elapsed_ms} temp={temperature} seed={seed}]"
        ).strip()
        status = "ok"
    except Exception as exc:
        labels = ensure_labels_template(labels_path, job_id)
        labels["human"]["notes"] = f"llm_label_failed: {exc}"
        status = "failed"

    with open(labels_path, "w", encoding="utf-8") as handle:
        json.dump(labels, handle, ensure_ascii=True, indent=2)
        handle.write("\n")

    print(f"[label_llm] status={status} labels.json: {labels_path}")
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
