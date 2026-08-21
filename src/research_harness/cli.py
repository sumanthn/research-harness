from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .domains import DomainCatalog
from .errors import HarnessValidationError
from .runs import RunPreparer
from .tasks import load_task_manifest, resolved_deliverables, validate_task


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="research-harness")
    parser.add_argument(
        "--domain-dir",
        action="append",
        default=None,
        help="Domain directory or domain.json path; repeat for multiple roots (default: ./domains)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("domains", help="List discovered domain packs")

    validate = subparsers.add_parser("validate", help="Validate a task manifest")
    validate.add_argument("task", type=Path)

    prepare = subparsers.add_parser("prepare", help="Prepare an isolated run workspace")
    prepare.add_argument("task", type=Path)
    prepare.add_argument("--runs-dir", type=Path, default=Path("runs"))
    prepare.add_argument("--run-id")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    roots = args.domain_dir or ["domains"]
    try:
        catalog = DomainCatalog.discover(roots)
        if args.command == "domains":
            for domain in catalog:
                print(f"{domain.id}\t{domain.name}\t{domain.description}")
            return 0

        task = load_task_manifest(args.task)
        domain = validate_task(task, catalog)
        if args.command == "validate":
            deliverables = resolved_deliverables(task, domain)
            print(
                f"valid task '{task.id}' for domain '{domain.id}' "
                f"({len(task.inputs)} inputs, {len(deliverables)} deliverables)"
            )
            return 0

        prepared = RunPreparer(catalog).prepare(
            task, output_root=args.runs_dir, run_id=args.run_id
        )
        print(prepared.run_dir)
        return 0
    except HarnessValidationError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
