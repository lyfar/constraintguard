"""Shared serialization helpers local to the adapter lane."""

from __future__ import annotations

from hashlib import sha256


def source_record(
    payload: bytes,
    *,
    name: str,
    format_name: str,
    engine: str,
    engine_version: str,
) -> dict[str, str]:
    if not name:
        raise ValueError("source name must not be empty")
    if not engine_version:
        raise ValueError("engine version must not be empty")
    return {
        "name": name,
        "format": format_name,
        "sha256": sha256(payload).hexdigest(),
        "engine": engine,
        "engine_version": engine_version,
    }
