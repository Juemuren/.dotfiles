#!/usr/bin/env python3

"""Count Codex sessions per day from ~/.codex/sessions rollouts."""

import argparse
import sys
from collections import Counter
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.codex_sessions import (
    add_format_argument,
    collect_rollout_files,
    format_table,
    parse_date,
    render_delimited,
    render_json,
    render_jsonl,
    rollout_date,
    validate_date_range,
)

COUNT_FIELDS = ["date", "sessions"]


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        f"{program}",
        f"{program} --from 2026-01-01 --to 2026-01-31 --fill",
        f"{program} --format csv",
    )
    parser = argparse.ArgumentParser(
        description=(
            "Count Codex sessions per day from ~/.codex/sessions rollouts. "
            "The day is taken from the local start time in the rollout filename."
        ),
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="rollout files or directories to scan (when omitted, $CODEX_HOME/sessions)",
    )
    parser.add_argument(
        "--from",
        "--since",
        dest="date_from",
        type=parse_date,
        metavar="DATE",
        help="start date, inclusive (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--to",
        "--until",
        dest="date_to",
        type=parse_date,
        metavar="DATE",
        help="end date, inclusive (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--fill",
        action="store_true",
        help="include days with zero sessions between the bounds",
    )
    parser.add_argument(
        "--no-total",
        action="store_true",
        help="omit the TOTAL footer row in table output",
    )
    add_format_argument(parser, ("table", "json", "jsonl", "csv", "tsv"), "table")
    return parser


def count_sessions(
    files: list[Path],
    date_from: date | None,
    date_to: date | None,
) -> Counter[date]:
    counts: Counter[date] = Counter()
    for path in files:
        day = rollout_date(path)
        if day is None:
            continue
        if date_from and day < date_from:
            continue
        if date_to and day > date_to:
            continue
        counts[day] += 1
    return counts


def day_range(
    counts: Counter[date],
    date_from: date | None,
    date_to: date | None,
) -> list[date]:
    start = date_from or min(counts, default=None)
    end = date_to or max(counts, default=None)
    if start is None or end is None:
        return []

    days: list[date] = []
    current = start
    while current <= end:
        days.append(current)
        current += timedelta(days=1)
    return days


def render_rows(
    counts: Counter[date],
    date_from: date | None,
    date_to: date | None,
    fill: bool,
) -> list[tuple[date, int]]:
    if fill:
        days = day_range(counts, date_from, date_to)
    else:
        days = sorted(counts)
    return [(day, counts.get(day, 0)) for day in days]


def render_table(
    rows: list[tuple[date, int]],
    no_total: bool,
) -> str:
    values = [[day.isoformat(), str(count)] for day, count in rows]
    footer = None
    if not no_total and rows:
        footer = ["TOTAL", str(sum(count for _, count in rows))]
    return format_table(["Date", "Sessions"], values, 1, footer)


def count_records(rows: list[tuple[date, int]]) -> list[dict[str, object]]:
    return [{"date": day.isoformat(), "sessions": count} for day, count in rows]


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_date_range(parser, args.date_from, args.date_to)

    try:
        files = collect_rollout_files(args.paths)
    except ValueError as error:
        parser.error(str(error))

    counts = count_sessions(files, args.date_from, args.date_to)
    rows = render_rows(counts, args.date_from, args.date_to, args.fill)
    records = count_records(rows)
    renderers: dict[str, Callable[[], str]] = {
        "table": lambda: render_table(rows, args.no_total),
        "json": lambda: render_json(
            {"total": sum(count for _, count in rows), "rows": records}
        ),
        "jsonl": lambda: render_jsonl(records),
        "csv": lambda: render_delimited(records, COUNT_FIELDS, "csv"),
        "tsv": lambda: render_delimited(records, COUNT_FIELDS, "tsv"),
    }

    sys.stdout.write(renderers[args.output_format]())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
