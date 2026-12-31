#!/usr/bin/env python3

import argparse
import csv
import io
import json
import os
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROLLOUT_NAME_RE = re.compile(r"^rollout-(\d{4}-\d{2}-\d{2})T\d{2}-\d{2}-\d{2}-")


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"invalid date: {value}") from error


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


def default_codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def collect_files(raw_paths: list[str]) -> list[Path]:
    if not raw_paths:
        raw_paths = [str(default_codex_home() / "sessions")]

    files: list[Path] = []
    for raw_path in raw_paths:
        path = Path(raw_path).expanduser()
        if not path.exists():
            raise ValueError(f"path does not exist: {raw_path}")
        if path.is_file():
            files.append(path)
        else:
            files.extend(sorted(path.rglob("*")))
    return [path for path in files if path.is_file() and is_rollout_file(path)]


def is_rollout_file(path: Path) -> bool:
    return path.name.endswith((".jsonl", ".zst"))


def rollout_date(path: Path) -> date | None:
    match = ROLLOUT_NAME_RE.match(path.name)
    if match:
        return date.fromisoformat(match.group(1))

    parts = path.parts
    for index in range(len(parts) - 3):
        year, month, day = parts[index : index + 3]
        if (
            len(year) == 4
            and year.isdigit()
            and len(month) == 2
            and month.isdigit()
            and len(day) == 2
            and day.isdigit()
        ):
            try:
                return date(int(year), int(month), int(day))
            except ValueError:
                continue
    return None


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
    values: list[tuple[str, int]] = [(day.isoformat(), count) for day, count in rows]
    if not no_total and values:
        values.append(("TOTAL", sum(count for _, count in rows)))

    date_width = max(len("Date"), *(len(label) for label, _ in values))
    count_width = max(len("Sessions"), *(len(str(count)) for _, count in values))
    lines = [f"{'Date':<{date_width}}  {'Sessions':>{count_width}}"]
    lines.append(f"{'-' * date_width}  {'-' * count_width}")
    lines.extend(
        f"{label:<{date_width}}  {count:>{count_width}}" for label, count in values
    )
    return "\n".join(lines) + "\n"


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
        files = collect_files(args.paths)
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
