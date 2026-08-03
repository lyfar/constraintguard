"""Strict manifest model for public corpus inputs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

_SHA256 = re.compile(r"^[a-f0-9]{64}$")
_ENTRY_KEYS = {
    "id",
    "kind",
    "source_url",
    "source_sha256",
    "source_license",
    "retrieved_at",
}
_MANIFEST_KEYS = {
    "schema_version",
    "name",
    "description",
    "selection",
    "generator",
    "entries",
}


@dataclass(frozen=True)
class CorpusEntry:
    """One independent public molecular structure."""

    id: str
    kind: str
    source_url: str
    source_sha256: str
    source_license: str
    retrieved_at: str

    @classmethod
    def from_dict(cls, raw: dict[str, Any], *, index: int) -> CorpusEntry:
        if set(raw) != _ENTRY_KEYS:
            raise ValueError(f"entry {index} requires exactly fields {sorted(_ENTRY_KEYS)!r}")
        entry = cls(**raw)
        if not entry.id or entry.id.lower() != entry.id:
            raise ValueError(f"entry {index} id must be non-empty lowercase text")
        if entry.kind != "valid_public":
            raise ValueError(f"entry {entry.id!r} must be classified valid_public")
        if not entry.source_url.startswith("https://"):
            raise ValueError(f"entry {entry.id!r} source_url must use HTTPS")
        if not _SHA256.fullmatch(entry.source_sha256):
            raise ValueError(f"entry {entry.id!r} has invalid source_sha256")
        if entry.source_license != "CC0-1.0":
            raise ValueError(f"entry {entry.id!r} must name its CC0-1.0 source license")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry.retrieved_at):
            raise ValueError(f"entry {entry.id!r} has invalid retrieval date")
        return entry


@dataclass(frozen=True)
class CorpusManifest:
    """Pinned sources and one exact generation recipe."""

    schema_version: str
    name: str
    description: str
    selection: dict[str, Any]
    generator: dict[str, Any]
    entries: tuple[CorpusEntry, ...]
    path: Path
    sha256: str

    @property
    def public_count(self) -> int:
        return len(self.entries)


def bytes_sha256(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_file(path: Path, expected_sha256: str) -> None:
    actual = file_sha256(path)
    if actual != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {path}: expected {expected_sha256}, got {actual}")


def load_manifest(path: Path) -> CorpusManifest:
    payload = path.read_bytes()
    try:
        raw = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"invalid corpus manifest JSON: {error}") from error
    if not isinstance(raw, dict) or set(raw) != _MANIFEST_KEYS:
        raise ValueError(f"manifest requires exactly fields {sorted(_MANIFEST_KEYS)!r}")
    if raw["schema_version"] != "constraintguard-public-corpus-v0":
        raise ValueError(f"unsupported corpus schema: {raw['schema_version']!r}")
    if not isinstance(raw["name"], str) or not raw["name"]:
        raise ValueError("manifest name must be a non-empty string")
    if not isinstance(raw["description"], str) or not raw["description"]:
        raise ValueError("manifest description must be a non-empty string")
    if not isinstance(raw["selection"], dict) or not isinstance(raw["generator"], dict):
        raise TypeError("manifest selection and generator must be objects")
    if not isinstance(raw["entries"], list):
        raise TypeError("manifest entries must be an array")
    entries = tuple(
        CorpusEntry.from_dict(entry, index=index)
        if isinstance(entry, dict)
        else _raise_entry_type(index)
        for index, entry in enumerate(raw["entries"])
    )
    ids = [entry.id for entry in entries]
    if len(ids) != len(set(ids)):
        raise ValueError("manifest entry ids must be unique")
    source_urls = [entry.source_url for entry in entries]
    if len(source_urls) != len(set(source_urls)):
        raise ValueError("manifest sources must be independent URLs, not duplicated variants")
    return CorpusManifest(
        schema_version=raw["schema_version"],
        name=raw["name"],
        description=raw["description"],
        selection=raw["selection"],
        generator=raw["generator"],
        entries=entries,
        path=path,
        sha256=bytes_sha256(payload),
    )


def _raise_entry_type(index: int) -> CorpusEntry:
    raise TypeError(f"manifest entry {index} must be an object")
