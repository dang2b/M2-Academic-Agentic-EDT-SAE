"""iCalendar (RFC 5545) export. Pure text formatting."""
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

LINE_LIMIT = 75  # octets


@dataclass(frozen=True)
class Event:
    uid: str
    start: datetime
    end: datetime
    summary: str
    location: str
    description: Sequence[str]  # one entry per line


def escape(text: str) -> str:
    text = text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    # A lone carriage return would otherwise end the content line early
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")


def fold(line: str) -> str:
    """Splits a content line into chunks of at most 75 UTF-8 octets, never inside a character."""
    chunks, current = [], ""
    for character in line:
        if len((current + character).encode()) > LINE_LIMIT:
            chunks.append(current)
            current = " "
        current += character
    chunks.append(current)
    return "\r\n".join(chunks)


def _utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _event_lines(event: Event, stamp: str) -> list[str]:
    lines = [
        "BEGIN:VEVENT",
        f"UID:{event.uid}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{_utc(event.start)}",
        f"DTEND:{_utc(event.end)}",
        f"SUMMARY:{escape(event.summary)}",
    ]
    if event.location:
        lines.append(f"LOCATION:{escape(event.location)}")
    description = escape("\n".join(event.description))
    return [*lines, f"DESCRIPTION:{description}", "END:VEVENT"]


def build_calendar(name: str, events: Sequence[Event]) -> str:
    stamp = _utc(datetime.now(UTC))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SAE-EDT//Calendar Export//FR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape(name)}",
    ]
    for event in events:
        lines += _event_lines(event, stamp)
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"
