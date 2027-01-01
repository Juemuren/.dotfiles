#!/usr/bin/env python3
"""Run a record or restore action across selected dotfiles modules."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} restore --selected msys,tex --modules-file .scripts/windows/modules.json",
        f"{program} record --selected vscode --modules-file .scripts/unix/modules.json",
        f"{program} restore --selected tex --modules-file .scripts/windows/modules.json --bootstrap",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "action",
        choices=("record", "restore"),
        help="action to run for each selected module",
    )
    parser.add_argument(
        "--selected",
        default="",
        help="comma- or space-separated module names",
    )
    parser.add_argument(
        "--modules-file",
        type=Path,
        required=True,
        help="path to a modules manifest",
    )
    parser.add_argument(
        "--bootstrap",
        action="store_true",
        help="include recursive module dependencies",
    )
    return parser


def load_manifest(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["modules"], data.get("dependencies", {})


def select_modules(
    modules: list[str],
    dependencies: dict[str, list[str]],
    selected: str,
    bootstrap: bool,
) -> list[str]:
    chosen = set(selected.replace(",", " ").split())
    if bootstrap:
        pending = list(chosen)
        while pending:
            for dependency in dependencies.get(pending.pop(), []):
                if dependency not in chosen:
                    chosen.add(dependency)
                    pending.append(dependency)

    unknown = sorted(chosen - set(modules))
    if unknown:
        raise ValueError(f"unknown modules: {', '.join(unknown)}")
    return [module for module in modules if module in chosen]


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        modules, dependencies = load_manifest(args.modules_file)
        selected = select_modules(modules, dependencies, args.selected, args.bootstrap)
    except (OSError, ValueError) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1

    for module in selected:
        result = subprocess.run(["just", f"{module}::{args.action}"], check=False)
        if result.returncode != 0:
            return result.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
