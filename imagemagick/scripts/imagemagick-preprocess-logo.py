#!/usr/bin/env python3
"""Generate ImageMagick logo variants and preview them with Chafa."""

import argparse
import itertools
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.logo import convert_logo


def expand_range(spec: str) -> list[int]:
    if re.fullmatch(r"[0-9]+", spec):
        return [int(spec)]
    if match := re.fullmatch(r"([0-9]+):([0-9]+):([0-9]+)", spec):
        start, end, step = map(int, match.groups())
        if step > 0 and start <= end:
            return list(range(start, end + 1, step))
    raise argparse.ArgumentTypeError(f"Expected N or START:END:STEP: {spec}")


def percent(value: str) -> int:
    if not re.fullmatch(r"[0-9]+", value):
        raise argparse.ArgumentTypeError(f"Expected a nonnegative integer: {value}")
    return int(value)


def geometry(value: str) -> str:
    if not re.fullmatch(r"[0-9]+x[0-9]+[+-][0-9]+[+-][0-9]+", value):
        raise argparse.ArgumentTypeError(f"Expected WIDTHxHEIGHT+X+Y: {value}")
    return value


@dataclass(init=False, slots=True)
class Args:
    input: Path
    output_dir: Path
    force: bool
    contrast: list[int]
    saturation: list[int]
    line_strength: list[int]
    line_width: list[int]
    crop: str | None
    midpoint: int
    edge_scale: int
    canny_low: int
    canny_high: int
    preview: Literal["braille", "block", "both", "none"]


def parse_args() -> Args:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} logo.png out",
        f"{program} logo.png out --contrast 2:6:2 --preview none",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "input",
        type=Path,
        help="Source image",
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        help="Directory for logo variants and candidates (created if missing)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite conflicting logo variants and candidates",
    )
    variants = parser.add_argument_group(
        "Variant settings",
        "Use a nonnegative integer or START:END:STEP for each RANGE. The step must be positive.",
    )
    variants.add_argument(
        "--contrast",
        type=expand_range,
        default="4",
        metavar="RANGE",
        help="Sigmoidal contrast strength (0 disables contrast adjustment)",
    )
    variants.add_argument(
        "--saturation",
        type=expand_range,
        default="125",
        metavar="RANGE",
        help="Saturation in percent (0 for grayscale, 100 for unchanged)",
    )
    variants.add_argument(
        "--line-strength",
        type=expand_range,
        default="25",
        metavar="RANGE",
        help="Edge darkening in percent (0-100, 0 skips edge detection)",
    )
    variants.add_argument(
        "--line-width",
        type=expand_range,
        default="1",
        metavar="RANGE",
        help="Edge dilation radius in pixels at detection scale (0 skips dilation)",
    )
    shared = parser.add_argument_group(
        "Shared settings",
        "Each option takes a single value that applies to all variants.",
    )
    shared.add_argument(
        "--crop",
        type=geometry,
        metavar="GEOMETRY",
        help="Crop before processing, e.g. 1350x1350+260+180",
    )
    shared.add_argument(
        "--midpoint",
        type=percent,
        default=72,
        metavar="PCT",
        help="Contrast midpoint in percent (0-100)",
    )
    shared.add_argument(
        "--edge-scale",
        type=percent,
        default=30,
        metavar="PCT",
        help="Image size for edge detection in percent (positive, 100 uses full size)",
    )
    shared.add_argument(
        "--canny-low",
        type=percent,
        default=10,
        metavar="PCT",
        help="Lower Canny threshold in percent (0-100, below --canny-high)",
    )
    shared.add_argument(
        "--canny-high",
        type=percent,
        default=30,
        metavar="PCT",
        help="Upper Canny threshold in percent (0-100, above --canny-low)",
    )
    shared.add_argument(
        "--preview",
        choices=("braille", "block", "both", "none"),
        default="block",
        help="Preview each logo variant with Chafa (none skips previews)",
    )
    args = parser.parse_args(namespace=Args())

    if any(strength > 100 for strength in args.line_strength):
        parser.error("--line-strength must be between 0 and 100")
    if args.midpoint > 100:
        parser.error("--midpoint must be between 0 and 100")
    if args.edge_scale == 0:
        parser.error("--edge-scale must be positive")
    if not args.canny_low < args.canny_high <= 100:
        parser.error("expected 0 <= --canny-low < --canny-high <= 100")
    return args


def image_dimensions(source: list[str]) -> str:
    return subprocess.run(
        ["magick", *source, "-format", "%wx%h", "info:"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def create_candidate(
    args: Args,
    source: list[str],
    image_size: str,
    output: Path,
    contrast: int,
    saturation: int,
    line_strength: int,
    line_width: int,
) -> None:
    command = ["magick", *source]
    if line_strength:
        edge_args = [
            "-resize",
            f"{args.edge_scale}%",
            "-colorspace",
            "Gray",
            "-canny",
            f"0x1+{args.canny_low}%+{args.canny_high}%",
        ]
        if line_width:
            edge_args += ["-morphology", "Dilate", f"Disk:{line_width}"]
        command += [
            "(",
            "+clone",
            *edge_args,
            "-resize",
            f"{image_size}!",
            "-fx",
            f"1-({line_strength}/100)*u",
            ")",
            "-compose",
            "Multiply",
            "-composite",
        ]
    if contrast:
        command += ["-sigmoidal-contrast", f"{contrast}x{args.midpoint}%"]
    if saturation != 100:
        command += ["-modulate", f"100,{saturation},100"]
    subprocess.run([*command, str(output)], check=True)


def preview_candidate(output: Path, preview: str) -> None:
    for mode in ("braille", "block"):
        if preview in (mode, "both"):
            convert_logo(mode, output, None)


def candidate_outputs(args: Args) -> Iterator[tuple[Path, tuple[int, int, int, int]]]:
    combinations = itertools.product(
        args.contrast, args.saturation, args.line_strength, args.line_width
    )
    for index, settings in enumerate(combinations, 1):
        yield args.output_dir / f"candidate-{index:04d}.png", settings


def check_output(path: Path, force: bool) -> None:
    if path.is_symlink() or (path.exists() and not path.is_file()):
        sys.exit(f"Expected a regular output file: {path}")
    if not force and path.exists():
        sys.exit(f"Output already exists: {path}. Use --force to overwrite it.")


def generate_candidates(args: Args, source: list[str], image_size: str) -> None:
    manifest_path = args.output_dir / "candidates.tsv"
    check_output(manifest_path, args.force)
    for output, _ in candidate_outputs(args):
        check_output(output, args.force)

    with manifest_path.open(
        "w" if args.force else "x", encoding="utf-8", newline=""
    ) as manifest:
        manifest.write("file\tcontrast\tsaturation\tline_strength\tline_width\n")
        for output, settings in candidate_outputs(args):
            contrast, saturation, strength, width = settings
            create_candidate(
                args, source, image_size, output, contrast, saturation, strength, width
            )
            manifest.write(
                f"{output.name}\t{contrast}\t{saturation}\t{strength}\t{width}\n"
            )
            manifest.flush()
            print(
                f"{output} contrast={contrast} saturation={saturation} "
                f"line={strength} width={width}",
                flush=True,
            )
            preview_candidate(output, args.preview)


def main() -> None:
    args = parse_args()
    source = [str(args.input)]
    if args.crop:
        source += ["-crop", args.crop, "+repage"]
    image_size = image_dimensions(source)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    generate_candidates(args, source, image_size)


if __name__ == "__main__":
    main()
