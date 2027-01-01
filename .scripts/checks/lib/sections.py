"""Update marker-delimited sections in documentation and config files."""

from __future__ import annotations

import re
from pathlib import Path

MARKER_TEMPLATES = {
    ".md": ("<!-- {marker}:BEGIN -->", "<!-- {marker}:END -->"),
    ".toml": ("# {marker}:BEGIN", "# {marker}:END"),
}


def update_section(path: Path, marker: str, content: str) -> None:
    """Replace the content between the marker pair in a file."""
    try:
        begin_template, end_template = MARKER_TEMPLATES[path.suffix]
    except KeyError as error:
        raise ValueError(f"unsupported section file: {path}") from error

    begin = begin_template.format(marker=marker)
    end = end_template.format(marker=marker)
    pattern = re.compile(re.escape(begin) + r".*" + re.escape(end), re.DOTALL)
    text = path.read_text(encoding="utf-8")
    updated, replacements = pattern.subn(lambda _: f"{begin}\n{content}\n{end}", text)
    if replacements == 0:
        raise ValueError(f"section markers not found in {path}: {marker}")
    path.write_text(updated, encoding="utf-8", newline="\n")
