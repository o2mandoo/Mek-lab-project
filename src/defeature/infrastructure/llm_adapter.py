import json
import urllib.request
from typing import Optional


def call_ollama(
    prompt: str,
    model: str,
    url: str,
    timeout_sec: float,
    temperature: Optional[float] = None,
    seed: Optional[int] = None,
) -> str:
    endpoint = url.rstrip("/") + "/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    options = {}
    if temperature is not None:
        options["temperature"] = float(temperature)
    if seed is not None:
        options["seed"] = int(seed)
    if options:
        payload["options"] = options
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout_sec) as response:
        body = response.read().decode("utf-8")
    parsed = json.loads(body)
    if not isinstance(parsed, dict) or "response" not in parsed:
        raise ValueError("Unexpected Ollama response format.")
    return str(parsed.get("response", ""))


def parse_timeout(value: Optional[str], default: float) -> float:
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def parse_float(value: Optional[str], default: Optional[float]) -> Optional[float]:
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def parse_int(value: Optional[str], default: Optional[int]) -> Optional[int]:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default
