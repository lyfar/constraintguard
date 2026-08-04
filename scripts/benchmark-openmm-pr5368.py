#!/usr/bin/env -S uv run python
"""Paired base/head Context-creation benchmark for OpenMM PR 5368."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import statistics
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

BASE_REVISION = "e91a4d9e5a21bcefdbd9468df7a6d296788108b5"
HEAD_REVISION = "ed57db2fb7d88615f2d57288872214909b7aae97"
WORKLOADS = (
    ("none", 1_000),
    ("none", 10_000),
    ("none", 100_000),
    ("chain", 1_000),
    ("chain", 10_000),
    ("hbond", 250),
    ("hbond", 2_500),
    ("star", 100),
    ("star", 1_000),
    ("water", 100),
    ("water", 1_000),
    ("water", 10_000),
    ("unequal_triangle", 1),
    ("unequal_triangle", 1_000),
    ("unequal_triangle", 10_000),
    ("hinge", 1),
    ("hinge", 1_000),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def compile_probe(prefix: Path, source: Path, output: Path) -> None:
    compiler = os.environ.get("CXX", "c++")
    subprocess.run(
        [
            compiler,
            "-O3",
            "-std=c++17",
            str(source),
            f"-I{prefix / 'include'}",
            f"-L{prefix / 'lib'}",
            "-lOpenMM",
            f"-Wl,-rpath,{prefix / 'lib'}",
            "-o",
            str(output),
        ],
        check=True,
    )


def run_probe(binary: Path, workload: str, size: int) -> dict[str, object]:
    completed = subprocess.run(
        [str(binary), workload, str(size), "1"],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return json.loads(completed.stdout)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, int(len(ordered) * fraction + 0.999999) - 1)]


def bootstrap_ci(values: list[float], seed: int = 5368) -> list[float]:
    generator = random.Random(seed)
    medians = []
    for _ in range(10_000):
        sample = [generator.choice(values) for _ in values]
        medians.append(statistics.median(sample))
    return [percentile(medians, 0.025), percentile(medians, 0.975)]


def summarize(base: list[float], head: list[float]) -> dict[str, object]:
    delta = [after - before for before, after in zip(base, head, strict=True)]
    percent = [100.0 * difference / before for before, difference in zip(base, delta, strict=True)]
    return {
        "base_median_ms": statistics.median(base),
        "base_p95_ms": percentile(base, 0.95),
        "head_median_ms": statistics.median(head),
        "head_p95_ms": percentile(head, 0.95),
        "paired_delta_median_ms": statistics.median(delta),
        "paired_delta_p95_ms": percentile(delta, 0.95),
        "paired_delta_median_percent": statistics.median(percent),
        "paired_delta_percent_bootstrap_95ci": bootstrap_ci(percent),
        "base_samples_ms": base,
        "head_samples_ms": head,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-prefix", type=Path, required=True)
    parser.add_argument("--head-prefix", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=30)
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("benchmarks/openmm-pr5368/context_creation.cpp"),
    )
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    build_dir = args.output.parent / ".openmm-pr5368-probes"
    build_dir.mkdir(exist_ok=True)
    base_binary = build_dir / "context-creation-base"
    head_binary = build_dir / "context-creation-head"
    compile_probe(args.base_prefix.resolve(), args.source.resolve(), base_binary)
    compile_probe(args.head_prefix.resolve(), args.source.resolve(), head_binary)

    generator = random.Random(5368)
    results = []
    for workload, size in WORKLOADS:
        print(f"benchmarking {workload} size={size}", file=sys.stderr, flush=True)
        samples: dict[str, list[float]] = {"base": [], "head": []}
        orders = []
        for _ in range(args.rounds):
            order = ["base", "head"]
            generator.shuffle(order)
            orders.append(order)
            for variant in order:
                binary = base_binary if variant == "base" else head_binary
                result = run_probe(binary, workload, size)
                samples[variant].append(float(result["samples_ms"][0]))
        results.append(
            {
                "workload": workload,
                "size": size,
                "rounds": args.rounds,
                "execution_orders": orders,
                **summarize(samples["base"], samples["head"]),
            }
        )

    compiler = subprocess.run(
        [os.environ.get("CXX", "c++"), "--version"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()[0]
    receipt = {
        "schema_version": "constraintguard-openmm-pr5368-context-benchmark-v0",
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "method": "full Reference Context construction; System construction excluded",
        "base_revision": BASE_REVISION,
        "head_revision": HEAD_REVISION,
        "rounds_per_variant": args.rounds,
        "randomization_seed": 5368,
        "environment": {
            "os": platform.platform(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "compiler": compiler,
        },
        "artifacts": {
            "probe_source_sha256": sha256(args.source),
            "base_binary_sha256": sha256(base_binary),
            "head_binary_sha256": sha256(head_binary),
        },
        "limitations": [
            "Reference platform only",
            "synthetic topology matrix only",
            "System construction and allocations are outside the timed interval",
            "peak RSS and allocation counts are not measured by this harness",
            "thresholds are project triage budgets, not OpenMM acceptance criteria",
        ],
        "results": results,
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
