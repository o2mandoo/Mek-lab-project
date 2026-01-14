import os
import sys
from typing import Optional

try:
    script_path = __file__
except NameError:
    script_path = os.path.join(os.getcwd(), "scripts", "defeature_runner.py")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(script_path)))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from defeature.application.defeature_usecase import run_defeature  # noqa: E402

DEFAULT_MODE = "automatic"
DEFAULT_STEP_FILE = "input.step"
DEFAULT_LLM_MODEL = "gpt-oss:20b"
DEFAULT_LLM_URL = "http://localhost:11434"


def env_value(name: str) -> Optional[str]:
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value if value else None


def main() -> None:
    step_file = env_value("STEP_FILE") or DEFAULT_STEP_FILE
    out_dir = env_value("OUT_DIR")
    rules_json = env_value("RULES_JSON")
    mode = (env_value("MODE") or DEFAULT_MODE).lower()
    selected_items = env_value("SELECTED_ITEMS_JSON")
    llm_model = env_value("LLM_MODEL")
    if llm_model and llm_model.lower() in ("off", "none", "disable", "disabled"):
        llm_model = None
    if llm_model is None:
        llm_model = DEFAULT_LLM_MODEL
    llm_url = env_value("LLM_URL") or DEFAULT_LLM_URL
    llm_timeout = env_value("LLM_TIMEOUT_SEC")
    llm_timeout_sec = 120.0
    if llm_timeout:
        try:
            llm_timeout_sec = float(llm_timeout)
        except ValueError:
            llm_timeout_sec = 30.0
    llm_temperature = env_value("LLM_TEMPERATURE")
    llm_temperature_val = None
    if llm_temperature is not None:
        try:
            llm_temperature_val = float(llm_temperature)
        except ValueError:
            llm_temperature_val = None
    llm_seed = env_value("LLM_SEED")
    llm_seed_val = None
    if llm_seed is not None:
        try:
            llm_seed_val = int(llm_seed)
        except ValueError:
            llm_seed_val = None

    run_defeature(
        step_file=step_file,
        out_dir=out_dir,
        rules_path=rules_json,
        mode=mode,
        selected_items_path=selected_items,
        llm_model=llm_model,
        llm_url=llm_url,
        llm_timeout_sec=llm_timeout_sec,
        llm_temperature=llm_temperature_val,
        llm_seed=llm_seed_val,
    )


if __name__ == "__main__":
    main()
