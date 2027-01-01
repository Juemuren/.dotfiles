#!/usr/bin/env python3
"""Record installed VS Code extensions into module profiles."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.profiles import (
    GLOBAL_PROFILE_NAME,
    extract_profile_id,
    profile_names,
    vscode_dirs,
)

GLOBAL_EXTENSIONS_FILE = Path.home() / ".vscode/extensions/extensions.json"
IGNORED_PROFILE_EXTENSIONS = ("github.copilot-chat",)


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(f"Examples:\n  {program} profiles all\n  {program} profiles web"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "profiles_dir",
        type=Path,
        help="directory containing VS Code profiles",
    )
    parser.add_argument(
        "profile_name",
        help="profile name, 'global', or 'all'",
    )
    return parser


def is_application_scoped_gallery(entry: dict[str, Any]) -> bool:
    metadata = entry["metadata"]
    return (
        metadata.get("isApplicationScoped") is True
        and metadata.get("source") == "gallery"
    )


def load_extensions(path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    return entries


def global_extension_ids() -> list[str]:
    entries = load_extensions(GLOBAL_EXTENSIONS_FILE)
    return sorted(
        entry["identifier"]["id"]
        for entry in entries
        if is_application_scoped_gallery(entry)
    )


def profile_extension_ids(profile_name: str) -> list[str]:
    user_dir, _ = vscode_dirs()
    profile_id = extract_profile_id(profile_name)
    profile_file = user_dir / "profiles" / profile_id / "extensions.json"
    entries = load_extensions(profile_file)
    global_entries = load_extensions(GLOBAL_EXTENSIONS_FILE)
    global_ids = {
        entry["identifier"]["id"]
        for entry in global_entries
        if is_application_scoped_gallery(entry)
    }
    ignored = set(IGNORED_PROFILE_EXTENSIONS)
    return sorted(
        entry["identifier"]["id"]
        for entry in entries
        if entry["metadata"].get("isApplicationScoped") is not True
        and entry["metadata"].get("source") == "gallery"
        and entry["identifier"]["id"] not in ignored
        and entry["identifier"]["id"] not in global_ids
    )


def write_extensions(
    profiles_dir: Path, profile_name: str, extensions: list[str]
) -> None:
    target = profiles_dir / profile_name / "extensions.txt"
    content = "".join(f"{extension}\n" for extension in extensions)
    target.write_text(content, encoding="utf-8", newline="\n")


def extract_global_extensions(profiles_dir: Path) -> None:
    write_extensions(profiles_dir, GLOBAL_PROFILE_NAME, global_extension_ids())


def extract_profile_extensions(profiles_dir: Path, profile_name: str) -> None:
    write_extensions(profiles_dir, profile_name, profile_extension_ids(profile_name))


def extract_all_extensions(profiles_dir: Path) -> None:
    extract_global_extensions(profiles_dir)
    for profile_name in profile_names(profiles_dir):
        extract_profile_extensions(profiles_dir, profile_name)


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        vscode_dirs()
        if args.profile_name == GLOBAL_PROFILE_NAME:
            extract_global_extensions(args.profiles_dir)
        elif args.profile_name == "all":
            extract_all_extensions(args.profiles_dir)
        else:
            extract_profile_extensions(args.profiles_dir, args.profile_name)
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
    ) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
