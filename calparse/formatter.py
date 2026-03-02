"""Output formatting for calendar events."""

import json
from datetime import date
from itertools import groupby

from .parser import Event

BOX_WIDTH = 68


def format_duration(event: Event) -> str:
    """Format event duration as (5m), (30m), (1h), (1h 30m)."""
    if event.is_all_day:
        return ""

    delta = event.end - event.start
    total_minutes = int(delta.total_seconds() / 60)

    hours = total_minutes // 60
    minutes = total_minutes % 60

    if hours == 0:
        return f"({minutes}m)"
    elif minutes == 0:
        return f"({hours}h)"
    else:
        return f"({hours}h {minutes}m)"


def truncate_url(url: str, max_len: int = 40) -> str:
    """Truncate URL for display, keeping domain visible."""
    if len(url) <= max_len:
        return url
    # Remove protocol prefix for display
    display = url.replace("https://", "").replace("http://", "")
    if len(display) <= max_len:
        return display
    return display[:max_len - 3] + "..."


def format_time(event: Event) -> str:
    """Format event time for display."""
    if event.is_all_day:
        return "All day"

    start_str = event.start.strftime("%-I:%M %p").lower()
    end_str = event.end.strftime("%-I:%M %p").lower()
    return f"{start_str} - {end_str}"


def format_events_text(events: list[Event]) -> str:
    """Format events as human-readable text grouped by day."""
    if not events:
        return "No events found."

    lines = []

    # Group by date
    def get_date(e: Event) -> date:
        return e.start.date()

    for event_date, day_events in groupby(events, key=get_date):
        day_events = list(day_events)

        # Day header
        day_name = event_date.strftime("%A, %B %-d, %Y")
        lines.append(f"\n{day_name}")
        lines.append("-" * len(day_name))

        for event in day_events:
            time_str = format_time(event)
            lines.append(f"  {time_str}")
            lines.append(f"    {event.summary}")
            if event.location:
                lines.append(f"    📍 {event.location}")

    return "\n".join(lines).strip()


def format_events_json(events: list[Event]) -> str:
    """Format events as JSON."""
    event_dicts = []
    for event in events:
        event_dicts.append({
            "summary": event.summary,
            "start": event.start.isoformat(),
            "end": event.end.isoformat(),
            "location": event.location,
            "description": event.description,
            "is_all_day": event.is_all_day
        })
    return json.dumps(event_dicts, indent=2)


def format_events_box(events: list[Event]) -> str:
    """Format events in a visually appealing box format."""
    if not events:
        return "No events found."

    lines = []
    inner_width = BOX_WIDTH - 2  # Width between │ and │

    def get_date(e: Event) -> date:
        return e.start.date()

    for event_date, day_events in groupby(events, key=get_date):
        day_events = list(day_events)

        # Day header with box
        day_name = event_date.strftime("%A, %B %-d, %Y")
        header_content = f"─ {day_name} "
        header_padding = "─" * (inner_width - len(header_content))
        lines.append(f"┌{header_content}{header_padding}┐")

        for event in day_events:
            # Format time
            if event.is_all_day:
                time_str = "All day"
            else:
                time_str = event.start.strftime("%-I:%M %p").lower()

            duration = format_duration(event)

            # Layout: │ {time:>9}   {title:<N}  {duration:>7} │
            time_part = f"{time_str:>9}"
            duration_part = f"{duration:>7}" if duration else "       "

            # Available space for title
            title_space = inner_width - 1 - 9 - 3 - 2 - 7 - 1  # spaces and padding
            title = event.summary[:title_space] if len(event.summary) > title_space else event.summary
            title_padded = f"{title:<{title_space}}"

            line = f"│ {time_part}   {title_padded}  {duration_part} │"
            lines.append(line)

            # Location on separate line if present
            if event.location:
                loc_display = truncate_url(event.location)
                # Indent to align under title (13 spaces), then emoji takes 2 visual chars
                loc_space = inner_width - 13 - 1 - 2  # 13 indent, 1 space after emoji, emoji=2
                loc_padded = f"{loc_display:<{loc_space}}"
                lines.append(f"│{' ' * 13}📍 {loc_padded}│")

        # Bottom of box
        lines.append(f"└{'─' * inner_width}┘")

    return "\n".join(lines)


def format_events_skill(events: list[Event]) -> str:
    """Format events as markdown for /calendar skill consumption."""
    if not events:
        return "No events found."

    lines = []

    def get_date(e: Event) -> date:
        return e.start.date()

    for event_date, day_events in groupby(events, key=get_date):
        day_events = list(day_events)

        # Day header
        day_name = event_date.strftime("%A, %B %-d, %Y")
        lines.append(f"## {day_name}")
        lines.append("")

        for event in day_events:
            # Time range
            if event.is_all_day:
                time_str = "All day"
            else:
                start_str = event.start.strftime("%-I:%M %p").lower()
                end_str = event.end.strftime("%-I:%M %p").lower()
                time_str = f"{start_str} - {end_str}"

            lines.append(f"- **{time_str}** {event.summary}")

            if event.location:
                lines.append(f"  - Location: {event.location}")

        lines.append("")

    return "\n".join(lines).strip()
