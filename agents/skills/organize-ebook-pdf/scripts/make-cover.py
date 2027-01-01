#!/usr/bin/env python3

"""Render the skill's SVG cover template into a single-page PDF (or PNG).

The cover page keeps the exact physical size of the book page it will be
prepended to, so the finished PDF never mixes page formats.
"""

from __future__ import annotations

import argparse
import locale
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from html import escape
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = SKILL_DIR / "assets" / "cover.svg"

# Design height of the template; the width follows the target page aspect ratio.
DESIGN_HEIGHT = 2400
DEFAULT_PAGE_SIZE = (360.0, 540.0)  # points, 2:3 fallback when no book is given
PAGE_SIZE_RE = re.compile(r"Page(?:\s+\d+)?\s+size:\s+([\d.]+)\s+x\s+([\d.]+)\s+pts")
META_KEYS = ("Title", "Author")


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description="Render a book cover from the skill's SVG template.",
        epilog=(
            f"Examples:\n"
            f"  {program} --title '书名' --author '作者' --year 2009 --like book.pdf -o cover.pdf\n"
            f"  {program} --title '书名' --page-size 420x595 -o cover.png\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--title", help="book title; defaults to the --like file metadata"
    )
    parser.add_argument("--author", help="author; defaults to the --like file metadata")
    parser.add_argument(
        "--year", help="edition or publication year; omitted leaves the line blank"
    )
    parser.add_argument(
        "--like",
        type=Path,
        help="existing PDF to copy page size from (also a metadata fallback)",
    )
    parser.add_argument(
        "--page-size",
        default=None,
        help="cover page size in points, e.g. 360x540 (default: taken from --like, "
        "else 360x540)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("cover.pdf"),
        help="output file; .pdf matches the body page size, .png renders pixels "
        "(default: cover.pdf)",
    )
    parser.add_argument("--font", help="font family used by the template")
    parser.add_argument(
        "--template",
        type=Path,
        default=TEMPLATE_PATH,
        help="SVG template with @TITLE@ / @AUTHOR@ / @YEAR@ placeholders",
    )
    return parser


def run(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode != 0:
        raise SystemExit(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            f"{decode(result.stderr)}"
        )
    return decode(result.stdout)


def decode(data: bytes) -> str:
    """Decode tool output that may mix UTF-8 text with locale-encoded dates."""
    for encoding in ("utf-8", locale.getpreferredencoding(False)):
        try:
            return data.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", errors="replace")


def pdf_info(path: Path) -> str:
    return run(["pdfinfo", "-enc", "UTF-8", str(path)])


def metadata(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in pdf_info(path).splitlines():
        key, _, value = line.partition(":")
        if key.strip() in META_KEYS and value.strip():
            values[key.strip()] = value.strip()
    return values


def page_size(path: Path) -> tuple[float, float]:
    info = run(["pdfinfo", "-enc", "UTF-8", str(path)])
    pages_match = re.search(r"^Pages:\s+(\d+)", info, flags=re.MULTILINE)
    sizes = PAGE_SIZE_RE.findall(info)
    if pages_match and int(pages_match.group(1)) > 1:
        all_info = run(
            [
                "pdfinfo",
                "-enc",
                "UTF-8",
                "-f",
                "1",
                "-l",
                pages_match.group(1),
                str(path),
            ]
        )
        sizes = PAGE_SIZE_RE.findall(all_info) or sizes
    if not sizes:
        raise SystemExit(f"cannot read page size from {path}")
    (width, height), _ = Counter(sizes).most_common(1)[0]
    return float(width), float(height)


def parse_page_size(text: str) -> tuple[float, float]:
    match = re.fullmatch(r"\s*([\d.]+)\s*[xX×]\s*([\d.]+)\s*", text)
    if not match:
        raise SystemExit(
            f"invalid page size: {text!r} (expected WIDTHxHEIGHT in points)"
        )
    return float(match.group(1)), float(match.group(2))


def find_font() -> str:
    if os.name == "nt" or Path("C:/Windows/Fonts/msyh.ttc").exists():
        return "Microsoft YaHei"
    for candidate in (
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "SimSun",
        "WenQuanYi Zen Hei",
    ):
        result = subprocess.run(
            ["fc-match", "-f", "%{family}", candidate],
            capture_output=True,
            text=True,
            check=False,
        )
        if candidate in result.stdout:
            return candidate
    return "sans-serif"


def render_svg(template: Path, values: dict[str, str], target: Path) -> None:
    content = template.read_text(encoding="utf-8")
    for key, value in values.items():
        content = content.replace(f"@{key}@", value)
    target.write_text(content, encoding="utf-8")


def main() -> int:
    args = build_parser().parse_args()
    if shutil.which("magick") is None:
        raise SystemExit("ImageMagick (magick) is required")

    fallback = metadata(args.like) if args.like else {}
    title = args.title if args.title is not None else fallback.get("Title", "")
    author = args.author if args.author is not None else fallback.get("Author", "")

    if args.page_size:
        width_pt, height_pt = parse_page_size(args.page_size)
    elif args.like:
        width_pt, height_pt = page_size(args.like)
    else:
        width_pt, height_pt = DEFAULT_PAGE_SIZE

    design_width = round(DESIGN_HEIGHT * width_pt / height_pt)
    values = {
        "W": str(design_width),
        "H": str(DESIGN_HEIGHT),
        "CX": str(design_width // 2),
        "FONT": escape(args.font or find_font(), quote=True),
        "TITLE": escape(title),
        "AUTHOR": escape(author),
        "YEAR": escape(args.year or ""),
    }

    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        svg_path = tmp_dir / "cover.svg"
        png_path = tmp_dir / "cover.png"
        render_svg(args.template, values, svg_path)
        run(["magick", "-background", "none", str(svg_path), str(png_path)])

        if output.suffix.lower() == ".png":
            shutil.copyfile(png_path, output)
        else:
            # Pixel-to-point density keeps the PDF page at the target size.
            density = DESIGN_HEIGHT / height_pt * 72.0
            run(
                [
                    "magick",
                    "-units",
                    "PixelsPerInch",
                    "-density",
                    f"{density:.6f}",
                    str(png_path),
                    str(output),
                ]
            )

    print(f"cover written: {output} ({width_pt:g}x{height_pt:g} pt)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
