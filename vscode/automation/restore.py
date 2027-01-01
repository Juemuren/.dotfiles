#!/usr/bin/env python3
"""Restore VS Code extensions recorded in module profiles."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.profiles import GLOBAL_PROFILE_NAME, profile_names, vscode_dirs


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


def code_command(*arguments: str) -> list[str]:
    # VS Code installs a .cmd wrapper on Windows, which CreateProcess cannot run directly.
    command = ["code", *arguments]
    if sys.platform == "win32":
        return ["cmd", "/c", *command]
    return command


def install_extensions(
    profiles_dir: Path, profile_name: str, *, use_profile: bool
) -> int:
    extensions_file = profiles_dir / profile_name / "extensions.txt"
    for extension in extensions_file.read_text(encoding="utf-8").splitlines():
        arguments = ["--install-extension", extension]
        if use_profile:
            arguments += ["--profile", profile_name]
        result = subprocess.run(code_command(*arguments), check=False)
        if result.returncode != 0:
            return result.returncode
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        vscode_dirs()
        if args.profile_name == GLOBAL_PROFILE_NAME:
            return install_extensions(
                args.profiles_dir, GLOBAL_PROFILE_NAME, use_profile=False
            )
        if args.profile_name == "all":
            result = install_extensions(
                args.profiles_dir, GLOBAL_PROFILE_NAME, use_profile=False
            )
            if result != 0:
                return result
            for profile_name in profile_names(args.profiles_dir):
                result = install_extensions(
                    args.profiles_dir, profile_name, use_profile=True
                )
                if result != 0:
                    return result
            return 0
        return install_extensions(
            args.profiles_dir, args.profile_name, use_profile=True
        )
    except (OSError, RuntimeError) as error:
        print(f"{parser.prog}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
