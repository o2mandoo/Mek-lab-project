import json
import os
from typing import Any, Dict, List

from defeature.domain.schemas import coerce_and_fill_defaults, validate_llm_json

PROMPT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "prompts",
    "defeature_policy_prompt.md",
)


def load_prompt_template() -> str:
    try:
        with open(PROMPT_PATH, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except FileNotFoundError:
        return (
            "You are a CAD defeaturing planner. Return JSON only. No markdown."
        )


def build_llm_prompt(
    shape_summary: Dict[str, Any],
    rules: Dict[str, Any],
    thresholds_used: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    preserve_rules: Dict[str, Any],
    limit: int = 50,
) -> str:
    prompt_header = load_prompt_template()
    trimmed = candidates[:limit]
    payload = {
        "objective": (
            "Reduce mesh time by removing details smaller than mesh_size_mm-based thresholds "
            "while preserving large planar faces and functional holes."
        ),
        "shape_summary": shape_summary,
        "rules": rules,
        "thresholds_used": thresholds_used,
        "preserve_rules": preserve_rules,
        "candidates": [
            {
                "type": item.get("type"),
                "refs": item.get("refs"),
                "estimated_size_mm": item.get("estimated_size_mm"),
                "confidence": item.get("confidence"),
                "preserve_reason": item.get("preserve_reason", ""),
            }
            for item in trimmed
        ],
        "candidates_total": len(candidates),
        "candidates_truncated": len(trimmed) < len(candidates),
    }

    schema = {
        "mode": "automatic",
        "thresholds_used": {
            "small_hole_max_diameter_mm": 3.0,
            "small_fillet_max_radius_mm": 1.0,
            "small_chamfer_max_width_mm": 1.0,
        },
        "selected_groups": [
            {
                "group_id": "g1",
                "type": "hole_candidate",
                "candidate_refs": ["Face12", "Face13"],
                "reason": "small feature",
            }
        ],
        "notes": ["..."],
    }

    return (
        f"{prompt_header}\n\n"
        "Context JSON:\n"
        f"{json.dumps(payload, ensure_ascii=True)}\n\n"
        "Return JSON in this schema (JSON only):\n"
        f"{json.dumps(schema, ensure_ascii=True)}"
    )


def parse_llm_response(
    text: str,
    default_thresholds: Dict[str, float],
) -> Dict[str, Any]:
    data = json.loads(text)
    ok, errors = validate_llm_json(data)
    if not ok:
        raise ValueError("LLM JSON validation failed: " + "; ".join(errors))
    return coerce_and_fill_defaults(data, default_thresholds)
