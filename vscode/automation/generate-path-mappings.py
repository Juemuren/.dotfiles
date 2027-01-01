#!/usr/bin/env python3
"""Generate VS Code profile path mappings for mise dotfiles."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.profiles import extract_profile_id, profile_names, vscode_dirs


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(f"Example:\n  {program} profiles mise.local.toml"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "profiles_dir",
        type=Path,
        help="directory containing VS Code profiles",
    )
    parser.add_argument(
        "output_file",
        type=Path,
        help="mise config file to write",
    )
    return parser


def write_profile_config(
    output_file: Path, user_target: str, profile_name: str
) -> None:
    profile_id = extract_profile_id(profile_name)
    key = f'dotfiles."{user_target}/profiles/{profile_id}/settings.json"'
    commands = (
        [
            "mise",
            "config",
            "set",
            "--file",
            str(output_file),
            f"{key}.source",
            f"profiles/{profile_name}/settings.jsonc",
        ],
        [
            "mise",
            "config",
            "set",
            "--file",
            str(output_file),
            f"{key}.mode",
            "symlink",
        ],
    )
    for command in commands:
        subprocess.run(command, check=True)


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        _, user_target = vscode_dirs()
        args.output_file.write_text("", encoding="utf-8")
        for profile_name in profile_names(args.profiles_dir):
            write_profile_config(args.output_file, user_target, profile_name)
    except (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return getattr(error, "returncode", None) or 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
