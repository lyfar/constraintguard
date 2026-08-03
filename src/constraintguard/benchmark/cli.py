"""Command line for corpus fetch, preparation and benchmark replay."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from constraintguard.contracts import ROOT

from .cache import fetch_sources, prepare_sources
from .manifest import load_manifest

DEFAULT_MANIFEST = ROOT / "fixtures" / "corpus" / "public-openmm-v0.json"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="constraintguard-benchmark")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--cache", type=Path, default=ROOT / ".constraintguard-corpus")
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="fetch and verify all pinned public PDBs")
    fetch.add_argument("--timeout", type=float, default=60.0)

    commands.add_parser(
        "prepare",
        help="build local OpenMM System XML/PDB pairs; requires OpenMM and PDBFixer",
    )

    run = commands.add_parser("run", help="run adapters and native exact core")
    run.add_argument("--output", type=Path, default=ROOT / "benchmark-results" / "latest")
    run.add_argument("--core-binary", type=Path)

    smoke = commands.add_parser(
        "smoke", help="run authored adapter-to-core fixtures without network"
    )
    smoke.add_argument("--output", type=Path, default=ROOT / "benchmark-results" / "smoke")
    smoke.add_argument("--core-binary", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    manifest = load_manifest(args.manifest)
    if args.command == "fetch":
        files = fetch_sources(manifest, args.cache, timeout_seconds=args.timeout)
        print(f"verified {len(files)} public sources in {args.cache}")
        return 0
    if args.command == "prepare":
        outputs = prepare_sources(manifest, args.cache)
        print(f"prepared {len(outputs)} OpenMM systems in {args.cache}")
        return 0
    if args.command == "smoke":
        from .runner import run_offline_smoke

        report = run_offline_smoke(
            args.output,
            repository_root=ROOT,
            core_binary=args.core_binary,
        )
        print(args.output / "smoke.json")
        return 0 if report["overall_pass"] else 2

    from .runner import run_benchmark

    report = run_benchmark(
        manifest,
        args.cache,
        args.output,
        repository_root=ROOT,
        core_binary=args.core_binary,
    )
    print(args.output / "benchmark.json")
    return 0 if report["public"]["gate"]["overall_pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
