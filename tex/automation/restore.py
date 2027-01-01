#!/usr/bin/env python3
"""Restore TeX packages recorded in the module package list."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.tlmgr import tlmgr_command


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=f"Examples:\n  {program} linux/packages.txt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "packages_file",
        type=Path,
        help="file listing packages to install",
    )
    return parser


def install_packages(packages_file: Path) -> int:
    packages = [
        package.strip()
        for package in packages_file.read_text(encoding="utf-8").splitlines()
        if package.strip()
    ]
    if not packages:
        return 0
    result = subprocess.run(
        tlmgr_command("install", *packages),
        check=False,
    )
    if result.returncode != 0:
        print(
            f"tlmgr install failed with exit code {result.returncode}.",
            file=sys.stderr,
        )
    return result.returncode


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return install_packages(args.packages_file)
    except OSError as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
