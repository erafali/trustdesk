
import os

import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path

from common.pii import mask_pii


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_PATH = Path(
    os.getenv(
        "TRUSTDESK_DB_PATH",
        str(PROJECT_ROOT / "data" / "processed" / "tickets.db")
    )
)


def create_ticket(question, reason):

    # Validate input.
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")

    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Ticket reason cannot be empty.")

    # Mask personal information before saving.
    safe_question = mask_pii(question)

    # Generate a unique ticket ID.
    ticket_id = "TKT-" + uuid.uuid4().hex[:8].upper()

    # Generate UTC timestamp.
    created_at = datetime.now(timezone.utc).isoformat()

    # Ensure database directory exists.
    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save ticket in SQLite.
    with sqlite3.connect(DATABASE_PATH) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO tickets (
                ticket_id,
                question,
                reason,
                created_at,
                status
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            ticket_id,
            safe_question,
            reason,
            created_at,
            "Open"
        ))

    return {
        "ticket_id": ticket_id,
        "question": safe_question,
        "reason": reason,
        "created_at": created_at,
        "status": "Open"
    }




def get_tickets():
    """Return all tickets, newest first."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        rows = connection.execute("""
            SELECT ticket_id, question, reason, created_at, status
            FROM tickets
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def resolve_ticket(ticket_id):
    """Mark a ticket as resolved."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                question TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        connection.execute("""
            UPDATE tickets
            SET status = ?
            WHERE ticket_id = ?
        """, ("Resolved", ticket_id))

        row = connection.execute("""
            SELECT ticket_id, question, reason, created_at, status
            FROM tickets
            WHERE ticket_id = ?
        """, (ticket_id,)).fetchone()

    if row is None:
        return None

    return dict(row)
