
from pipeline.dates import parse_ticket_date


def test_year_first_date():
    result = parse_ticket_date("2024-06-08")
    assert result["clean_date"] == "2024-06-08"
    assert result["date_status"] == "valid"


def test_month_name_date():
    result = parse_ticket_date("Apr 18 2024")
    assert result["clean_date"] == "2024-04-18"


def test_clear_day_first_date():
    result = parse_ticket_date("18/07/2025")
    assert result["clean_date"] == "2025-07-18"


def test_same_interpretation_date():
    result = parse_ticket_date("09/09/2025")
    assert result["clean_date"] == "2025-09-09"


def test_ambiguous_date():
    result = parse_ticket_date("05/07/2024")

    assert result["date_status"] == "needs_review"
    assert result["possible_day_first"] == "2024-07-05"
    assert result["possible_month_first"] == "2024-05-07"
    assert result["clean_date"] == ""


def test_missing_date():
    result = parse_ticket_date("")
    assert result["date_status"] == "missing"


def test_none_date():
    result = parse_ticket_date(None)
    assert result["date_status"] == "missing"


def test_invalid_calendar_date():
    result = parse_ticket_date("2024-15-40")
    assert result["date_status"] == "invalid"


def test_invalid_slash_date():
    result = parse_ticket_date("31/02/2025")
    assert result["date_status"] == "invalid"


def test_unknown_format():
    result = parse_ticket_date("not a date")
    assert result["date_status"] == "invalid"
