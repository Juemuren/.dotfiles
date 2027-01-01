"""Shared VS Code profile helpers for automation scripts."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

GLOBAL_PROFILE_NAME = "global"
VSCODE_HOME_TARGET = "~"


def vscode_dirs() -> tuple[Path, str]:
    """Return the local VS Code user directory and its mise config target."""
    if sys.platform == "win32":
        user_dir = Path(os.environ["APPDATA"]) / "Code" / "User"
        user_target = f"{VSCODE_HOME_TARGET}/AppData/Roaming/Code/User"
        return user_dir, user_target
    if sys.platform.startswith("linux"):
        config_home = os.environ.get("XDG_CONFIG_HOME")
        user_dir = Path(config_home or Path.home() / ".config") / "Code" / "User"
        config_target = config_home or f"{VSCODE_HOME_TARGET}/.config"
        return user_dir, f"{config_target}/Code/User"
    raise RuntimeError(f"Unsupported platform: {sys.platform}")


def extract_profile_id(profile_name: str) -> str:
    """Return the storage location id for a named VS Code profile."""
    user_dir, _ = vscode_dirs()
    storage_file = user_dir / "globalStorage" / "storage.json"
    storage = json.loads(storage_file.read_text(encoding="utf-8"))
    for profile in storage.get("userDataProfiles", []):
        if profile.get("name") != profile_name:
            continue
        location = profile.get("location")
        if isinstance(location, str):
            return location
        break
    raise ValueError(f"profile not found: {profile_name}")


def profile_names(profiles_dir: Path) -> list[str]:
    """List non-global profile directory names in sorted order."""
    return [
        entry.name
        for entry in sorted(profiles_dir.iterdir(), key=lambda path: path.name)
        if entry.is_dir()
        and not entry.name.startswith(".")
        and entry.name != GLOBAL_PROFILE_NAME
    ]
