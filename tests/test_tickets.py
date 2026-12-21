import csv
from pipeline.tickets import (
    normalize_status,
    check_ticket_issues,
    deduplicate_tickets,
    prepare_ticket,
    process_ticket_file,
    write_ticket_outputs
)


# 1. Status normalization

def test_normalize_open_status():
    assert normalize_status("open") == "Open"


def test_normalize_resolved_status():
    assert normalize_status("RESOLVED") == "Resolved"


def test_normalize_closed_status():
    assert normalize_status(" closed ") == "Closed"


def test_normalize_blank_status():
    assert normalize_status("") == ""


def test_normalize_none_status():
    assert normalize_status(None) == ""


# 2. Ticket issue detection

def test_open_ticket_with_resolution():
    ticket = {
        "status": "Open",
        "resolution": "Contact IT",
    }

    assert "open_ticket_has_resolution" in check_ticket_issues(ticket)


def test_open_ticket_without_resolution():
    ticket = {
        "status": "Open",
        "resolution": "",
    }

    assert check_ticket_issues(ticket) == []


def test_resolved_ticket_without_resolution():
    ticket = {
        "status": "Resolved",
        "resolution": "",
    }

    assert "completed_ticket_missing_resolution" in check_ticket_issues(ticket)


def test_blank_status_is_flagged():
    ticket = {
        "status": "",
        "resolution": "Contact HR",
    }

    assert "missing_or_unknown_status" in check_ticket_issues(ticket)


# 3. Duplicate removal

def test_exact_duplicate_is_removed():
    tickets = [
        {"ticket_id": "TCK-1001", "status": "Open"},
        {"ticket_id": "TCK-1001", "status": "Open"},
    ]

    cleaned, removed = deduplicate_tickets(tickets)

    assert len(cleaned) == 1
    assert removed == 1


def test_different_records_with_same_id_are_preserved():
    tickets = [
        {"ticket_id": "TCK-1001", "status": "Open"},
        {"ticket_id": "TCK-1001", "status": "Resolved"},
    ]

    cleaned, removed = deduplicate_tickets(tickets)

    assert len(cleaned) == 2
    assert removed == 0


def test_blank_ticket_ids_are_preserved():
    tickets = [
        {"ticket_id": "", "status": "Open"},
        {"ticket_id": "", "status": "Open"},
    ]

    cleaned, removed = deduplicate_tickets(tickets)

    assert len(cleaned) == 2
    assert removed == 0


def test_prepare_ticket_cleans_and_masks_information():
    ticket = {
        "ticket_id": "TCK-1001",
        "created_date": "18/07/2025",
        "category": " IT ",
        "question": "Contact user@gmail.com",
        "resolution": "Contact IT",
        "status": "resolved",
    }

    result = prepare_ticket(ticket)

    assert result["created_date_clean"] == "2025-07-18"
    assert result["date_status"] == "valid"
    assert result["category"] == "IT"
    assert result["question"] == "Contact [EMAIL]"
    assert result["status"] == "Resolved"


def test_prepare_ticket_flags_ambiguous_date():
    ticket = {
        "ticket_id": "TCK-1002",
        "created_date": "05/07/2024",
        "category": "HR",
        "question": "Leave policy question",
        "resolution": "",
        "status": "Open",
    }

    result = prepare_ticket(ticket)

    assert result["date_status"] == "needs_review"
    assert result["created_date_clean"] == ""
    assert "ambiguous_date" in result["issues"]


def test_prepare_ticket_preserves_official_email():
    ticket = {
        "ticket_id": "TCK-1003",
        "created_date": "2024-06-08",
        "category": "HR",
        "question": "Contact hr@northwind.example",
        "resolution": "",
        "status": "Open",
    }

    result = prepare_ticket(ticket)

    assert result["question"] == "Contact hr@northwind.example"



def test_process_ticket_file(tmp_path):
    csv_file = tmp_path / "tickets.csv"

    csv_file.write_text(
        "ticket_id,created_date,category,question,resolution,status\n"
        "TCK-1001,2024-06-08,IT,VPN issue,Contact IT,Resolved\n"
        "TCK-1001,2024-06-08,IT,VPN issue,Contact IT,Resolved\n"
        "TCK-1002,18/07/2025,HR,Leave question,,Open\n",
        encoding="utf-8",
    )

    tickets, summary = process_ticket_file(csv_file)

    assert len(tickets) == 2
    assert summary["raw_rows"] == 3
    assert summary["cleaned_rows"] == 2
    assert summary["removed_duplicates"] == 1

    assert tickets[0]["status"] == "Resolved"
    assert tickets[1]["created_date_clean"] == "2025-07-18"



def test_write_ticket_outputs(tmp_path):
    tickets = [
        {
            "ticket_id": "TCK-1001",
            "created_date": "2024-06-08",
            "created_date_clean": "2024-06-08",
            "date_status": "valid",
            "possible_day_first": "",
            "possible_month_first": "",
            "category": "IT",
            "question": "VPN issue",
            "resolution": "Contact IT",
            "status": "Resolved",
            "issues": [],
        },
        {
            "ticket_id": "TCK-1002",
            "created_date": "05/06/2025",
            "created_date_clean": "",
            "date_status": "needs_review",
            "possible_day_first": "2025-06-05",
            "possible_month_first": "2025-05-06",
            "category": "HR",
            "question": "Leave question",
            "resolution": "",
            "status": "Open",
            "issues": ["ambiguous_date"],
        },
    ]

    clean_file, review_file = write_ticket_outputs(
        tickets, tmp_path
    )

    assert clean_file.exists()
    assert review_file.exists()

    with review_file.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 1
    assert rows[0]["ticket_id"] == "TCK-1002"
    assert rows[0]["confirmed_date"] == ""
