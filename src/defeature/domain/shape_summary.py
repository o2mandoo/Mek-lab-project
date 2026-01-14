from typing import Any, Dict, Optional

from defeature.domain.defeature_logic import compute_bbox_diag_mm


def _surface_type(face) -> str:
    surface = getattr(face, "Surface", None)
    if surface is None:
        return "unknown"
    return surface.__class__.__name__.lower()


def build_shape_summary(
    shape, hole_diameter_limit_mm: Optional[float]
) -> Dict[str, Any]:
    face_count = len(shape.Faces)
    edge_count = len(shape.Edges)
    vertex_count = len(shape.Vertexes)

    planar_count = 0
    cylindrical_count = 0
    cylindrical_diameters = []
    hole_candidates = 0

    for face in shape.Faces:
        surface_type = _surface_type(face)
        if "plane" in surface_type:
            planar_count += 1
        if "cylinder" in surface_type:
            cylindrical_count += 1
            surface = getattr(face, "Surface", None)
            radius = getattr(surface, "Radius", None)
            if radius is not None:
                diameter = float(radius) * 2.0
                cylindrical_diameters.append(diameter)
                if (
                    hole_diameter_limit_mm is not None
                    and diameter <= hole_diameter_limit_mm
                ):
                    hole_candidates += 1

    planar_ratio = (planar_count / face_count) if face_count else 0.0
    cylindrical_ratio = (cylindrical_count / face_count) if face_count else 0.0

    bbox = shape.BoundBox
    bbox_diag_mm = float(compute_bbox_diag_mm(shape))

    summary = {
        "bbox": {
            "x_len_mm": float(bbox.XLength),
            "y_len_mm": float(bbox.YLength),
            "z_len_mm": float(bbox.ZLength),
            "diag_mm": bbox_diag_mm,
        },
        "face_count": face_count,
        "edge_count": edge_count,
        "vertex_count": vertex_count,
        "planar_face_ratio": float(planar_ratio),
        "cylindrical_face_ratio": float(cylindrical_ratio),
        "hole_candidates_count": hole_candidates,
        "cylindrical_diameter_min_mm": None,
        "cylindrical_diameter_max_mm": None,
    }

    if cylindrical_diameters:
        summary["cylindrical_diameter_min_mm"] = float(min(cylindrical_diameters))
        summary["cylindrical_diameter_max_mm"] = float(max(cylindrical_diameters))

    return summary
