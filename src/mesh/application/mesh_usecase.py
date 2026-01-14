import os
import traceback
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from mesh.domain.mesh_rules import compute_recommended_h
from mesh.infrastructure.gmsh_cli import (
    detect_gmsh_bin,
    gmsh_version,
    parse_counts_from_msh,
    run_gmsh,
    write_geo,
)


def load_bbox_diag(job_dir: str) -> Optional[float]:
    path = os.path.join(job_dir, "before_metrics.json")
    if not os.path.exists(path):
        return None
    try:
        import json

        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        value = data.get("bbox_diag_mm")
        return float(value) if value is not None else None
    except Exception:
        return None


def load_mesh_size_used(job_dir: str) -> Optional[float]:
    path = os.path.join(job_dir, "operations.json")
    if not os.path.exists(path):
        return None
    try:
        import json

        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        thresholds = data.get("thresholds_used", {})
        if isinstance(thresholds, dict):
            value = thresholds.get("mesh_size_used_mm")
            if value is not None:
                return float(value)
        rules = data.get("rules", {})
        if isinstance(rules, dict):
            value = rules.get("mesh_size_mm")
            if value is not None:
                return float(value)
    except Exception:
        return None
    return None


def choose_step_path(job_dir: str) -> Tuple[str, str]:
    defeatured = os.path.join(job_dir, "defeatured.step")
    if os.path.exists(defeatured):
        return defeatured, "defeatured.step"
    return os.path.join(job_dir, "input.step"), "input.step"


def run_mesh(
    job_dir: str, h_override: Optional[float]
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    started_at = datetime.now().isoformat(timespec="seconds")
    summary: Dict[str, Any] = {
        "status": "failed",
        "error": None,
        "traceback": None,
        "started_at": started_at,
        "finished_at": None,
    }
    metrics: Dict[str, Any] = {
        "status": "failed",
        "error": None,
        "input_step": None,
        "mesh_time_sec": None,
        "mesh_nodes": None,
        "mesh_elements": None,
        "h_used_mm": None,
        "h_recommended_mm": None,
        "h_source": None,
        "gmsh_version": None,
        "mesh_geo": None,
        "mesh_msh": None,
        "started_at": started_at,
        "finished_at": None,
    }

    try:
        gmsh_bin = detect_gmsh_bin()
        version = gmsh_version(gmsh_bin)
        metrics["gmsh_version"] = version
        step_path, step_name = choose_step_path(job_dir)
        metrics["input_step"] = step_name
        if not os.path.exists(step_path):
            summary["status"] = "failed"
            summary["error"] = f"STEP not found: {step_path}"
            metrics["error"] = summary["error"]
            return summary, metrics

        bbox_diag = load_bbox_diag(job_dir)
        if bbox_diag is not None:
            h_rec = compute_recommended_h(bbox_diag)
        else:
            h_rec = None
        metrics["h_recommended_mm"] = h_rec

        h_from_rules = load_mesh_size_used(job_dir)
        if h_override is not None:
            h_used = h_override
            metrics["h_source"] = "override"
        elif h_from_rules is not None:
            h_used = h_from_rules
            metrics["h_source"] = "rules"
        elif h_rec is not None:
            h_used = h_rec
            metrics["h_source"] = "recommended"
        else:
            h_used = 3.0
            metrics["h_source"] = "default"
        metrics["h_used_mm"] = float(h_used)

        geo_path = os.path.join(job_dir, "mesh.geo")
        msh_path = os.path.join(job_dir, "mesh.msh")
        write_geo(step_path, geo_path, h_used, h_used)

        metrics["mesh_geo"] = os.path.basename(geo_path)
        metrics["mesh_msh"] = os.path.basename(msh_path)

        elapsed, code, output = run_gmsh(gmsh_bin, geo_path, msh_path)
        metrics["mesh_time_sec"] = round(elapsed, 6)
        if code != 0:
            summary["status"] = "failed"
            summary["error"] = f"gmsh failed: {output.strip().splitlines()[:1]}"
            metrics["error"] = summary["error"]
            return summary, metrics

        nodes, elements = parse_counts_from_msh(msh_path)
        metrics["mesh_nodes"] = nodes
        metrics["mesh_elements"] = elements
        summary["status"] = "completed"
        metrics["status"] = "completed"
        summary["error"] = None
    except FileNotFoundError:
        summary["status"] = "failed"
        summary["error"] = "gmsh not found"
        metrics["error"] = "gmsh not found"
    except Exception:
        summary["status"] = "failed"
        summary["error"] = "mesh failed"
        summary["traceback"] = traceback.format_exc()
        metrics["error"] = summary["error"]
    finally:
        finished_at = datetime.now().isoformat(timespec="seconds")
        summary["finished_at"] = finished_at
        metrics["finished_at"] = finished_at

    return summary, metrics
