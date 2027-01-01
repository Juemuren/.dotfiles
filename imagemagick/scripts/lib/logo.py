"""Shared Chafa logo conversion helpers for ImageMagick scripts."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

LogoMode = Literal["braille", "block"]


def convert_logo(mode: LogoMode, source: Path, output: Path | None = None) -> None:
    """Convert an image to a Chafa logo, printing to stdout when output is None."""
    command = [
        "chafa",
        "--format",
        "symbols",
        "--symbols",
        mode,
        "--colors",
        "none" if mode == "braille" else "full",
        "--size",
        "48x24",
        "--polite",
        "on",
        str(source),
    ]
    if output is None:
        subprocess.run(command, check=True)
    else:
        with output.open("xb") as handle:
            subprocess.run(command, stdout=handle, check=True)
