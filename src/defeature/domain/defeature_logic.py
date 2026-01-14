import math
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_RULES = {
    "mesh_size_mm": 3.0,
    "small_hole_max_diameter_mm": 3.0,
    "small_fillet_max_radius_mm": 1.0,
}


def parse_float(name: str, value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {name}: {value}") from exc


def is_step_file(path: str) -> bool:
    lower = path.lower()
    return lower.endswith(".stp") or lower.endswith(".step")


def normalize_rules(
    data: Optional[Dict[str, Any]]
) -> Tuple[Dict[str, float], List[str], bool]:
    rules = dict(DEFAULT_RULES)
    extra_keys: List[str] = []
    has_mesh_size = False
    if data is None:
        return rules, extra_keys, has_mesh_size
    if not isinstance(data, dict):
        raise ValueError("RULES_JSON must contain a JSON object.")
    if "mesh_size_mm" in data:
        rules["mesh_size_mm"] = parse_float("mesh_size_mm", data["mesh_size_mm"])
        has_mesh_size = True
    if "small_hole_max_diameter_mm" in data:
        rules["small_hole_max_diameter_mm"] = parse_float(
            "small_hole_max_diameter_mm", data["small_hole_max_diameter_mm"]
        )
    if "small_fillet_max_radius_mm" in data:
        rules["small_fillet_max_radius_mm"] = parse_float(
            "small_fillet_max_radius_mm", data["small_fillet_max_radius_mm"]
        )
    if "hole_diameter_max_mm" in data:
        rules["small_hole_max_diameter_mm"] = parse_float(
            "hole_diameter_max_mm", data["hole_diameter_max_mm"]
        )
    extra_keys = [
        key
        for key in data.keys()
        if key
        not in (
            "mesh_size_mm",
            "small_hole_max_diameter_mm",
            "small_fillet_max_radius_mm",
            "hole_diameter_max_mm",
        )
    ]
    return rules, extra_keys, has_mesh_size


def normalize_selected_items(data: Any) -> List[Dict[str, Any]]:
    if data is None:
        return []
    if isinstance(data, dict):
        data = data.get("selected_items", [])
    if not isinstance(data, list):
        raise ValueError("SELECTED_ITEMS_JSON must be a list or {selected_items:[...]}.")
    items: List[Dict[str, Any]] = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        item = {
            "type": entry.get("type", "face"),
            "ref": entry.get("ref"),
            "note": entry.get("note", "manual selection"),
        }
        if item["ref"]:
            items.append(item)
    return items


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def compute_bbox_diag_mm(shape) -> float:
    bbox = shape.BoundBox
    return math.sqrt(
        (bbox.XLength ** 2) + (bbox.YLength ** 2) + (bbox.ZLength ** 2)
    )


def compute_mesh_recommended_mm(bbox_diag_mm: float) -> float:
    return clamp(bbox_diag_mm / 200.0, 1.0, 10.0)


def compute_scale_class(bbox_diag_mm: float) -> str:
    if bbox_diag_mm < 200.0:
        return "small"
    if bbox_diag_mm > 2000.0:
        return "large"
    return "medium"


def compute_thresholds_used(h_used_mm: float) -> Dict[str, float]:
    return {
        "remove_hole_max_diameter_mm": 2.0 * h_used_mm,
        "remove_fillet_max_radius_mm": 0.75 * h_used_mm,
        "remove_chamfer_max_width_mm": 0.75 * h_used_mm,
        "remove_slot_max_width_mm": 1.5 * h_used_mm,
        "remove_pocket_max_depth_mm": 1.5 * h_used_mm,
        "preserve_hole_min_diameter_mm": 4.0 * h_used_mm,
        "preserve_large_planar_faces_top_n": 10,
    }


def parse_face_ref(ref: Optional[str]) -> Optional[int]:
    if not ref or not isinstance(ref, str):
        return None
    lower = ref.lower()
    if not lower.startswith("face"):
        return None
    value = ref[4:]
    if not value.isdigit():
        return None
    return int(value)


def face_surface_type(face) -> str:
    surface = getattr(face, "Surface", None)
    if surface is None:
        return "unknown"
    return surface.__class__.__name__.lower()


def edge_key(edge) -> Tuple[str, Any]:
    if hasattr(edge, "hashCode"):
        try:
            return ("hash", int(edge.hashCode()))
        except Exception:
            pass
    try:
        vertices = []
        for vertex in edge.Vertexes:
            point = vertex.Point
            vertices.append((round(point.x, 6), round(point.y, 6), round(point.z, 6)))
        vertices.sort()
        return ("verts", tuple(vertices))
    except Exception:
        return ("id", id(edge))


def build_edge_face_map(part_obj, face_indices: Optional[List[int]] = None):
    faces = part_obj.Shape.Faces
    if face_indices is None:
        face_indices = list(range(1, len(faces) + 1))
    edge_map: Dict[Tuple[str, Any], List[int]] = {}
    for idx in face_indices:
        face = faces[idx - 1]
        for edge in face.Edges:
            key = edge_key(edge)
            edge_map.setdefault(key, []).append(idx)
    return edge_map


def build_face_adjacency(part_obj, face_indices: List[int]) -> Dict[int, set]:
    edge_map = build_edge_face_map(part_obj, face_indices)
    adjacency: Dict[int, set] = {idx: set() for idx in face_indices}
    for idxs in edge_map.values():
        if len(idxs) < 2:
            continue
        for left in idxs:
            for right in idxs:
                if left != right:
                    adjacency[left].add(right)
    return adjacency


def collect_planar_faces(part_obj) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for idx, face in enumerate(part_obj.Shape.Faces, start=1):
        surface = getattr(face, "Surface", None)
        if surface is None:
            continue
        if "plane" not in surface.__class__.__name__.lower():
            continue
        results.append(
            {
                "index": idx,
                "face": face,
                "area": float(getattr(face, "Area", 0.0)),
            }
        )
    return results


def select_large_planar_faces(part_obj, top_n: int) -> List[int]:
    planar_faces = collect_planar_faces(part_obj)
    planar_faces.sort(key=lambda item: item["area"], reverse=True)
    return [item["index"] for item in planar_faces[:top_n]]


def face_bbox_width(face) -> float:
    bbox = face.BoundBox
    return min(bbox.XLength, bbox.YLength, bbox.ZLength)


def face_bbox_lengths(face) -> List[float]:
    bbox = face.BoundBox
    return [bbox.XLength, bbox.YLength, bbox.ZLength]


def collect_cylindrical_faces(part_obj) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for idx, face in enumerate(part_obj.Shape.Faces, start=1):
        surface = getattr(face, "Surface", None)
        if surface is None or "cylinder" not in surface.__class__.__name__.lower():
            continue
        radius = getattr(surface, "Radius", None)
        axis = getattr(surface, "Axis", None)
        if radius is None or axis is None:
            continue
        if hasattr(axis, "Direction") and hasattr(axis, "Location"):
            axis_dir = axis.Direction
            axis_loc = axis.Location
        else:
            axis_dir = axis
            axis_loc = (
                getattr(surface, "Location", None)
                or getattr(surface, "Center", None)
                or getattr(face, "CenterOfMass", None)
            )
        if axis_dir is None or axis_loc is None:
            continue
        diameter = float(radius) * 2.0
        results.append(
            {
                "index": idx,
                "ref": f"Face{idx}",
                "radius": float(radius),
                "diameter": diameter,
                "axis_dir": (axis_dir.x, axis_dir.y, axis_dir.z),
                "axis_loc": (axis_loc.x, axis_loc.y, axis_loc.z),
                "face": face,
            }
        )
    return results


def collect_torus_faces(part_obj) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for idx, face in enumerate(part_obj.Shape.Faces, start=1):
        surface = getattr(face, "Surface", None)
        if surface is None or "torus" not in surface.__class__.__name__.lower():
            continue
        minor = getattr(surface, "MinorRadius", None)
        if minor is None:
            continue
        results.append(
            {
                "index": idx,
                "ref": f"Face{idx}",
                "radius": float(minor),
                "face": face,
            }
        )
    return results


def axis_distance(axis_loc: Tuple[float, float, float], axis_dir: Tuple[float, float, float], point: Tuple[float, float, float]) -> float:
    dx, dy, dz = axis_dir
    px, py, pz = point
    ox, oy, oz = axis_loc
    vx, vy, vz = px - ox, py - oy, pz - oz
    cx = vy * dz - vz * dy
    cy = vz * dx - vx * dz
    cz = vx * dy - vy * dx
    return math.sqrt(cx * cx + cy * cy + cz * cz)


def normalize_dir(vector: Tuple[float, float, float]) -> Tuple[float, float, float]:
    x, y, z = vector
    length = math.sqrt(x * x + y * y + z * z)
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (x / length, y / length, z / length)


def group_cylindrical_faces(
    part_obj, face_infos: List[Dict[str, Any]], h_used_mm: float
) -> List[Dict[str, Any]]:
    if not face_infos:
        return []
    radius_tol = 0.1 * h_used_mm
    axis_tol = 0.1 * h_used_mm
    dir_dot_min = 0.99
    indices = [info["index"] for info in face_infos]
    info_map = {info["index"]: info for info in face_infos}
    adjacency = build_face_adjacency(part_obj, indices)

    groups: List[Dict[str, Any]] = []
    visited = set()
    group_index = 1
    for idx in indices:
        if idx in visited:
            continue
        seed = info_map[idx]
        seed_dir = normalize_dir(seed["axis_dir"])
        stack = [idx]
        visited.add(idx)
        members: List[int] = []
        while stack:
            current = stack.pop()
            members.append(current)
            current_info = info_map[current]
            for neighbor in adjacency.get(current, set()):
                if neighbor in visited:
                    continue
                neighbor_info = info_map[neighbor]
                if abs(neighbor_info["radius"] - seed["radius"]) > radius_tol:
                    continue
                neighbor_dir = normalize_dir(neighbor_info["axis_dir"])
                dot = (
                    seed_dir[0] * neighbor_dir[0]
                    + seed_dir[1] * neighbor_dir[1]
                    + seed_dir[2] * neighbor_dir[2]
                )
                if abs(dot) < dir_dot_min:
                    continue
                dist = axis_distance(seed["axis_loc"], seed_dir, neighbor_info["axis_loc"])
                if dist > axis_tol:
                    continue
                visited.add(neighbor)
                stack.append(neighbor)

        refs = [f"Face{face_id}" for face_id in sorted(members)]
        groups.append(
            {
                "group_id": f"hole_group_{group_index}",
                "type": "hole_candidate",
                "refs": refs,
                "rule": "axis+radius+connected",
            }
        )
        group_index += 1

    return groups


def group_radius_faces(
    part_obj, face_infos: List[Dict[str, Any]], h_used_mm: float, prefix: str
) -> List[Dict[str, Any]]:
    if not face_infos:
        return []
    radius_tol = 0.1 * h_used_mm
    indices = [info["index"] for info in face_infos]
    info_map = {info["index"]: info for info in face_infos}
    adjacency = build_face_adjacency(part_obj, indices)

    groups: List[Dict[str, Any]] = []
    visited = set()
    group_index = 1
    for idx in indices:
        if idx in visited:
            continue
        seed = info_map[idx]
        stack = [idx]
        visited.add(idx)
        members: List[int] = []
        while stack:
            current = stack.pop()
            members.append(current)
            current_info = info_map[current]
            for neighbor in adjacency.get(current, set()):
                if neighbor in visited:
                    continue
                neighbor_info = info_map[neighbor]
                if abs(neighbor_info["radius"] - seed["radius"]) > radius_tol:
                    continue
                visited.add(neighbor)
                stack.append(neighbor)

        refs = [f"Face{face_id}" for face_id in sorted(members)]
        groups.append(
            {
                "group_id": f"{prefix}_{group_index}",
                "type": "fillet_candidate",
                "refs": refs,
                "rule": "radius+connected",
            }
        )
        group_index += 1

    return groups
def group_selected_faces(
    part_obj, selected_items: List[Dict[str, Any]], group_prefix: str
):
    faces = part_obj.Shape.Faces
    face_count = len(faces)
    selected_indices: List[int] = []
    invalid_refs: List[str] = []
    seen = set()
    for item in selected_items:
        if item.get("type") != "face":
            continue
        ref = item.get("ref")
        idx = parse_face_ref(ref)
        if idx is None or idx < 1 or idx > face_count:
            if ref:
                invalid_refs.append(str(ref))
            continue
        if idx in seen:
            continue
        seen.add(idx)
        selected_indices.append(idx)

    if not selected_indices:
        return [], invalid_refs

    surface_types: Dict[int, str] = {}
    edge_map: Dict[Tuple[str, Any], List[int]] = {}
    for idx in selected_indices:
        face = faces[idx - 1]
        surface_types[idx] = face_surface_type(face)
        for edge in face.Edges:
            key = edge_key(edge)
            edge_map.setdefault(key, []).append(idx)

    adjacency: Dict[int, set] = {idx: set() for idx in selected_indices}
    for idxs in edge_map.values():
        if len(idxs) < 2:
            continue
        for left in idxs:
            for right in idxs:
                if left != right:
                    adjacency[left].add(right)

    groups: List[Dict[str, Any]] = []
    visited = set()
    group_index = 1
    for idx in selected_indices:
        if idx in visited:
            continue
        group_surface = surface_types.get(idx, "unknown")
        stack = [idx]
        visited.add(idx)
        members: List[int] = []
        while stack:
            current = stack.pop()
            members.append(current)
            for neighbor in adjacency.get(current, set()):
                if neighbor in visited:
                    continue
                if surface_types.get(neighbor, "unknown") != group_surface:
                    continue
                visited.add(neighbor)
                stack.append(neighbor)

        members_sorted = sorted(members)
        groups.append(
            {
                "group_id": f"{group_prefix}_{group_index}",
                "surface_type": group_surface,
                "faces": [f"Face{face_id}" for face_id in members_sorted],
                "rule": "connected+surface_type",
            }
        )
        group_index += 1

    return groups, invalid_refs


def group_face_refs(part_obj, face_refs: List[str], group_prefix: str):
    selected_items = [{"type": "face", "ref": ref} for ref in face_refs]
    return group_selected_faces(part_obj, selected_items, group_prefix)


def list_small_cylindrical_faces(part_obj, max_diameter_mm: float) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for idx, face in enumerate(part_obj.Shape.Faces, start=1):
        surface = getattr(face, "Surface", None)
        if surface is None:
            continue
        if "cylinder" not in surface.__class__.__name__.lower():
            continue
        radius = getattr(surface, "Radius", None)
        if radius is None:
            continue
        diameter = float(radius) * 2.0
        if diameter > max_diameter_mm:
            continue
        com = face.CenterOfMass
        results.append(
            {
                "type": "cylindrical_face",
                "ref": f"Face{idx}",
                "radius_mm": float(radius),
                "diameter_mm": diameter,
                "center": [com.x, com.y, com.z],
                "confidence": 0.7,
            }
        )
    return results


def compute_metrics(shape, status: str, notes: List[str]) -> Dict[str, Any]:
    metrics = {
        "status": status,
        "face_count": 0,
        "solid_count": 0,
        "volume_mm3": 0.0,
        "bbox_diag_mm": None,
        "notes": notes,
    }
    if status != "completed":
        return metrics
    metrics["face_count"] = len(shape.Faces)
    metrics["solid_count"] = len(shape.Solids)
    metrics["volume_mm3"] = float(getattr(shape, "Volume", 0.0))
    metrics["bbox_diag_mm"] = float(compute_bbox_diag_mm(shape))
    return metrics


def build_attempts(op_name: str, target_refs: List[str]) -> List[Dict[str, Any]]:
    if not target_refs:
        return []
    return [
        {
            "op": op_name,
            "target_refs": target_refs,
            "status": "fail",
            "error": "removal not implemented in v0",
        }
    ]


def detect_chamfer_faces(
    part_obj, max_width_mm: float
) -> Tuple[List[Dict[str, Any]], List[str]]:
    planar_faces = collect_planar_faces(part_obj)
    candidates: List[Dict[str, Any]] = []
    refs: List[str] = []
    for item in planar_faces:
        face = item["face"]
        width = face_bbox_width(face)
        if width <= 0:
            continue
        if width > max_width_mm:
            continue
        ref = f"Face{item['index']}"
        refs.append(ref)
        candidates.append(
            {
                "ref": ref,
                "width": float(width),
            }
        )
    return candidates, refs


def estimate_pocket_depth(face, shape_bbox) -> float:
    try:
        point = face.CenterOfMass
        u, v = face.Surface.parameter(point)
        normal = face.normalAt(u, v)
    except Exception:
        return 0.0
    nx, ny, nz = abs(normal.x), abs(normal.y), abs(normal.z)
    if nx >= ny and nx >= nz:
        return min(abs(point.x - shape_bbox.XMin), abs(shape_bbox.XMax - point.x))
    if ny >= nx and ny >= nz:
        return min(abs(point.y - shape_bbox.YMin), abs(shape_bbox.YMax - point.y))
    return min(abs(point.z - shape_bbox.ZMin), abs(shape_bbox.ZMax - point.z))


def detect_slot_pocket_faces(
    part_obj, max_slot_width_mm: float, max_pocket_depth_mm: float
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    faces = part_obj.Shape.Faces
    edge_map = build_edge_face_map(part_obj)
    shape_bbox = part_obj.Shape.BoundBox

    slot_candidates: List[Dict[str, Any]] = []
    pocket_candidates: List[Dict[str, Any]] = []

    for idx, face in enumerate(faces, start=1):
        surface = getattr(face, "Surface", None)
        if surface is None or "plane" not in surface.__class__.__name__.lower():
            continue
        outer = getattr(face, "OuterWire", None)
        inner_wires = []
        for wire in face.Wires:
            if outer is not None:
                try:
                    if wire.isSame(outer):
                        continue
                except Exception:
                    if wire == outer:
                        continue
            inner_wires.append(wire)
        if not inner_wires:
            continue

        for wire in inner_wires:
            bbox = wire.BoundBox
            dims = sorted([bbox.XLength, bbox.YLength, bbox.ZLength])
            if len(dims) < 2:
                continue
            width = dims[1]
            length = dims[2]
            ratio = (length / width) if width > 0 else 0.0

            refs = [f"Face{idx}"]
            for edge in wire.Edges:
                key = edge_key(edge)
                for neighbor in edge_map.get(key, []):
                    if neighbor == idx:
                        continue
                    refs.append(f"Face{neighbor}")
            refs = sorted(set(refs))

            if width <= max_slot_width_mm and ratio >= 2.0:
                slot_candidates.append(
                    {
                        "refs": refs,
                        "width": float(width),
                    }
                )
            else:
                depth = estimate_pocket_depth(face, shape_bbox)
                if depth <= max_pocket_depth_mm:
                    pocket_candidates.append(
                        {
                            "refs": refs,
                            "depth": float(depth),
                        }
                    )

    return slot_candidates, pocket_candidates
