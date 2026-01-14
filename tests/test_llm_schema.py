import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), os.pardir, "src"))

from defeature.domain.schemas import validate_llm_json


def test_validate_llm_json_rejects_non_json():
    ok, errors = validate_llm_json("not json")
    assert not ok
    assert errors


def test_validate_llm_json_accepts_valid_schema():
    payload = {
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
                "candidate_refs": ["Face1", "Face2"],
                "reason": "small feature",
            }
        ],
        "notes": ["ok"],
    }
    ok, errors = validate_llm_json(payload)
    assert ok
    assert errors == []
