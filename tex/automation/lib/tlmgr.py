"""Helpers for invoking tlmgr across platforms."""

from __future__ import annotations

import sys


def tlmgr_command(*arguments: str) -> list[str]:
    # TeX Live installs a .bat wrapper on Windows, which CreateProcess cannot run directly.
    command = ["tlmgr", *arguments]
    if sys.platform == "win32":
        return ["cmd", "/c", *command]
    return command
