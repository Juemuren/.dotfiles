#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26"]
# ///
"""Inspect, assemble and verify an organized ebook PDF with PyMuPDF."""

from __future__ import annotations

import argparse
import io
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, NoReturn

import pymupdf

META_KEYS = ("title", "author", "subject", "keywords", "creator", "producer")
SIZE_TOLERANCE = 0.5


def fail(message: str) -> NoReturn:
    raise SystemExit(f"error: {message}")


def parse_page_token(token: str, page_count: int) -> int:
    token = token.strip().lower()
    if token == "z":
        return page_count
    if not token.isdigit():
        fail(f"invalid page number: {token!r}")
    number = int(token)
    if not 1 <= number <= page_count:
        fail(f"page {number} out of range 1-{page_count}")
    return number


def parse_pages(spec: str, page_count: int) -> list[int]:
    """Turn a page spec such as ``3-12,15-z`` into 0-based page indexes."""
    indexes: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_text, end_text = part.split("-", 1)
            start = parse_page_token(start_text, page_count)
            end = parse_page_token(end_text, page_count)
            if start > end:
                fail(f"invalid page range: {part!r}")
            indexes.extend(range(start - 1, end))
        else:
            indexes.append(parse_page_token(part, page_count) - 1)
    if not indexes:
        fail(f"empty page selection: {spec!r}")
    return indexes


def load_bookmarks(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read bookmarks from {path}: {error}")
    if not isinstance(data, dict) or not isinstance(data.get("bookmarks"), list):
        fail(f"{path}: expected an object with a 'bookmarks' array")
    return data["bookmarks"]


def flatten_toc(
    entries: list[dict[str, Any]], page_count: int, level: int = 1
) -> list[list[Any]]:
    """Flatten nested bookmarks into PyMuPDF's [level, title, page] rows."""
    rows: list[list[Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            fail("bookmark entry must be an object")
        title = entry.get("title")
        page = entry.get("page")
        if not isinstance(title, str) or not title.strip():
            fail(f"bookmark title must be a non-empty string, got {title!r}")
        if not isinstance(page, int) or isinstance(page, bool):
            fail(f"bookmark {title!r}: page must be an integer, got {page!r}")
        page_number = int(page)
        if not 1 <= page_number <= page_count:
            fail(
                f"bookmark {title!r}: page {page} out of range 1-{page_count} "
                "(pages count from 1 in the processed file, cover included)"
            )
        rows.append([level, title, page_number])
        kids = entry.get("kids") or []
        if not isinstance(kids, list):
            fail(f"bookmark {title!r}: 'kids' must be an array")
        rows.extend(flatten_toc(kids, page_count, level + 1))
    return rows


def nest_toc(rows: list[list[Any]]) -> list[dict[str, Any]]:
    roots: list[dict[str, Any]] = []
    stack: list[tuple[int, list[dict[str, Any]]]] = []
    for level, title, page in rows:
        while stack and stack[-1][0] >= level:
            stack.pop()
        node: dict[str, Any] = {"title": title, "page": page}
        children = stack[-1][1] if stack else roots
        children.append(node)
        stack.append((level, node.setdefault("kids", [])))
    return roots


def unembedded_fonts(doc: pymupdf.Document) -> list[str]:
    missing: list[str] = []
    seen: set[int] = set()
    for page in doc:
        for font in page.get_fonts(full=True):
            xref = font[0]
            if xref in seen:
                continue
            seen.add(xref)
            if font[2] == "Type3":
                continue
            info = doc.extract_font(xref)
            if not info or not info[3]:
                missing.append(f"{font[3]} ({font[2]})")
    return missing


def page_size(page: pymupdf.Page) -> tuple[float, float]:
    return round(page.rect.width, 1), round(page.rect.height, 1)


def dominant_size(sizes: list[tuple[float, float]]) -> tuple[float, float]:
    return Counter(sizes).most_common(1)[0][0]


def read_metadata(doc: pymupdf.Document) -> dict[str, Any]:
    return dict(doc.metadata or {})


def format_size(size: tuple[float, float]) -> str:
    return f"{size[0]:g}x{size[1]:g}"


def parse_size(text: str) -> tuple[float, float]:
    parts = text.lower().replace("×", "x").split("x")
    if len(parts) != 2:
        fail(f"invalid page size: {text!r} (expected WIDTHxHEIGHT in points)")
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        fail(f"invalid page size: {text!r} (expected WIDTHxHEIGHT in points)")


def cmd_inspect(args: argparse.Namespace) -> int:
    doc = pymupdf.open(args.input)
    sizes: dict[tuple[float, float], list[int]] = {}
    text_pages: list[int] = []
    for index in range(len(doc)):
        page = doc[index]
        sizes.setdefault(page_size(page), []).append(index + 1)
        if page.get_text().strip():
            text_pages.append(index + 1)
    report = {
        "file": str(args.input),
        "pages": len(doc),
        "page_sizes": [
            {"size": format_size(size), "pages": indexes}
            for size, indexes in sizes.items()
        ],
        "metadata": {key: read_metadata(doc).get(key) for key in META_KEYS},
        "text_layer": {
            "pages_with_text": len(text_pages),
            "pages": len(doc),
            "first_page_with_text": text_pages[0] if text_pages else None,
        },
        "bookmarks": nest_toc(doc.get_toc(simple=True)),
        "unembedded_fonts": unembedded_fonts(doc),
        "repaired": getattr(doc, "is_repaired", False),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    source = pymupdf.open(args.input)
    source_pages = len(source)
    indexes = (
        parse_pages(args.pages, source_pages)
        if args.pages
        else list(range(source_pages))
    )

    geometry = dominant_size([page_size(source[index]) for index in indexes])
    output = pymupdf.open()

    if args.cover:
        cover = pymupdf.open(args.cover)
        if len(cover) != 1:
            fail(f"cover must be a single page, got {len(cover)}")
        cover_size = page_size(cover[0])
        if any(
            abs(actual - expected) > SIZE_TOLERANCE
            for actual, expected in zip(cover_size, geometry, strict=True)
        ):
            fail(
                f"cover page size {format_size(cover_size)} does not match body "
                f"page size {format_size(geometry)}; regenerate it against this book"
            )
        output.insert_pdf(cover)

    run_start = indexes[0]
    run_end = indexes[0]
    for index in indexes[1:] + [None]:
        if index is not None and index == run_end + 1:
            run_end = index
            continue
        output.insert_pdf(source, from_page=run_start, to_page=run_end)
        if index is not None:
            run_start = run_end = index

    source_metadata = read_metadata(source)
    metadata = {key: value for key in META_KEYS if (value := source_metadata.get(key))}
    if args.title is not None:
        metadata["title"] = args.title
    if args.author is not None:
        metadata["author"] = args.author
    if metadata:
        output.set_metadata(metadata)

    total = len(output)
    if args.bookmarks:
        rows = flatten_toc(load_bookmarks(args.bookmarks), total)
        output.set_toc(rows)
    elif source.get_toc(simple=True) and not args.pages:
        # Keep the original outline when nothing was removed or reordered.
        output.set_toc(source.get_toc(simple=True))

    output.save(args.output, garbage=3, deflate=True)
    output.close()

    with pymupdf.open(args.output) as written:
        if getattr(written, "is_repaired", False):
            fail(f"{args.output} required repair after writing; check the inputs")
        print(
            f"written: {args.output} "
            f"({len(written)} pages, {format_size(geometry)}, "
            f"{len(written.get_toc(simple=True))} bookmarks)"
        )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    doc = pymupdf.open(args.input)
    problems: list[str] = []

    if getattr(doc, "is_repaired", False):
        problems.append("file structure was repaired while opening")

    if args.expect_pages is not None and len(doc) != args.expect_pages:
        problems.append(f"page count {len(doc)} != expected {args.expect_pages}")

    sizes = [page_size(page) for page in doc]
    reference = dominant_size(sizes)
    if args.expect_size:
        expected_size = parse_size(args.expect_size)
        if any(
            abs(actual - expected) > SIZE_TOLERANCE
            for actual, expected in zip(reference, expected_size, strict=True)
        ):
            problems.append(
                f"body page size {format_size(reference)} "
                f"!= expected {format_size(expected_size)}"
            )
    if sizes and any(
        abs(actual - expected) > SIZE_TOLERANCE
        for actual, expected in zip(sizes[0], reference, strict=True)
    ):
        problems.append(
            f"cover page size {format_size(sizes[0])} "
            f"!= body size {format_size(reference)}"
        )
    outliers = sum(1 for size in sizes[1:] if size != reference)
    if outliers:
        print(f"note: {outliers} page(s) differ slightly from {format_size(reference)}")

    missing_fonts = unembedded_fonts(doc)
    if missing_fonts:
        problems.append("fonts not embedded: " + ", ".join(missing_fonts))

    for page_number in args.spot_pages or []:
        if not 1 <= page_number <= len(doc):
            problems.append(f"spot page {page_number} out of range 1-{len(doc)}")
        elif not doc[page_number - 1].get_text().strip():
            problems.append(f"spot page {page_number} has no extractable text")

    if args.bookmarks:
        expected_rows = flatten_toc(load_bookmarks(args.bookmarks), len(doc))
        actual_rows = [list(row) for row in doc.get_toc(simple=True)]
        if actual_rows != expected_rows:
            problems.append(
                "bookmarks differ from source: "
                f"expected {len(expected_rows)} entries, found {len(actual_rows)}"
            )

    metadata = read_metadata(doc)
    if args.title is not None and metadata.get("title") != args.title:
        problems.append(f"title {metadata.get('title')!r} != {args.title!r}")
    if args.author is not None and metadata.get("author") != args.author:
        problems.append(f"author {metadata.get('author')!r} != {args.author!r}")

    if problems:
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)
        return 1
    print(
        f"ok: {args.input} ({len(doc)} pages, "
        f"{format_size(reference)}, "
        f"{len(doc.get_toc(simple=True))} bookmarks, fonts embedded)"
    )
    return 0


def cmd_text(args: argparse.Namespace) -> int:
    doc = pymupdf.open(args.input)
    indexes = parse_pages(args.pages, len(doc)) if args.pages else list(range(len(doc)))
    pages = [doc[index].get_text() for index in indexes]
    sys.stdout.write("\f".join(pages))
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    doc = pymupdf.open(args.input)
    if not 1 <= args.page <= len(doc):
        fail(f"page {args.page} out of range 1-{len(doc)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pixmap = doc[args.page - 1].get_pixmap(dpi=args.dpi)
    pixmap.save(str(args.output))
    print(f"rendered: {args.output} (page {args.page}, {pixmap.width}x{pixmap.height})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        prog=program,
        description="Inspect, extract, assemble and verify an organized ebook PDF.",
        epilog=(
            "Examples:\n"
            f"  {program} inspect book.pdf\n"
            f"  {program} text book.pdf --pages 5-7\n"
            f"  {program} render book.pdf 5 -o page5.png --dpi 120\n"
            f"  {program} build book.pdf --pages 3-12,15-z --cover cover.pdf "
            "--bookmarks toc.json --title '书名' --author '作者' -o out.pdf\n"
            f"  {program} verify out.pdf --expect-pages 198 --bookmarks toc.json "
            "--title '书名' --author '作者' --spot-pages 2,100,198\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)

    inspect = commands.add_parser(
        "inspect", help="report pages, text, fonts, bookmarks"
    )
    inspect.add_argument("input", type=Path)
    inspect.set_defaults(func=cmd_inspect)

    text = commands.add_parser("text", help="extract text, pages separated by \\f")
    text.add_argument("input", type=Path)
    text.add_argument("--pages", help="pages to read, e.g. 5-7 (default: all pages)")
    text.set_defaults(func=cmd_text)

    render = commands.add_parser("render", help="render one page to an image")
    render.add_argument("input", type=Path)
    render.add_argument("page", type=int, help="page number, 1-based")
    render.add_argument("-o", "--output", type=Path, required=True)
    render.add_argument("--dpi", type=int, default=150)
    render.set_defaults(func=cmd_render)

    build = commands.add_parser("build", help="rebuild the PDF in the target order")
    build.add_argument("input", type=Path)
    build.add_argument(
        "--pages",
        help="pages to keep, in final order, e.g. 3-12,15-z (default: all pages)",
    )
    build.add_argument("--cover", type=Path, help="single-page cover PDF to prepend")
    build.add_argument(
        "--bookmarks",
        type=Path,
        help="bookmarks JSON; pages count from 1 in the processed file",
    )
    build.add_argument("--title", help="metadata title; keeps the old value if omitted")
    build.add_argument(
        "--author", help="metadata author; keeps the old value if omitted"
    )
    build.add_argument("-o", "--output", type=Path, required=True)
    build.set_defaults(func=cmd_build)

    verify = commands.add_parser("verify", help="check the finished PDF")
    verify.add_argument("input", type=Path)
    verify.add_argument("--expect-pages", type=int)
    verify.add_argument("--expect-size", help="page size in points, e.g. 360x540")
    verify.add_argument("--bookmarks", type=Path, help="bookmarks JSON to compare")
    verify.add_argument("--title", help="expected metadata title")
    verify.add_argument("--author", help="expected metadata author")
    verify.add_argument(
        "--spot-pages",
        help="comma-separated pages that must expose text, e.g. 2,100,198",
    )
    verify.set_defaults(func=cmd_verify)

    return parser


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()
    if args.command == "verify" and getattr(args, "spot_pages", None):
        try:
            args.spot_pages = [int(part) for part in args.spot_pages.split(",")]
        except ValueError:
            fail(f"invalid --spot-pages: {args.spot_pages!r}")
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
