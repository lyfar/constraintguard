"""Adapter-to-native-core corpus benchmark with honest denominators."""

from __future__ import annotations

import json
import math
import platform
import statistics
import subprocess
import tempfile
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from constraintguard.adapters import parse_openmm_system_with_pdb
from constraintguard.contracts import CONTRACTS, validate_trusted_instance
from constraintguard.jsonio import dumps_json

from .cache import load_prepared_metadata, prepared_paths
from .manifest import CorpusManifest, bytes_sha256, file_sha256
from .mutations import controlled_triangle_cases

_REQUIRED_PUBLIC_SYSTEMS = 100
_MAX_FALSE_POSITIVE_RATE = 0.001
_MAX_SCAN_MS = 5_000.0


def _evidence_environment(repository_root: Path, binary: Path) -> dict[str, Any]:
    """Bind a benchmark receipt to the exact source checkout and executable bytes."""
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repository_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=repository_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    try:
        binary_name = str(binary.relative_to(repository_root))
    except ValueError:
        binary_name = binary.name
    return {
        "os": platform.system(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "repository_revision": revision,
        "repository_dirty": dirty,
        "native_analyzer": binary_name,
        "native_analyzer_sha256": file_sha256(binary),
    }


def _build_core(root: Path) -> Path:
    subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "-p",
            "constraintguard-core",
            "--example",
            "analyze",
        ],
        cwd=root,
        check=True,
    )
    binary = root / "target" / "release" / "examples" / "analyze"
    if not binary.is_file():
        raise RuntimeError(f"native analyzer was not built at {binary}")
    return binary


def _run_core(binary: Path, graph_bytes: bytes) -> tuple[dict[str, Any], float]:
    with tempfile.NamedTemporaryFile(suffix=".graph.json") as graph_file:
        graph_file.write(graph_bytes)
        graph_file.flush()
        started = time.perf_counter_ns()
        completed = subprocess.run(
            [str(binary), graph_file.name],
            check=False,
            capture_output=True,
            text=True,
        )
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or "native analyzer failed")
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError("native analyzer emitted invalid JSON") from error
    validate_trusted_instance(CONTRACTS / "diagnostic-result.schema.json", result)
    return result, elapsed_ms


def _triangle_count(graph: dict[str, Any]) -> int:
    adjacency: dict[int, set[int]] = defaultdict(set)
    for constraint in graph["constraints"]:
        first, second = constraint["atom_ids"]
        adjacency[first].add(second)
        adjacency[second].add(first)
    count = 0
    for first, neighbors in adjacency.items():
        for second in (neighbor for neighbor in neighbors if neighbor > first):
            count += sum(third > second for third in neighbors & adjacency[second])
    return count


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return round(ordered[index], 3)


def _timing_summary(values: list[float]) -> dict[str, float | None]:
    return {
        "min_ms": round(min(values), 3) if values else None,
        "median_ms": round(statistics.median(values), 3) if values else None,
        "p95_ms": _percentile(values, 0.95),
        "max_ms": round(max(values), 3) if values else None,
    }


def _public_case(
    manifest: CorpusManifest,
    cache_dir: Path,
    entry_id: str,
    binary: Path,
) -> dict[str, Any]:
    metadata = load_prepared_metadata(manifest, cache_dir, entry_id)
    system_path, pdb_path = prepared_paths(cache_dir, entry_id)
    started = time.perf_counter_ns()
    graph = parse_openmm_system_with_pdb(
        system_path.read_bytes(),
        pdb_path.read_bytes(),
        system_name=f"{entry_id}.system.xml",
        pdb_name=f"{entry_id}.topology.pdb",
        engine_version=manifest.generator["openmm_version"],
    )
    validate_trusted_instance(CONTRACTS / "constraint-graph.schema.json", graph)
    adapter_ms = (time.perf_counter_ns() - started) / 1_000_000
    graph_bytes = dumps_json(graph)
    result, core_ms = _run_core(binary, graph_bytes)
    finding_count = result["summary"]["finding_count"]
    complete_triangle_count = _triangle_count(graph)
    reported_triangle_count = result["summary"]["coverage"]["exact_complete_triangles_examined"]
    if reported_triangle_count != complete_triangle_count:
        raise RuntimeError("native coverage disagrees with the independent complete-triangle count")
    return {
        "id": entry_id,
        "kind": "valid_public",
        "source_sha256": metadata["source_sha256"],
        "system_sha256": metadata["system_sha256"],
        "pdb_sha256": metadata["pdb_sha256"],
        "graph_sha256": bytes_sha256(graph_bytes),
        "validity_oracle": metadata["validity_oracle"],
        "atom_count": len(graph["atoms"]),
        "constraint_count": len(graph["constraints"]),
        "complete_triangle_count": reported_triangle_count,
        "status": result["summary"]["status"],
        "finding_count": finding_count,
        "false_positive": finding_count > 0,
        "adapter_ms": round(adapter_ms, 3),
        "core_ms": round(core_ms, 3),
        "total_ms": round(adapter_ms + core_ms, 3),
    }


def _controlled_cases(binary: Path) -> list[dict[str, Any]]:
    outcomes = []
    for case in controlled_triangle_cases():
        graph = case["graph"]
        validate_trusted_instance(CONTRACTS / "constraint-graph.schema.json", graph)
        graph_bytes = dumps_json(graph)
        result, core_ms = _run_core(binary, graph_bytes)
        kinds = [finding["kind"] for finding in result["findings"]]
        expected_kind = case["expected_kind"]
        correct = result["summary"]["status"] == case["expected_status"] and (
            expected_kind is None or expected_kind in kinds
        )
        outcomes.append(
            {
                "id": case["id"],
                "kind": "controlled",
                "expected_status": case["expected_status"],
                "actual_status": result["summary"]["status"],
                "expected_kind": expected_kind,
                "actual_kinds": kinds,
                "correct": correct,
                "graph_sha256": bytes_sha256(graph_bytes),
                "core_ms": round(core_ms, 3),
            }
        )
    return outcomes


def run_offline_smoke(
    output_dir: Path,
    *,
    repository_root: Path,
    core_binary: Path | None = None,
) -> dict[str, Any]:
    """Replay authored raw OpenMM pass/warn/fail fixtures without network access."""
    binary = core_binary or _build_core(repository_root)
    fixtures = repository_root / "fixtures"
    cases = (
        (
            "feasible",
            fixtures / "corpus/smoke/feasible-triangle.system.xml",
            fixtures / "corpus/smoke/feasible-triangle.pdb",
            "pass",
            None,
        ),
        (
            "degenerate",
            fixtures / "openmm/degenerate-linear.system.xml",
            fixtures / "openmm/degenerate-linear.pdb",
            "warn",
            "degeneracy",
        ),
        (
            "impossible",
            fixtures / "openmm/impossible-triangle.system.xml",
            fixtures / "openmm/impossible-triangle.pdb",
            "fail",
            "exact_infeasibility",
        ),
    )
    outcomes = []
    for case_id, system_path, pdb_path, expected_status, expected_kind in cases:
        graph = parse_openmm_system_with_pdb(
            system_path.read_bytes(),
            pdb_path.read_bytes(),
            system_name=system_path.name,
            pdb_name=pdb_path.name,
            engine_version="offline-smoke",
        )
        validate_trusted_instance(CONTRACTS / "constraint-graph.schema.json", graph)
        graph_bytes = dumps_json(graph)
        result, core_ms = _run_core(binary, graph_bytes)
        actual_kinds = [finding["kind"] for finding in result["findings"]]
        correct = result["summary"]["status"] == expected_status and (
            expected_kind is None or expected_kind in actual_kinds
        )
        outcomes.append(
            {
                "id": case_id,
                "expected_status": expected_status,
                "actual_status": result["summary"]["status"],
                "expected_kind": expected_kind,
                "actual_kinds": actual_kinds,
                "correct": correct,
                "core_ms": round(core_ms, 3),
            }
        )
    report = {
        "schema_version": "constraintguard-offline-smoke-v0",
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "environment": _evidence_environment(repository_root, binary),
        "case_count": len(outcomes),
        "correct_count": sum(item["correct"] for item in outcomes),
        "overall_pass": all(item["correct"] for item in outcomes),
        "excluded_from_public_denominator": True,
        "cases": outcomes,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "smoke.json").write_bytes(
        dumps_json(
            report,
            pretty=True,
            newline=True,
        )
    )
    return report


def run_benchmark(
    manifest: CorpusManifest,
    cache_dir: Path,
    output_dir: Path,
    *,
    repository_root: Path,
    core_binary: Path | None = None,
) -> dict[str, Any]:
    """Run all available pinned public systems and the separate controlled suite."""
    output_dir.mkdir(parents=True, exist_ok=True)
    binary = core_binary or _build_core(repository_root)
    public_results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for entry in manifest.entries:
        try:
            public_results.append(_public_case(manifest, cache_dir, entry.id, binary))
        except Exception as error:
            errors.append(
                {
                    "id": entry.id,
                    "stage": "public_pipeline",
                    "error_type": type(error).__name__,
                    "message": str(error),
                }
            )

    controlled_results = _controlled_cases(binary)
    completed_count = len(public_results)
    false_positives = sum(item["false_positive"] for item in public_results)
    false_positive_rate = false_positives / completed_count if completed_count else None
    totals = [item["total_ms"] for item in public_results]
    adapter = [item["adapter_ms"] for item in public_results]
    core = [item["core_ms"] for item in public_results]
    eligible = completed_count >= _REQUIRED_PUBLIC_SYSTEMS and not errors
    fp_pass = (
        eligible
        and false_positive_rate is not None
        and false_positive_rate < _MAX_FALSE_POSITIVE_RATE
    )
    speed_pass = eligible and bool(totals) and max(totals) < _MAX_SCAN_MS
    controlled_pass = all(item["correct"] for item in controlled_results)
    report: dict[str, Any] = {
        "schema_version": "constraintguard-corpus-benchmark-v0",
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "manifest": {
            "name": manifest.name,
            "sha256": manifest.sha256,
            "declared_public_count": manifest.public_count,
        },
        "environment": _evidence_environment(repository_root, binary),
        "public": {
            "required_count": _REQUIRED_PUBLIC_SYSTEMS,
            "completed_count": completed_count,
            "error_count": len(errors),
            "false_positive_count": false_positives,
            "false_positive_rate": false_positive_rate,
            "applicable_complete_triangle_count": sum(
                item["complete_triangle_count"] for item in public_results
            ),
            "applicable_system_count": sum(
                item["complete_triangle_count"] > 0 for item in public_results
            ),
            "atom_count": sum(item["atom_count"] for item in public_results),
            "constraint_count": sum(item["constraint_count"] for item in public_results),
            "status_counts": dict(
                sorted(Counter(item["status"] for item in public_results).items())
            ),
            "gate": {
                "eligible": eligible,
                "false_positive_pass": fp_pass,
                "speed_pass": speed_pass,
                "overall_pass": fp_pass and speed_pass,
                "reason": (
                    "evaluated"
                    if eligible
                    else (
                        "requires at least 100 completed valid public systems "
                        "and zero pipeline errors"
                    )
                ),
            },
        },
        "controlled": {
            "count": len(controlled_results),
            "correct_count": sum(item["correct"] for item in controlled_results),
            "overall_pass": controlled_pass,
            "excluded_from_public_denominator": True,
        },
        "timing": {
            "adapter": _timing_summary(adapter),
            "core": _timing_summary(core),
            "total": _timing_summary(totals),
        },
        "systems": public_results,
        "controlled_cases": controlled_results,
        "errors": errors,
    }
    json_path = output_dir / "benchmark.json"
    json_path.write_bytes(
        dumps_json(
            report,
            pretty=True,
            newline=True,
        )
    )
    (output_dir / "benchmark.md").write_text(render_markdown(report), encoding="utf-8")
    return report


def render_markdown(report: dict[str, Any]) -> str:
    public = report["public"]
    controlled = report["controlled"]
    timing = report["timing"]["total"]
    gate = public["gate"]
    fp_rate = public["false_positive_rate"]
    fp_text = "not evaluated" if fp_rate is None else f"{100 * fp_rate:.4f}%"
    public_count = f"{public['completed_count']} / {public['required_count']}"
    triangle_count = public["applicable_complete_triangle_count"]
    applicable_system_count = public["applicable_system_count"]
    atom_constraint_count = f"{public['atom_count']} / {public['constraint_count']}"
    timing_values = f"{timing['median_ms']} / {timing['p95_ms']} / {timing['max_ms']} ms"
    controlled_count = f"{controlled['correct_count']} / {controlled['count']}"
    return "\n".join(
        [
            "# ConstraintGuard corpus benchmark",
            "",
            f"Generated: {report['created_at']}",
            "",
            f"- Valid public systems completed: {public_count}",
            f"- Public pipeline errors: {public['error_count']}",
            f"- Public false positives: {public['false_positive_count']} ({fp_text})",
            f"- Public systems with applicable triangles: {applicable_system_count}",
            f"- Applicable complete constrained triangles: {triangle_count}",
            f"- Atoms / constraints: {atom_constraint_count}",
            f"- End-to-end median / p95 / max: {timing_values}",
            f"- Controlled exact cases: {controlled_count} correct",
            "- Controlled cases are excluded from the public denominator.",
            f"- Public corpus gate eligible: {str(gate['eligible']).lower()}",
            f"- Public corpus gate passed: {str(gate['overall_pass']).lower()}",
            f"- Gate note: {gate['reason']}",
            "",
        ]
    )
