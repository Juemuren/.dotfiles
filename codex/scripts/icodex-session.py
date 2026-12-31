#!/usr/bin/env python3

"""Interactively browse, search and resume Codex sessions with fzf."""

import argparse
import os
import re
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from compression import zstd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.codex_sessions import (
    MESSAGE_MARKER,
    collect_rollout_files,
    default_session_id,
    iter_messages,
    parse_message_line,
)

ROLLOUT_STEM_RE = re.compile(r"^rollout-(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2})-(.+)$")
INTERNAL_COMMANDS = ("--list", "--render", "--edit")
MESSAGE_MARKER_BYTES = MESSAGE_MARKER.encode("utf-8")
RENDERER = "bat --color=always --style=plain --language=markdown"
ROLE_LABELS = {"user": "User", "assistant": "Assistant"}


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (f"{program} path", f"{program} content")
    parser = argparse.ArgumentParser(
        description=(
            "Interactively browse, search and resume Codex sessions with fzf. "
            "'path' matches rollout file names, 'content' matches message texts."
        ),
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "mode",
        nargs="?",
        choices=("path", "content"),
        help="session source to list",
    )
    return parser


def rollout_stem(path: Path) -> re.Match[str] | None:
    return ROLLOUT_STEM_RE.match(default_session_id(path))


def smart_case(query: str) -> tuple[bool, str]:
    case_sensitive = any(char.isupper() for char in query)
    return case_sensitive, query if case_sensitive else query.lower()


def needle_is_cased(needle: str) -> bool:
    return any(char.lower() != char.upper() for char in needle)


def contains(haystack: str, needle: str, case_sensitive: bool) -> bool:
    if case_sensitive:
        return needle in haystack
    return needle in haystack.lower()


def list_path_mode(query: str) -> list[Path]:
    case_sensitive, needle = smart_case(query)
    return [
        path for path in rollout_files() if contains(path.name, needle, case_sensitive)
    ]


def rollout_contains(
    path: Path,
    case_sensitive: bool,
    needle: str,
    needle_bytes: bytes,
) -> bool:
    try:
        data = path.read_bytes()
        if path.suffix == ".zst":
            data = zstd.decompress(data)
    except (OSError, zstd.ZstdError):
        return False

    if needle_is_cased(needle) and not case_sensitive:
        haystack = data.lower()
    else:
        haystack = data

    position = haystack.find(needle_bytes)
    while position != -1:
        line_start = haystack.rfind(b"\n", 0, position) + 1
        line_end = haystack.find(b"\n", position)
        if line_end == -1:
            line_end = len(haystack)
        line = data[line_start:line_end]
        if MESSAGE_MARKER_BYTES in line:
            message = parse_message_line(line.decode("utf-8", errors="replace"))
            if (
                message is not None
                and message.role in ROLE_LABELS
                and not message.injected
                and contains(message.text, needle, case_sensitive)
            ):
                return True
        position = haystack.find(needle_bytes, line_end)
    return False


def list_content_mode(query: str) -> list[Path]:
    files = rollout_files()
    if not query:
        return files

    case_sensitive, needle = smart_case(query)
    needle_bytes = needle.encode("utf-8")

    def matches(path: Path) -> bool:
        return rollout_contains(path, case_sensitive, needle, needle_bytes)

    workers = min(8, os.cpu_count() or 1)
    if workers == 1:
        return [path for path in files if matches(path)]
    with ThreadPoolExecutor(workers) as executor:
        flags = list(executor.map(matches, files))
    return [path for path, matched in zip(files, flags, strict=True) if matched]


def rollout_files() -> list[Path]:
    try:
        return collect_rollout_files([])
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


def list_entries(mode: str, query: str) -> str:
    paths = list_path_mode(query) if mode == "path" else list_content_mode(query)
    entries = []
    for path in paths:
        match = rollout_stem(path)
        if match is None:
            continue
        timestamp, session_id = match.groups()
        entries.append((timestamp, session_id, path))
    entries.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    return "".join(
        f"{path}\t{timestamp}\t{session_id}\n"
        for timestamp, session_id, path in entries
    )


def render_session(path: Path) -> str:
    blocks = [
        f"---\n# {ROLE_LABELS[message.role]}\n---\n\n{message.text}\n\n"
        for message in iter_messages(path, roles=tuple(ROLE_LABELS))
    ]
    return "".join(blocks)


def edit_session(path: Path) -> None:
    editor = os.environ.get("EDITOR", "vi")
    target = path
    original: bytes | None = None
    if path.suffix == ".zst":
        original = zstd.decompress(path.read_bytes())
        with tempfile.NamedTemporaryFile("wb", suffix=".jsonl", delete=False) as handle:
            handle.write(original)
        target = Path(handle.name)
    try:
        subprocess.run(["sh", "-c", f'{editor} "$1"', "sh", str(target)], check=False)
        if original is not None:
            if target.read_bytes() != original:
                print(
                    "note: edits to a compressed rollout are not written back: "
                    f"{target}",
                    file=sys.stderr,
                )
            else:
                target.unlink(missing_ok=True)
    except BaseException:
        if original is not None:
            target.unlink(missing_ok=True)
        raise


def run_fzf(mode: str) -> int:
    python = shlex.quote(sys.executable)
    script = shlex.quote(str(Path(__file__).resolve()))
    render_command = f"{python} {script} --render {{1}} | {RENDERER}"
    list_command = f"{python} {script} --list {mode} {{q}}"
    edit_command = f"{python} {script} --edit {{1}}"
    if mode == "content":
        preview_command = (
            f"[ -n {{1}} ] || exit; if [ -n {{q}} ]; then {render_command}"
            " | rg --color=always --context 3 --smart-case -- {q};"
            f" else {render_command}; fi"
        )
    else:
        preview_command = f"[ -n {{1}} ] || exit; {render_command}"
    args = [
        "fzf",
        "--disabled",
        "--with-shell",
        "sh -c",
        "--delimiter",
        "\t",
        "--with-nth",
        "2,3",
        "--header",
        "Enter: browser | Ctrl-E: edit | Ctrl-R: resume",
        "--bind",
        f"start:reload:{list_command}",
        "--bind",
        f"change:reload:{list_command}",
        "--bind",
        f"enter:become:{render_command} --paging=always",
        "--bind",
        f"ctrl-e:become:{edit_command}",
        "--bind",
        "ctrl-r:become:codex resume {3}",
        "--preview",
        preview_command,
        "--preview-window",
        "wrap,up,70%",
    ]
    return subprocess.run(args, check=False).returncode


def run_internal(args: list[str]) -> None:
    command = args[0]
    if command == "--list" and len(args) == 3 and args[1] in {"path", "content"}:
        sys.stdout.write(list_entries(args[1], args[2]))
    elif command == "--render" and len(args) == 2:
        sys.stdout.write(render_session(Path(args[1])))
    elif command == "--edit" and len(args) == 2:
        edit_session(Path(args[1]))
    else:
        print(f"invalid internal command: {' '.join(args)}", file=sys.stderr)
        raise SystemExit(2)


def main(argv: list[str] | None = None) -> None:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and raw_args[0] in INTERNAL_COMMANDS:
        run_internal(raw_args)
        return

    parser = build_parser()
    args = parser.parse_args(raw_args)
    if args.mode is None:
        parser.error("mode is required: choose 'path' or 'content'")
    raise SystemExit(run_fzf(args.mode))


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        raise SystemExit(0) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
