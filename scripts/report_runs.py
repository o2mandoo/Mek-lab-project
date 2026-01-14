import csv
import os
import sys
from typing import Any, Dict, Iterable, List

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts.dataset_append import RUNS_FIELDS, build_runs_row, ensure_labels_template, load_json


def is_job_dir(path: str) -> bool:
    if not os.path.isdir(path):
        return False
    return os.path.exists(os.path.join(path, "summary.json"))


def iter_job_dirs(root: str) -> Iterable[str]:
    if not os.path.isdir(root):
        return []
    for entry in sorted(os.listdir(root)):
        candidate = os.path.join(root, entry)
        if is_job_dir(candidate):
            yield candidate
            continue
        if entry.startswith("batch_") and os.path.isdir(candidate):
            for job in sorted(os.listdir(candidate)):
                job_dir = os.path.join(candidate, job)
                if is_job_dir(job_dir):
                    yield job_dir


def build_rows(root: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for job_dir in iter_job_dirs(root):
        summary = load_json(os.path.join(job_dir, "summary.json")) or {}
        ops = load_json(os.path.join(job_dir, "operations.json")) or {}
        job_id = summary.get("job_id") or os.path.basename(job_dir)
        labels_path = os.path.join(job_dir, "labels.json")
        labels = ensure_labels_template(labels_path, job_id)
        rows.append(build_runs_row(summary, ops, labels))
    return rows


def write_runs_csv(path: str, rows: List[Dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RUNS_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> int:
    root = os.getenv("ARTIFACTS_ROOT") or os.path.join(ROOT_DIR, "artifacts")
    out_csv = os.path.join(ROOT_DIR, "reports", "runs.csv")
    rows = build_rows(root)
    write_runs_csv(out_csv, rows)
    print(f"[report_runs] rows: {len(rows)} -> {out_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
