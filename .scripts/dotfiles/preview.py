#!/usr/bin/env python3
"""Preview mise dotfile changes with delta or VS Code."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

HUNK_HEADER_PATTERN = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def filter_diff(lines: Iterable[str]) -> tuple[str, list[str]]:
    line_list = list(lines)
    kept: list[str] = []
    metadata: list[str] = []
    index = 0
    while index < len(line_list):
        content = line_list[index].rstrip("\r\n")
        if (
            content.startswith("--- ")
            and index + 1 < len(line_list)
            and line_list[index + 1].startswith("+++ ")
        ):
            kept.append(line_list[index])
            kept.append(line_list[index + 1])
            index += 2
            continue

        match = HUNK_HEADER_PATTERN.match(content)
        if match is None:
            if content.strip():
                metadata.append(content)
            index += 1
            continue

        old_remaining = int(match.group(2) or 1)
        new_remaining = int(match.group(4) or 1)
        kept.append(line_list[index])
        index += 1

        while index < len(line_list) and (old_remaining > 0 or new_remaining > 0):
            line = line_list[index]
            content = line.rstrip("\r\n")
            if content.startswith("\\"):
                kept.append(line)
            elif content == "":
                kept.append(" \n")
                old_remaining -= 1
                new_remaining -= 1
            elif content.startswith("-"):
                kept.append(line)
                old_remaining -= 1
            elif content.startswith("+"):
                kept.append(line)
                new_remaining -= 1
            elif content.startswith(" "):
                kept.append(line)
                old_remaining -= 1
                new_remaining -= 1
            else:
                break
            index += 1

    return "".join(kept), metadata


def render_diff(root: Path) -> tuple[str, list[str]]:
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
    return filter_diff(result.stdout.splitlines(keepends=True))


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
        diff, metadata = render_diff(root)
        if metadata:
            print("\n".join(metadata), file=sys.stderr)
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
