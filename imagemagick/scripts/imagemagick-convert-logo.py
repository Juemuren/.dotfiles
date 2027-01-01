#!/usr/bin/env python3
"""Convert an image to a Chafa logo."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import cast

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.logo import LogoMode, convert_logo


def main() -> None:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} braille logo.png -",
        f"{program} block logo.png logo.txt",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("mode", choices=("braille", "block"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", help="Output path, or - to print to the terminal")
    args = parser.parse_args()

    output = None if args.output == "-" else Path(args.output)
    convert_logo(cast(LogoMode, args.mode), args.input, output)


if __name__ == "__main__":
    main()
