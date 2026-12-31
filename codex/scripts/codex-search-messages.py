#!/usr/bin/env python3

"""Search messages containing a keyword in a single Codex session."""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.codex_sessions import (
    add_format_argument,
    iter_messages,
    message_record,
    open_session,
    render_delimited,
    render_json,
    render_jsonl,
    render_message_text,
)

MESSAGE_FIELDS = ["index", "timestamp", "role", "text"]


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program} 01a2cdb1-3edb 内容",
        f"{program} 01a2cdb1-3edb 关键词 --role user --format json",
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
    add_format_argument(parser, ("text", "json", "jsonl", "csv", "tsv"), "text")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        session, path = open_session(args.session_id)
    except ValueError as error:
        parser.error(str(error))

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
    records = [
        message_record(index, message, include_role=True)
        for index, message in enumerate(matches, start=1)
    ]
    renderers: dict[str, Callable[[], str]] = {
        "text": lambda: render_message_text(matches, include_role=True),
        "json": lambda: render_json(
            {"session": session.id, "count": len(records), "rows": records}
        ),
        "jsonl": lambda: render_jsonl(records),
        "csv": lambda: render_delimited(records, MESSAGE_FIELDS, "csv"),
        "tsv": lambda: render_delimited(records, MESSAGE_FIELDS, "tsv"),
    }
    sys.stdout.write(renderers[args.output_format]())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
