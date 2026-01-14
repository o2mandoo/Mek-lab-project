import json
import os
from typing import Any, Dict, List, Optional


SCRIPT_NAME = "defeature_script.py"


def _extract_groups(operations: Dict[str, Any]) -> List[Dict[str, Any]]:
    mode = operations.get("mode", "automatic")
    groups: List[Dict[str, Any]] = []
    if mode == "manual":
        for group in operations.get("selected_groups", []) or []:
            faces = group.get("faces", [])
            if not isinstance(faces, list):
                continue
            groups.append(
                {
                    "type": "manual_group",
                    "group_id": group.get("group_id", ""),
                    "refs": faces,
                }
            )
        return groups

    for group in operations.get("candidate_groups", []) or []:
        refs = group.get("refs", [])
        if not isinstance(refs, list):
            continue
        groups.append(
            {
                "type": group.get("type", ""),
                "group_id": group.get("group_id", ""),
                "refs": refs,
            }
        )
    return groups


def write_defeature_script(
    out_dir: str,
    job_id: str,
    operations: Dict[str, Any],
    notes: Optional[List[str]] = None,
) -> Optional[str]:
    groups = _extract_groups(operations)
    payload = json.dumps(groups, indent=2, ensure_ascii=True)
    content = f"""import os
import sys

import FreeCAD
import Part

# Auto-generated defeature replay script (headless).

JOB_ID = {json.dumps(job_id, ensure_ascii=True)}
JOB_DIR = os.path.dirname(os.path.abspath(__file__))

ROOT_DIR = os.path.abspath(os.path.join(JOB_DIR, os.pardir, os.pardir))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from defeature.infrastructure import freecad_adapter

STEP_FILE = os.path.join(JOB_DIR, "input.step")

part_obj = freecad_adapter.import_step(STEP_FILE, JOB_ID)
base_shape = part_obj.Shape.copy()

GROUPS = {payload}

for group in GROUPS:
    group_type = group.get("type")
    refs = group.get("refs", [])
    if not refs:
        continue

    if group_type in ("manual_group", "hole_candidate"):
        new_shape, _ = freecad_adapter.attempt_remove_cylindrical_faces(
            part_obj, refs, base_shape
        )
    elif group_type == "chamfer_candidate":
        new_shape, _ = freecad_adapter.attempt_remove_chamfer_faces(
            part_obj, refs, None, base_shape
        )
    elif group_type in ("pocket_candidate", "slot_candidate"):
        new_shape, _ = freecad_adapter.attempt_remove_pocket_faces(
            part_obj, refs, None, base_shape
        )
    elif group_type == "fillet_candidate":
        new_shape, _ = freecad_adapter.attempt_remove_fillet_faces(
            part_obj, refs, base_shape
        )
    else:
        new_shape = None

    if new_shape:
        try:
            part_obj.Shape = new_shape
        except Exception:
            pass

freecad_adapter.export_step(part_obj, JOB_DIR, [])
"""
    try:
        os.makedirs(out_dir, exist_ok=True)
        dest = os.path.join(out_dir, SCRIPT_NAME)
        with open(dest, "w", encoding="utf-8") as handle:
            handle.write(content)
        return dest
    except Exception as exc:
        if notes is not None:
            notes.append(f"Failed to write {SCRIPT_NAME}: {exc}")
        return None
