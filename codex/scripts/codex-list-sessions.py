#!/usr/bin/env python3

"""List Codex sessions in a date range, searching by session title."""

import argparse
import csv
import io
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from codex.scripts.lib.codex_sessions import (
    SessionInfo,
    format_table,
    load_sessions,
    matches_pattern,
    parse_date,
)


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        program,
        f"{program} 字体 --from 2026-12-01 --to 2026-12-31",
        f"{program} --exclude-subagents --format json",
    )
    parser = argparse.ArgumentParser(
        description="List Codex sessions in a date range, searching by session title.",
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="title search pattern (case-insensitive substring or glob)",
    )
    parser.add_argument(
        "--from",
        "--since",
        dest="date_from",
        type=parse_date,
        metavar="DATE",
        help="start date, inclusive (YYYY-MM-DD, local time)",
    )
    parser.add_argument(
        "--to",
        "--until",
        dest="date_to",
        type=parse_date,
        metavar="DATE",
        help="end date, inclusive (YYYY-MM-DD, local time)",
    )
    parser.add_argument(
        "--thread-source",
        action="extend",
        metavar="LIST",
        help="only include these thread_source values (repeatable or comma-separated)",
    )
    parser.add_argument(
        "--exclude-subagents",
        action="store_true",
        help="skip sessions whose thread_source is 'subagent'",
    )
    parser.add_argument(
        "--limit",
        type=int,
        metavar="N",
        help="show only the first N sessions",
    )
    parser.add_argument(
        "--no-total",
        action="store_true",
        help="omit the TOTAL footer row in table output",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("table", "json", "jsonl", "csv", "tsv"),
        default="table",
        help="output format",
    )
    return parser


def session_matches(
    session: SessionInfo,
    query: str | None,
    date_from: date | None,
    date_to: date | None,
    thread_sources: set[str],
    exclude_subagents: bool,
) -> bool:
    if exclude_subagents and session.thread_source == "subagent":
        return False
    if thread_sources and session.thread_source not in thread_sources:
        return False
    if date_from and (session.date is None or session.date < date_from):
        return False
    if date_to and (session.date is None or session.date > date_to):
        return False
    return matches_pattern(session.title, query)


def render_table(rows: list[SessionInfo], no_total: bool) -> str:
    table = [
        [
            session.date.isoformat() if session.date else "-",
            one_line(session.title),
            session.id,
        ]
        for session in rows
    ]
    footer = None
    if not no_total and table:
        footer = ["TOTAL", str(len(table)), ""]
    return format_table(["Date", "Title", "ID"], table, 3, footer)


def one_line(value: str) -> str:
    return " ".join(value.split())


def render_json(rows: list[SessionInfo]) -> str:
    payload = {
        "total": len(rows),
        "rows": [
            {
                "date": session.date.isoformat() if session.date else None,
                "title": session.title,
                "id": session.id,
                "thread_source": session.thread_source,
            }
            for session in rows
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_jsonl(rows: list[SessionInfo]) -> str:
    return "".join(
        json.dumps(
            {
                "date": session.date.isoformat() if session.date else None,
                "title": session.title,
                "id": session.id,
                "thread_source": session.thread_source,
            },
            ensure_ascii=False,
        )
        + "\n"
        for session in rows
    )


def render_delimited(rows: list[SessionInfo], output_format: str) -> str:
    output = io.StringIO()
    writer = csv.writer(
        output,
        delimiter="\t" if output_format == "tsv" else ",",
        lineterminator="\n",
    )
    writer.writerow(["date", "title", "id", "thread_source"])
    for session in rows:
        writer.writerow(
            [
                session.date.isoformat() if session.date else "",
                session.title,
                session.id,
                session.thread_source,
            ]
        )
    return output.getvalue()


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.date_from and args.date_to and args.date_from > args.date_to:
        parser.error("--from must not be later than --to")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")

    thread_sources: set[str] = set()
    for value in args.thread_source or []:
        thread_sources.update(part for part in value.split(",") if part)

    rows = [
        session
        for session in load_sessions()
        if session_matches(
            session,
            args.query,
            args.date_from,
            args.date_to,
            thread_sources,
            args.exclude_subagents,
        )
    ]
    rows.sort(
        key=lambda session: (
            session.date is None,
            session.date or date.min,
            session.id,
        )
    )
    if args.limit is not None:
        rows = rows[: args.limit]

    if args.output_format == "json":
        output = render_json(rows)
    elif args.output_format == "jsonl":
        output = render_jsonl(rows)
    elif args.output_format in ("csv", "tsv"):
        output = render_delimited(rows, args.output_format)
    else:
        output = render_table(rows, args.no_total)
    sys.stdout.write(output)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
