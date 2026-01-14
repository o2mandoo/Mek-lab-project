import os
import subprocess
import time
from typing import Any, Dict, Optional, Tuple


def detect_gmsh_bin() -> str:
    return os.getenv("GMSH_BIN") or "gmsh"


def gmsh_version(gmsh_bin: str) -> Optional[str]:
    try:
        result = subprocess.run(
            [gmsh_bin, "--version"], capture_output=True, text=True, check=False
        )
    except FileNotFoundError:
        return None
    output = (result.stdout or "").strip() or (result.stderr or "").strip()
    return output or None


def write_geo(step_path: str, out_path: str, h_min: float, h_max: float) -> None:
    content = (
        "SetFactory(\"OpenCASCADE\");\n"
        f"Merge \"{step_path}\";\n"
        f"Mesh.CharacteristicLengthMin = {h_min};\n"
        f"Mesh.CharacteristicLengthMax = {h_max};\n"
        "Mesh 3;\n"
        f"Save \"{out_path}\";\n"
    )
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(content)


def run_gmsh(
    gmsh_bin: str, geo_path: str, msh_path: str
) -> Tuple[float, int, str]:
    start = time.time()
    result = subprocess.run(
        [gmsh_bin, "-3", "-format", "msh4", geo_path, "-o", msh_path],
        capture_output=True,
        text=True,
        check=False,
    )
    elapsed = time.time() - start
    output = (result.stdout or "") + "\n" + (result.stderr or "")
    return elapsed, result.returncode, output


def parse_counts_from_msh(msh_path: str) -> Tuple[Optional[int], Optional[int]]:
    if not os.path.exists(msh_path):
        return None, None
    nodes = None
    elements = None
    try:
        with open(msh_path, "r", encoding="utf-8", errors="ignore") as handle:
            lines = handle.readlines()
        for idx, line in enumerate(lines):
            if line.strip() == "$Nodes" and idx + 1 < len(lines):
                parts = lines[idx + 1].split()
                if len(parts) >= 1:
                    nodes = int(parts[0])
            if line.strip() == "$Elements" and idx + 1 < len(lines):
                parts = lines[idx + 1].split()
                if len(parts) >= 1:
                    elements = int(parts[0])
    except Exception:
        return None, None
    return nodes, elements


def ensure_temp_geo(step_path: str, h_min: float, h_max: float) -> str:
    raise RuntimeError("ensure_temp_geo no longer used; write geo in job dir.")
