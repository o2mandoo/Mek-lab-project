import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from typing import Any, Dict, Optional, Tuple


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def load_json(path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: str, payload: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def get_bbox_diag_mm(job_dir: str) -> Optional[float]:
    before_metrics = load_json(os.path.join(job_dir, "before_metrics.json"))
    if not before_metrics:
        return None
    value = before_metrics.get("bbox_diag_mm")
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_gmsh_version() -> Optional[str]:
    try:
        result = subprocess.run(
            ["gmsh", "--version"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    output = (result.stdout or "").strip() or (result.stderr or "").strip()
    return output or None


def parse_nodes_elements(info_text: str) -> Tuple[Optional[int], Optional[int]]:
    nodes = None
    elements = None
    patterns = {
        "nodes": [
            re.compile(r"Nodes\s*:\s*(\d+)", re.IGNORECASE),
            re.compile(r"Number of nodes\s*:\s*(\d+)", re.IGNORECASE),
            re.compile(r"Nodes\s*=\s*(\d+)", re.IGNORECASE),
        ],
        "elements": [
            re.compile(r"Elements\s*:\s*(\d+)", re.IGNORECASE),
            re.compile(r"Number of elements\s*:\s*(\d+)", re.IGNORECASE),
            re.compile(r"Elements\s*=\s*(\d+)", re.IGNORECASE),
        ],
    }
    for line in info_text.splitlines():
        if nodes is None:
            for pattern in patterns["nodes"]:
                match = pattern.search(line)
                if match:
                    nodes = int(match.group(1))
                    break
        if elements is None:
            for pattern in patterns["elements"]:
                match = pattern.search(line)
                if match:
                    elements = int(match.group(1))
                    break
        if nodes is not None and elements is not None:
            break
    return nodes, elements


def run_gmsh_info(msh_path: str) -> Tuple[Optional[int], Optional[int]]:
    try:
        result = subprocess.run(
            ["gmsh", msh_path, "-info"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None, None
    info_text = (result.stdout or "") + "\n" + (result.stderr or "")
    return parse_nodes_elements(info_text)


def build_mesh_metrics(
    job_dir: str,
    which: str,
    h_override: Optional[float],
) -> Dict[str, Any]:
    job_id = os.path.basename(os.path.normpath(job_dir))
    bbox_diag_mm = get_bbox_diag_mm(job_dir)
    h_reco_mm = clamp(bbox_diag_mm / 200.0, 1.0, 10.0) if bbox_diag_mm else None

    if h_override is not None:
        h_used_mm = h_override
        h_source = "override"
    elif h_reco_mm is not None:
        h_used_mm = h_reco_mm
        h_source = "recommended"
    else:
        h_used_mm = 3.0
        h_source = "unknown"

    input_step = "input.step" if which == "before" else "defeatured.step"
    step_path = os.path.join(job_dir, input_step)
    output_msh = os.path.join(job_dir, f"mesh_{which}.msh")
    gmsh_command = (
        f"gmsh {shlex.quote(step_path)} -3 -clmax {h_used_mm} "
        f"-o {shlex.quote(output_msh)} -format msh2"
    )

    payload: Dict[str, Any] = {
        "job_id": job_id,
        "which": which,
        "status": "failed",
        "reason": None,
        "input_step": input_step,
        "gmsh": {"version": None, "command": gmsh_command},
        "mesh": {
            "h_used_mm": h_used_mm,
            "h_reco_mm": h_reco_mm,
            "h_source": h_source,
            "mesh_time_sec": None,
            "num_nodes": None,
            "num_elements": None,
            "output_msh": os.path.relpath(output_msh, job_dir),
        },
        "bbox_diag_mm": bbox_diag_mm,
    }

    if not os.path.exists(step_path):
        payload["status"] = "skipped" if which == "after" else "failed"
        payload["reason"] = f"{input_step} not found"
        if payload["status"] == "skipped":
            payload["mesh"]["output_msh"] = None
        return payload

    gmsh_version = get_gmsh_version()
    payload["gmsh"]["version"] = gmsh_version

    try:
        start = time.perf_counter()
        result = subprocess.run(
            [
                "gmsh",
                step_path,
                "-3",
                "-clmax",
                str(h_used_mm),
                "-o",
                output_msh,
                "-format",
                "msh2",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        elapsed = round(time.perf_counter() - start, 6)
        payload["mesh"]["mesh_time_sec"] = elapsed
    except FileNotFoundError:
        payload["status"] = "failed"
        payload["reason"] = "gmsh not found"
        payload["mesh"]["output_msh"] = None
        return payload

    if result.returncode != 0:
        stderr = (result.stderr or "").strip().splitlines()
        summary = stderr[0] if stderr else "gmsh failed"
        payload["status"] = "failed"
        payload["reason"] = f"gmsh error (code {result.returncode}): {summary}"
        payload["mesh"]["output_msh"] = None
        return payload

    nodes, elements = run_gmsh_info(output_msh)
    payload["mesh"]["num_nodes"] = nodes
    payload["mesh"]["num_elements"] = elements
    payload["status"] = "completed"
    payload["reason"] = None
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Run gmsh mesh benchmark for a job.")
    parser.add_argument("--job", required=True, help="artifacts job directory")
    parser.add_argument("--which", required=True, choices=["before", "after"])
    parser.add_argument("--h", type=float, default=None, help="override mesh size (mm)")
    args = parser.parse_args()

    payload = build_mesh_metrics(args.job, args.which, args.h)
    output_name = f"mesh_metrics_{args.which}.json"
    output_path = os.path.join(args.job, output_name)
    write_json(output_path, payload)
    print(f"[mesh_benchmark] {args.which} -> {output_path} ({payload['status']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
