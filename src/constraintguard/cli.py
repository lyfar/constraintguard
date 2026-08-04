"""Local contract command surface for ConstraintGuard integration."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from constraintguard import __version__
from constraintguard.adapters import (
    parse_lammps_constraint_fixture,
    parse_openmm_system_with_pdb,
    parse_openmm_system_xml,
)
from constraintguard.contracts import (
    CONTRACTS,
    DEMO_FIXTURES,
    load_json,
    validate_demo_fixtures,
    validate_document,
    validate_trusted_instance,
)
from constraintguard.jsonio import dumps_json
from constraintguard.preflight import (
    EXIT_INPUT,
    EXIT_INTERNAL,
    InputError,
    InternalError,
    ItemOutcome,
    OpenMMJob,
    analyze_openmm,
    discover_openmm_directory,
    load_batch_manifest,
    run_batch,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="constraintguard")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("print-demo", help="print the frozen demo diagnostic")
    commands.add_parser("validate-fixtures", help="validate both schemas and demo fixtures")

    validate = commands.add_parser("validate", help="validate a JSON document")
    validate.add_argument(
        "kind",
        choices=("graph", "result", "batch-summary", "item-error"),
    )
    validate.add_argument("document", type=Path)

    ingest = commands.add_parser("ingest", help="normalize a supported engine input to graph JSON")
    formats = ingest.add_subparsers(dest="format", required=True)

    openmm = formats.add_parser("openmm-xml", help="ingest bounded OpenMM System XML")
    openmm.add_argument("system", type=Path)
    openmm.add_argument("output", type=Path)
    openmm.add_argument("--engine-version", required=True)
    openmm.add_argument("--pdb", type=Path, help="bounded PDB coordinates and elements")

    lammps = formats.add_parser("lammps-fixture", help="ingest lammps-constraint-fixture-v0 JSON")
    lammps.add_argument("fixture", type=Path)
    lammps.add_argument("output", type=Path)

    check = commands.add_parser("check", help="run the exact native core on a raw input")
    check_formats = check.add_subparsers(dest="format", required=True)
    check_openmm = check_formats.add_parser(
        "openmm", help="check one OpenMM System XML and optional matching PDB"
    )
    check_openmm.add_argument("system", type=Path)
    check_openmm.add_argument("--pdb", type=Path)
    check_openmm.add_argument("--engine-version", required=True)
    check_openmm.add_argument(
        "--platform",
        metavar="NAME",
        help="declared OpenMM platform (Reference is the only numerical v0 implementation)",
    )
    check_openmm.add_argument("--tolerance", help="declared applyConstraints tolerance")
    check_openmm.add_argument(
        "--confirm-particle-order",
        action="store_true",
        help="declare that PDB atom order matches System particle order",
    )
    check_openmm.add_argument("--output", type=Path, required=True)
    check_openmm.add_argument("--native-binary", type=Path)

    batch = commands.add_parser("batch", help="check multiple raw OpenMM systems locally")
    batch_sources = batch.add_subparsers(dest="source", required=True)
    batch_manifest = batch_sources.add_parser(
        "manifest", help="run a strict constraintguard-openmm-batch-v0 manifest"
    )
    batch_manifest.add_argument("manifest", type=Path)
    batch_manifest.add_argument("--output-dir", type=Path, required=True)
    batch_manifest.add_argument("--native-binary", type=Path)
    batch_directory = batch_sources.add_parser(
        "directory", help="discover .xml files and optional same-stem PDB/ENT files"
    )
    batch_directory.add_argument("directory", type=Path)
    batch_directory.add_argument("--engine-version", required=True)
    batch_directory.add_argument("--output-dir", type=Path, required=True)
    batch_directory.add_argument("--native-binary", type=Path)
    return parser


def _write_graph(graph: dict[str, object], output: Path) -> None:
    validate_trusted_instance(CONTRACTS / "constraint-graph.schema.json", graph)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(dumps_json(graph, newline=True))


def _print_command_error(kind: str, message: str) -> None:
    print(
        dumps_json(
            {"schema_version": "constraintguard-cli-error-v0", "kind": kind, "message": message}
        ).decode(),
        file=sys.stderr,
    )


def _print_check_summary(outcome: ItemOutcome) -> None:
    finding_count = outcome.finding_count
    if outcome.status == "pass" and not any((outcome.coverage or {}).values()):
        label = "NO APPLICABLE CHECKS"
    else:
        label = {
            "pass": "NO COVERED VIOLATION FOUND",
            "warn": "WARNING - REVIEW REQUIRED",
            "fail": "EXACT FAILURE",
        }[outcome.status]
    noun = "finding" if finding_count == 1 else "findings"
    print(f"{label}: {finding_count} {noun}", file=sys.stderr)


def _count_phrase(count: int, singular: str, plural: str | None = None) -> str:
    noun = singular if count == 1 else plural or f"{singular}s"
    return f"{count} {noun}"


def _batch_summary_line(summary_path: Path) -> str:
    try:
        summary = load_json(summary_path)
        counts = summary["counts"]
        finding_count = sum(item["finding_count"] or 0 for item in summary["items"])
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise InternalError(f"could not read generated batch summary: {error}") from error
    if summary["exit_code"] == 0 and not any(summary["coverage"].values()):
        return (
            f"NO APPLICABLE CHECKS: {_count_phrase(counts['total'], 'item')}; "
            f"{_count_phrase(finding_count, 'finding')}"
        )
    return (
        f"BATCH COMPLETE: {_count_phrase(counts['total'], 'item')}; "
        f"{_count_phrase(counts['pass'], 'pass', 'passes')}, "
        f"{_count_phrase(counts['warn'], 'warning')}, "
        f"{_count_phrase(counts['fail'], 'failure')}, "
        f"{_count_phrase(counts['input_error'], 'input error')}, "
        f"{_count_phrase(counts['internal_error'], 'internal error')}; "
        f"{_count_phrase(finding_count, 'finding')}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the local integration CLI."""
    args = _parser().parse_args(argv)

    if args.command == "print-demo":
        demo = load_json(DEMO_FIXTURES / "impossible-triangle.result.json")
        print(json.dumps(demo, indent=2))
        return 0

    if args.command == "validate-fixtures":
        validated = validate_demo_fixtures()
        for path in validated:
            print(path.relative_to(CONTRACTS.parent))
        return 0

    if args.command == "ingest":
        if args.format == "openmm-xml":
            system_payload = args.system.read_bytes()
            if args.pdb is None:
                graph = parse_openmm_system_xml(
                    system_payload,
                    name=args.system.name,
                    engine_version=args.engine_version,
                )
            else:
                graph = parse_openmm_system_with_pdb(
                    system_payload,
                    args.pdb.read_bytes(),
                    system_name=args.system.name,
                    pdb_name=args.pdb.name,
                    engine_version=args.engine_version,
                )
        else:
            graph = parse_lammps_constraint_fixture(
                args.fixture.read_bytes(), name=args.fixture.name
            )
        _write_graph(graph, args.output)
        print(args.output)
        return 0

    if args.command == "check":
        job = OpenMMJob(
            id="single",
            system=args.system.resolve(),
            pdb=args.pdb.resolve() if args.pdb else None,
            engine_version=args.engine_version,
            platform=args.platform,
            tolerance=args.tolerance,
            particle_order_confirmed=args.confirm_particle_order,
        )
        try:
            outcome = analyze_openmm(
                job,
                args.output,
                native_binary=args.native_binary,
            )
        except InputError as error:
            _print_command_error("input_error", str(error))
            return EXIT_INPUT
        except InternalError as error:
            _print_command_error("internal_error", str(error))
            return EXIT_INTERNAL
        print(args.output)
        _print_check_summary(outcome)
        return outcome.exit_code

    if args.command == "batch":
        try:
            if args.source == "manifest":
                jobs = load_batch_manifest(args.manifest)
                source_path = args.manifest
            else:
                jobs = discover_openmm_directory(args.directory, args.engine_version)
                source_path = args.directory
            exit_code, summary_path = run_batch(
                jobs,
                args.output_dir,
                source_mode=args.source,
                source_path=source_path,
                native_binary=args.native_binary,
            )
            human_summary = _batch_summary_line(summary_path)
        except InputError as error:
            _print_command_error("input_error", str(error))
            return EXIT_INPUT
        except InternalError as error:
            _print_command_error("internal_error", str(error))
            return EXIT_INTERNAL
        print(summary_path)
        print(human_summary, file=sys.stderr)
        return exit_code

    schema_name = {
        "graph": "constraint-graph.schema.json",
        "result": "diagnostic-result.schema.json",
        "batch-summary": "batch-summary.schema.json",
        "item-error": "item-error.schema.json",
    }[args.kind]
    validate_document(CONTRACTS / schema_name, args.document)
    print(args.document)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
