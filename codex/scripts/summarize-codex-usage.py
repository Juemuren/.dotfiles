#!/usr/bin/env python3

import argparse
import csv
import fnmatch
import json
import os
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from compression import zstd

TOKEN_FIELDS = (
    "input_tokens",
    "cached_input_tokens",
    "cache_write_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)

TOKEN_ALIASES = {
    "input": "input_tokens",
    "cached": "cached_input_tokens",
    "cache_write": "cache_write_input_tokens",
    "output": "output_tokens",
    "reasoning": "reasoning_output_tokens",
    "total": "total_tokens",
}

GROUP_FIELDS = ("day", "month", "session", "model", "cwd", "thread_source")

LINE_MARKERS = (
    '"token_count"',
    '"token_usage_record"',
    '"turn_context"',
    '"session_meta"',
)


@dataclass(slots=True)
class UsageEvent:
    timestamp: datetime
    usage: dict[str, int]
    model: str
    cwd: str


@dataclass(slots=True)
class SessionUsage:
    path: Path
    session_id: str
    thread_source: str
    events: list[UsageEvent]
    bad_lines: int = 0


@dataclass(slots=True)
class ScanStats:
    files_scanned: int = 0
    files_failed: int = 0
    files_with_usage: int = 0
    events: int = 0
    bad_lines: int = 0
    min_timestamp: datetime | None = None
    max_timestamp: datetime | None = None
    session_ids: set[str] = field(default_factory=set)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="summarize-codex-usage.py",
        description="Aggregate Codex token usage from ~/.codex/sessions rollouts.",
        epilog=(
            "Token fields: "
            + ", ".join(TOKEN_FIELDS)
            + "\nAliases: "
            + ", ".join(f"{alias}={name}" for alias, name in TOKEN_ALIASES.items())
            + "\n\nExamples:\n"
            "  summarize-codex-usage.py\n"
            "  summarize-codex-usage.py --from 2026-12-01 --to 2026-12-31 --tokens output_tokens\n"
            "  summarize-codex-usage.py --by day --tokens input_tokens,cached_input_tokens\n"
            "  summarize-codex-usage.py --by month,model --format csv\n"
            "  summarize-codex-usage.py ~/.codex/sessions/2026/12 --format json\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="rollout files or directories to scan (default: $CODEX_HOME/sessions)",
    )
    parser.add_argument(
        "--from",
        "--since",
        dest="date_from",
        metavar="DATE",
        help="start date/time (YYYY-MM-DD or ISO datetime, interpreted in --tz)",
    )
    parser.add_argument(
        "--to",
        "--until",
        dest="date_to",
        metavar="DATE",
        help="end date/time, inclusive (YYYY-MM-DD or ISO datetime, in --tz)",
    )
    parser.add_argument(
        "--tz",
        default="local",
        metavar="TIMEZONE",
        help="timezone for date filters and day/month grouping (default: local)",
    )
    parser.add_argument(
        "--tokens",
        "--token",
        dest="tokens",
        action="append",
        metavar="LIST",
        help="comma-separated token fields to report, or 'all' (default: all)",
    )
    parser.add_argument(
        "--by",
        "--group-by",
        dest="group_by",
        action="append",
        metavar="LIST",
        help="comma-separated grouping fields: " + ", ".join(GROUP_FIELDS),
    )
    parser.add_argument(
        "--format",
        choices=("table", "json", "jsonl", "csv", "tsv"),
        default="table",
        help="output format (default: table)",
    )
    parser.add_argument(
        "--sort",
        metavar="FIELD",
        help="group sort field: a token field or 'key' (default: total_tokens or first selected token)",
    )
    parser.add_argument(
        "--order",
        choices=("asc", "desc"),
        help="sort order (default: desc)",
    )
    parser.add_argument(
        "--reverse",
        action="store_true",
        help="reverse the sort order",
    )
    parser.add_argument(
        "--limit",
        type=int,
        metavar="N",
        help="show only the top N groups",
    )
    parser.add_argument(
        "--model",
        metavar="PATTERN",
        help="only include events whose model matches (substring or glob)",
    )
    parser.add_argument(
        "--cwd",
        metavar="PATTERN",
        help="only include events whose working directory matches (substring or glob)",
    )
    parser.add_argument(
        "--thread-source",
        action="append",
        metavar="LIST",
        help="only include sessions with these thread_source values (comma-separated)",
    )
    parser.add_argument(
        "--exclude-subagents",
        action="store_true",
        help="skip sessions whose thread_source is 'subagent'",
    )
    parser.add_argument(
        "--no-total",
        action="store_true",
        help="omit the TOTAL footer row in table output",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print scan diagnostics to stderr",
    )
    return parser


def parse_tz(value: str) -> tzinfo:
    if value.lower() == "local":
        return datetime.now().astimezone().tzinfo or UTC
    if value.upper() in {"UTC", "Z"}:
        return UTC
    try:
        return ZoneInfo(value)
    except ZoneInfoNotFoundError as exc:
        raise argparse.ArgumentTypeError(f"unknown timezone: {value}") from exc


def parse_datetime_arg(value: str, tz: tzinfo, *, end_of_day: bool) -> datetime:
    try:
        day = date.fromisoformat(value)
    except ValueError:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid date/time: {value}") from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=tz)
        return parsed

    if end_of_day:
        return datetime.combine(day, time.max, tzinfo=tz)
    return datetime.combine(day, time.min, tzinfo=tz)


def split_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    result: list[str] = []
    for value in values:
        result.extend(part.strip() for part in value.split(",") if part.strip())
    return result


def resolve_tokens(
    values: list[str] | None, parser: argparse.ArgumentParser
) -> list[str]:
    requested: list[str] = []
    for item in split_list(values) or ["all"]:
        if item.lower() == "all":
            requested.extend(TOKEN_FIELDS)
            continue
        name = TOKEN_ALIASES.get(item, item)
        if name not in TOKEN_FIELDS:
            parser.error(
                f"unknown token field: {item} (valid: {', '.join(TOKEN_FIELDS)})"
            )
        if name not in requested:
            requested.append(name)
    return requested


def resolve_groups(
    values: list[str] | None, parser: argparse.ArgumentParser
) -> list[str]:
    groups: list[str] = []
    for item in split_list(values):
        if item not in GROUP_FIELDS:
            parser.error(
                f"unknown group field: {item} (valid: {', '.join(GROUP_FIELDS)})"
            )
        if item not in groups:
            groups.append(item)
    return groups


def is_rollout_file(path: Path) -> bool:
    return path.name.endswith(".jsonl") or path.name.endswith(".zst")


def default_codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def collect_files(raw_paths: list[str], parser: argparse.ArgumentParser) -> list[Path]:
    if not raw_paths:
        raw_paths = [str(default_codex_home() / "sessions")]

    files: list[Path] = []
    seen: set[Path] = set()
    for raw in raw_paths:
        path = Path(raw).expanduser()
        if not path.exists():
            parser.error(f"path does not exist: {path}")
        candidates = [path] if path.is_file() else sorted(path.rglob("*"))
        explicit_file = path.is_file()
        for candidate in candidates:
            if not candidate.is_file():
                continue
            if not explicit_file and not is_rollout_file(candidate):
                continue
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            files.append(candidate)
    return files


def iter_lines(path: Path) -> Iterator[str]:
    if path.suffix == ".zst":
        with zstd.open(path, "rt", encoding="utf-8") as handle:
            yield from handle
    else:
        with path.open("rt", encoding="utf-8") as handle:
            yield from handle


def parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def normalize_usage(raw: dict[str, Any]) -> dict[str, int]:
    usage: dict[str, int] = {}
    for token_field in TOKEN_FIELDS:
        value = raw.get(token_field)
        try:
            usage[token_field] = int(value) if value is not None else 0
        except (TypeError, ValueError):
            usage[token_field] = 0
    if raw.get("total_tokens") is None:
        usage["total_tokens"] = usage["input_tokens"] + usage["output_tokens"]
    return usage


def extract_thread_source(payload: dict[str, Any]) -> str:
    thread_source = payload.get("thread_source")
    if isinstance(thread_source, str) and thread_source:
        return thread_source
    source = payload.get("source")
    if isinstance(source, dict) and "subagent" in source:
        return "subagent"
    if isinstance(source, str) and source:
        return source
    return ""


def default_session_id(path: Path) -> str:
    name = path.name
    for suffix in (".jsonl.zst", ".zst", ".jsonl"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def convert_token_count_events(
    raw_events: list[tuple[datetime | None, dict[str, Any], str, str]],
    fallback_timestamp: datetime,
) -> list[UsageEvent]:
    events: list[UsageEvent] = []
    previous: dict[str, int] | None = None
    for timestamp, raw_total, model, cwd in raw_events:
        current = normalize_usage(raw_total)
        if previous is None or current["total_tokens"] < previous["total_tokens"]:
            delta = dict(current)
        else:
            delta = {
                token_field: current[token_field] - previous[token_field]
                for token_field in TOKEN_FIELDS
            }
        previous = current
        if not any(delta[token_field] for token_field in TOKEN_FIELDS):
            continue
        events.append(
            UsageEvent(
                timestamp=timestamp or fallback_timestamp,
                usage=delta,
                model=model,
                cwd=cwd,
            )
        )
    return events


def parse_rollout(path: Path) -> SessionUsage:
    session_id = default_session_id(path)
    thread_source = ""
    current_cwd = ""
    current_model = ""
    meta_timestamp: datetime | None = None
    meta_seen = False
    bad_lines = 0

    raw_token_count: list[tuple[datetime | None, dict[str, Any], str, str]] = []
    raw_usage_records: list[tuple[datetime | None, dict[str, Any], str, str]] = []

    for line in iter_lines(path):
        if not any(marker in line for marker in LINE_MARKERS):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            bad_lines += 1
            continue
        if not isinstance(event, dict):
            continue

        event_type = event.get("type")
        payload = event.get("payload")
        if not isinstance(payload, dict):
            continue
        timestamp = parse_timestamp(event.get("timestamp"))

        if event_type == "session_meta":
            if not meta_seen:
                meta_seen = True
                candidate_id = payload.get("id") or payload.get("session_id")
                if isinstance(candidate_id, str) and candidate_id:
                    session_id = candidate_id
                thread_source = extract_thread_source(payload)
                candidate_cwd = payload.get("cwd")
                if isinstance(candidate_cwd, str) and candidate_cwd:
                    current_cwd = candidate_cwd
                meta_timestamp = parse_timestamp(payload.get("timestamp"))
            if meta_timestamp is None:
                meta_timestamp = timestamp or parse_timestamp(payload.get("timestamp"))
        elif event_type == "turn_context":
            model = payload.get("model")
            if isinstance(model, str) and model:
                current_model = model
            cwd = payload.get("cwd")
            if isinstance(cwd, str) and cwd:
                current_cwd = cwd
        elif event_type == "token_usage_record":
            usage = payload.get("usage")
            if not isinstance(usage, dict):
                continue
            model = payload.get("model")
            if not isinstance(model, str) or not model:
                model = current_model
            raw_usage_records.append((timestamp, usage, model, current_cwd))
        elif event_type == "event_msg" and payload.get("type") == "token_count":
            info = payload.get("info")
            if not isinstance(info, dict):
                continue
            total_usage = info.get("total_token_usage")
            if not isinstance(total_usage, dict):
                continue
            raw_token_count.append((timestamp, total_usage, current_model, current_cwd))

    if meta_timestamp is None:
        meta_timestamp = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)

    events: list[UsageEvent] = []
    if raw_usage_records:
        for timestamp, raw_usage, model, cwd in raw_usage_records:
            usage = normalize_usage(raw_usage)
            if not any(usage[token_field] for token_field in TOKEN_FIELDS):
                continue
            events.append(
                UsageEvent(
                    timestamp=timestamp or meta_timestamp,
                    usage=usage,
                    model=model,
                    cwd=cwd,
                )
            )
    else:
        events = convert_token_count_events(raw_token_count, meta_timestamp)

    return SessionUsage(
        path=path,
        session_id=session_id,
        thread_source=thread_source,
        events=events,
        bad_lines=bad_lines,
    )


def matches_pattern(value: str, pattern: str | None) -> bool:
    if not pattern:
        return True
    lowered_value = value.lower()
    lowered_pattern = pattern.lower()
    if any(char in lowered_pattern for char in "*?["):
        return fnmatch.fnmatchcase(lowered_value, lowered_pattern)
    return lowered_pattern in lowered_value


def dimension_value(
    dimension: str,
    event: UsageEvent,
    session: SessionUsage,
    display_tz: tzinfo,
) -> str:
    if dimension == "day":
        return event.timestamp.astimezone(display_tz).strftime("%Y-%m-%d")
    if dimension == "month":
        return event.timestamp.astimezone(display_tz).strftime("%Y-%m")
    if dimension == "session":
        return session.session_id
    if dimension == "model":
        return event.model or "(unknown)"
    if dimension == "cwd":
        return event.cwd or "(unknown)"
    if dimension == "thread_source":
        return session.thread_source or "(unknown)"
    raise AssertionError(f"unexpected dimension: {dimension}")


def format_int(value: int) -> str:
    return f"{value:,}"


def print_table(
    headers: list[str],
    rows: list[list[str]],
    right_aligned_from: int,
    footer: list[str] | None = None,
) -> None:
    widths = [len(header) for header in headers]
    for row in rows + ([footer] if footer else []):
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def format_row(row: list[str]) -> str:
        cells = []
        for index, cell in enumerate(row):
            if index >= right_aligned_from:
                cells.append(cell.rjust(widths[index]))
            else:
                cells.append(cell.ljust(widths[index]))
        return "  ".join(cells).rstrip()

    print(format_row(headers))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print(format_row(row))
    if footer:
        print("  ".join("-" * width for width in widths))
        print(format_row(footer))


def aggregate(
    files: list[Path],
    args: argparse.Namespace,
    display_tz: tzinfo,
    groups: list[str],
    date_from: datetime | None,
    date_to: datetime | None,
    thread_sources: set[str],
    sort_field: str,
) -> tuple[dict[str, int], list[tuple[tuple[str, ...], dict[str, int]]], ScanStats]:
    totals = {token_field: 0 for token_field in TOKEN_FIELDS}
    grouped: dict[tuple[str, ...], dict[str, int]] = defaultdict(
        lambda: {token_field: 0 for token_field in TOKEN_FIELDS}
    )
    stats = ScanStats()

    for path in files:
        try:
            session = parse_rollout(path)
        except Exception as error:  # noqa: BLE001
            stats.files_failed += 1
            print(f"warning: failed to read {path}: {error}", file=sys.stderr)
            continue

        stats.files_scanned += 1
        stats.bad_lines += session.bad_lines

        if args.exclude_subagents and session.thread_source == "subagent":
            continue
        if thread_sources and session.thread_source not in thread_sources:
            continue

        file_has_usage = False
        for event in session.events:
            if date_from and event.timestamp < date_from:
                continue
            if date_to and event.timestamp > date_to:
                continue
            if not matches_pattern(event.model, args.model):
                continue
            if not matches_pattern(event.cwd, args.cwd):
                continue

            file_has_usage = True
            stats.events += 1
            if stats.min_timestamp is None or event.timestamp < stats.min_timestamp:
                stats.min_timestamp = event.timestamp
            if stats.max_timestamp is None or event.timestamp > stats.max_timestamp:
                stats.max_timestamp = event.timestamp

            for token_field in TOKEN_FIELDS:
                value = event.usage[token_field]
                totals[token_field] += value
                if groups:
                    key = tuple(
                        dimension_value(dimension, event, session, display_tz)
                        for dimension in groups
                    )
                    grouped[key][token_field] += value

        if file_has_usage:
            stats.files_with_usage += 1
            stats.session_ids.add(session.session_id)

    sorted_groups = sorted(
        grouped.items(),
        key=lambda item: item[0] if sort_field == "key" else item[1][sort_field],
        reverse=args.order == "desc",
    )
    if args.limit is not None:
        sorted_groups = sorted_groups[: args.limit]

    return totals, sorted_groups, stats


def summary_payload(
    stats: ScanStats, display_tz: tzinfo, **extra: Any
) -> dict[str, Any]:
    return {
        "files_scanned": stats.files_scanned,
        "files_failed": stats.files_failed,
        "files_with_usage": stats.files_with_usage,
        "sessions": len(stats.session_ids),
        "requests": stats.events,
        "bad_lines": stats.bad_lines,
        "from": (
            stats.min_timestamp.astimezone(display_tz).isoformat(timespec="seconds")
            if stats.min_timestamp
            else None
        ),
        "to": (
            stats.max_timestamp.astimezone(display_tz).isoformat(timespec="seconds")
            if stats.max_timestamp
            else None
        ),
        **extra,
    }


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        display_tz = parse_tz(args.tz)
        date_from = (
            parse_datetime_arg(args.date_from, display_tz, end_of_day=False)
            if args.date_from
            else None
        )
        date_to = (
            parse_datetime_arg(args.date_to, display_tz, end_of_day=True)
            if args.date_to
            else None
        )
    except argparse.ArgumentTypeError as error:
        parser.error(str(error))

    if date_from and date_to and date_from > date_to:
        parser.error("--from must not be later than --to")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")

    selected_tokens = resolve_tokens(args.tokens, parser)
    group_fields = resolve_groups(args.group_by, parser)
    thread_sources = set(split_list(args.thread_source))

    valid_sort_fields = set(TOKEN_FIELDS) | {"key"}
    if args.sort is not None and args.sort not in valid_sort_fields:
        parser.error(
            f"invalid --sort field: {args.sort} (valid: key, {', '.join(TOKEN_FIELDS)})"
        )
    default_sort = (
        "total_tokens" if "total_tokens" in selected_tokens else selected_tokens[0]
    )
    sort_field = args.sort or default_sort
    if not args.order:
        args.order = "asc" if sort_field == "key" else "desc"
    if args.reverse:
        args.order = "asc" if args.order == "desc" else "desc"

    files = collect_files(args.paths, parser)
    totals, sorted_groups, stats = aggregate(
        files,
        args,
        display_tz,
        group_fields,
        date_from,
        date_to,
        thread_sources,
        sort_field,
    )

    if args.verbose:
        print(
            f"scanned {stats.files_scanned} files "
            f"(failed: {stats.files_failed}, bad lines: {stats.bad_lines}), "
            f"{len(stats.session_ids)} sessions, {stats.events} usage events",
            file=sys.stderr,
        )

    if args.format == "json":
        payload = {
            "summary": summary_payload(
                stats,
                display_tz,
                timezone=str(display_tz),
                selected_tokens=selected_tokens,
                group_by=group_fields,
            ),
            "totals": {token: totals[token] for token in selected_tokens},
            "rows": [
                {
                    **dict(zip(group_fields, key)),
                    **{token: usage[token] for token in selected_tokens},
                }
                for key, usage in sorted_groups
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    if args.format == "jsonl":
        if group_fields:
            for key, usage in sorted_groups:
                record = {
                    **dict(zip(group_fields, key)),
                    **{token: usage[token] for token in selected_tokens},
                }
                print(json.dumps(record, ensure_ascii=False))
        else:
            print(
                json.dumps(
                    {token: totals[token] for token in selected_tokens},
                    ensure_ascii=False,
                )
            )
        return

    if args.format in {"csv", "tsv"}:
        writer = csv.writer(
            sys.stdout,
            delimiter="\t" if args.format == "tsv" else ",",
            lineterminator="\n",
        )
        writer.writerow(group_fields + selected_tokens)
        rows_source: list[tuple[tuple[str, ...], dict[str, int]]] = (
            sorted_groups if group_fields else [((), totals)]
        )
        for key, usage in rows_source:
            writer.writerow(list(key) + [usage[token] for token in selected_tokens])
        return

    if group_fields:
        headers = group_fields + selected_tokens
        table_rows = [
            list(key) + [format_int(usage[token]) for token in selected_tokens]
            for key, usage in sorted_groups
        ]
        footer = None
        if not args.no_total:
            footer = (
                ["TOTAL"]
                + [""] * (len(group_fields) - 1)
                + [format_int(totals[token]) for token in selected_tokens]
            )
        print_table(headers, table_rows, len(group_fields), footer)
    else:
        summary = summary_payload(stats, display_tz)
        print(
            f"Files: {summary['files_with_usage']}  "
            f"Sessions: {summary['sessions']}  "
            f"Requests: {summary['requests']}  "
            f"Range: {summary['from'] or '-'} .. {summary['to'] or '-'}"
        )
        print()
        metric_rows = [[token, format_int(totals[token])] for token in selected_tokens]
        print_table(["Metric", "Value"], metric_rows, 1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
