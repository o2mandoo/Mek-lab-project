import json
import os
import sys


def load_json(path: str):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else os.getenv("OUT_DIR", "")
    if not base:
        print("Usage: python3 scripts/print_run_status.py <artifacts_dir>")
        return 1

    summary_path = os.path.join(base, "summary.json")
    ops_path = os.path.join(base, "operations.json")

    summary = load_json(summary_path)
    ops = load_json(ops_path)

    print(f"artifacts_dir: {base}")
    if summary is None:
        print(f"summary.json missing: {summary_path}")
    else:
        print("summary.status:", summary.get("status"))
        print("summary.mode:", summary.get("mode"))
        print("summary.notes:", summary.get("notes", [])[:3])

    if ops is None:
        print(f"operations.json missing: {ops_path}")
    else:
        print("ops.mode:", ops.get("mode"))
        print("rules:", ops.get("rules"))
        print("candidates:", len(ops.get("candidates", [])))
        print("selected_groups:", len(ops.get("selected_groups", [])))
        print("candidate_groups:", len(ops.get("candidate_groups", [])))
        print("attempts:", len(ops.get("attempts", [])))

        success = sum(1 for a in ops.get("attempts", []) if a.get("status") == "success")
        fail = sum(1 for a in ops.get("attempts", []) if a.get("status") != "success")
        print("attempts_success:", success, "attempts_fail:", fail)

    print(
        "defeatured.step exists:",
        os.path.exists(os.path.join(base, "defeatured.step")),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
