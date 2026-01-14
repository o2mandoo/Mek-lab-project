import json
import os
import subprocess
import sys
import time
from typing import Dict, Iterable, List, Optional, Tuple

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover
    tqdm = None

DEFAULT_FREECADCMD = "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
DEFAULT_INPUT_DIR = "input_files"
DEFAULT_RULES = "rules/defeature_rules.json"
DEFAULT_MODE = "automatic"


def env_value(name: str) -> Optional[str]:
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def collect_step_files(root_dir: str) -> List[str]:
    step_files: List[str] = []
    for current_dir, _, files in os.walk(root_dir):
        for filename in files:
            lower = filename.lower()
            if lower.endswith(".stp") or lower.endswith(".step"):
                step_files.append(os.path.join(current_dir, filename))
    return sorted(step_files)


def safe_job_name(input_root: str, step_path: str, used: Dict[str, int]) -> str:
    relpath = os.path.relpath(step_path, input_root)
    base = os.path.splitext(relpath)[0]
    safe = base.replace(os.sep, "__").replace(" ", "_")
    safe = safe.strip("._") or "job"
    count = used.get(safe, 0)
    used[safe] = count + 1
    if count:
        return f"{safe}_{count}"
    return safe


def iter_steps(step_files: List[str]) -> Iterable[str]:
    if tqdm is None:
        return step_files
    return tqdm(step_files, desc="batch defeature", unit="file")


def run_job(
    root_dir: str,
    freecadcmd: str,
    step_file: str,
    out_dir: str,
    rules_json: Optional[str],
    mode: str,
    selected_items: Optional[str],
    llm_model: Optional[str],
    llm_url: Optional[str],
    llm_timeout: Optional[str],
) -> Tuple[int, Optional[str]]:
    os.makedirs(out_dir, exist_ok=True)
    env = os.environ.copy()
    env["STEP_FILE"] = step_file
    env["OUT_DIR"] = out_dir
    env["MODE"] = mode
    if rules_json:
        env["RULES_JSON"] = rules_json
    if selected_items:
        env["SELECTED_ITEMS_JSON"] = selected_items
    if llm_model:
        env["LLM_MODEL"] = llm_model
    if llm_url:
        env["LLM_URL"] = llm_url
    if llm_timeout:
        env["LLM_TIMEOUT_SEC"] = llm_timeout

    cmd = [
        freecadcmd,
        "-c",
        "import runpy; runpy.run_path('scripts/defeature_runner.py', run_name='__main__')",
    ]
    try:
        result = subprocess.run(
            cmd,
            cwd=root_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        log_path = os.path.join(out_dir, "log.txt")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(result.stdout or "")
            if result.stderr:
                f.write("\n[stderr]\n")
                f.write(result.stderr)
        try:
            subprocess.run(
                [sys.executable, "scripts/dataset_append.py", "--job", out_dir],
                cwd=root_dir,
                check=False,
            )
        except Exception:
            pass
        return result.returncode, log_path
    except Exception as exc:
        log_path = os.path.join(out_dir, "log.txt")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(f"Failed to run FreeCAD command: {exc}\n")
        return 1, log_path


def main() -> None:
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    input_dir = env_value("BATCH_INPUT") or DEFAULT_INPUT_DIR
    rules_json = env_value("BATCH_RULES") or DEFAULT_RULES
    mode = (env_value("BATCH_MODE") or DEFAULT_MODE).lower()
    selected_items = env_value("BATCH_SELECTED")
    freecadcmd = env_value("FREECADCMD") or DEFAULT_FREECADCMD
    llm_model = env_value("BATCH_LLM_MODEL")
    llm_url = env_value("BATCH_LLM_URL")
    llm_timeout = env_value("BATCH_LLM_TIMEOUT_SEC")

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    out_root = env_value("BATCH_OUT") or os.path.join("artifacts", f"batch_{timestamp}")
    out_root = os.path.abspath(out_root)

    step_files = collect_step_files(input_dir)
    limit_value = env_value("BATCH_LIMIT")
    if limit_value:
        try:
            limit = max(0, int(limit_value))
            step_files = step_files[:limit]
        except ValueError:
            pass

    os.makedirs(out_root, exist_ok=True)

    jobs: List[Dict[str, Optional[str]]] = []
    name_counts: Dict[str, int] = {}
    interrupted = False
    try:
        for step_path in iter_steps(step_files):
            job_name = safe_job_name(input_dir, step_path, name_counts)
            job_out_dir = os.path.join(out_root, job_name)
            exit_code, log_path = run_job(
                root_dir=root_dir,
                freecadcmd=freecadcmd,
                step_file=step_path,
                out_dir=job_out_dir,
                rules_json=rules_json,
                mode=mode,
                selected_items=selected_items,
                llm_model=llm_model,
                llm_url=llm_url,
                llm_timeout=llm_timeout,
            )
            jobs.append(
                {
                    "step_file": step_path,
                    "out_dir": job_out_dir,
                    "exit_code": exit_code,
                    "log": log_path,
                }
            )
    except KeyboardInterrupt:
        interrupted = True
        print("[batch_defeature] interrupted; writing partial summary.")
    finally:
        summary = {
            "input_dir": input_dir,
            "out_root": out_root,
            "rules_json": rules_json,
            "mode": mode,
            "selected_items_json": selected_items,
            "llm_model": llm_model,
            "llm_url": llm_url,
            "llm_timeout_sec": llm_timeout,
            "job_count": len(jobs),
            "interrupted": interrupted,
            "jobs": jobs,
        }

        summary_path = os.path.join(out_root, "batch_summary.json")
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=True, indent=2)

        print(f"[batch_defeature] jobs: {len(jobs)}")
        print(f"[batch_defeature] summary: {summary_path}")


if __name__ == "__main__":
    main()
