
import sqlite3

import services.ticket_store as ticket_store


def test_create_ticket(tmp_path, monkeypatch):

    # Use a temporary database for testing.
    test_database = tmp_path / "test_tickets.db"

    monkeypatch.setattr(
        ticket_store,
        "DATABASE_PATH",
        test_database
    )

    # Create a ticket.
    ticket = ticket_store.create_ticket(
        question="My ID is NW-12345. What is my insurance coverage?",
        reason="Retrieved company information is insufficient."
    )

    # Check returned ticket details.
    assert ticket["ticket_id"].startswith("TKT-")
    assert ticket["status"] == "Open"
    assert "[EMPLOYEE_ID]" in ticket["question"]
    assert "NW-12345" not in ticket["question"]

    # Verify that ticket was actually saved.
    with sqlite3.connect(test_database) as connection:

        row = connection.execute(
            "SELECT ticket_id, question, status FROM tickets"
        ).fetchone()

    assert row is not None
    assert row[0] == ticket["ticket_id"]
    assert row[1] == ticket["question"]
    assert row[2] == "Open"


def test_empty_question_rejected():

    import pytest

    with pytest.raises(ValueError):
        ticket_store.create_ticket(
            "",
            "Insufficient information"
        )
