"""Local raw-input orchestration over the shared native Rust exact core."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import tempfile
import unicodedata
import uuid
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from constraintguard import __version__
from constraintguard.adapters import (
    parse_openmm_analysis_input,
    parse_openmm_system_with_pdb,
    parse_openmm_system_xml,
)
from constraintguard.contracts import CONTRACTS, ROOT, validate_trusted_instance
from constraintguard.jsonio import dumps_json

EXIT_PASS = 0
EXIT_WARNING = 10
EXIT_FAILURE = 20
EXIT_INPUT = 30
EXIT_INTERNAL = 70

_SCIENTIFIC_CODES = {"pass": EXIT_PASS, "warn": EXIT_WARNING, "fail": EXIT_FAILURE}
_BATCH_PRECEDENCE = {
    "pass": EXIT_PASS,
    "warn": EXIT_WARNING,
    "fail": EXIT_FAILURE,
    "input_error": EXIT_INPUT,
    "internal_error": EXIT_INTERNAL,
}
_ITEM_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_MANIFEST_VERSION = "constraintguard-openmm-batch-v0"
_SUMMARY_VERSION = "constraintguard-batch-summary-v0"
_COVERAGE_KEYS = (
    "exact_complete_triangles_examined",
    "openmm_bounded_hinge_components_recognized",
    "openmm_hinge_numerical_screens_evaluated",
    "openmm_hinge_static_warnings",
)


class InputError(ValueError):
    """The caller supplied an unreadable or unsupported scientific input."""


class InternalError(RuntimeError):
    """The local toolchain failed after accepting the caller's input."""


@dataclass(frozen=True)
class OpenMMJob:
    """One raw OpenMM System XML and optional matching PDB."""

    id: str
    system: Path
    pdb: Path | None
    engine_version: str
    platform: str | None = None
    tolerance: str | None = None
    particle_order_confirmed: bool = False


@dataclass(frozen=True)
class ItemOutcome:
    """One batch outcome with a stable status and report location."""

    id: str
    status: str
    exit_code: int
    system: Path
    pdb: Path | None
    engine_version: str
    report: Path
    error: str | None = None
    coverage: dict[str, int] | None = None
    finding_count: int | None = None


def utc_now() -> str:
    """Return an RFC 3339 UTC timestamp without platform-local ambiguity."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _tool_version() -> str:
    try:
        return importlib.metadata.version("constraintguard")
    except importlib.metadata.PackageNotFoundError:
        return __version__


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as error:
        raise InternalError(f"could not hash {path}: {error}") from error
    return digest.hexdigest()


def _atomic_write(path: Path, payload: bytes) -> None:
    temporary: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            dir=path.parent, prefix=f".{path.name}.", suffix=".part"
        )
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
        os.replace(temporary, path)
    except OSError as error:
        raise InternalError(f"could not write {path}: {error}") from error
    finally:
        if temporary is not None:
            with suppress(OSError):
                Path(temporary).unlink(missing_ok=True)


def _safe_resolve(path: Path, *, role: str) -> Path:
    try:
        return path.expanduser().resolve(strict=False)
    except (OSError, RuntimeError) as error:
        raise InputError(f"could not resolve {role} path {path}: {error}") from error


def _portable_path_key(path: Path) -> str:
    resolved = _safe_resolve(path, role="filesystem")
    return unicodedata.normalize("NFC", os.fspath(resolved)).casefold()


def _paths_alias(first: Path, second: Path) -> bool:
    try:
        if first.exists() and second.exists() and os.path.samefile(first, second):
            return True
    except OSError as error:
        raise InputError(f"could not compare paths {first} and {second}: {error}") from error
    return _portable_path_key(first) == _portable_path_key(second)


def _validate_output_path(job: OpenMMJob, output: Path) -> None:
    if output.exists() and output.is_dir():
        raise InputError(f"output path must be a file, not a directory: {output}")
    inputs = [("System XML", job.system)]
    if job.pdb is not None:
        inputs.append(("PDB", job.pdb))
    for label, input_path in inputs:
        if _paths_alias(output, input_path):
            raise InputError(f"output path must not alias the {label}: {output}")


def _item_id_key(item_id: str) -> str:
    return unicodedata.normalize("NFC", item_id).casefold()


def _remember_item_id(item_id: str, seen: dict[str, str]) -> None:
    if not _ITEM_ID.fullmatch(item_id):
        raise InputError(
            f"item id {item_id!r} must match {_ITEM_ID.pattern} and be at most 128 characters"
        )
    key = _item_id_key(item_id)
    previous = seen.get(key)
    if previous is not None:
        raise InputError(
            f"case-insensitive duplicate batch item id: {item_id!r} conflicts with {previous!r}"
        )
    seen[key] = item_id


def _validate_job(job: OpenMMJob) -> None:
    if not _ITEM_ID.fullmatch(job.id):
        raise InputError(
            f"item id {job.id!r} must match {_ITEM_ID.pattern} and be at most 128 characters"
        )
    if not job.engine_version:
        raise InputError(f"item {job.id!r} requires a non-empty OpenMM engine version")
    if not job.system.is_file():
        raise InputError(f"item {job.id!r} System XML does not exist: {job.system}")
    if job.pdb is not None and not job.pdb.is_file():
        raise InputError(f"item {job.id!r} PDB does not exist: {job.pdb}")


def resolve_native_binary(explicit: Path | None = None) -> Path:
    """Locate caller-owned Rust or ask Cargo to refresh the local release binary."""
    configured = explicit
    if configured is None:
        environment = os.environ.get("CONSTRAINTGUARD_NATIVE")
        configured = Path(environment) if environment else None
    if configured is not None:
        try:
            binary = configured.expanduser().resolve(strict=False)
        except (OSError, RuntimeError) as error:
            raise InternalError(f"could not resolve configured native analyzer: {error}") from error
        if not binary.is_file():
            raise InternalError(f"configured native analyzer does not exist: {binary}")
        if not os.access(binary, os.X_OK):
            raise InternalError(f"configured native analyzer is not executable: {binary}")
        return binary

    binary = ROOT / "target" / "release" / "constraintguard-cli"
    command = ["cargo", "build", "--release", "-p", "constraintguard-cli"]
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as error:
        raise InternalError(f"could not launch Cargo for the native analyzer: {error}") from error
    if completed.returncode != 0:
        detail = completed.stderr.strip()
        raise InternalError(detail or "could not build the local native Rust analyzer")
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise InternalError(f"Cargo did not produce an executable native analyzer: {binary}")
    return binary


def _parse_openmm(job: OpenMMJob) -> dict[str, object]:
    _validate_job(job)
    try:
        system_payload = job.system.read_bytes()
        contextual = (
            job.platform is not None or job.tolerance is not None or job.particle_order_confirmed
        )
        if contextual:
            if (
                job.pdb is None
                or job.platform is None
                or job.tolerance is None
                or not job.particle_order_confirmed
            ):
                raise ValueError(
                    "numerical OpenMM analysis requires PDB, platform, tolerance, and explicit "
                    "particle-order confirmation"
                )
            document = parse_openmm_analysis_input(
                system_payload,
                job.pdb.read_bytes(),
                system_name=job.system.name,
                pdb_name=job.pdb.name,
                openmm_version=job.engine_version,
                platform=job.platform,
                tolerance=job.tolerance,
                particle_order_confirmed=True,
            )
            graph = document["graph"]
            validate_trusted_instance(
                CONTRACTS / "openmm-analysis-context.schema.json",
                document["analysis_context"],
            )
            validate_trusted_instance(
                CONTRACTS / "openmm-analysis-input.schema.json",
                document,
            )
        elif job.pdb is None:
            graph = parse_openmm_system_xml(
                system_payload,
                name=job.system.name,
                engine_version=job.engine_version,
            )
            document = graph
        else:
            graph = parse_openmm_system_with_pdb(
                system_payload,
                job.pdb.read_bytes(),
                system_name=job.system.name,
                pdb_name=job.pdb.name,
                engine_version=job.engine_version,
            )
            document = graph
        validate_trusted_instance(CONTRACTS / "constraint-graph.schema.json", graph)
        return document
    except (OSError, TypeError, ValueError) as error:
        raise InputError(f"item {job.id!r} could not be imported: {error}") from error


def analyze_openmm(
    job: OpenMMJob,
    output: Path,
    *,
    native_binary: Path | None = None,
    run_id: str | None = None,
    created_at: str | None = None,
) -> ItemOutcome:
    """Parse one raw OpenMM input, invoke Rust, validate, and atomically publish JSON."""
    parsed_input = _parse_openmm(job)
    contextual = parsed_input.get("schema_version") == "constraintguard-openmm-analysis-input-v0"
    _validate_output_path(job, output)
    binary = resolve_native_binary(native_binary)
    run_id = run_id or f"constraintguard-{uuid.uuid4()}"
    created_at = created_at or utc_now()
    with tempfile.TemporaryDirectory(prefix="constraintguard-check-") as temporary:
        temporary_root = Path(temporary)
        graph_path = temporary_root / (
            "input.openmm-analysis.json" if contextual else "input.graph.json"
        )
        diagnostic_path = temporary_root / "diagnostic.json"
        _atomic_write(
            graph_path,
            dumps_json(parsed_input, newline=True),
        )
        native_command = "analyze-open-mm-input" if contextual else "analyze-graph"
        try:
            completed = subprocess.run(
                [
                    str(binary),
                    native_command,
                    str(graph_path),
                    "--output",
                    str(diagnostic_path),
                    "--run-id",
                    run_id,
                    "--created-at",
                    created_at,
                ],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError as error:
            raise InternalError(f"could not launch native analyzer {binary}: {error}") from error
        if completed.returncode == EXIT_INPUT:
            raise InputError(completed.stderr.strip() or "native analyzer rejected the graph")
        if completed.returncode not in _SCIENTIFIC_CODES.values():
            raise InternalError(
                completed.stderr.strip()
                or f"native analyzer exited unexpectedly with {completed.returncode}"
            )
        try:
            payload = diagnostic_path.read_bytes()
            diagnostic = json.loads(payload)
            validate_trusted_instance(CONTRACTS / "diagnostic-result.schema.json", diagnostic)
        except (
            OSError,
            json.JSONDecodeError,
            UnicodeDecodeError,
            TypeError,
            ValueError,
        ) as error:
            raise InternalError(
                f"native analyzer emitted an invalid diagnostic: {error}"
            ) from error
        status = diagnostic["summary"]["status"]
        expected_exit = _SCIENTIFIC_CODES.get(status)
        if expected_exit != completed.returncode:
            raise InternalError(
                f"native status/exit mismatch: status {status!r}, exit {completed.returncode}"
            )
        _atomic_write(output, payload)
    return ItemOutcome(
        id=job.id,
        status=status,
        exit_code=completed.returncode,
        system=job.system,
        pdb=job.pdb,
        engine_version=job.engine_version,
        report=output,
        finding_count=diagnostic["summary"]["finding_count"],
        coverage=diagnostic["summary"]["coverage"],
    )


def load_batch_manifest(path: Path) -> list[OpenMMJob]:
    """Load the strict v0 OpenMM batch manifest with paths relative to the manifest."""
    try:
        document = json.loads(path.read_bytes())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise InputError(f"could not read batch manifest {path}: {error}") from error
    try:
        validate_trusted_instance(CONTRACTS / "openmm-batch.schema.json", document)
    except ValueError as error:
        raise InputError(f"invalid batch manifest: {error}") from error
    if not isinstance(document, dict) or set(document) != {"schema_version", "items"}:
        raise InputError("batch manifest requires exactly schema_version and items")
    if document["schema_version"] != _MANIFEST_VERSION:
        raise InputError(f"unsupported batch manifest version: {document['schema_version']!r}")
    if not isinstance(document["items"], list) or not document["items"]:
        raise InputError("batch manifest items must be a non-empty array")

    jobs: list[OpenMMJob] = []
    seen: dict[str, str] = {}
    for index, raw in enumerate(document["items"]):
        if not isinstance(raw, dict):
            raise InputError(f"batch item {index} must be an object")
        if (
            not {"id", "system", "engine_version"}
            <= set(raw)
            <= {
                "id",
                "system",
                "pdb",
                "engine_version",
                "platform",
                "tolerance",
                "particle_order_confirmed",
            }
        ):
            raise InputError(
                f"batch item {index} requires id, system and engine_version; pdb is optional"
            )
        if not all(isinstance(raw[field], str) for field in ("id", "system", "engine_version")):
            raise InputError(f"batch item {index} id, system and engine_version must be strings")
        if "pdb" in raw and raw["pdb"] is not None and not isinstance(raw["pdb"], str):
            raise InputError(f"batch item {index} pdb must be a string or null")
        for field in ("platform", "tolerance"):
            if field in raw and raw[field] is not None and not isinstance(raw[field], str):
                raise InputError(f"batch item {index} {field} must be a string or null")
        if "particle_order_confirmed" in raw and not isinstance(
            raw["particle_order_confirmed"], bool
        ):
            raise InputError(f"batch item {index} particle_order_confirmed must be boolean")
        item_id = raw["id"]
        _remember_item_id(item_id, seen)
        system = _safe_resolve(path.parent / raw["system"], role=f"item {item_id!r} System XML")
        pdb = (
            _safe_resolve(path.parent / raw["pdb"], role=f"item {item_id!r} PDB")
            if raw.get("pdb")
            else None
        )
        job = OpenMMJob(
            item_id,
            system,
            pdb,
            raw["engine_version"],
            raw.get("platform"),
            raw.get("tolerance"),
            raw.get("particle_order_confirmed", False),
        )
        if not job.engine_version:
            raise InputError(f"item {job.id!r} requires a non-empty OpenMM engine version")
        jobs.append(job)
    return jobs


def discover_openmm_directory(directory: Path, engine_version: str) -> list[OpenMMJob]:
    """Discover sorted XML files and optional same-stem PDB/ENT files recursively."""
    if not directory.is_dir():
        raise InputError(f"batch directory does not exist: {directory}")
    if not engine_version:
        raise InputError("directory mode requires a non-empty OpenMM engine version")
    jobs: list[OpenMMJob] = []
    seen: dict[str, str] = {}
    for system in sorted(directory.rglob("*.xml")):
        relative = system.relative_to(directory)
        stem = relative.as_posix().removesuffix(".system.xml").removesuffix(".xml")
        item_id = re.sub(r"[^A-Za-z0-9._-]+", "__", stem)
        if not item_id:
            raise InputError(f"directory entry produces an empty item id: {stem!r}")
        _remember_item_id(item_id, seen)
        base = system.name.removesuffix(".system.xml").removesuffix(".xml")
        pdb_candidates = [system.with_name(f"{base}.pdb"), system.with_name(f"{base}.ent")]
        existing = [candidate for candidate in pdb_candidates if candidate.is_file()]
        if len(existing) > 1:
            raise InputError(f"ambiguous PDB/ENT pair for {system}")
        jobs.append(
            OpenMMJob(
                item_id,
                system.resolve(),
                existing[0].resolve() if existing else None,
                engine_version,
            )
        )
    if not jobs:
        raise InputError(f"batch directory contains no .xml files: {directory}")
    return jobs


def _error_payload(job: OpenMMJob, kind: str, message: str) -> dict[str, Any]:
    return {
        "schema_version": "constraintguard-item-error-v0",
        "id": job.id,
        "kind": kind,
        "message": message,
        "system": str(job.system),
        "pdb": str(job.pdb) if job.pdb else None,
        "engine_version": job.engine_version,
    }


def _publish_generated_contract(
    schema_name: str,
    payload: dict[str, Any],
    path: Path,
    *,
    label: str,
) -> None:
    try:
        validate_trusted_instance(CONTRACTS / schema_name, payload)
        serialized = dumps_json(payload, pretty=True, newline=True)
    except (TypeError, ValueError) as error:
        raise InternalError(f"generated {label} failed contract validation: {error}") from error
    _atomic_write(path, serialized)


def _validate_batch_jobs(jobs: list[OpenMMJob]) -> None:
    seen: dict[str, str] = {}
    for job in jobs:
        _remember_item_id(job.id, seen)


def _validate_batch_output_dir(
    output_dir: Path,
    jobs: list[OpenMMJob],
    *,
    source_mode: Literal["manifest", "directory"],
    source_path: Path,
) -> None:
    if output_dir.is_symlink() and not output_dir.exists():
        raise InputError(f"batch output directory is a broken symlink: {output_dir}")
    if output_dir.exists():
        if not output_dir.is_dir():
            raise InputError(f"batch output must be a directory: {output_dir}")
        try:
            has_entries = next(output_dir.iterdir(), None) is not None
        except OSError as error:
            raise InputError(
                f"could not inspect batch output directory {output_dir}: {error}"
            ) from error
        if has_entries:
            raise InputError(f"batch output directory must be new or empty: {output_dir}")

    output_key = _portable_path_key(output_dir)
    source_key = _portable_path_key(source_path)
    if output_key == source_key:
        raise InputError("batch output directory must not alias the batch source")
    for job in jobs:
        for input_path in (job.system, job.pdb):
            if input_path is not None and _paths_alias(output_dir, input_path):
                raise InputError(
                    f"batch output directory must not alias an input for item {job.id!r}"
                )

    if source_mode == "directory":
        source_prefix = source_key.rstrip(os.sep) + os.sep
        if output_key.startswith(source_prefix):
            raise InputError("batch output directory must be outside the input directory")


def run_batch(
    jobs: list[OpenMMJob],
    output_dir: Path,
    *,
    source_mode: Literal["manifest", "directory"],
    source_path: Path,
    native_binary: Path | None = None,
    created_at: str | None = None,
) -> tuple[int, Path]:
    """Run every job, preserve all outcomes, and write one machine-readable summary."""
    if not jobs:
        raise InputError("batch requires at least one item")
    _validate_batch_jobs(jobs)
    _validate_batch_output_dir(
        output_dir,
        jobs,
        source_mode=source_mode,
        source_path=source_path,
    )
    binary = resolve_native_binary(native_binary)
    binary_sha256 = _sha256(binary)
    created_at = created_at or utc_now()
    batch_id = f"constraintguard-batch-{uuid.uuid4()}"
    items_dir = output_dir / "items"
    outcomes: list[ItemOutcome] = []
    for job in jobs:
        diagnostic_path = items_dir / f"{job.id}.diagnostic.json"
        try:
            outcome = analyze_openmm(
                job,
                diagnostic_path,
                native_binary=binary,
                run_id=f"{batch_id}:{job.id}",
                created_at=created_at,
            )
        except InputError as error:
            error_path = items_dir / f"{job.id}.error.json"
            _publish_generated_contract(
                "item-error.schema.json",
                _error_payload(job, "input_error", str(error)),
                error_path,
                label="item error",
            )
            outcome = ItemOutcome(
                id=job.id,
                status="input_error",
                exit_code=EXIT_INPUT,
                system=job.system,
                pdb=job.pdb,
                engine_version=job.engine_version,
                report=error_path,
                error=str(error),
            )
        except InternalError as error:
            error_path = items_dir / f"{job.id}.error.json"
            _publish_generated_contract(
                "item-error.schema.json",
                _error_payload(job, "internal_error", str(error)),
                error_path,
                label="item error",
            )
            outcome = ItemOutcome(
                id=job.id,
                status="internal_error",
                exit_code=EXIT_INTERNAL,
                system=job.system,
                pdb=job.pdb,
                engine_version=job.engine_version,
                report=error_path,
                error=str(error),
            )
        outcomes.append(outcome)

    counts = Counter(outcome.status for outcome in outcomes)
    coverage = {
        key: sum((outcome.coverage or {}).get(key, 0) for outcome in outcomes)
        for key in _COVERAGE_KEYS
    }
    exit_code = max(_BATCH_PRECEDENCE[outcome.status] for outcome in outcomes)
    summary_path = output_dir / "summary.json"
    summary = {
        "schema_version": _SUMMARY_VERSION,
        "batch_id": batch_id,
        "created_at": created_at,
        "source": {"mode": source_mode, "path": str(source_path.resolve())},
        "tool": {
            "adapter_version": _tool_version(),
            "native_binary_sha256": binary_sha256,
        },
        "counts": {
            "total": len(outcomes),
            **{status: counts.get(status, 0) for status in _BATCH_PRECEDENCE},
        },
        "coverage": coverage,
        "exit_code": exit_code,
        "items": [
            {
                "id": outcome.id,
                "status": outcome.status,
                "exit_code": outcome.exit_code,
                "system": str(outcome.system),
                "pdb": str(outcome.pdb) if outcome.pdb else None,
                "engine_version": outcome.engine_version,
                "report": str(outcome.report.relative_to(output_dir)),
                "finding_count": outcome.finding_count,
                "error": outcome.error,
                "coverage": outcome.coverage,
            }
            for outcome in outcomes
        ],
        "limitations": [
            "Exact findings cover complete three-vertex constraint subgraphs only.",
            "No covered violation found means only that the counted bounded checks emitted no "
            "violation; it does not certify OpenMM, a force field, numerical stability, or "
            "biology.",
            "Batch coverage totals include successful diagnostics only; errored items report null.",
            "Input errors are reported separately and never converted into scientific findings.",
        ],
    }
    _publish_generated_contract(
        "batch-summary.schema.json",
        summary,
        summary_path,
        label="batch summary",
    )
    return exit_code, summary_path
