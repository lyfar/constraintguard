"""Select independent, buildable public systems from a pinned PDBFixer list."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
import urllib.request
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Any

import openmm
from openmm import XmlSerializer, app
from pdbfixer import PDBFixer

from constraintguard.benchmark.cache import _atomic_write, _prepare_entry
from constraintguard.benchmark.manifest import CorpusEntry

PDBFIXER_COMMIT = "5e658a4fb8d2b90d65ca8408c845cbf104ce7099"
PDBFIXER_LIST_SHA256 = "e0164d06a2d30d7cc4fd3c9b5991becdc4eeb8d633ed9a5f6f86a2b23ec56157"
PDBFIXER_LIST_URL = (
    "https://raw.githubusercontent.com/openmm/pdbfixer/"
    f"{PDBFIXER_COMMIT}/pdbfixer/tests/test_build_and_simulate.py"
)
RCSB_TEMPLATE = "https://files.rcsb.org/download/{pdb_id}.pdb"
USER_AGENT = "ConstraintGuard-corpus-builder/0.1"


def _download(url: str, *, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _candidate_ids(payload: bytes) -> list[str]:
    if sha256(payload).hexdigest() != PDBFIXER_LIST_SHA256:
        raise ValueError("pinned PDBFixer candidate list hash changed")
    text = payload.decode()
    assignments = re.findall(r"pdbcodes_to_build = \[(.*?)\]", text, re.DOTALL)
    lists = [re.findall(r"['\"]([0-9A-Za-z]{4})['\"]", item) for item in assignments]
    candidates = max(lists, key=len)
    return [candidate.upper() for candidate in candidates if candidate.upper() != "1AO9"]


def _manifest(entries: list[dict[str, str]], failures: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "schema_version": "constraintguard-public-corpus-v0",
        "name": "rcsb-pdbfixer-independent-100-v0",
        "description": (
            "Independent RCSB PDB entries selected from a pinned PDBFixer regression "
            "candidate list and successfully prepared with one pinned OpenMM recipe."
        ),
        "selection": {
            "candidate_source_url": PDBFIXER_LIST_URL,
            "candidate_source_revision": PDBFIXER_COMMIT,
            "candidate_source_sha256": PDBFIXER_LIST_SHA256,
            "rule": (
                "In upstream order, take the first 100 unique RCSB entries whose "
                "source hash verifies and whose single pinned preparation recipe completes."
            ),
            "excluded_known_upstream_case": "1AO9",
            "build_failures_before_completion": failures,
            "rcsb_license": "CC0-1.0",
            "rcsb_license_url": "https://www.rcsb.org/pages/usage-policy",
        },
        "generator": {
            "openmm_version": openmm.__version__,
            "pdbfixer_version": importlib.metadata.version("pdbfixer"),
            "forcefields": ["amber14-all.xml", "amber14/tip3pfb.xml"],
            "nonbonded_method": "NoCutoff",
            "constraints": "HBonds",
            "rigid_water": True,
            "keep_crystallographic_water": True,
            "remove_other_heterogens": True,
            "ph": 7.0,
            "preparation_platform": "Reference",
            "random_seed_policy": "low 31 bits of the first SHA-256(entry id) word",
        },
        "entries": entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--max-candidates", type=int, default=220)
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    if args.count < 1 or args.max_candidates < args.count:
        parser.error("max-candidates must be at least count")
    if openmm.__version__ != "8.5.1" or importlib.metadata.version("pdbfixer") != "1.12.0":
        raise RuntimeError("this manifest recipe requires OpenMM 8.5.1 and PDBFixer 1.12.0")

    candidate_payload = _download(PDBFIXER_LIST_URL, timeout=args.timeout)
    candidates = _candidate_ids(candidate_payload)
    forcefield = app.ForceField("amber14-all.xml", "amber14/tip3pfb.xml")
    entries: list[dict[str, str]] = []
    failures: list[dict[str, str]] = []
    retrieved_at = date.today().isoformat()
    for pdb_id in candidates[: args.max_candidates]:
        source_url = RCSB_TEMPLATE.format(pdb_id=pdb_id)
        entry_id = f"rcsb-{pdb_id.lower()}"
        try:
            payload = _download(source_url, timeout=args.timeout)
            source_sha256 = sha256(payload).hexdigest()
            entry = CorpusEntry(
                id=entry_id,
                kind="valid_public",
                source_url=source_url,
                source_sha256=source_sha256,
                source_license="CC0-1.0",
                retrieved_at=retrieved_at,
            )
            source_path = args.cache / "entries" / entry_id / "source.pdb"
            _atomic_write(source_path, payload)
            _prepare_entry(
                entry,
                args.cache,
                openmm=openmm,
                app=app,
                xml_serializer=XmlSerializer,
                pdbfixer=PDBFixer,
                forcefield=forcefield,
                pdbfixer_version="1.12.0",
            )
            entries.append(
                {
                    "id": entry.id,
                    "kind": entry.kind,
                    "source_url": entry.source_url,
                    "source_sha256": entry.source_sha256,
                    "source_license": entry.source_license,
                    "retrieved_at": entry.retrieved_at,
                }
            )
            print(f"accepted {pdb_id}: {len(entries)}/{args.count}", flush=True)
            if len(entries) == args.count:
                break
        except Exception as error:
            failures.append(
                {
                    "pdb_id": pdb_id,
                    "error_type": type(error).__name__,
                    "message": str(error),
                }
            )
            print(f"rejected {pdb_id}: {type(error).__name__}: {error}", flush=True)

    document = _manifest(entries, failures)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(document, sort_keys=True, indent=2) + "\n")
    print(f"wrote {len(entries)} entries to {args.output}")
    return 0 if len(entries) == args.count else 2


if __name__ == "__main__":
    raise SystemExit(main())
