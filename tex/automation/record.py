#!/usr/bin/env python3
"""Record installed TeX packages into the module package list."""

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
        help="file to write the installed packages to",
    )
    return parser


def installed_packages() -> list[str]:
    result = subprocess.run(
        tlmgr_command("info", "--list", "--only-installed", "--data", "name"),
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or (
            f"tlmgr info failed with exit code {result.returncode}."
        )
        raise RuntimeError(message)
    return sorted(
        package for line in result.stdout.splitlines() if (package := line.strip())
    )


def record_packages(packages_file: Path) -> None:
    packages = installed_packages()
    content = "".join(f"{package}\n" for package in packages)
    packages_file.parent.mkdir(parents=True, exist_ok=True)
    packages_file.write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        record_packages(args.packages_file)
    except (OSError, RuntimeError) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
