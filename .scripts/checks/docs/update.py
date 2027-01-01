#!/usr/bin/env python3
"""Update directory and module listings in the repository README."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.sections import update_section

VARS_SECTION = re.compile(r"^\[vars\]$", re.MULTILINE)
PATH_MAPPING_RECIPE = re.compile(r"^generate-path-mappings:", re.MULTILINE)


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=f"Example:\n  {program} ../../..",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("root", type=Path, help="dotfiles repository root")
    return parser


def visible_directories(path: Path) -> list[Path]:
    if not path.is_dir():
        return []
    return sorted(
        (
            entry
            for entry in path.iterdir()
            if entry.is_dir() and not entry.name.startswith(".")
        ),
        key=lambda entry: entry.name,
    )


def generate_directories(root: Path, relative: Path) -> str:
    return "\n".join(
        f"- [{entry.name}]({entry.relative_to(root).as_posix()})"
        for entry in visible_directories(root / relative)
    )


def generate_var_dirs(root: Path) -> str:
    lines = []
    for entry in visible_directories(root):
        config = entry / "mise.toml"
        if config.is_file() and VARS_SECTION.search(config.read_text(encoding="utf-8")):
            lines.append(f"- {entry.name}")
    return "\n".join(lines)


def generate_mapping_dirs(root: Path) -> str:
    lines = []
    for entry in visible_directories(root):
        justfile = entry / "mod.just"
        if justfile.is_file() and PATH_MAPPING_RECIPE.search(
            justfile.read_text(encoding="utf-8")
        ):
            lines.append(f"- {entry.name}")
    return "\n".join(lines)


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        readme = root / "README.md"
        update_section(readme, "TOOL", generate_directories(root, Path(".")))
        update_section(
            readme,
            "VSCODE-PROFILE",
            generate_directories(root, Path("vscode/profiles")),
        )
        update_section(
            readme, "AGENT-SKILL", generate_directories(root, Path("agents/skills"))
        )
        update_section(
            readme, "PWSH-MODULE", generate_directories(root, Path("pwsh/modules"))
        )
        update_section(readme, "MACHINE-VARS", generate_var_dirs(root))
        update_section(readme, "PATH-MAPPINGS", generate_mapping_dirs(root))
    except (OSError, ValueError) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
