#!/usr/bin/env python3
"""Filter mise dot diff output so delta can render it cleanly."""

from __future__ import annotations

import argparse
import sys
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


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"mise dot diff | {program} | delta",
        f"{program} < diff.patch",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    return parser


def main() -> int:
    build_parser().parse_args()
    output = sys.stdout.buffer
    for line in filter_lines(sys.stdin):
        output.write(line.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
