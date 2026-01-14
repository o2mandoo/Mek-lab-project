import csv
import os
from typing import Dict, List

try:
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None


def _lock_file(handle) -> None:
    if fcntl is None:
        return
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    except Exception:
        return


def _unlock_file(handle) -> None:
    if fcntl is None:
        return
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except Exception:
        return


def append_row(csv_path: str, fieldnames: List[str], row: Dict[str, object]) -> None:
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    write_header = not os.path.exists(csv_path)
    with open(csv_path, "a", encoding="utf-8", newline="") as handle:
        _lock_file(handle)
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
        _unlock_file(handle)
