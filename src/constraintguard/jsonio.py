"""Small deterministic JSON helpers with no third-party runtime."""

from __future__ import annotations

import json
from typing import Any


def dumps_json(value: Any, *, pretty: bool = False, newline: bool = False) -> bytes:
    """Serialize JSON with stable key order and UTF-8 bytes."""
    options: dict[str, Any] = {
        "allow_nan": False,
        "ensure_ascii": False,
        "sort_keys": True,
    }
    if pretty:
        options["indent"] = 2
    else:
        options["separators"] = (",", ":")
    payload = json.dumps(value, **options)
    if newline:
        payload += "\n"
    return payload.encode()
