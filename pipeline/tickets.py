from pipeline.cleaning import clean_text
from pipeline.dates import parse_ticket_date
from common.pii import mask_pii
import csv
from pathlib import Path


def normalize_status(status):
    """Standardize known ticket status values."""

    if status is None:
        return ""

    status = status.strip().lower()

    status_mapping = {
        "open": "Open",
        "resolved": "Resolved",
        "closed": "Closed",
    }

    return status_mapping.get(status, "")


def check_ticket_issues(ticket):
    """Identify inconsistencies without changing ticket meaning."""

    issues = []

    status = normalize_status(ticket.get("status"))
    resolution = (ticket.get("resolution") or "").strip()

    if not status:
        issues.append("missing_or_unknown_status")

    if status == "Open" and resolution:
        issues.append("open_ticket_has_resolution")

    if status in ("Resolved", "Closed") and not resolution:
        issues.append("completed_ticket_missing_resolution")

    return issues


def deduplicate_tickets(tickets):
    """
    Remove exact duplicate records with nonblank ticket IDs.

    Keep records with blank ticket IDs.
    """

    unique_tickets = []
    seen_records = set()

    removed_count = 0

    for ticket in tickets:

        ticket_id = (ticket.get("ticket_id") or "").strip()

        # Do not remove records with missing IDs.
        if not ticket_id:
            unique_tickets.append(ticket)
            continue

        # Compare all fields after trimming whitespace.
        record_key = tuple(
            (value or "").strip()
            for value in ticket.values()
        )

        if record_key in seen_records:
            removed_count += 1
            continue

        seen_records.add(record_key)
        unique_tickets.append(ticket)

    return unique_tickets, removed_count




def prepare_ticket(ticket):
    """Clean one historical ticket record."""

    # Preserve the original date.
    original_date = (ticket.get("created_date") or "").strip()

    # Validate and normalize the date.
    date_result = parse_ticket_date(original_date)

    # Clean and mask ticket text.
    category = mask_pii(clean_text(ticket.get("category") or ""))
    question = mask_pii(clean_text(ticket.get("question") or ""))
    resolution = mask_pii(clean_text(ticket.get("resolution") or ""))

    # Standardize the status.
    status = normalize_status(ticket.get("status"))

    # Build the cleaned ticket.
    cleaned_ticket = {
        "ticket_id": clean_text(ticket.get("ticket_id") or ""),
        "created_date": original_date,
        "created_date_clean": date_result["clean_date"],
        "date_status": date_result["date_status"],
        "possible_day_first": date_result["possible_day_first"],
        "possible_month_first": date_result["possible_month_first"],
        "category": category,
        "question": question,
        "resolution": resolution,
        "status": status,
    }

    # Detect data-quality issues.
    issues = check_ticket_issues(cleaned_ticket)

    if date_result["date_status"] == "needs_review":
        issues.append("ambiguous_date")

    if date_result["date_status"] == "invalid":
        issues.append("invalid_date")

    if date_result["date_status"] == "missing":
        issues.append("missing_date")

    cleaned_ticket["issues"] = issues

    return cleaned_ticket



def process_ticket_file(input_path):
    """Read, deduplicate and clean a historical ticket CSV."""

    input_path = Path(input_path)

    if not input_path.exists():
        raise FileNotFoundError(
            f"Ticket file not found: {input_path}"
        )

    with input_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        required_columns = {
            "ticket_id",
            "created_date",
            "category",
            "question",
            "resolution",
            "status",
        }

        if not reader.fieldnames:
            raise ValueError("Ticket CSV has no header.")

        missing_columns = required_columns - set(reader.fieldnames)

        if missing_columns:
            raise ValueError(
                f"Missing CSV columns: {sorted(missing_columns)}"
            )

        raw_tickets = list(reader)

    # Remove exact duplicate records.
    unique_tickets, removed_count = deduplicate_tickets(
        raw_tickets
    )

    # Clean every remaining ticket.
    cleaned_tickets = [
        prepare_ticket(ticket)
        for ticket in unique_tickets
    ]

    summary = {
        "raw_rows": len(raw_tickets),
        "cleaned_rows": len(cleaned_tickets),
        "removed_duplicates": removed_count,
        "tickets_with_issues": sum(
            bool(ticket["issues"])
            for ticket in cleaned_tickets
        ),
    }

    return cleaned_tickets, summary



def write_ticket_outputs(tickets, output_dir):
    """Save cleaned tickets and ambiguous dates for review."""

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Save all cleaned tickets.
    clean_file = output_dir / "tickets_clean.csv"

    clean_columns = [
        "ticket_id",
        "created_date",
        "created_date_clean",
        "date_status",
        "possible_day_first",
        "possible_month_first",
        "category",
        "question",
        "resolution",
        "status",
        "issues",
    ]

    with clean_file.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=clean_columns
        )
        writer.writeheader()

        for ticket in tickets:
            row = ticket.copy()
            row["issues"] = "; ".join(row["issues"])
            writer.writerow(row)

    # 2. Save ambiguous dates separately.
    review_file = output_dir / "date_review.csv"

    review_columns = [
        "ticket_id",
        "raw_date",
        "possible_day_first",
        "possible_month_first",
        "confirmed_date",
    ]

    with review_file.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=review_columns
        )
        writer.writeheader()

        for ticket in tickets:
            if ticket["date_status"] == "needs_review":
                writer.writerow({
                    "ticket_id": ticket["ticket_id"],
                    "raw_date": ticket["created_date"],
                    "possible_day_first": ticket["possible_day_first"],
                    "possible_month_first": ticket["possible_month_first"],
                    "confirmed_date": "",
                })

    return clean_file, review_file
