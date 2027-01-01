#!/usr/bin/env python3
"""Remove stale symlinks created by mise dotfiles."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ENV_PATTERN = re.compile(r"\{\{\s*env\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
WINDOWS_EXTENDED_PREFIX = "\\\\?\\"


def expand_home(text: str) -> str:
    if text == "~":
        return str(Path.home())
    if text.startswith(("~/", "~\\")):
        return str(Path.home()) + text[1:]
    return text


def normalize(path: str | os.PathLike[str]) -> str:
    text = expand_home(os.fspath(path)).removeprefix(WINDOWS_EXTENDED_PREFIX)
    return os.path.normcase(os.path.abspath(text))


def is_under(path: str, root: str) -> bool:
    try:
        return os.path.commonpath((path, root)) == root
    except ValueError:
        return False


def expand_target(expression: str) -> Path | None:
    expression = expand_home(expression)

    match = ENV_PATTERN.search(expression)
    if match:
        missing = [
            m.group(1)
            for m in ENV_PATTERN.finditer(expression)
            if m.group(1) not in os.environ
        ]
        if missing:
            return None
        expression = ENV_PATTERN.sub(lambda m: os.environ[m.group(1)], expression)

    target = Path(expression)
    if "{{" in expression or not target.is_absolute():
        return None
    return target


def is_target_key(key: str) -> bool:
    return key.startswith(("~", "/", "{{"))


def iter_targets(document: dict[str, object]) -> list[tuple[str, str | None]]:
    targets: list[tuple[str, str | None]] = []

    groups = document.get("dotfile_groups")
    if isinstance(groups, dict):
        for spec in groups.values():
            if isinstance(spec, dict) and isinstance(spec.get("target"), str):
                targets.append((spec["target"], spec.get("mode")))

    dotfiles = document.get("dotfiles")
    if isinstance(dotfiles, dict):
        for key, spec in dotfiles.items():
            if not isinstance(spec, dict):
                continue
            mode = spec.get("mode")
            if mode == "absent":
                continue
            if is_target_key(key):
                targets.append((key, mode))
            if isinstance(spec.get("target"), str):
                targets.append((spec["target"], mode))
            variants = spec.get("variants")
            if isinstance(variants, list):
                for variant in variants:
                    if isinstance(variant, dict) and isinstance(
                        variant.get("target"), str
                    ):
                        targets.append((variant["target"], mode))

    return targets


def read_scan_dirs(root: Path) -> tuple[set[str], set[str]]:
    scan_dirs: set[str] = set()
    recursive_dirs: set[str] = set()
    config_files = sorted(root.glob("mise*.toml")) + sorted(root.glob("*/mise*.toml"))

    for config_file in config_files:
        with config_file.open("rb") as file:
            document = tomllib.load(file)
        for expression, mode in iter_targets(document):
            target = expand_target(expression)
            if target is None:
                continue
            scan_dirs.add(normalize(target.parent))
            if mode == "symlink-each":
                normalized = normalize(target)
                scan_dirs.add(normalized)
                recursive_dirs.add(normalized)

    return scan_dirs, recursive_dirs


def load_status(root: Path) -> dict[str, object]:
    result = subprocess.run(
        ["mise", "dot", "status", "--json"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return json.loads(result.stdout)


def read_expected_targets(
    status: dict[str, object],
) -> tuple[set[str], set[str], set[str]]:
    expected: set[str] = set()
    scan_dirs: set[str] = set()
    recursive_dirs: set[str] = set()
    entries = status.get("files")
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("target"), str):
                continue
            target_path = Path(expand_home(entry["target"]))
            expected.add(normalize(target_path))
            scan_dirs.add(normalize(target_path.parent))
            if entry.get("mode") == "symlink-each":
                normalized = normalize(target_path)
                scan_dirs.add(normalized)
                recursive_dirs.add(normalized)
                source = entry.get("source")
                if isinstance(source, str):
                    source_path = Path(
                        expand_home(source).removeprefix(WINDOWS_EXTENDED_PREFIX)
                    )
                    if source_path.is_dir():
                        for child in source_path.rglob("*"):
                            if child.is_file():
                                relative = child.relative_to(source_path)
                                expected.add(normalize(target_path / relative))

    edits = status.get("edits")
    if isinstance(edits, list):
        for entry in edits:
            if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                target = normalize(entry["path"])
                expected.add(target)
                scan_dirs.add(normalize(Path(target).parent))

    return expected, scan_dirs, recursive_dirs


def link_target(path: Path) -> Path | None:
    try:
        raw_target = os.readlink(path)
    except OSError:
        return None
    target = Path(raw_target.removeprefix(WINDOWS_EXTENDED_PREFIX))
    if not target.is_absolute():
        target = path.parent / target
    return target


def is_managed_target(target: Path, repo_root: str, conf_dir: str) -> bool:
    lexical = normalize(target)
    resolved = normalize(os.path.realpath(target))
    return is_under(resolved, repo_root) or is_under(lexical, conf_dir)


def iter_directory(directory: Path, recursive: bool) -> list[Path]:
    if not directory.is_dir():
        return []
    if recursive:
        entries: list[Path] = []
        for base, dirs, files in os.walk(directory, followlinks=False):
            base_path = Path(base)
            for name in [*dirs, *files]:
                entries.append(base_path / name)
        return entries
    return list(directory.iterdir())


def find_stale_links(
    scan_dirs: set[str],
    recursive_dirs: set[str],
    expected: set[str],
    repo_root: Path,
) -> list[Path]:
    normalized_repo = normalize(os.path.realpath(repo_root))
    conf_dir = normalize(Path.home() / ".config/mise/conf.d")
    stale: list[Path] = []
    seen: set[str] = set()

    for directory in sorted(scan_dirs):
        directory_path = Path(directory)
        entries = iter_directory(directory_path, directory in recursive_dirs)
        for entry in entries:
            normalized_entry = normalize(entry)
            if normalized_entry in seen or normalized_entry in expected:
                continue
            seen.add(normalized_entry)
            target = link_target(entry)
            if target is None:
                continue
            if is_managed_target(target, normalized_repo, conf_dir):
                stale.append(entry)

    return sorted(stale)


def remove_link(path: Path) -> None:
    if os.name == "nt" and os.path.isdir(path):
        os.rmdir(path)
    else:
        os.unlink(path)


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} ../..",
        f"{program} ../.. --dry-run",
    )
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("root", type=Path, help="Dotfiles repository root")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print stale symlinks without removing them",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    root = args.root.resolve()
    config_dirs, config_recursive = read_scan_dirs(root)

    for _ in range(10):
        status = load_status(root)
        expected, status_dirs, status_recursive = read_expected_targets(status)
        stale = find_stale_links(
            config_dirs | status_dirs,
            config_recursive | status_recursive,
            expected,
            root,
        )
        if not stale:
            break

        for path in stale:
            if args.dry_run:
                print(f"would remove {path}")
            else:
                remove_link(path)
                print(f"removed {path}")

        if args.dry_run:
            break


if __name__ == "__main__":
    main()
