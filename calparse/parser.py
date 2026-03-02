"""ICS parsing and RRULE expansion."""

import re
from datetime import datetime, date, timedelta
from typing import Optional
from dataclasses import dataclass

import requests
from dateutil import rrule
from dateutil.parser import parse as parse_datetime
import pytz


# Windows timezone name to IANA/Olson mapping
WINDOWS_TZ_MAP = {
    "Pacific Standard Time": "America/Los_Angeles",
    "Mountain Standard Time": "America/Denver",
    "Central Standard Time": "America/Chicago",
    "Eastern Standard Time": "America/New_York",
    "UTC": "UTC",
    "GMT Standard Time": "Europe/London",
    "W. Europe Standard Time": "Europe/Berlin",
    "Central European Standard Time": "Europe/Warsaw",
    "India Standard Time": "Asia/Kolkata",
    "China Standard Time": "Asia/Shanghai",
    "Tokyo Standard Time": "Asia/Tokyo",
    "AUS Eastern Standard Time": "Australia/Sydney",
}


def get_timezone(tz_name: str) -> pytz.BaseTzInfo | None:
    """Get a pytz timezone, handling Windows timezone names."""
    # Try direct lookup first
    try:
        return pytz.timezone(tz_name)
    except pytz.UnknownTimeZoneError:
        pass

    # Try Windows timezone mapping
    if tz_name in WINDOWS_TZ_MAP:
        return pytz.timezone(WINDOWS_TZ_MAP[tz_name])

    return None


@dataclass
class Event:
    """Represents a calendar event."""
    summary: str
    start: datetime
    end: datetime
    location: Optional[str] = None
    description: Optional[str] = None
    is_all_day: bool = False


def unfold_ics(content: str) -> str:
    """Unfold ICS line continuations (lines starting with space/tab)."""
    return re.sub(r'\r?\n[ \t]', '', content)


def parse_ics_datetime(value: str, tzinfo: Optional[pytz.BaseTzInfo] = None) -> datetime:
    """Parse an ICS datetime value.

    Handles:
    - YYYYMMDD (all-day events)
    - YYYYMMDDTHHMMSS (local time)
    - YYYYMMDDTHHMMSSZ (UTC)
    """
    value = value.strip()

    # All-day event (date only)
    if len(value) == 8 and value.isdigit():
        dt = datetime.strptime(value, '%Y%m%d')
        if tzinfo:
            dt = tzinfo.localize(dt)
        return dt

    # UTC time
    if value.endswith('Z'):
        dt = datetime.strptime(value[:-1], '%Y%m%dT%H%M%S')
        return pytz.UTC.localize(dt)

    # Local time
    try:
        dt = datetime.strptime(value, '%Y%m%dT%H%M%S')
        if tzinfo:
            dt = tzinfo.localize(dt)
        return dt
    except ValueError:
        # Fall back to dateutil parser
        return parse_datetime(value)


def parse_dtstart(line: str, default_tz: pytz.BaseTzInfo) -> tuple[datetime, bool]:
    """Parse DTSTART line, returning (datetime, is_all_day)."""
    is_all_day = False
    tzinfo = default_tz

    # Check for TZID parameter
    if ';' in line:
        params, value = line.split(':', 1)
        if 'TZID=' in params:
            tz_name = re.search(r'TZID=([^;:]+)', params).group(1)
            parsed_tz = get_timezone(tz_name)
            if parsed_tz:
                tzinfo = parsed_tz
        if 'VALUE=DATE' in params:
            is_all_day = True
    else:
        value = line.split(':', 1)[1]

    # Detect all-day from value format
    if len(value.strip()) == 8:
        is_all_day = True

    dt = parse_ics_datetime(value, tzinfo)
    return dt, is_all_day


def parse_dtend(line: str, default_tz: pytz.BaseTzInfo) -> datetime:
    """Parse DTEND line."""
    tzinfo = default_tz

    if ';' in line:
        params, value = line.split(':', 1)
        if 'TZID=' in params:
            tz_name = re.search(r'TZID=([^;:]+)', params).group(1)
            parsed_tz = get_timezone(tz_name)
            if parsed_tz:
                tzinfo = parsed_tz
    else:
        value = line.split(':', 1)[1]

    return parse_ics_datetime(value, tzinfo)


def expand_rrule(rrule_str: str, dtstart: datetime, start_date: date, end_date: date) -> list[datetime]:
    """Expand an RRULE to get all occurrences in the date range."""
    # Parse the RRULE
    rule = rrule.rrulestr(rrule_str, dtstart=dtstart)

    # Convert date range to datetime for comparison
    range_start = datetime.combine(start_date, datetime.min.time())
    range_end = datetime.combine(end_date, datetime.max.time())

    if dtstart.tzinfo:
        range_start = dtstart.tzinfo.localize(range_start)
        range_end = dtstart.tzinfo.localize(range_end)

    # Get occurrences in range
    occurrences = rule.between(range_start, range_end, inc=True)

    # Fix DST offset issue: dateutil.rrule preserves the original UTC offset,
    # but we want the wall-clock time to stay constant (e.g., always 6:30 AM).
    # Re-localize each occurrence to get the correct offset for that date.
    fixed_occurrences = []
    for occ in occurrences:
        if occ.tzinfo and hasattr(dtstart.tzinfo, 'localize'):
            # Get the naive local time and re-localize for the correct DST offset
            naive_time = occ.replace(tzinfo=None)
            fixed_occ = dtstart.tzinfo.localize(naive_time)
            fixed_occurrences.append(fixed_occ)
        else:
            fixed_occurrences.append(occ)

    return fixed_occurrences


def fetch_ics(url: str) -> str:
    """Fetch ICS content from a URL."""
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.text


def parse_ics(content: str, start_date: date, end_date: date,
              local_tz: pytz.BaseTzInfo) -> list[Event]:
    """Parse ICS content and return events in the date range."""
    content = unfold_ics(content)
    lines = content.split('\n')

    events = []
    in_event = False
    event_lines = []

    for line in lines:
        line = line.strip()
        if line == 'BEGIN:VEVENT':
            in_event = True
            event_lines = []
        elif line == 'END:VEVENT':
            in_event = False
            parsed_events = parse_event_lines(event_lines, start_date, end_date, local_tz)
            events.extend(parsed_events)
        elif in_event:
            event_lines.append(line)

    # Sort by start time
    events.sort(key=lambda e: e.start)
    return events


def parse_event_lines(lines: list[str], start_date: date, end_date: date,
                      local_tz: pytz.BaseTzInfo) -> list[Event]:
    """Parse a single VEVENT's lines into Event object(s)."""
    summary = ""
    dtstart = None
    dtend = None
    location = None
    description = None
    rrule_str = None
    is_all_day = False
    exdates = []

    for line in lines:
        if line.startswith('SUMMARY:'):
            summary = line[8:]
        elif line.startswith('DTSTART'):
            dtstart, is_all_day = parse_dtstart(line, local_tz)
        elif line.startswith('DTEND'):
            dtend = parse_dtend(line, local_tz)
        elif line.startswith('LOCATION:'):
            location = line[9:]
        elif line.startswith('DESCRIPTION:'):
            description = line[12:]
        elif line.startswith('RRULE:'):
            rrule_str = line[6:]
        elif line.startswith('EXDATE'):
            # Parse excluded dates
            if ':' in line:
                exdate_value = line.split(':', 1)[1]
                for ex in exdate_value.split(','):
                    try:
                        ex_dt = parse_ics_datetime(ex.strip(), local_tz)
                        exdates.append(ex_dt.date() if hasattr(ex_dt, 'date') else ex_dt)
                    except:
                        pass

    if not dtstart:
        return []

    # Calculate duration
    if dtend:
        duration = dtend - dtstart
    else:
        duration = timedelta(hours=1) if not is_all_day else timedelta(days=1)

    events = []

    if rrule_str:
        # Expand recurring event
        occurrences = expand_rrule(f"RRULE:{rrule_str}", dtstart, start_date, end_date)
        for occ in occurrences:
            # Skip excluded dates
            occ_date = occ.date() if hasattr(occ, 'date') else occ
            if any(occ_date == ex if isinstance(ex, date) else occ_date == ex.date() for ex in exdates):
                continue

            occ_end = occ + duration

            # Convert to local timezone for display
            if occ.tzinfo:
                occ = occ.astimezone(local_tz)
            if occ_end.tzinfo:
                occ_end = occ_end.astimezone(local_tz)

            events.append(Event(
                summary=summary,
                start=occ,
                end=occ_end,
                location=location,
                description=description,
                is_all_day=is_all_day
            ))
    else:
        # Single event - check if it falls in range
        event_date = dtstart.date() if hasattr(dtstart, 'date') else dtstart
        if start_date <= event_date <= end_date:
            # Convert to local timezone
            if dtstart.tzinfo:
                dtstart = dtstart.astimezone(local_tz)
            event_end = dtstart + duration
            if dtend and dtend.tzinfo:
                event_end = dtend.astimezone(local_tz)

            events.append(Event(
                summary=summary,
                start=dtstart,
                end=event_end,
                location=location,
                description=description,
                is_all_day=is_all_day
            ))

    return events
