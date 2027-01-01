#!/usr/bin/env python3
"""Preview mise dotfile changes with delta or VS Code."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path

SKIP_PREFIXES = ("dotfile differs: ", "  content differs: ")


def filter_lines(lines: Iterable[str]) -> Iterator[str]:
    in_hunk = False
    for line in lines:
        content = line.rstrip("\r\n")
        if content.startswith(SKIP_PREFIXES):
            continue
        if content.startswith('--- "'):
            in_hunk = False
        elif content.startswith("@@ "):
            in_hunk = True
        elif content == "" and in_hunk:
            yield " \n"
            continue
        yield line


def render_diff(root: Path) -> str:
    result = subprocess.run(
        ["mise", "dot", "diff"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        message = result.stderr.strip() or (
            f"mise dot diff failed with exit code {result.returncode}."
        )
        raise RuntimeError(message)
    return "".join(filter_lines(result.stdout.splitlines(keepends=True)))


def preview_with_delta(text: str, root: Path) -> int:
    if shutil.which("delta") is None:
        raise RuntimeError("delta not found in PATH.")
    result = subprocess.run(
        ["delta"],
        cwd=root,
        check=False,
        input=text,
        text=True,
        encoding="utf-8",
    )
    return result.returncode


def code_command(*arguments: str) -> list[str]:
    # VS Code installs a .cmd wrapper on Windows, which CreateProcess cannot run directly.
    command = ["code", *arguments]
    if sys.platform == "win32":
        return ["cmd", "/c", *command]
    return command


def preview_with_code(text: str, root: Path) -> int:
    if shutil.which("code") is None:
        raise RuntimeError("code not found in PATH.")
    with tempfile.TemporaryDirectory(prefix="dotfiles-preview-") as temp_dir:
        path = Path(temp_dir) / "diff.patch"
        path.write_text(text, encoding="utf-8", newline="\n")
        result = subprocess.run(
            code_command("--wait", str(path)),
            cwd=root,
            check=False,
        )
    return result.returncode


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} ../..",
        f"{program} ../.. --viewer code",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("root", type=Path, help="Dotfiles repository root")
    parser.add_argument(
        "--viewer",
        choices=("delta", "code"),
        default="delta",
        help="viewer to display the filtered diff (default: delta)",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        diff = render_diff(root)
        if not diff.strip():
            return 0
        if args.viewer == "code":
            return preview_with_code(diff, root)
        return preview_with_delta(diff, root)
    except (OSError, RuntimeError) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
