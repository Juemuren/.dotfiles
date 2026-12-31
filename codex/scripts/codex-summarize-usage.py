#!/usr/bin/env python3

"""Aggregate Codex token usage from ~/.codex/sessions rollouts."""

import argparse
import csv
import fnmatch
import io
import json
import os
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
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
class RawUsageRecordEvent:
    timestamp: datetime | None
    usage: dict[str, Any]
    model: str
    cwd: str


@dataclass(slots=True)
class RawTokenCountEvent:
    timestamp: datetime | None
    total_usage: dict[str, Any]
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


@dataclass(slots=True)
class Options:
    files: list[Path]
    date_from: datetime | None
    date_to: datetime | None
    timezone: tzinfo
    tokens: list[str]
    groups: list[str]
    output_format: str
    sort_field: str
    order: str
    limit: int | None
    model_pattern: str | None
    cwd_pattern: str | None
    thread_sources: set[str]
    exclude_subagents: bool
    no_total: bool
    verbose: bool


@dataclass(slots=True)
class AggregationResult:
    totals: dict[str, int]
    rows: list[tuple[tuple[str, ...], dict[str, int]]]
    stats: ScanStats


def parse_tz(value: str) -> tzinfo:
    if value.lower() == "local":
        return datetime.now().astimezone().tzinfo or UTC
    if value.upper() in {"UTC", "Z"}:
        return UTC
    try:
        return ZoneInfo(value)
    except ZoneInfoNotFoundError as exc:
        raise argparse.ArgumentTypeError(f"unknown timezone: {value}") from exc


def parse_date_or_datetime(value: str) -> date | datetime:
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid date/time: {value}") from exc


def resolve_bound(
    value: date | datetime | None, tz: tzinfo, *, end_of_day: bool
) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=tz)
    bound_time = time.max if end_of_day else time.min
    return datetime.combine(value, bound_time, tzinfo=tz)


def positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid integer: {value}") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("value must be >= 1")
    return parsed


def parse_comma_list(value: str) -> list[str]:
    items = [part.strip() for part in value.split(",") if part.strip()]
    if not items:
        raise argparse.ArgumentTypeError("list must not be empty")
    return items


class CommaChoices(tuple[str, ...]):
    def __contains__(self, value: object) -> bool:
        if isinstance(value, (list, tuple)):
            return bool(value) and all(tuple.__contains__(self, item) for item in value)
        return tuple.__contains__(self, value)


def parse_token_list(value: str) -> list[str]:
    allowed = ("all", *TOKEN_ALIASES)
    tokens = parse_comma_list(value)
    for token in tokens:
        if token not in allowed:
            raise argparse.ArgumentTypeError(
                f"invalid choice: {token!r} (choose from {', '.join(map(repr, allowed))})"
            )
    return tokens


def parse_group_list(value: str) -> list[str]:
    groups = parse_comma_list(value)
    for group in groups:
        if group not in GROUP_FIELDS:
            raise argparse.ArgumentTypeError(
                f"invalid choice: {group!r} "
                f"(choose from {', '.join(map(repr, GROUP_FIELDS))})"
            )
    return groups


def unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


class HelpFormatter(
    argparse.RawDescriptionHelpFormatter,
    argparse.ArgumentDefaultsHelpFormatter,
):
    pass


def build_parser() -> argparse.ArgumentParser:
    program = Path(sys.argv[0]).name
    examples = (
        program,
        f"{program} --by day --tokens output",
        f"{program} --from 2026-12-01 --to 2026-12-31 --format json",
        f"{program} --by month,model --format csv",
    )
    parser = argparse.ArgumentParser(
        description="Aggregate Codex token usage from ~/.codex/sessions rollouts.",
        epilog="Examples:\n" + "\n".join(f"  {example}" for example in examples),
        formatter_class=HelpFormatter,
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
        type=parse_date_or_datetime,
        metavar="DATE",
        help="start date/time (YYYY-MM-DD or ISO datetime, interpreted in --tz)",
    )
    parser.add_argument(
        "--to",
        "--until",
        dest="date_to",
        type=parse_date_or_datetime,
        metavar="DATE",
        help="end date/time, inclusive (YYYY-MM-DD or ISO datetime, in --tz)",
    )
    parser.add_argument(
        "--tz",
        type=parse_tz,
        default="local",
        metavar="TIMEZONE",
        help="timezone for date filters and day/month grouping",
    )
    parser.add_argument(
        "--tokens",
        "--token",
        dest="tokens",
        action="extend",
        type=parse_token_list,
        choices=CommaChoices(("all", *TOKEN_ALIASES)),
        help="token field to report (repeatable or comma-separated; use 'all' for every field)",
    )
    parser.add_argument(
        "--by",
        "--group-by",
        dest="group_by",
        action="extend",
        type=parse_group_list,
        choices=CommaChoices(GROUP_FIELDS),
        help="grouping field (repeatable or comma-separated)",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=("table", "json", "jsonl", "csv", "tsv"),
        default="table",
        help="output format",
    )
    parser.add_argument(
        "--sort",
        dest="sort_field",
        choices=("key", *TOKEN_ALIASES),
        help=(
            "group sort field (when omitted, uses total_tokens if selected, "
            "otherwise the first selected token)"
        ),
    )
    parser.add_argument(
        "--order",
        choices=("asc", "desc"),
        help="sort order (when omitted, desc, or asc for key)",
    )
    parser.add_argument(
        "--reverse",
        action="store_true",
        help="reverse the sort order",
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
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
        action="extend",
        type=parse_comma_list,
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


def parse_cli(argv: list[str] | None = None) -> Options:
    parser = build_parser()
    args = parser.parse_args(argv)

    raw_timezone = args.tz
    timezone = parse_tz(raw_timezone) if isinstance(raw_timezone, str) else raw_timezone
    date_from = resolve_bound(args.date_from, timezone, end_of_day=False)
    date_to = resolve_bound(args.date_to, timezone, end_of_day=True)
    if date_from and date_to and date_from > date_to:
        parser.error("--from must not be later than --to")

    if not args.tokens or "all" in args.tokens:
        tokens = list(TOKEN_FIELDS)
    else:
        tokens = unique([TOKEN_ALIASES[alias] for alias in args.tokens])
    groups = unique(args.group_by) if args.group_by else []
    if args.sort_field == "key":
        sort_field = "key"
    elif args.sort_field:
        sort_field = TOKEN_ALIASES[args.sort_field]
    else:
        sort_field = "total_tokens" if "total_tokens" in tokens else tokens[0]
    order = args.order or ("asc" if sort_field == "key" else "desc")
    if args.reverse:
        order = "asc" if order == "desc" else "desc"

    try:
        files = collect_files(args.paths)
    except ValueError as error:
        parser.error(str(error))

    return Options(
        files=files,
        date_from=date_from,
        date_to=date_to,
        timezone=timezone,
        tokens=tokens,
        groups=groups,
        output_format=args.output_format,
        sort_field=sort_field,
        order=order,
        limit=args.limit,
        model_pattern=args.model,
        cwd_pattern=args.cwd,
        thread_sources=set(args.thread_source or []),
        exclude_subagents=args.exclude_subagents,
        no_total=args.no_total,
        verbose=args.verbose,
    )


def is_rollout_file(path: Path) -> bool:
    return path.name.endswith(".jsonl") or path.name.endswith(".zst")


def default_codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def collect_files(raw_paths: list[str]) -> list[Path]:
    if not raw_paths:
        raw_paths = [str(default_codex_home() / "sessions")]

    files: list[Path] = []
    seen: set[Path] = set()
    for raw in raw_paths:
        path = Path(raw).expanduser()
        if not path.exists():
            raise ValueError(f"path does not exist: {path}")
        explicit_file = path.is_file()
        candidates = [path] if explicit_file else sorted(path.rglob("*"))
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


def nonempty_str(value: Any) -> str:
    return value if isinstance(value, str) and value else ""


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
    thread_source = nonempty_str(payload.get("thread_source"))
    if thread_source:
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
    raw_events: list[RawTokenCountEvent],
    fallback_timestamp: datetime,
) -> list[UsageEvent]:
    events: list[UsageEvent] = []
    previous: dict[str, int] | None = None
    for raw_event in raw_events:
        current = normalize_usage(raw_event.total_usage)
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
                timestamp=raw_event.timestamp or fallback_timestamp,
                usage=delta,
                model=raw_event.model,
                cwd=raw_event.cwd,
            )
        )
    return events


def build_usage_events(
    raw_usage_records: list[RawUsageRecordEvent],
    raw_token_count: list[RawTokenCountEvent],
    fallback_timestamp: datetime,
) -> list[UsageEvent]:
    if not raw_usage_records:
        return convert_token_count_events(raw_token_count, fallback_timestamp)

    events: list[UsageEvent] = []
    for raw_event in raw_usage_records:
        usage = normalize_usage(raw_event.usage)
        if not any(usage[token_field] for token_field in TOKEN_FIELDS):
            continue
        events.append(
            UsageEvent(
                timestamp=raw_event.timestamp or fallback_timestamp,
                usage=usage,
                model=raw_event.model,
                cwd=raw_event.cwd,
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
    raw_usage_records: list[RawUsageRecordEvent] = []
    raw_token_count: list[RawTokenCountEvent] = []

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
                session_id = (
                    nonempty_str(payload.get("id"))
                    or nonempty_str(payload.get("session_id"))
                    or session_id
                )
                thread_source = extract_thread_source(payload)
                current_cwd = nonempty_str(payload.get("cwd")) or current_cwd
                meta_timestamp = parse_timestamp(payload.get("timestamp"))
            meta_timestamp = (
                meta_timestamp or timestamp or parse_timestamp(payload.get("timestamp"))
            )
        elif event_type == "turn_context":
            current_model = nonempty_str(payload.get("model")) or current_model
            current_cwd = nonempty_str(payload.get("cwd")) or current_cwd
        elif event_type == "token_usage_record":
            usage = payload.get("usage")
            if not isinstance(usage, dict):
                continue
            raw_usage_records.append(
                RawUsageRecordEvent(
                    timestamp=timestamp,
                    usage=usage,
                    model=nonempty_str(payload.get("model")) or current_model,
                    cwd=current_cwd,
                )
            )
        elif event_type == "event_msg" and payload.get("type") == "token_count":
            info = payload.get("info")
            if not isinstance(info, dict):
                continue
            total_usage = info.get("total_token_usage")
            if not isinstance(total_usage, dict):
                continue
            raw_token_count.append(
                RawTokenCountEvent(
                    timestamp=timestamp,
                    total_usage=total_usage,
                    model=current_model,
                    cwd=current_cwd,
                )
            )

    fallback_timestamp = meta_timestamp or datetime.fromtimestamp(
        path.stat().st_mtime, tz=UTC
    )
    return SessionUsage(
        path=path,
        session_id=session_id,
        thread_source=thread_source,
        events=build_usage_events(
            raw_usage_records, raw_token_count, fallback_timestamp
        ),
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


def event_matches(event: UsageEvent, options: Options) -> bool:
    if options.date_from and event.timestamp < options.date_from:
        return False
    if options.date_to and event.timestamp > options.date_to:
        return False
    if not matches_pattern(event.model, options.model_pattern):
        return False
    return matches_pattern(event.cwd, options.cwd_pattern)


def aggregate(options: Options) -> AggregationResult:
    totals = {token_field: 0 for token_field in TOKEN_FIELDS}
    grouped: dict[tuple[str, ...], dict[str, int]] = defaultdict(
        lambda: {token_field: 0 for token_field in TOKEN_FIELDS}
    )
    stats = ScanStats()

    for path in options.files:
        try:
            session = parse_rollout(path)
        except Exception as error:  # noqa: BLE001
            stats.files_failed += 1
            print(f"warning: failed to read {path}: {error}", file=sys.stderr)
            continue

        stats.files_scanned += 1
        stats.bad_lines += session.bad_lines

        if options.exclude_subagents and session.thread_source == "subagent":
            continue
        if (
            options.thread_sources
            and session.thread_source not in options.thread_sources
        ):
            continue

        file_has_usage = False
        for event in session.events:
            if not event_matches(event, options):
                continue
            file_has_usage = True
            stats.events += 1
            stats.min_timestamp = (
                event.timestamp
                if stats.min_timestamp is None
                else min(stats.min_timestamp, event.timestamp)
            )
            stats.max_timestamp = (
                event.timestamp
                if stats.max_timestamp is None
                else max(stats.max_timestamp, event.timestamp)
            )

            key = tuple(
                dimension_value(dimension, event, session, options.timezone)
                for dimension in options.groups
            )
            bucket = grouped[key] if options.groups else None
            for token_field in TOKEN_FIELDS:
                value = event.usage[token_field]
                totals[token_field] += value
                if bucket is not None:
                    bucket[token_field] += value

        if file_has_usage:
            stats.files_with_usage += 1
            stats.session_ids.add(session.session_id)

    sorted_groups = sorted(
        grouped.items(),
        key=lambda item: (
            item[0] if options.sort_field == "key" else item[1][options.sort_field]
        ),
        reverse=options.order == "desc",
    )
    if options.limit is not None:
        sorted_groups = sorted_groups[: options.limit]

    return AggregationResult(totals=totals, rows=sorted_groups, stats=stats)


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


def selected_values(usage: dict[str, int], options: Options) -> dict[str, int]:
    return {token: usage[token] for token in options.tokens}


def selected_record(
    key: tuple[str, ...],
    usage: dict[str, int],
    options: Options,
) -> dict[str, Any]:
    return {
        **dict(zip(options.groups, key)),
        **selected_values(usage, options),
    }


def format_int(value: int) -> str:
    return f"{value:,}"


def format_table(
    headers: list[str],
    rows: list[list[str]],
    right_aligned_from: int,
    footer: list[str] | None = None,
) -> str:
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

    separator = "  ".join("-" * width for width in widths)
    lines = [format_row(headers), separator]
    lines.extend(format_row(row) for row in rows)
    if footer:
        lines.append(separator)
        lines.append(format_row(footer))
    return "\n".join(lines) + "\n"


def render_json(options: Options, result: AggregationResult) -> str:
    payload = {
        "summary": summary_payload(
            result.stats,
            options.timezone,
            timezone=str(options.timezone),
            selected_tokens=options.tokens,
            group_by=options.groups,
        ),
        "totals": selected_values(result.totals, options),
        "rows": [selected_record(key, usage, options) for key, usage in result.rows],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_jsonl(options: Options, result: AggregationResult) -> str:
    if options.groups:
        records = [selected_record(key, usage, options) for key, usage in result.rows]
    else:
        records = [selected_values(result.totals, options)]
    return "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)


def render_delimited(options: Options, result: AggregationResult) -> str:
    output = io.StringIO()
    writer = csv.writer(
        output,
        delimiter="\t" if options.output_format == "tsv" else ",",
        lineterminator="\n",
    )
    writer.writerow(options.groups + options.tokens)
    rows = result.rows if options.groups else [((), result.totals)]
    for key, usage in rows:
        writer.writerow(list(key) + [usage[token] for token in options.tokens])
    return output.getvalue()


def render_table(options: Options, result: AggregationResult) -> str:
    if not options.groups:
        summary = summary_payload(result.stats, options.timezone)
        header = (
            f"Files: {summary['files_with_usage']}  "
            f"Sessions: {summary['sessions']}  "
            f"Requests: {summary['requests']}  "
            f"Range: {summary['from'] or '-'} .. {summary['to'] or '-'}\n\n"
        )
        rows = [[token, format_int(result.totals[token])] for token in options.tokens]
        return header + format_table(["Metric", "Value"], rows, 1)

    headers = options.groups + options.tokens
    rows = [
        list(key) + [format_int(usage[token]) for token in options.tokens]
        for key, usage in result.rows
    ]
    footer = None
    if not options.no_total:
        footer = (
            ["TOTAL"]
            + [""] * (len(options.groups) - 1)
            + [format_int(result.totals[token]) for token in options.tokens]
        )
    return format_table(headers, rows, len(options.groups), footer)


Renderer = Callable[[Options, AggregationResult], str]

RENDERERS: dict[str, Renderer] = {
    "table": render_table,
    "json": render_json,
    "jsonl": render_jsonl,
    "csv": render_delimited,
    "tsv": render_delimited,
}


def print_verbose_stats(stats: ScanStats) -> None:
    print(
        f"scanned {stats.files_scanned} files "
        f"(failed: {stats.files_failed}, bad lines: {stats.bad_lines}), "
        f"{len(stats.session_ids)} sessions, {stats.events} usage events",
        file=sys.stderr,
    )


def main(argv: list[str] | None = None) -> None:
    options = parse_cli(argv)
    result = aggregate(options)
    if options.verbose:
        print_verbose_stats(result.stats)
    sys.stdout.write(RENDERERS[options.output_format](options, result))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130) from None
