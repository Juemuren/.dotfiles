#!/usr/bin/env python3

"""Search messages containing a keyword in a single Codex session."""

import argparse
import csv
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from codex.scripts.lib.codex_sessions import (
    Message,
    find_session,
    format_local,
    iter_messages,
    resolve_session_file,
)


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} 01a2cdb1-3edb 字体",
        f"{program} 01a2cdb1-3edb keyword --role user --format json",
    )
    parser = argparse.ArgumentParser(
        description=(
            "Search messages containing a keyword in a single Codex session "
            "(case-insensitive substring)."
        ),
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("session_id", help="session id or unique id prefix")
    parser.add_argument("keyword", help="case-insensitive substring to search for")
    parser.add_argument(
        "--role",
        choices=("all", "user", "assistant"),
        default="all",
        help="message role to search",
    )
    parser.add_argument(
        "--include-injected",
        action="store_true",
        help="include injected user messages such as AGENTS.md instructions",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("text", "json", "jsonl", "csv", "tsv"),
        default="text",
        help="output format",
    )
    return parser


def render_text(matches: list[Message]) -> str:
    blocks = []
    for index, message in enumerate(matches, start=1):
        timestamp = format_local(message.timestamp) if message.timestamp else "-"
        blocks.append(f"[{index}] {message.role} {timestamp}\n{message.text.strip()}")
    if not blocks:
        return ""
    return "\n\n".join(blocks) + "\n"


def record(index: int, message: Message) -> dict[str, object]:
    return {
        "index": index,
        "timestamp": format_local(message.timestamp) if message.timestamp else None,
        "role": message.role,
        "text": message.text.strip(),
    }


def render_json(session_id: str, matches: list[Message]) -> str:
    payload = {
        "session": session_id,
        "count": len(matches),
        "rows": [record(index, message) for index, message in enumerate(matches, 1)],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_jsonl(matches: list[Message]) -> str:
    return "".join(
        json.dumps(record(index, message), ensure_ascii=False) + "\n"
        for index, message in enumerate(matches, 1)
    )


def render_delimited(matches: list[Message], output_format: str) -> str:
    output = io.StringIO()
    writer = csv.writer(
        output,
        delimiter="\t" if output_format == "tsv" else ",",
        lineterminator="\n",
    )
    writer.writerow(["index", "timestamp", "role", "text"])
    for index, message in enumerate(matches, 1):
        writer.writerow(
            [
                index,
                format_local(message.timestamp) if message.timestamp else "",
                message.role,
                message.text.strip(),
            ]
        )
    return output.getvalue()


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        session = find_session(args.session_id)
    except ValueError as error:
        parser.error(str(error))
    if session is None:
        parser.error(f"session not found: {args.session_id}")

    path = resolve_session_file(session.id, session.rollout_path)
    if path is None:
        parser.error(f"rollout file not found for session: {session.id}")

    roles = ("user", "assistant") if args.role == "all" else (args.role,)
    keyword = args.keyword.lower()
    matches = [
        message
        for message in iter_messages(
            path,
            roles=roles,
            include_injected=args.include_injected,
        )
        if keyword in message.text.lower()
    ]

    if args.output_format == "json":
        output = render_json(session.id, matches)
    elif args.output_format == "jsonl":
        output = render_jsonl(matches)
    elif args.output_format in ("csv", "tsv"):
        output = render_delimited(matches, args.output_format)
    else:
        output = render_text(matches)
    sys.stdout.write(output)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
