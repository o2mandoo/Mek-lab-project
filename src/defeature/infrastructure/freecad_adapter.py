import os
from typing import Any, Dict, List, Optional, Tuple

import FreeCAD
import Part
from defeature.domain.defeature_logic import parse_face_ref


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


def pick_first_shape_object(doc):
    for obj in doc.Objects:
        if hasattr(obj, "Shape") and getattr(obj.Shape, "Faces", None):
            if len(obj.Shape.Faces) > 0:
                return obj
    return None


def import_step(step_file: str, job_id: str):
    doc = FreeCAD.newDocument(f"Defeature_{job_id}")
    Part.insert(step_file, doc.Name)
    doc.recompute()
    part_obj = pick_first_shape_object(doc)
    if part_obj is None:
        raise RuntimeError("No valid shape object found after STEP import.")
    return part_obj


def export_step(part_obj, out_dir: str, notes) -> Optional[str]:
    dest = os.path.join(out_dir, "defeatured.step")
    try:
        Part.export([part_obj], dest)
        return dest
    except Exception as exc:
        notes.append(f"Failed to export defeatured.step: {exc}")
    return None


def bbox_corner_points(bbox) -> List[FreeCAD.Vector]:
    return [
        FreeCAD.Vector(bbox.XMin, bbox.YMin, bbox.ZMin),
        FreeCAD.Vector(bbox.XMin, bbox.YMin, bbox.ZMax),
        FreeCAD.Vector(bbox.XMin, bbox.YMax, bbox.ZMin),
        FreeCAD.Vector(bbox.XMin, bbox.YMax, bbox.ZMax),
        FreeCAD.Vector(bbox.XMax, bbox.YMin, bbox.ZMin),
        FreeCAD.Vector(bbox.XMax, bbox.YMin, bbox.ZMax),
        FreeCAD.Vector(bbox.XMax, bbox.YMax, bbox.ZMin),
        FreeCAD.Vector(bbox.XMax, bbox.YMax, bbox.ZMax),
    ]


def bbox_within(
    base: FreeCAD.BoundBox, candidate: FreeCAD.BoundBox, tol_mm: float
) -> bool:
    return (
        candidate.XMin >= base.XMin - tol_mm
        and candidate.XMax <= base.XMax + tol_mm
        and candidate.YMin >= base.YMin - tol_mm
        and candidate.YMax <= base.YMax + tol_mm
        and candidate.ZMin >= base.ZMin - tol_mm
        and candidate.ZMax <= base.ZMax + tol_mm
    )


def bbox_corner_points(bbox: FreeCAD.BoundBox) -> List[FreeCAD.Vector]:
    return [
        FreeCAD.Vector(bbox.XMin, bbox.YMin, bbox.ZMin),
        FreeCAD.Vector(bbox.XMin, bbox.YMin, bbox.ZMax),
        FreeCAD.Vector(bbox.XMin, bbox.YMax, bbox.ZMin),
        FreeCAD.Vector(bbox.XMin, bbox.YMax, bbox.ZMax),
        FreeCAD.Vector(bbox.XMax, bbox.YMin, bbox.ZMin),
        FreeCAD.Vector(bbox.XMax, bbox.YMin, bbox.ZMax),
        FreeCAD.Vector(bbox.XMax, bbox.YMax, bbox.ZMin),
        FreeCAD.Vector(bbox.XMax, bbox.YMax, bbox.ZMax),
    ]


def axis_span_for_shape(
    shape: Part.Shape, axis_loc: FreeCAD.Vector, axis_dir: FreeCAD.Vector
) -> Tuple[float, float]:
    bbox = shape.BoundBox
    corners = bbox_corner_points(bbox)
    projections = []
    for point in corners:
        projections.append(point.sub(axis_loc).dot(axis_dir))
    return min(projections), max(projections)


def extract_cylinder_params(
    face,
) -> Tuple[float, FreeCAD.Vector, FreeCAD.Vector]:
    surface = face.Surface
    radius = float(getattr(surface, "Radius", 0.0))
    axis = surface.Axis
    if hasattr(axis, "Direction"):
        direction = FreeCAD.Vector(axis.Direction)
    else:
        direction = FreeCAD.Vector(axis)
    if direction.Length == 0:
        raise ValueError("Cylindrical face has zero-length axis direction.")
    direction.normalize()
    if hasattr(axis, "Location"):
        base_point = FreeCAD.Vector(axis.Location)
    else:
        base_point = FreeCAD.Vector(
            getattr(surface, "Location", None)
            or getattr(surface, "Center", None)
            or face.CenterOfMass
        )
    return radius, base_point, direction


def build_cylinder_for_faces(
    faces: List[Part.Face],
    radius_override: Optional[float] = None,
    min_proj: Optional[float] = None,
    max_proj: Optional[float] = None,
) -> Part.Shape:
    if not faces:
        raise ValueError("No faces provided for cylinder build.")
    base_radius, base_point, direction = extract_cylinder_params(faces[0])
    radius = radius_override if radius_override is not None else base_radius

    if min_proj is None or max_proj is None:
        projections: List[float] = []
        for face in faces:
            for vertex in face.Vertexes:
                vec = vertex.Point.sub(base_point)
                projections.append(vec.dot(direction))
        if not projections:
            raise ValueError("No vertices found to derive cylinder height.")
        min_proj = min(projections)
        max_proj = max(projections)

    height = float(max_proj) - float(min_proj)
    if height <= 1e-6:
        raise ValueError("Cylindrical face height is too small.")
    padding = max(0.1, 0.01 * height)
    base = base_point + (direction * (float(min_proj) - padding))
    return Part.makeCylinder(radius, height + (2 * padding), base, direction)


def build_cylinder_for_face(face) -> Part.Shape:
    return build_cylinder_for_faces([face])


def compute_face_normal(face) -> Optional[FreeCAD.Vector]:
    try:
        umin, umax, vmin, vmax = face.ParameterRange
        u = (umin + umax) * 0.5
        v = (vmin + vmax) * 0.5
        normal = face.normalAt(u, v)
        return FreeCAD.Vector(normal)
    except Exception:
        try:
            point = face.CenterOfMass
            u, v = face.Surface.parameter(point)
            normal = face.normalAt(u, v)
            return FreeCAD.Vector(normal)
        except Exception:
            return None


def extract_inner_wires(face) -> List[Part.Wire]:
    outer = getattr(face, "OuterWire", None)
    wires: List[Part.Wire] = []
    for wire in face.Wires:
        if outer is not None:
            try:
                if wire.isSame(outer):
                    continue
            except Exception:
                if wire == outer:
                    continue
        wires.append(wire)
    return wires


def extract_inner_wire(face) -> Optional[Part.Wire]:
    wires = extract_inner_wires(face)
    return wires[0] if wires else None


def build_extruded_face(face, depth_mm: float, direction_sign: float) -> Part.Shape:
    depth = max(float(depth_mm), 0.1)
    normal = compute_face_normal(face)
    if normal is None:
        raise ValueError("failed to compute face normal")
    if normal.Length == 0:
        raise ValueError("face normal has zero length")
    normal.normalize()
    normal = normal.multiply(depth * direction_sign)
    try:
        base_face = Part.Face(face.OuterWire)
    except Exception:
        base_face = face
    return base_face.extrude(normal)


def build_extruded_inner_wire(
    face, wire: Part.Wire, depth_mm: float, direction_sign: float
) -> Part.Shape:
    depth = max(float(depth_mm), 0.1)
    normal = compute_face_normal(face)
    if normal is None:
        raise ValueError("failed to compute face normal")
    if normal.Length == 0:
        raise ValueError("face normal has zero length")
    normal.normalize()
    normal = normal.multiply(depth * direction_sign)
    base_face = Part.Face(wire)
    return base_face.extrude(normal)


def build_extruded_wire_along_direction(
    wire: Part.Wire, direction: FreeCAD.Vector, depth_mm: float
) -> Part.Shape:
    depth = max(float(depth_mm), 0.1)
    if direction.Length == 0:
        raise ValueError("direction has zero length")
    direction.normalize()
    vector = direction.multiply(depth)
    base_face = Part.Face(wire)
    return base_face.extrude(vector)


def fuse_if_valid(
    shape: Part.Shape,
    tool: Part.Shape,
    base_solid_count: int,
    bbox_tol_mm: float = 0.05,
) -> Tuple[Optional[Part.Shape], Optional[str]]:
    try:
        fused = shape.fuse(tool)
    except Exception as exc:
        return None, str(exc)

    try:
        if len(fused.Solids) > base_solid_count:
            return None, "fuse created multiple solids"
    except Exception:
        pass
    try:
        if bbox_tol_mm is not None:
            if not bbox_within(shape.BoundBox, fused.BoundBox, bbox_tol_mm):
                return None, "bbox expanded beyond tolerance"
    except Exception:
        pass
    try:
        is_valid = getattr(fused, "isValid", None)
        if callable(is_valid) and not is_valid():
            return None, "fused shape invalid"
    except Exception:
        pass

    return fused, None


def build_edge_face_map(shape: Part.Shape):
    edge_map: Dict[Tuple[str, Any], List[int]] = {}
    for idx, face in enumerate(shape.Faces, start=1):
        for edge in face.Edges:
            key = edge_key(edge)
            edge_map.setdefault(key, []).append(idx)
    return edge_map


def adjacent_face_indices(
    shape: Part.Shape, face_indices: List[int]
) -> List[int]:
    edge_map = build_edge_face_map(shape)
    neighbors = set()
    face_set = set(face_indices)
    for indices in edge_map.values():
        if len(indices) < 2:
            continue
        shared = face_set.intersection(indices)
        if not shared:
            continue
        for idx in indices:
            if idx not in face_set:
                neighbors.add(idx)
    return sorted(neighbors)


def face_vertices_projection(
    faces: List[Part.Face],
    base_point: FreeCAD.Vector,
    direction: FreeCAD.Vector,
) -> List[float]:
    projections: List[float] = []
    for face in faces:
        for vertex in face.Vertexes:
            vec = vertex.Point.sub(base_point)
            projections.append(vec.dot(direction))
    return projections


def planar_faces_with_inner_wire(
    shape: Part.Shape, face_indices: List[int]
) -> List[Tuple[Part.Face, Part.Wire, int]]:
    matches: List[Tuple[Part.Face, Part.Wire, int]] = []
    for idx in face_indices:
        if idx < 1 or idx > len(shape.Faces):
            continue
        face = shape.Faces[idx - 1]
        surface = getattr(face, "Surface", None)
        if surface is None or "plane" not in surface.__class__.__name__.lower():
            continue
        wires = extract_inner_wires(face)
        if not wires:
            continue
        for wire in wires:
            matches.append((face, wire, idx))
    return matches


def attempt_remove_cylindrical_faces(
    part_obj,
    face_refs: List[str],
    source_shape: Optional[Part.Shape] = None,
    radius_pad_mm: Optional[float] = None,
) -> Tuple[Optional[Part.Shape], List[Dict[str, Any]]]:
    source_shape = source_shape or part_obj.Shape
    shape = part_obj.Shape
    attempts: List[Dict[str, Any]] = []
    updated = False
    valid_faces: List[Part.Face] = []
    valid_refs: List[str] = []
    radius_tol = 0.05
    dir_dot_min = 0.995

    for ref in face_refs:
        idx = parse_face_ref(ref)
        if idx is None or idx < 1 or idx > len(source_shape.Faces):
            attempts.append(
                {
                    "op": "fill_cylindrical_face",
                    "target_refs": [ref],
                    "status": "fail",
                    "error": "invalid face ref",
                }
            )
            continue

        face = source_shape.Faces[idx - 1]
        surface = getattr(face, "Surface", None)
        if surface is None or "cylinder" not in surface.__class__.__name__.lower():
            attempts.append(
                {
                    "op": "fill_cylindrical_face",
                    "target_refs": [ref],
                    "status": "fail",
                    "error": "not a cylindrical face",
                }
            )
            continue
        valid_faces.append(face)
        valid_refs.append(ref)

    if not valid_faces:
        return None, attempts

    clusters: List[Dict[str, Any]] = []
    for face, ref in zip(valid_faces, valid_refs):
        radius, base_point, direction = extract_cylinder_params(face)
        assigned = False
        for cluster in clusters:
            if abs(radius - cluster["radius"]) > radius_tol:
                continue
            dot = abs(direction.dot(cluster["direction"]))
            if dot < dir_dot_min:
                continue
            cluster["faces"].append(face)
            cluster["refs"].append(ref)
            assigned = True
            break
        if not assigned:
            clusters.append(
                {
                    "radius": radius,
                    "direction": direction,
                    "faces": [face],
                    "refs": [ref],
                }
            )

    def attempt_fill_group(
        group_faces: List[Part.Face], group_refs: List[str]
    ) -> bool:
        nonlocal attempts, updated, shape
        entry: Dict[str, Any] = {
            "op": "fill_cylindrical_face",
            "target_refs": list(group_refs),
            "status": "fail",
            "error": "",
        }
        try:
            base_radius, base_point, base_dir = extract_cylinder_params(group_faces[0])
            pad = float(radius_pad_mm) if radius_pad_mm else 0.1
            pad = max(0.02, min(pad, base_radius * 0.4))
            pad_candidates = [
                pad * 0.25,
                pad * 0.5,
                pad * 0.75,
                pad,
                min(base_radius * 0.3, pad * 1.5),
                base_radius * 0.1,
                base_radius * 0.2,
            ]
            pad_candidates = [
                max(0.01, min(val, base_radius * 0.4)) for val in pad_candidates
            ]
            pad_candidates = [round(val, 6) for val in pad_candidates]
            seen = set()
            pad_candidates = [val for val in pad_candidates if not (val in seen or seen.add(val))]

            neighbor_indices = adjacent_face_indices(
                source_shape,
                [parse_face_ref(ref) for ref in group_refs if parse_face_ref(ref)],
            )
            support_faces = list(group_faces)
            for idx in neighbor_indices:
                if idx < 1 or idx > len(source_shape.Faces):
                    continue
                support_faces.append(source_shape.Faces[idx - 1])

            projections = face_vertices_projection(group_faces, base_point, base_dir)
            if projections:
                min_proj = min(projections)
                max_proj = max(projections)
            else:
                min_proj = None
                max_proj = None

            if min_proj is None or max_proj is None:
                projections = face_vertices_projection(
                    support_faces, base_point, base_dir
                )
                if not projections:
                    raise ValueError("No vertices found to derive cylinder height.")
                min_proj = min(projections)
                max_proj = max(projections)

            for pad_value in pad_candidates:
                radius = base_radius + pad_value
                filler = build_cylinder_for_faces(
                    group_faces,
                    radius_override=radius,
                    min_proj=min_proj,
                    max_proj=max_proj,
                )
                bbox_tol = max(0.05, pad_value * 1.5)
                fused, error = fuse_if_valid(
                    shape, filler, len(shape.Solids), bbox_tol_mm=bbox_tol
                )
                if fused is None:
                    entry["error"] = error or "fuse failed"
                    if entry["error"] != "fuse created multiple solids":
                        break
                    continue
                base_vol = float(getattr(shape, "Volume", 0.0))
                new_vol = float(getattr(fused, "Volume", 0.0))
                if abs(new_vol - base_vol) <= max(1e-3, 1e-4 * max(base_vol, 1.0)):
                    entry["error"] = "no volume change"
                    continue
                try:
                    fused = fused.removeSplitter()
                except Exception:
                    pass
                shape = fused
                updated = True
                entry["status"] = "success"
                entry["error"] = ""
                break
        except Exception as exc:
            entry["error"] = str(exc)
        attempts.append(entry)
        return entry["status"] == "success"

    for cluster in clusters:
        cluster_refs = list(cluster["refs"])
        cluster_success = attempt_fill_group(cluster["faces"], cluster_refs)
        if cluster_success:
            continue

        fallback_entry: Dict[str, Any] = {
            "op": "fill_cylindrical_face_fallback",
            "target_refs": list(cluster_refs),
            "status": "fail",
            "error": "",
        }
        base_point = None
        base_dir = None
        try:
            base_radius, base_point, base_dir = extract_cylinder_params(
                cluster["faces"][0]
            )
            min_proj, max_proj = axis_span_for_shape(shape, base_point, base_dir)
            filler = build_cylinder_for_faces(
                cluster["faces"],
                radius_override=base_radius,
                min_proj=min_proj,
                max_proj=max_proj,
            )
            fused, error = fuse_if_valid(
                shape, filler, len(shape.Solids), bbox_tol_mm=0.2
            )
            if fused is None:
                fallback_entry["error"] = error or "fuse failed"
            else:
                base_vol = float(getattr(shape, "Volume", 0.0))
                new_vol = float(getattr(fused, "Volume", 0.0))
                if abs(new_vol - base_vol) <= max(1e-3, 1e-4 * max(base_vol, 1.0)):
                    fallback_entry["error"] = "no volume change"
                else:
                    try:
                        fused = fused.removeSplitter()
                    except Exception:
                        pass
                    shape = fused
                    updated = True
                    cluster_success = True
                    fallback_entry["status"] = "success"
                    fallback_entry["error"] = ""
        except Exception as exc:
            fallback_entry["error"] = str(exc)
        attempts.append(fallback_entry)

        if cluster_success:
            continue

        neighbor_indices = adjacent_face_indices(
            source_shape,
            [parse_face_ref(ref) for ref in cluster_refs if parse_face_ref(ref)],
        )
        planar_faces = planar_faces_with_inner_wire(source_shape, neighbor_indices)
        if not planar_faces:
            planar_faces = planar_faces_with_inner_wire(
                source_shape, list(range(1, len(source_shape.Faces) + 1))
            )

        for face, wire, face_idx in planar_faces:
            fallback_entry = {
                "op": "fill_cylindrical_face_planar_fallback",
                "target_refs": list(cluster_refs),
                "support_face": f"Face{face_idx}",
                "status": "fail",
                "error": "",
            }
            try:
                normal = compute_face_normal(face)
                if normal is None or normal.Length == 0:
                    raise ValueError("failed to compute face normal")
                normal.normalize()
                min_proj, max_proj = axis_span_for_shape(
                    shape, face.CenterOfMass, normal
                )
                depth = max_proj - min_proj
                depth = max(depth + 0.5, 0.1)

                solid = build_extruded_inner_wire(face, wire, depth, -1.0)
                fused, error = fuse_if_valid(
                    shape, solid, len(shape.Solids), bbox_tol_mm=0.2
                )
                if fused is None:
                    solid = build_extruded_inner_wire(face, wire, depth, 1.0)
                    fused, error = fuse_if_valid(
                        shape, solid, len(shape.Solids), bbox_tol_mm=0.2
                    )
                if fused is None:
                    fallback_entry["error"] = error or "fuse failed"
                else:
                    base_vol = float(getattr(shape, "Volume", 0.0))
                    new_vol = float(getattr(fused, "Volume", 0.0))
                    if abs(new_vol - base_vol) <= max(1e-3, 1e-4 * max(base_vol, 1.0)):
                        fallback_entry["error"] = "no volume change"
                    else:
                        try:
                            fused = fused.removeSplitter()
                        except Exception:
                            pass
                        shape = fused
                        updated = True
                        cluster_success = True
                        fallback_entry["status"] = "success"
                        fallback_entry["error"] = ""
                        attempts.append(fallback_entry)
                        break
            except Exception as exc:
                fallback_entry["error"] = str(exc)
            attempts.append(fallback_entry)

        if cluster_success:
            continue

        if base_point is None or base_dir is None:
            continue

        planar_faces = planar_faces_with_inner_wire(
            source_shape, list(range(1, len(source_shape.Faces) + 1))
        )
        for face, wire, face_idx in planar_faces:
            axis_entry = {
                "op": "fill_cylindrical_face_axis_wire_fallback",
                "target_refs": list(cluster_refs),
                "support_face": f"Face{face_idx}",
                "status": "fail",
                "error": "",
            }
            try:
                min_proj, max_proj = axis_span_for_shape(
                    shape, base_point, base_dir
                )
                depth = max((max_proj - min_proj) + 0.5, 0.1)
                solid = build_extruded_wire_along_direction(wire, base_dir, depth)
                fused, error = fuse_if_valid(
                    shape, solid, len(shape.Solids), bbox_tol_mm=0.2
                )
                if fused is None:
                    solid = build_extruded_wire_along_direction(
                        wire, base_dir.multiply(-1.0), depth
                    )
                    fused, error = fuse_if_valid(
                        shape, solid, len(shape.Solids), bbox_tol_mm=0.2
                    )
                if fused is None:
                    axis_entry["error"] = error or "fuse failed"
                else:
                    base_vol = float(getattr(shape, "Volume", 0.0))
                    new_vol = float(getattr(fused, "Volume", 0.0))
                    if abs(new_vol - base_vol) <= max(1e-3, 1e-4 * max(base_vol, 1.0)):
                        axis_entry["error"] = "no volume change"
                    else:
                        try:
                            fused = fused.removeSplitter()
                        except Exception:
                            pass
                        shape = fused
                        updated = True
                        axis_entry["status"] = "success"
                        axis_entry["error"] = ""
                        attempts.append(axis_entry)
                        break
            except Exception as exc:
                axis_entry["error"] = str(exc)
            attempts.append(axis_entry)

    return (shape if updated else None), attempts


def attempt_remove_chamfer_faces(
    part_obj,
    face_refs: List[str],
    depth_mm: Optional[float],
    source_shape: Optional[Part.Shape] = None,
) -> Tuple[Optional[Part.Shape], List[Dict[str, Any]]]:
    source_shape = source_shape or part_obj.Shape
    shape = part_obj.Shape
    attempts: List[Dict[str, Any]] = []
    updated = False
    depth = depth_mm if depth_mm is not None else 0.5

    for ref in face_refs:
        entry: Dict[str, Any] = {
            "op": "fill_chamfer_face",
            "target_refs": [ref],
            "status": "fail",
            "error": "",
        }
        idx = parse_face_ref(ref)
        if idx is None or idx < 1 or idx > len(source_shape.Faces):
            entry["error"] = "invalid face ref"
            attempts.append(entry)
            continue

        face = source_shape.Faces[idx - 1]
        surface = getattr(face, "Surface", None)
        if surface is None or "plane" not in surface.__class__.__name__.lower():
            entry["error"] = "not a planar face"
            attempts.append(entry)
            continue

        try:
            solid = build_extruded_face(face, depth, -1.0)
            fused, error = fuse_if_valid(shape, solid, len(shape.Solids))
            if fused is None:
                entry["error"] = error or "fuse failed"
            else:
                shape = fused
                updated = True
                entry["status"] = "success"
        except Exception:
            try:
                solid = build_extruded_face(face, depth, 1.0)
                fused, error = fuse_if_valid(shape, solid, len(shape.Solids))
                if fused is None:
                    entry["error"] = error or "fuse failed"
                else:
                    shape = fused
                    updated = True
                    entry["status"] = "success"
            except Exception as exc:
                entry["error"] = str(exc)
        attempts.append(entry)

    return (shape if updated else None), attempts


def attempt_remove_pocket_faces(
    part_obj,
    face_refs: List[str],
    depth_mm: Optional[float],
    source_shape: Optional[Part.Shape] = None,
) -> Tuple[Optional[Part.Shape], List[Dict[str, Any]]]:
    source_shape = source_shape or part_obj.Shape
    shape = part_obj.Shape
    attempts: List[Dict[str, Any]] = []
    updated = False
    depth = depth_mm if depth_mm is not None else 0.5
    depth = max(float(depth), 0.1)
    depth += max(0.1, 0.05 * depth)

    entry: Dict[str, Any] = {
        "op": "fill_pocket",
        "target_refs": list(face_refs),
        "status": "fail",
        "error": "",
    }

    base_face = None
    inner_wires: List[Part.Wire] = []
    for ref in face_refs:
        idx = parse_face_ref(ref)
        if idx is None or idx < 1 or idx > len(source_shape.Faces):
            continue
        candidate_face = source_shape.Faces[idx - 1]
        surface = getattr(candidate_face, "Surface", None)
        if surface is None or "plane" not in surface.__class__.__name__.lower():
            continue
        wires = extract_inner_wires(candidate_face)
        if not wires:
            continue
        base_face = candidate_face
        inner_wires = wires
        break

    if base_face is None or not inner_wires:
        entry["error"] = "no planar face with inner wire"
        attempts.append(entry)
        return None, attempts

    try:
        normal = compute_face_normal(base_face)
        if normal is None or normal.Length == 0:
            raise ValueError("failed to compute face normal")
        normal.normalize()
        if depth_mm is None or depth_mm <= 0:
            min_proj, max_proj = axis_span_for_shape(shape, base_face.CenterOfMass, normal)
            depth = max((max_proj - min_proj) + 0.5, 0.1)

        for wire_index, inner_wire in enumerate(inner_wires, start=1):
            wire_entry = dict(entry)
            wire_entry["wire_index"] = wire_index
            solid = build_extruded_inner_wire(base_face, inner_wire, depth, -1.0)
            fused, error = fuse_if_valid(shape, solid, len(shape.Solids))
            if fused is None:
                solid = build_extruded_inner_wire(base_face, inner_wire, depth, 1.0)
                fused, error = fuse_if_valid(shape, solid, len(shape.Solids))
            if fused is None:
                wire_entry["error"] = error or "fuse failed"
            else:
                shape = fused
                updated = True
                wire_entry["status"] = "success"
                wire_entry["error"] = ""
            attempts.append(wire_entry)
    except Exception:
        entry["error"] = "pocket fill failed"
        attempts.append(entry)
    return (shape if updated else None), attempts


def attempt_remove_fillet_faces(
    part_obj,
    face_refs: List[str],
    source_shape: Optional[Part.Shape] = None,
) -> Tuple[Optional[Part.Shape], List[Dict[str, Any]]]:
    source_shape = source_shape or part_obj.Shape
    shape = part_obj.Shape
    attempts: List[Dict[str, Any]] = []
    updated = False

    for ref in face_refs:
        entry: Dict[str, Any] = {
            "op": "remove_fillet_face",
            "target_refs": [ref],
            "status": "fail",
            "error": "",
        }
        idx = parse_face_ref(ref)
        if idx is None or idx < 1 or idx > len(source_shape.Faces):
            entry["error"] = "invalid face ref"
            attempts.append(entry)
            continue

        face = source_shape.Faces[idx - 1]
        surface = getattr(face, "Surface", None)
        if surface is None or "torus" not in surface.__class__.__name__.lower():
            entry["error"] = "not a torus fillet face"
            attempts.append(entry)
            continue

        try:
            shape = shape.removeShape(face)
            shape = shape.removeSplitter()
            updated = True
            entry["status"] = "success"
        except Exception as exc:
            entry["error"] = str(exc)
        attempts.append(entry)

    return (shape if updated else None), attempts
