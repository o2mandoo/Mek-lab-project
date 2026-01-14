import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from mesh.application.mesh_usecase import run_mesh


def env_value(name: str):
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def main() -> int:
    job_dir = env_value("RUN_OUT") or env_value("OUT_DIR")
    if not job_dir:
        print("RUN_OUT or OUT_DIR is required")
        return 1

    h_override = env_value("RUN_MESH_H") or env_value("MESH_H")
    h_value = None
    if h_override:
        try:
            h_value = float(h_override)
        except ValueError:
            h_value = None

    summary, metrics = run_mesh(job_dir, h_value)
    os.makedirs(job_dir, exist_ok=True)
    summary_path = os.path.join(job_dir, "mesh_summary.json")
    metrics_path = os.path.join(job_dir, "mesh_metrics.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
        handle.write("\n")
    with open(metrics_path, "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
        handle.write("\n")

    print(f"[mesh_runner] summary: {summary_path}")
    print(f"[mesh_runner] metrics: {metrics_path}")
    return 0 if summary.get("status") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
