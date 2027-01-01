#!/usr/bin/env python3
"""Delete images that do not match the specified resolution."""

import argparse
import re
import shutil
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path


class Args(argparse.Namespace):
    resolution: str
    directory: Path
    pattern: str
    dry_run: bool


def parse_args() -> Args:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} 1280x720 images",
        f"{program} 1920x1080 . --pattern '*.jpg' --dry-run",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "resolution",
        metavar="WIDTHxHEIGHT",
        help="Resolution to keep (e.g. 1280x720)",
    )
    parser.add_argument(
        "directory",
        nargs="?",
        type=Path,
        default=Path("."),
        help="Target directory",
    )
    parser.add_argument(
        "-p",
        "--pattern",
        default="*.png",
        help="Case-insensitive glob",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Preview without deleting files",
    )

    args = Args()
    parser.parse_intermixed_args(namespace=args)
    if not re.fullmatch(r"[1-9][0-9]*x[1-9][0-9]*", args.resolution):
        parser.error("Invalid resolution. Expected WIDTHxHEIGHT.")
    if not args.directory.is_dir():
        parser.error(f"Directory not found: {args.directory}")
    if not args.pattern:
        parser.error("Empty filename pattern.")
    return args


def identify_command() -> list[str]:
    if magick := shutil.which("magick"):
        return [magick, "identify"]
    if identify := shutil.which("identify"):
        return [identify]
    sys.exit("ImageMagick is required.")


def filter_images(args: Args, command: list[str]) -> tuple[int, int, int]:
    kept = removed = skipped = 0
    pattern = args.pattern.lower()
    for path in args.directory.iterdir():
        if not fnmatchcase(path.name.lower(), pattern):
            continue
        if path.is_symlink() or not path.is_file():
            continue

        result = subprocess.run(
            [*command, "-format", "%wx%h", path.absolute()],
            check=False,
            stdout=subprocess.PIPE,
            text=True,
        )
        size = result.stdout.strip()
        if result.returncode or not re.fullmatch(r"[0-9]+x[0-9]+", size):
            print(f"[SKIP] {path} (failed to identify a single resolution)")
            skipped += 1
        elif size == args.resolution:
            print(f"[KEEP] {path} ({size})")
            kept += 1
        else:
            if args.dry_run:
                print(f"[DRY-RUN] Would delete: {path} ({size})")
            else:
                path.unlink()
                print(f"[DELETE] {path} ({size})")
            removed += 1

    return kept, removed, skipped


def main() -> int:
    args = parse_args()
    kept, removed, skipped = filter_images(args, identify_command())
    print(f"\nKept: {kept}")
    print(f"{'Would delete' if args.dry_run else 'Deleted'}: {removed}")
    print(f"Skipped: {skipped}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(str(error))
