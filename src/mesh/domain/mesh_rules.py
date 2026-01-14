from typing import Any, Dict


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def compute_recommended_h(bbox_diag_mm: float) -> float:
    return clamp(bbox_diag_mm / 200.0, 1.0, 10.0)


def extract_mesh_size(rules: Dict[str, Any]) -> float:
    value = rules.get("mesh_size_mm")
    if value is None:
        raise ValueError("mesh_size_mm missing")
    return float(value)
