import argparse
import os
import subprocess
import sys
from typing import List


def list_job_dirs(root: str) -> List[str]:
    jobs: List[str] = []
    if not os.path.isdir(root):
        return jobs
    for entry in sorted(os.listdir(root)):
        if not entry.startswith("batch_"):
            continue
        batch_dir = os.path.join(root, entry)
        if not os.path.isdir(batch_dir):
            continue
        for job in sorted(os.listdir(batch_dir)):
            job_dir = os.path.join(batch_dir, job)
            if os.path.isdir(job_dir):
                jobs.append(job_dir)
    return jobs


def run_mesh(job_dir: str, h_value: str) -> None:
    env = os.environ.copy()
    env["RUN_OUT"] = job_dir
    if h_value:
        env["RUN_MESH_H"] = h_value
    subprocess.run([sys.executable, "scripts/mesh_runner.py"], env=env, check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run mesh benchmark for batch jobs.")
    parser.add_argument("--root", default="artifacts", help="artifacts root")
    parser.add_argument("--h", default="", help="override mesh size (mm)")
    args = parser.parse_args()

    jobs = list_job_dirs(args.root)
    if not jobs:
        print("[mesh_batch] no batch jobs found")
        return 0

    for job_dir in jobs:
        print(f"[mesh_batch] meshing job: {job_dir}")
        run_mesh(job_dir, args.h)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
