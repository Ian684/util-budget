"""Built-in FPGA device resource budgets and custom JSON budget loader."""

from __future__ import annotations

import json
from pathlib import Path

RESOURCE_ORDER = ("LUT", "FF", "BRAM", "DSP", "IO")

DEVICE_PRESETS: dict[str, dict[str, int]] = {
    "xc7a35t": {"LUT": 20800, "FF": 41600, "BRAM": 50, "DSP": 90, "IO": 210},
    "xc7a100t": {"LUT": 63400, "FF": 126800, "BRAM": 135, "DSP": 240, "IO": 210},
    "xc7z020": {"LUT": 53200, "FF": 106400, "BRAM": 140, "DSP": 220, "IO": 200},
    "ice40up5k": {"LUT": 5280, "FF": 5280, "BRAM": 30, "DSP": 8, "IO": 39},
    "ecp5-85f": {"LUT": 83640, "FF": 83640, "BRAM": 208, "DSP": 156, "IO": 365},
}


def load_budget_file(path: Path) -> dict[str, int]:
    """Load custom resource limits from a JSON file."""
    if not path.exists():
        raise ValueError(f"Budget file not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid budget JSON {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Budget JSON must be an object mapping resource names to positive integers")

    limits: dict[str, int] = {}
    for key, val in raw.items():
        norm = key.strip().upper()
        if norm not in RESOURCE_ORDER:
            raise ValueError(f"Unknown resource key {key!r} in budget file (expected {RESOURCE_ORDER})")
        if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
            raise ValueError(f"Budget for {norm} must be a positive integer, got {val!r}")
        limits[norm] = val
    return limits
