# calparse

Parse and display ICS calendar feeds (like Outlook's published calendar URL).

## Installation

```bash
cd ~/code/calparse
pip install -e .
```

## Configuration

Set your calendar URL as an environment variable:

```bash
export OUTLOOK_CALENDAR_ICS="https://outlook.office365.com/owa/calendar/..."
```

## Usage

```bash
# Show this week's schedule (default)
calparse

# Show specific date ranges
calparse today
calparse tomorrow
calparse week
calparse 2026-02-23
calparse 2026-02-23 2026-02-27

# Use a different calendar URL
calparse --url "https://..."

# Change timezone (default: America/Los_Angeles)
calparse --tz "America/New_York"

# Output as JSON
calparse --json
```

## Output Example

```
Monday, February 23, 2026
-------------------------
  9:00 am - 10:00 am
    Team Standup
  2:00 pm - 3:00 pm
    Project Review
    📍 Conference Room A

Tuesday, February 24, 2026
--------------------------
  All day
    Company Holiday
```
