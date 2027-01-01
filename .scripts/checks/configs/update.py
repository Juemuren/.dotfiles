#!/usr/bin/env python3
"""Update dotfile group entries in the repository mise configuration."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.sections import update_section

CONFIG_FILES = ("mise.toml", "mise.windows.toml", "mise.linux.toml")


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=f"Example:\n  {program} ../../..",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("root", type=Path, help="dotfiles repository root")
    return parser


def config_dirs(root: Path) -> list[str]:
    names = []
    for entry in sorted(root.iterdir(), key=lambda path: path.name):
        if entry.name.startswith(".") or not entry.is_dir():
            continue
        if any((entry / name).is_file() for name in CONFIG_FILES):
            names.append(entry.name)
    return names


def render_groups(names: list[str]) -> str:
    return "\n\n".join(
        "\n".join(
            (
                f"[dotfile_groups.{name}]",
                f'root = "{name}"',
                f'target = "~/.config/mise/conf.d/{name}"',
                'mode = "symlink"',
            )
        )
        for name in names
    )


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        update_section(root / "mise.toml", "TOOL", render_groups(config_dirs(root)))
    except (OSError, ValueError) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
