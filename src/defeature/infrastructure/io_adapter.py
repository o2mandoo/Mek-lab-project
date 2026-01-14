import json
import os
import shutil
from typing import Any, Dict, List, Optional, Tuple

from defeature.domain.defeature_logic import normalize_rules, normalize_selected_items


def load_json_file(path: str) -> Any:
    if not os.path.exists(path):
        raise FileNotFoundError(f"JSON file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_rules_json(path: Optional[str]) -> Tuple[Dict[str, float], List[str], bool]:
    if not path:
        return normalize_rules(None)
    data = load_json_file(path)
    return normalize_rules(data)


def load_selected_items_json(path: Optional[str]) -> List[Dict[str, Any]]:
    if not path:
        return []
    data = load_json_file(path)
    return normalize_selected_items(data)


def ensure_output_dir(out_dir: str, notes: List[str]) -> str:
    try:
        out_dir = os.path.abspath(out_dir)
        os.makedirs(out_dir, exist_ok=True)
        return out_dir
    except Exception as exc:
        fallback = os.getcwd()
        notes.append(f"Failed to create out_dir; writing to cwd: {exc}")
        return fallback


def copy_input_step(step_file: str, out_dir: str, notes: List[str]) -> None:
    dest = os.path.join(out_dir, "input.step")
    try:
        if os.path.abspath(step_file) != os.path.abspath(dest):
            shutil.copyfile(step_file, dest)
    except Exception as exc:
        notes.append(f"Failed to copy input.step: {exc}")


def write_json(path: str, payload: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)


def safe_write_json(path: str, payload: Dict[str, Any], notes: List[str], label: str) -> None:
    try:
        write_json(path, payload)
    except Exception as exc:
        notes.append(f"Failed to write {label}: {exc}")
