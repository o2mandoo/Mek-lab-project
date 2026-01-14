import argparse
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts.dataset_append import ensure_labels_template, load_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Ensure labels.json exists.")
    parser.add_argument("--job", required=True, help="job directory")
    args = parser.parse_args()

    job_dir = os.path.abspath(args.job)
    if not os.path.isdir(job_dir):
        print(f"Job directory not found: {job_dir}")
        return 1

    summary = load_json(os.path.join(job_dir, "summary.json")) or {}
    job_id = summary.get("job_id") or os.path.basename(job_dir)
    labels_path = os.path.join(job_dir, "labels.json")
    ensure_labels_template(labels_path, job_id)
    print(f"[label_init] labels.json: {labels_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
