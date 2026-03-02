"""CLI entry point for calparse."""

import argparse
import os
import sys
from datetime import date, datetime, timedelta

import pytz

from .parser import fetch_ics, parse_ics
from .formatter import format_events_text, format_events_json, format_events_box, format_events_skill


DEFAULT_TIMEZONE = "America/Los_Angeles"


def parse_date_range(args: list[str]) -> tuple[date, date]:
    """Parse date range from positional arguments.

    Supports:
    - (empty) -> this week
    - today -> today
    - tomorrow -> tomorrow
    - week -> this week (Mon-Sun)
    - YYYY-MM-DD -> single day
    - YYYY-MM-DD YYYY-MM-DD -> date range
    """
    today = date.today()

    if not args:
        # Default: this week (Monday to Sunday)
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        return start, end

    arg = args[0].lower()

    if arg == "today":
        return today, today

    if arg == "tomorrow":
        tomorrow = today + timedelta(days=1)
        return tomorrow, tomorrow

    if arg == "week":
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        return start, end

    # Try parsing as date
    try:
        start = datetime.strptime(args[0], "%Y-%m-%d").date()
        if len(args) >= 2:
            end = datetime.strptime(args[1], "%Y-%m-%d").date()
        else:
            end = start
        return start, end
    except ValueError:
        print(f"Error: Invalid date format '{args[0]}'. Use YYYY-MM-DD.", file=sys.stderr)
        sys.exit(1)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="calparse",
        description="Parse and display ICS calendar feeds"
    )
    parser.add_argument(
        "date_range",
        nargs="*",
        help="Date range: today, tomorrow, week, YYYY-MM-DD, or YYYY-MM-DD YYYY-MM-DD"
    )
    parser.add_argument(
        "--url",
        help="ICS calendar URL (default: OUTLOOK_CALENDAR_ICS env var)"
    )
    parser.add_argument(
        "--tz", "--timezone",
        default=DEFAULT_TIMEZONE,
        help=f"Timezone for display (default: {DEFAULT_TIMEZONE})"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON"
    )
    parser.add_argument(
        "--skill",
        action="store_true",
        help="Output as markdown for /calendar skill"
    )

    args = parser.parse_args()

    # Get ICS URL
    ics_url = args.url or os.environ.get("OUTLOOK_CALENDAR_ICS")
    if not ics_url:
        print("Error: No ICS URL provided. Set OUTLOOK_CALENDAR_ICS env var or use --url.",
              file=sys.stderr)
        sys.exit(1)

    # Parse timezone
    try:
        local_tz = pytz.timezone(args.tz)
    except pytz.UnknownTimeZoneError:
        print(f"Error: Unknown timezone '{args.tz}'", file=sys.stderr)
        sys.exit(1)

    # Parse date range
    start_date, end_date = parse_date_range(args.date_range)

    # Fetch and parse ICS
    try:
        ics_content = fetch_ics(ics_url)
    except Exception as e:
        print(f"Error fetching calendar: {e}", file=sys.stderr)
        sys.exit(1)

    events = parse_ics(ics_content, start_date, end_date, local_tz)

    # Output
    if args.json:
        print(format_events_json(events))
    elif args.skill:
        print(format_events_skill(events))
    else:
        print(format_events_box(events))


if __name__ == "__main__":
    main()
