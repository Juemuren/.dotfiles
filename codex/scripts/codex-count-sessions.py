#!/usr/bin/env python3

"""Count Codex sessions per day from ~/.codex/sessions rollouts."""

import argparse
import csv
import io
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from codex.scripts.lib.codex_sessions import (
    collect_rollout_files,
    format_table,
    parse_date,
    rollout_date,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Count Codex sessions per day from ~/.codex/sessions rollouts. "
            "The day is taken from the local start time in the rollout filename."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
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
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("table", "json", "jsonl", "csv", "tsv"),
        default="table",
        help="output format",
    )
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


def render_json(rows: list[tuple[date, int]]) -> str:
    payload = {
        "total": sum(count for _, count in rows),
        "rows": [{"date": day.isoformat(), "sessions": count} for day, count in rows],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_jsonl(rows: list[tuple[date, int]]) -> str:
    return "".join(
        json.dumps({"date": day.isoformat(), "sessions": count}) + "\n"
        for day, count in rows
    )


def render_delimited(
    rows: list[tuple[date, int]],
    output_format: str,
) -> str:
    output = io.StringIO()
    writer = csv.writer(
        output,
        delimiter="\t" if output_format == "tsv" else ",",
        lineterminator="\n",
    )
    writer.writerow(["date", "sessions"])
    for day, count in rows:
        writer.writerow([day.isoformat(), count])
    return output.getvalue()


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.date_from and args.date_to and args.date_from > args.date_to:
        parser.error("--from must not be later than --to")

    try:
        files = collect_rollout_files(args.paths)
    except ValueError as error:
        parser.error(str(error))

    counts = count_sessions(files, args.date_from, args.date_to)
    rows = render_rows(counts, args.date_from, args.date_to, args.fill)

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
