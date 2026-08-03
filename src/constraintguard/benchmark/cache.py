"""Fetch and prepare public structures in an untracked local cache."""

from __future__ import annotations

import importlib.metadata
import json
import math
import os
import random
import tempfile
import urllib.request
from hashlib import sha256
from io import StringIO
from pathlib import Path
from typing import Any

from .manifest import CorpusEntry, CorpusManifest, file_sha256, verify_file

_USER_AGENT = "ConstraintGuard-corpus/0.1 (+https://github.com/lyfar)"


def _entry_root(cache_dir: Path, entry_id: str) -> Path:
    return cache_dir / "entries" / entry_id


def _entry_seed(entry_id: str) -> int:
    """Return a stable non-negative signed 32-bit preparation seed."""
    return int(sha256(entry_id.encode()).hexdigest()[:8], 16) & 0x7FFFFFFF


def fetch_sources(
    manifest: CorpusManifest,
    cache_dir: Path,
    *,
    timeout_seconds: float = 60.0,
) -> list[Path]:
    """Fetch every pinned source, rejecting partial or changed upstream bytes."""
    fetched = []
    for entry in manifest.entries:
        root = _entry_root(cache_dir, entry.id)
        root.mkdir(parents=True, exist_ok=True)
        destination = root / "source.pdb"
        if destination.exists():
            verify_file(destination, entry.source_sha256)
            fetched.append(destination)
            continue
        request = urllib.request.Request(entry.source_url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            payload = response.read()
        actual = sha256(payload).hexdigest()
        if actual != entry.source_sha256:
            raise ValueError(
                f"source changed for {entry.id}: expected {entry.source_sha256}, got {actual}"
            )
        _atomic_write(destination, payload)
        fetched.append(destination)
    return fetched


def prepare_sources(manifest: CorpusManifest, cache_dir: Path) -> list[Path]:
    """Build pinned OpenMM System XML/PDB pairs without running a simulation."""
    try:
        import openmm
        from openmm import XmlSerializer, app
        from pdbfixer import PDBFixer
    except ImportError as error:
        raise RuntimeError(
            "preparation requires OpenMM and PDBFixer; use the documented conda environment"
        ) from error

    expected_openmm = manifest.generator.get("openmm_version")
    expected_fixer = manifest.generator.get("pdbfixer_version")
    actual_fixer = importlib.metadata.version("pdbfixer")
    if openmm.__version__ != expected_openmm or actual_fixer != expected_fixer:
        raise RuntimeError(
            "generator version mismatch: "
            f"expected OpenMM {expected_openmm}/PDBFixer {expected_fixer}, "
            f"got OpenMM {openmm.__version__}/PDBFixer {actual_fixer}"
        )

    forcefield = app.ForceField("amber14-all.xml", "amber14/tip3pfb.xml")
    prepared: list[Path] = []
    for entry in manifest.entries:
        prepared.append(
            _prepare_entry(
                entry,
                cache_dir,
                openmm=openmm,
                app=app,
                xml_serializer=XmlSerializer,
                pdbfixer=PDBFixer,
                forcefield=forcefield,
                pdbfixer_version=actual_fixer,
            )
        )
    return prepared


def _prepare_entry(
    entry: CorpusEntry,
    cache_dir: Path,
    *,
    openmm: Any,
    app: Any,
    xml_serializer: Any,
    pdbfixer: Any,
    forcefield: Any,
    pdbfixer_version: str,
) -> Path:
    root = _entry_root(cache_dir, entry.id)
    source = root / "source.pdb"
    verify_file(source, entry.source_sha256)
    output = root / "prepared"
    output.mkdir(parents=True, exist_ok=True)
    system_path = output / "system.xml"
    pdb_path = output / "topology.pdb"
    metadata_path = output / "metadata.json"

    reference = openmm.Platform.getPlatformByName("Reference")
    fixer = pdbfixer(filename=str(source), platform=reference)
    modeller = app.Modeller(fixer.topology, fixer.positions)
    hydrogens = [atom for atom in fixer.topology.atoms() if atom.element == app.element.hydrogen]
    if hydrogens:
        modeller.delete(hydrogens)
        fixer.topology = modeller.topology
        fixer.positions = modeller.positions
    seed = _entry_seed(entry.id)
    random_state = random.getstate()
    try:
        random.seed(seed)
        fixer.findMissingResidues()
        fixer.findNonstandardResidues()
        fixer.replaceNonstandardResidues()
        # Retain crystallographic water so standard rigid-water complete
        # triangles exercise the exact predicate. Other heterogens are removed.
        fixer.removeHeterogens(True)
        fixer.findMissingAtoms()
        fixer.addMissingAtoms(seed=seed)
        fixer.addMissingHydrogens(7.0)
    finally:
        random.setstate(random_state)

    system = forcefield.createSystem(
        fixer.topology,
        nonbondedMethod=app.NoCutoff,
        constraints=app.HBonds,
        rigidWater=True,
    )
    tolerance = 1e-6
    integrator = openmm.VerletIntegrator(0.001)
    context = openmm.Context(system, integrator, reference)
    try:
        context.setPositions(fixer.positions)
        context.applyConstraints(tolerance)
        constrained = (
            context.getState(getPositions=True)
            .getPositions(asNumpy=True)
            .value_in_unit(openmm.unit.nanometer)
        )
        finite_positions = all(
            math.isfinite(float(coordinate)) for position in constrained for coordinate in position
        )
        if not finite_positions:
            raise ValueError("OpenMM Reference applyConstraints returned non-finite positions")
    finally:
        del context
        del integrator
    pdb_buffer = StringIO()
    app.PDBFile.writeFile(fixer.topology, fixer.positions, pdb_buffer, keepIds=False)
    system_bytes = xml_serializer.serialize(system).encode("utf-8")
    pdb_bytes = pdb_buffer.getvalue().encode("ascii")
    _atomic_write(system_path, system_bytes)
    _atomic_write(pdb_path, pdb_bytes)
    metadata: dict[str, Any] = {
        "schema_version": "constraintguard-prepared-source-v0",
        "entry_id": entry.id,
        "source_sha256": entry.source_sha256,
        "system_sha256": sha256(system_bytes).hexdigest(),
        "pdb_sha256": sha256(pdb_bytes).hexdigest(),
        "atom_count": system.getNumParticles(),
        "constraint_count": system.getNumConstraints(),
        "openmm_version": openmm.__version__,
        "pdbfixer_version": pdbfixer_version,
        "random_seed": seed,
        "validity_oracle": {
            "platform": "Reference",
            "operation": "Context.setPositions + applyConstraints",
            "tolerance": tolerance,
            "positions_finite": finite_positions,
        },
    }
    _atomic_write(
        metadata_path,
        (json.dumps(metadata, sort_keys=True, indent=2) + "\n").encode(),
    )
    return output


def load_prepared_metadata(
    manifest: CorpusManifest, cache_dir: Path, entry_id: str
) -> dict[str, Any]:
    root = _entry_root(cache_dir, entry_id) / "prepared"
    metadata_path = root / "metadata.json"
    try:
        metadata = json.loads(metadata_path.read_bytes())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"missing or invalid prepared metadata for {entry_id}") from error
    expected = {
        "schema_version",
        "entry_id",
        "source_sha256",
        "system_sha256",
        "pdb_sha256",
        "atom_count",
        "constraint_count",
        "openmm_version",
        "pdbfixer_version",
        "random_seed",
        "validity_oracle",
    }
    if not isinstance(metadata, dict) or set(metadata) != expected:
        raise ValueError(f"invalid prepared metadata fields for {entry_id}")
    entry = next(item for item in manifest.entries if item.id == entry_id)
    if metadata["entry_id"] != entry_id or metadata["source_sha256"] != entry.source_sha256:
        raise ValueError(f"prepared metadata source mismatch for {entry_id}")
    if metadata["random_seed"] != _entry_seed(entry_id):
        raise ValueError(f"prepared random seed mismatch for {entry_id}")
    oracle = metadata["validity_oracle"]
    if (
        not isinstance(oracle, dict)
        or oracle.get("platform") != "Reference"
        or oracle.get("operation") != "Context.setPositions + applyConstraints"
        or oracle.get("tolerance") != 1e-6
        or oracle.get("positions_finite") is not True
    ):
        raise ValueError(f"prepared validity oracle failed for {entry_id}")
    verify_file(_entry_root(cache_dir, entry_id) / "source.pdb", entry.source_sha256)
    verify_file(root / "system.xml", metadata["system_sha256"])
    verify_file(root / "topology.pdb", metadata["pdb_sha256"])
    return metadata


def prepared_paths(cache_dir: Path, entry_id: str) -> tuple[Path, Path]:
    root = _entry_root(cache_dir, entry_id) / "prepared"
    return root / "system.xml", root / "topology.pdb"


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".part"
    )
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def cache_file_sha256(cache_dir: Path, entry_id: str) -> str:
    return file_sha256(_entry_root(cache_dir, entry_id) / "source.pdb")
