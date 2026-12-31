"""Shared helpers for Codex session day-to-day scripts."""

import argparse
import csv
import fnmatch
import io
import json
import os
import re
import sqlite3
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from compression import zstd

ROLLOUT_NAME_RE = re.compile(r"^rollout-(\d{4}-\d{2}-\d{2})T\d{2}-\d{2}-\d{2}-")

INJECTED_USER_PREFIXES = (
    "# AGENTS.md instructions",
    "<environment_context>",
    "<user_instructions>",
    "<INSTRUCTIONS>",
    "<skills_instructions>",
    "<turn_aborted>",
    "The following is the Codex agent history",
)

MESSAGE_MARKER = '"response_item"'


@dataclass(slots=True)
class SessionInfo:
    id: str
    date: date | None
    title: str
    rollout_path: Path
    thread_source: str


@dataclass(slots=True)
class Message:
    timestamp: datetime | None
    role: str
    text: str
    injected: bool
    turn_id: str | None = None


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"invalid date: {value}") from error


def parse_comma_list(value: str) -> list[str]:
    items = [part.strip() for part in value.split(",") if part.strip()]
    if not items:
        raise argparse.ArgumentTypeError("list must not be empty")
    return items


def validate_date_range(
    parser: argparse.ArgumentParser,
    date_from: date | datetime | None,
    date_to: date | datetime | None,
) -> None:
    if date_from and date_to and date_from > date_to:
        parser.error("--from must not be later than --to")


def add_format_argument(
    parser: argparse.ArgumentParser,
    choices: tuple[str, ...],
    default: str,
) -> None:
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=choices,
        default=default,
        help="output format",
    )


def default_codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def sessions_dir() -> Path:
    return default_codex_home() / "sessions"


def state_db_path() -> Path:
    return default_codex_home() / "state_5.sqlite"


def session_index_path() -> Path:
    return default_codex_home() / "session_index.jsonl"


def is_rollout_file(path: Path) -> bool:
    return path.name.endswith((".jsonl", ".zst"))


def collect_rollout_files(raw_paths: list[str]) -> list[Path]:
    if not raw_paths:
        raw_paths = [str(sessions_dir())]

    files: list[Path] = []
    seen: set[Path] = set()
    for raw in raw_paths:
        path = Path(raw).expanduser()
        if not path.exists():
            raise ValueError(f"path does not exist: {raw}")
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


def iter_rollout_lines(path: Path) -> Iterator[str]:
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


def default_session_id(path: Path) -> str:
    name = path.name
    for suffix in (".jsonl.zst", ".zst", ".jsonl"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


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


def matches_pattern(value: str, pattern: str | None) -> bool:
    if not pattern:
        return True
    lowered_value = value.lower()
    lowered_pattern = pattern.lower()
    if any(char in lowered_pattern for char in "*?["):
        return fnmatch.fnmatchcase(lowered_value, lowered_pattern)
    return lowered_pattern in lowered_value


def format_local(timestamp: datetime) -> str:
    return timestamp.astimezone().isoformat(timespec="seconds")


def resolve_session_file(
    session_id: str,
    rollout_path: Path | None = None,
) -> Path | None:
    """Find the rollout file for a session id, handling compressed .zst moves."""
    if rollout_path is not None:
        for candidate in (
            rollout_path,
            Path(f"{rollout_path}.zst"),
        ):
            if candidate.is_file():
                return candidate

    root = sessions_dir()
    if not root.is_dir():
        return None
    for candidate in sorted(root.rglob(f"*{session_id}.jsonl*")):
        if candidate.is_file():
            return candidate
    return None


def find_session(session_id: str) -> SessionInfo | None:
    matches = [
        session
        for session in load_sessions()
        if session.id == session_id or session.id.startswith(session_id)
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(
            f"ambiguous session id prefix {session_id!r} matches {len(matches)} sessions"
        )
    return None


def open_session(session_id: str) -> tuple[SessionInfo, Path]:
    """Resolve a session id to its metadata and rollout file."""
    session = find_session(session_id)
    if session is None:
        raise ValueError(f"session not found: {session_id}")
    path = resolve_session_file(session.id, session.rollout_path)
    if path is None:
        raise ValueError(f"rollout file not found for session: {session.id}")
    return session, path


def load_sessions() -> list[SessionInfo]:
    database = state_db_path()
    if not database.is_file():
        return scan_sessions()

    index_names = load_index_names()
    try:
        with sqlite3.connect(
            f"file:{database}?mode=ro",
            uri=True,
            timeout=5,
        ) as connection:
            connection.execute("PRAGMA busy_timeout = 5000")
            rows = connection.execute(
                "SELECT id, name, title, created_at, rollout_path, thread_source "
                "FROM threads"
            ).fetchall()
    except sqlite3.Error:
        return scan_sessions()

    sessions = []
    for row in rows:
        session_id, name, title, created_at, rollout_path, thread_source = row
        title = (
            nonempty_str(name).strip()
            or index_names.get(str(session_id), "").strip()
            or nonempty_str(title).strip()
            or "(untitled)"
        )
        try:
            start = datetime.fromtimestamp(int(created_at)).astimezone()
        except (TypeError, ValueError, OverflowError, OSError):
            start = None
        sessions.append(
            SessionInfo(
                id=str(session_id),
                date=start.date() if start else None,
                title=title,
                rollout_path=Path(str(rollout_path)),
                thread_source=nonempty_str(thread_source),
            )
        )
    return sessions


def load_index_names() -> dict[str, str]:
    index_path = session_index_path()
    if not index_path.is_file():
        return {}

    names: dict[str, str] = {}
    with index_path.open("rt", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue
            session_id = nonempty_str(record.get("id"))
            name = nonempty_str(record.get("thread_name"))
            if session_id and name:
                names[session_id] = name
    return names


def scan_sessions() -> list[SessionInfo]:
    """Fallback when the state DB is unavailable: read rollout files directly."""
    sessions = []
    root = sessions_dir()
    if not root.is_dir():
        return sessions
    for path in sorted(root.rglob("*")):
        if not path.is_file() or not is_rollout_file(path):
            continue
        session = scan_session_file(path)
        if session is not None:
            sessions.append(session)
    return sessions


def scan_session_file(path: Path) -> SessionInfo | None:
    session_id = ""
    title = ""
    thread_source = ""
    try:
        for line in iter_rollout_lines(path):
            if '"session_meta"' in line:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                payload = event.get("payload")
                if not isinstance(payload, dict):
                    continue
                session_id = (
                    nonempty_str(payload.get("id"))
                    or nonempty_str(payload.get("session_id"))
                    or session_id
                )
                source = payload.get("source")
                if isinstance(source, dict) and "subagent" in source:
                    thread_source = "subagent"
                continue
            if MESSAGE_MARKER in line and not title:
                message = parse_message_line(line)
                if (
                    message is not None
                    and message.role == "user"
                    and not message.injected
                ):
                    title = message.text.strip().splitlines()[0][:120]
            if title and session_id:
                break
    except (OSError, zstd.ZstdError):
        return None

    if not session_id:
        session_id = default_session_id(path)
    return SessionInfo(
        id=session_id,
        date=rollout_date(path),
        title=title or "(untitled)",
        rollout_path=path,
        thread_source=thread_source,
    )


def iter_messages(
    path: Path,
    roles: Iterable[str] | None = None,
    include_injected: bool = False,
) -> Iterator[Message]:
    allowed_roles = set(roles) if roles is not None else None
    for line in iter_rollout_lines(path):
        if MESSAGE_MARKER not in line:
            continue
        message = parse_message_line(line)
        if message is None:
            continue
        if allowed_roles is not None and message.role not in allowed_roles:
            continue
        if message.injected and not include_injected:
            continue
        yield message


def parse_message_line(line: str) -> Message | None:
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(event, dict) or event.get("type") != "response_item":
        return None
    payload = event.get("payload")
    if not isinstance(payload, dict) or payload.get("type") != "message":
        return None

    role = nonempty_str(payload.get("role"))
    if not role:
        return None
    content = payload.get("content")
    if not isinstance(content, list):
        return None
    texts = [
        text
        for item in content
        if isinstance(item, dict) and (text := nonempty_str(item.get("text")))
    ]
    text = "\n".join(texts)
    meta = payload.get("internal_chat_message_metadata_passthrough")
    turn_id = None
    if isinstance(meta, dict):
        turn_id = nonempty_str(meta.get("turn_id")) or None

    return Message(
        timestamp=parse_timestamp(event.get("timestamp")),
        role=role,
        text=text,
        injected=role == "user" and is_injected_user_message(payload, text),
        turn_id=turn_id,
    )


def is_injected_user_message(payload: dict[str, Any], text: str) -> bool:
    meta = payload.get("internal_chat_message_metadata_passthrough")
    if isinstance(meta, dict):
        kinds = meta.get("content_item_kinds")
        if isinstance(kinds, list) and kinds:
            return "user.text" not in kinds
    return text.lstrip().startswith(INJECTED_USER_PREFIXES)


def message_record(
    index: int,
    message: Message,
    *,
    include_role: bool,
) -> dict[str, object]:
    record: dict[str, object] = {
        "index": index,
        "timestamp": format_local(message.timestamp) if message.timestamp else None,
    }
    if include_role:
        record["role"] = message.role
    record["text"] = message.text.strip()
    return record


def render_message_text(messages: list[Message], *, include_role: bool) -> str:
    blocks = []
    for index, message in enumerate(messages, start=1):
        timestamp = format_local(message.timestamp) if message.timestamp else "-"
        header = (
            f"[{index}] {message.role} {timestamp}"
            if include_role
            else f"[{index}] {timestamp}"
        )
        blocks.append(f"{header}\n{message.text.strip()}")
    if not blocks:
        return ""
    return "\n\n".join(blocks) + "\n"


def render_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_jsonl(records: list[dict[str, Any]]) -> str:
    return "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)


def render_delimited(
    records: list[dict[str, Any]],
    fieldnames: list[str],
    output_format: str,
) -> str:
    output = io.StringIO()
    writer = csv.writer(
        output,
        delimiter="\t" if output_format == "tsv" else ",",
        lineterminator="\n",
    )
    writer.writerow(fieldnames)
    for record in records:
        writer.writerow([record[field] for field in fieldnames])
    return output.getvalue()


def format_table(
    headers: list[str],
    rows: list[list[str]],
    right_aligned_from: int,
    footer: list[str] | None = None,
) -> str:
    widths = [len(header) for header in headers]
    for row in [*rows, *([footer] if footer else [])]:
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
