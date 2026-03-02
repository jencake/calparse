"""calparse - Parse and display ICS calendar feeds."""

from .parser import fetch_ics, parse_ics, Event

__version__ = "0.1.0"

__all__ = ["fetch_ics", "parse_ics", "Event"]
