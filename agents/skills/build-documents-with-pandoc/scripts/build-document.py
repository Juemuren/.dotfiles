#!/usr/bin/env python3

"""Build a PDF from Markdown with Pandoc and the skill's Typst template."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = SKILL_DIR / "assets" / "default.typ"
FONT_VARIABLES = ("mainfont", "latinfont", "cjkfont", "codefont", "mathfont")
PROBE_TEMPLATE = "".join(
    f"@@{key}\n$for({key})$${key}$\n$endfor$\n" for key in FONT_VARIABLES
)


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} document.md",
        f"{program} document.md -o out.pdf --theme mocha --toc --toc-depth 2",
        f"{program} document.md -- -V fontsize=12pt",
    )
    parser = argparse.ArgumentParser(
        description=(
            "Build a PDF from Markdown with Pandoc, the skill's Typst template, "
            "and a Catppuccin theme."
        ),
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("input", type=Path, help="Markdown input file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output PDF path (default: input path with .pdf extension)",
    )
    parser.add_argument(
        "--theme",
        choices=("latte", "mocha"),
        default="latte",
        help="Catppuccin theme (default: latte)",
    )
    parser.add_argument(
        "--toc", action="store_true", help="include a table of contents"
    )
    parser.add_argument(
        "--toc-depth",
        type=int,
        metavar="N",
        help="table of contents depth (only used with --toc)",
    )
    return parser


def effective_fonts(
    input_path: Path, extra: list[str]
) -> tuple[dict[str, list[str]], str | None]:
    """Inspect font variables after Pandoc metadata, defaults and filters."""
    with tempfile.TemporaryDirectory(prefix="pandoc-font-probe-") as temp_dir:
        temp_path = Path(temp_dir)
        probe_template = temp_path / "fonts.template"
        probe_output = temp_path / "fonts.out"
        probe_template.write_text(PROBE_TEMPLATE, encoding="utf-8")
        command = [
            "pandoc",
            str(input_path),
            *extra,
            "--standalone",
            "-t",
            "typst",
            f"--template={probe_template}",
            "-o",
            str(probe_output),
        ]
        result = subprocess.run(
            command,
            cwd=input_path.parent,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if result.returncode != 0:
            return {}, result.stderr.strip() or "pandoc font probe failed"
        lines = probe_output.read_text(encoding="utf-8").splitlines()

    fonts: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("@@"):
            current = stripped[2:]
            continue
        if current is not None and stripped:
            fonts.setdefault(current, []).append(stripped)
    return fonts, None


def unavailable_fonts(fonts: dict[str, list[str]], program: str) -> list[str]:
    """Return requested fonts that Typst cannot find."""
    if not fonts:
        return []
    result = subprocess.run(
        ["typst", "fonts"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        print(
            f"{program}: warning: `typst fonts` failed; skipping font check",
            file=sys.stderr,
        )
        return []
    available = {
        line.strip().casefold() for line in result.stdout.splitlines() if line.strip()
    }
    requested = [name for values in fonts.values() for name in values]
    missing: list[str] = []
    for name in requested:
        if name.casefold() not in available and name not in missing:
            missing.append(name)
    return missing


def resolve_theme(
    theme: str, input_dir: Path
) -> tuple[str, str, tempfile.TemporaryDirectory[str] | None]:
    """Return (Typst root, theme-file argument, optional staging cleanup)."""
    theme_path = SKILL_DIR / "assets" / "themes" / f"catppuccin-{theme}.tmTheme"
    if not theme_path.is_file():
        raise FileNotFoundError(f"theme file not found: {theme_path}")

    if os.name != "nt":
        return "/", theme_path.resolve().as_posix(), None

    theme_drive = os.path.splitdrive(str(theme_path.resolve()))[0]
    input_drive = os.path.splitdrive(str(input_dir))[0]
    if theme_drive.lower() == input_drive.lower():
        root = Path(theme_drive + "/")
        relative = theme_path.resolve().relative_to(root).as_posix()
        return f"{theme_drive}/", f"/{relative}", None

    staging = tempfile.TemporaryDirectory(prefix="pandoc-theme-", dir=input_dir)
    staged_path = Path(staging.name) / theme_path.name
    shutil.copy2(theme_path, staged_path)
    root = Path(input_drive + "/")
    relative = staged_path.resolve().relative_to(root).as_posix()
    return f"{input_drive}/", f"/{relative}", staging


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args, extra = parser.parse_known_args(argv)
    if extra and extra[0] == "--":
        extra = extra[1:]

    program = Path(sys.argv[0]).name
    input_path = args.input.expanduser().resolve()
    if not input_path.is_file():
        print(f"{program}: input file not found: {args.input}", file=sys.stderr)
        return 1

    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else input_path.with_suffix(".pdf")
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fonts, probe_error = effective_fonts(input_path, extra)
    if probe_error:
        print(
            f"{program}: warning: unable to inspect fonts: {probe_error}",
            file=sys.stderr,
        )
    missing_fonts = unavailable_fonts(fonts, program)
    if missing_fonts:
        print(
            f"{program}: unavailable font(s): {', '.join(missing_fonts)}",
            file=sys.stderr,
        )
        print(f"{program}: run `typst fonts` to list available fonts", file=sys.stderr)
        return 1

    try:
        root, theme_arg, staging = resolve_theme(args.theme, input_path.parent)
    except FileNotFoundError as error:
        print(f"{program}: {error}", file=sys.stderr)
        return 1

    try:
        command = [
            "pandoc",
            str(input_path),
            "-o",
            str(output_path),
            "--pdf-engine=typst",
            f"--template={TEMPLATE_PATH}",
            f"--resource-path={input_path.parent}",
            f"--pdf-engine-opt=--root={root}",
            "-V",
            f"theme={args.theme}",
            "-V",
            f"theme-file={theme_arg}",
        ]
        if args.toc:
            command.append("--toc")
            if args.toc_depth is not None:
                command.append(f"--toc-depth={args.toc_depth}")
        command.extend(extra)
        try:
            result = subprocess.run(command, cwd=input_path.parent, check=False)
        except FileNotFoundError as error:
            print(f"{program}: {error}", file=sys.stderr)
            return 1
        return result.returncode
    finally:
        if staging is not None:
            staging.cleanup()


if __name__ == "__main__":
    sys.exit(main())
