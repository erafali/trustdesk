
import re
from datetime import datetime


def parse_ticket_date(raw_date):
    """
    Validate and normalize a ticket date.

    Returns:
        clean_date
        date_status
        possible_day_first
        possible_month_first
    """

    if raw_date is None or not raw_date.strip():
        return {
            "clean_date": "",
            "date_status": "missing",
            "possible_day_first": "",
            "possible_month_first": "",
        }

    raw_date = raw_date.strip()

    # Format 1: YYYY-MM-DD
    if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", raw_date):
        try:
            date = datetime.strptime(raw_date, "%Y-%m-%d")

            return {
                "clean_date": date.strftime("%Y-%m-%d"),
                "date_status": "valid",
                "possible_day_first": "",
                "possible_month_first": "",
            }
        except ValueError:
            return _invalid_date()

    # Format 2: Month name, e.g. Apr 18 2024
    for date_format in ("%b %d %Y", "%B %d %Y"):
        try:
            date = datetime.strptime(raw_date, date_format)

            return {
                "clean_date": date.strftime("%Y-%m-%d"),
                "date_status": "valid",
                "possible_day_first": "",
                "possible_month_first": "",
            }
        except ValueError:
            continue

    # Format 3: Slash-separated dates
    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", raw_date):

        first, second, year = map(int, raw_date.split("/"))

        # First number greater than 12 means day-first.
        if first > 12:
            return _parse_slash_date(year, second, first)

        # Second number greater than 12 means month-first.
        if second > 12:
            return _parse_slash_date(year, first, second)

        # Both interpretations are identical.
        if first == second:
            return _parse_slash_date(year, first, second)

        # Both interpretations are possible.
        try:
            day_first = datetime(year, second, first)
            month_first = datetime(year, first, second)

            return {
                "clean_date": "",
                "date_status": "needs_review",
                "possible_day_first": day_first.strftime("%Y-%m-%d"),
                "possible_month_first": month_first.strftime("%Y-%m-%d"),
            }
        except ValueError:
            return _invalid_date()

    return _invalid_date()


def _parse_slash_date(year, month, day):
    """Convert a known slash-date interpretation."""

    try:
        date = datetime(year, month, day)

        return {
            "clean_date": date.strftime("%Y-%m-%d"),
            "date_status": "valid",
            "possible_day_first": "",
            "possible_month_first": "",
        }
    except ValueError:
        return _invalid_date()


def _invalid_date():
    """Return a consistent invalid-date result."""

    return {
        "clean_date": "",
        "date_status": "invalid",
        "possible_day_first": "",
        "possible_month_first": "",
    }
