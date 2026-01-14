import argparse
import json
import os
import sys
import traceback

import FreeCAD
import Part

USAGE_GUIDE = """Execution guide (headless):
  - Run via freecadcmd with -c/--run so the script executes.
  - Prefer env vars to avoid freecadcmd treating extra args as files.

Env vars:
  STEP_FILE, OUT_DIR, MESH_SIZE_MM, HOLE_DIAMETER_MAX_MM

Examples (macOS):
  STEP_FILE=input_files/nist_ctc_01_asme1_ap242-e1.stp \
  OUT_DIR=artifacts/seed_run \
  MESH_SIZE_MM=3.0 \
  HOLE_DIAMETER_MAX_MM=5.0 \
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -c seed_script.py

  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd --run seed_script.py -- \
    input_files/nist_ctc_01_asme1_ap242-e1.stp artifacts/seed_run 3.0
"""

DEFAULT_STEP_FILE = "input.step"
DEFAULT_OUT_DIR = "artifacts/seed_run"
DEFAULT_MESH_SIZE_MM = 3.0
DEFAULT_HOLE_DIAMETER_MAX_MM = 5.0


class NonExitingArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def build_arg_parser() -> argparse.ArgumentParser:
    return NonExitingArgumentParser(
        description=(
            "Headless FreeCAD defeaturing seed script: STEP import + "
            "small cylindrical hole detection (stub removal)."
        ),
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=USAGE_GUIDE,
    )


def env_value(name: str):
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def parse_float(name: str, value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {name}: {value}") from exc


def resolve_inputs(argv):
    parser = build_arg_parser()
    parser.add_argument("--guide", action="store_true", help="Print guide and exit.")
    parser.add_argument(
        "--hole-diameter-max-mm",
        type=float,
        default=DEFAULT_HOLE_DIAMETER_MAX_MM,
        help="Max hole diameter (mm) for cylindrical face detection.",
    )
    parser.add_argument(
        "step_file",
        nargs="?",
        default=DEFAULT_STEP_FILE,
        help="Path to STEP file (.stp/.step).",
    )
    parser.add_argument(
        "out_dir",
        nargs="?",
        default=DEFAULT_OUT_DIR,
        help="Directory for artifacts/summary.json.",
    )
    parser.add_argument(
        "mesh_size_mm",
        nargs="?",
        type=float,
        default=DEFAULT_MESH_SIZE_MM,
        help="Target mesh size in mm (unused in v0 defeaturing).",
    )

    args = parser.parse_args(argv)
    if args.guide:
        return {
            "guide": True,
            "step_file": DEFAULT_STEP_FILE,
            "out_dir": DEFAULT_OUT_DIR,
            "mesh_size_mm": DEFAULT_MESH_SIZE_MM,
            "hole_diameter_max_mm": DEFAULT_HOLE_DIAMETER_MAX_MM,
            "source": "guide",
            "notes": [],
        }

    env_step = env_value("STEP_FILE")
    env_out = env_value("OUT_DIR")
    env_mesh = env_value("MESH_SIZE_MM")
    env_hole = env_value("HOLE_DIAMETER_MAX_MM")
    using_env = any([env_step, env_out, env_mesh, env_hole])

    notes = []
    if using_env and argv:
        notes.append(
            "Env vars provided; positional args ignored to avoid freecadcmd arg pitfall."
        )

    step_file = env_step or args.step_file
    out_dir = env_out or args.out_dir
    mesh_size_mm = parse_float("MESH_SIZE_MM", env_mesh) if env_mesh else args.mesh_size_mm
    hole_diameter_max_mm = (
        parse_float("HOLE_DIAMETER_MAX_MM", env_hole) if env_hole else args.hole_diameter_max_mm
    )

    source = "env" if using_env else "args"
    return {
        "guide": False,
        "step_file": step_file,
        "out_dir": out_dir,
        "mesh_size_mm": mesh_size_mm,
        "hole_diameter_max_mm": hole_diameter_max_mm,
        "source": source,
        "notes": notes,
    }


def is_step_file(path: str) -> bool:
    lower = path.lower()
    return lower.endswith(".stp") or lower.endswith(".step")


def pick_first_shape_object(doc):
    """Pick the first document object that has a Shape with Faces."""
    for obj in doc.Objects:
        if hasattr(obj, "Shape") and getattr(obj.Shape, "Faces", None):
            if len(obj.Shape.Faces) > 0:
                return obj
    return None


def list_small_cylindrical_faces(part_obj, diameter_max_mm: float):
    faces = part_obj.Shape.Faces
    results = []
    for idx, face in enumerate(faces, start=1):
        surface = getattr(face, "Surface", None)
        if surface is None:
            continue
        surface_name = surface.__class__.__name__.lower()
        if "cylinder" not in surface_name:
            continue
        radius = getattr(surface, "Radius", None)
        if radius is None:
            continue
        diameter = float(radius) * 2.0
        if diameter > diameter_max_mm:
            continue
        com = face.CenterOfMass
        results.append(
            {
                "face": f"Face{idx}",
                "radius_mm": float(radius),
                "diameter_mm": diameter,
                "center": [com.x, com.y, com.z],
                "classification": "hole_candidate",
            }
        )
    return results


def build_operations(cyl_faces, diameter_max_mm: float):
    operations = []
    for idx, face_info in enumerate(cyl_faces, start=1):
        operations.append(
            {
                "op_id": f"hole_fill_{idx}",
                "type": "fill_hole",
                "status": "stub",
                "face": face_info["face"],
                "diameter_mm": face_info["diameter_mm"],
                "threshold_mm": diameter_max_mm,
                "note": (
                    "Identified by cylindrical face diameter threshold; removal not performed."
                ),
            }
        )
    return operations


def main():
    result = {
        "step_file": DEFAULT_STEP_FILE,
        "out_dir": DEFAULT_OUT_DIR,
        "mesh_size_mm": DEFAULT_MESH_SIZE_MM,
        "hole_diameter_max_mm": DEFAULT_HOLE_DIAMETER_MAX_MM,
        "status": "started",
        "selected_faces": {},
        "defeature": {"cylindrical_faces": []},
        "notes": [
            "Headless defeaturing seed script (no GUI imports).",
            "Small cylindrical hole detection only; removal is stubbed.",
        ],
    }
    operations_payload = {
        "status": "stub",
        "operations": [],
        "notes": [],
    }

    out_dir = env_value("OUT_DIR") or DEFAULT_OUT_DIR

    try:
        inputs = resolve_inputs(sys.argv[1:])
        result.update(
            {
                "step_file": inputs["step_file"],
                "out_dir": inputs["out_dir"],
                "mesh_size_mm": inputs["mesh_size_mm"],
                "hole_diameter_max_mm": inputs["hole_diameter_max_mm"],
                "input_source": inputs["source"],
            }
        )
        result["notes"].extend(inputs["notes"])
        out_dir = inputs["out_dir"]

        if inputs.get("guide"):
            result["status"] = "guide"
            result["notes"].append("Guide requested; skipping processing.")
            print(USAGE_GUIDE)
            return

        step_file = inputs["step_file"]
        if not is_step_file(step_file):
            raise ValueError("Only STEP files are supported (.stp/.step).")
        if not os.path.exists(step_file):
            raise FileNotFoundError(f"STEP file not found: {step_file}")

        out_dir = os.path.abspath(out_dir)
        os.makedirs(out_dir, exist_ok=True)

        doc = FreeCAD.newDocument("Defeature_Job")
        Part.insert(step_file, doc.Name)
        doc.recompute()

        part_obj = pick_first_shape_object(doc)
        if part_obj is None:
            raise RuntimeError("No valid shape object found after STEP import.")

        cyl_faces = list_small_cylindrical_faces(
            part_obj, inputs["hole_diameter_max_mm"]
        )
        result["defeature"]["cylindrical_faces"] = cyl_faces
        operations_payload["operations"] = build_operations(
            cyl_faces, inputs["hole_diameter_max_mm"]
        )
        operations_payload["status"] = "stub"

        result["status"] = "completed"

    except Exception as exc:
        result["status"] = "failed"
        result["error"] = str(exc)
        result["traceback"] = traceback.format_exc()
        operations_payload["status"] = "failed"
        operations_payload["notes"].append("Defeaturing pipeline failed.")

    finally:
        try:
            out_dir = os.path.abspath(out_dir)
            os.makedirs(out_dir, exist_ok=True)
        except Exception:
            pass

        summary_path = os.path.join(out_dir, "summary.json")
        operations_path = os.path.join(out_dir, "operations.json")

        try:
            with open(operations_path, "w", encoding="utf-8") as f:
                json.dump(operations_payload, f, ensure_ascii=True, indent=2)
        except Exception as exc:
            result["notes"].append(f"Failed to write operations.json: {exc}")

        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=True, indent=2)

        print(f"[seed_script] summary written: {summary_path}")
        print(f"[seed_script] status: {result.get('status')}")


if __name__ == "__main__":
    main()
