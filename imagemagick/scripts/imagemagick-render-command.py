#!/usr/bin/env python3
"""Run a program directly and render its command and output with ImageMagick."""

import argparse
import os
import shlex
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path


class Args(argparse.Namespace):
    command: list[str]
    output_path: Path
    width: int
    font: str
    background_color: str
    command_color: str
    result_color: str
    show_exit_code: bool
    exit_code_color: str
    command_font_size: int
    result_font_size: int


def parse_args() -> Args:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} -o out.png -- echo hello",
        f"{program} --show-exit-code -- git status",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="Program and arguments, after all image options",
    )
    parser.add_argument(
        "-o",
        "--output-path",
        type=Path,
        default=Path("record.png"),
        help="Output image",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=1600,
        help="Image width in pixels",
    )
    parser.add_argument(
        "--font",
        default="C:/Windows/Fonts/consola.ttf",
        help="Font file",
    )
    parser.add_argument(
        "--show-exit-code",
        action="store_true",
        help="Append the exit code",
    )

    colors = parser.add_argument_group("Colors")
    colors.add_argument(
        "--background-color",
        default="#14202d",
        help="Image background",
    )
    colors.add_argument(
        "--command-color",
        default="#e8f0f7",
        help="Command text",
    )
    colors.add_argument(
        "--result-color",
        default="#8de2a2",
        help="Program output",
    )
    colors.add_argument(
        "--exit-code-color",
        default="#8b98a5",
        help="Exit code",
    )

    sizes = parser.add_argument_group(
        "Font sizes in points",
    )
    sizes.add_argument(
        "--command-font-size",
        type=int,
        default=28,
        help="Command text",
    )
    sizes.add_argument(
        "--result-font-size",
        type=int,
        default=31,
        help="Output and exit code",
    )

    args = parser.parse_args(namespace=Args())
    if args.command[:1] == ["--"]:
        args.command.pop(0)
    if not args.command:
        parser.error("Expected a program to run.")
    if not 1 <= args.width <= 10000:
        parser.error("--width must be between 1 and 10000")
    if not 1 <= args.command_font_size <= 200:
        parser.error("--command-font-size must be between 1 and 200")
    if not 1 <= args.result_font_size <= 200:
        parser.error("--result-font-size must be between 1 and 200")
    return args


def escape_text(text: str) -> str:
    # Prevent ImageMagick from expanding properties or reading text from a file.
    text = text.replace("\\", "\\\\").replace("%", "%%")
    return "\\" + text if text.startswith("@") else text


@dataclass(frozen=True, slots=True)
class Section:
    lines: tuple[str, ...]
    color: str
    size: int
    spacing: int
    gap_after: int = 0

    @property
    def advance(self) -> int:
        return len(self.lines) * self.spacing + self.gap_after

    def annotate(self, x: int, y: int) -> Iterator[str]:
        yield from ("-fill", self.color, "-pointsize", str(self.size))
        for index, line in enumerate(self.lines):
            if line:
                yield from (
                    "-annotate",
                    f"+{x}+{y + index * self.spacing}",
                    escape_text(line),
                )


def record_sections(
    args: Args, result: subprocess.CompletedProcess[str]
) -> Iterator[Section]:
    if os.name == "nt":
        command = subprocess.list2cmdline(args.command)
    else:
        command = shlex.join(args.command)

    yield Section(
        lines=tuple(
            ("> " if index == 0 else "∙ ") + line
            for index, line in enumerate(command.splitlines())
        ),
        color=args.command_color,
        size=args.command_font_size,
        spacing=args.command_font_size + 14,
        gap_after=36,
    )

    size = args.result_font_size
    spacing = size + 15
    if result.stdout:
        yield Section(
            tuple(result.stdout.splitlines()), args.result_color, size, spacing
        )
    if args.show_exit_code:
        yield Section(
            (f"exit code: {result.returncode}",), args.exit_code_color, size, spacing
        )


def render_record(args: Args, result: subprocess.CompletedProcess[str]) -> None:
    margin = 40
    sections = tuple(record_sections(args, result))
    baselines = tuple(
        accumulate(
            (section.advance for section in sections[:-1]),
            initial=margin + sections[0].size,
        )
    )
    last = sections[-1]
    height = baselines[-1] + (len(last.lines) - 1) * last.spacing + margin
    draw = (
        token
        for section, y in zip(sections, baselines, strict=True)
        for token in section.annotate(margin, y)
    )

    args.output_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "magick",
            "-size",
            f"{args.width}x{height}",
            f"xc:{args.background_color}",
            "-font",
            args.font,
            *draw,
            str(args.output_path),
        ],
        check=True,
    )


def main() -> int:
    args = parse_args()
    result = subprocess.run(
        args.command,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
    )
    render_record(args, result)
    print(f"Generated {args.output_path}")
    return result.returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(str(error))
    except subprocess.CalledProcessError as error:
        sys.exit(f"ImageMagick failed with exit code {error.returncode}.")
