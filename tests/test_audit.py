
import json

from common.audit import log_audit_event, LOG_FILE


def read_latest_audit_record():
    with open(LOG_FILE, "r", encoding="utf-8") as file:
        lines = file.readlines()

    return json.loads(lines[-1]), lines[-1]


def test_audit_event_masks_pii():

    log_audit_event(
        "employee_question",
        {
            "question": "Contact me at ali@gmail.com, ID NW-12345",
            "confidence": "low"
        }
    )

    record, raw_line = read_latest_audit_record()

    assert record["event"] == "employee_question"
    assert "[EMAIL]" in record["details"]["question"]
    assert "[EMPLOYEE_ID]" in record["details"]["question"]
    assert "ali@gmail.com" not in raw_line
    assert "NW-12345" not in raw_line


def test_audit_event_masks_nested_pii():

    log_audit_event(
        "chat_completed",
        {
            "sources": [
                "Company policy",
                {
                    "contact": "ali@gmail.com",
                    "employee": "NW-12345"
                }
            ]
        }
    )

    record, raw_line = read_latest_audit_record()

    nested = record["details"]["sources"][1]

    assert nested["contact"] == "[EMAIL]"
    assert nested["employee"] == "[EMPLOYEE_ID]"

    assert "ali@gmail.com" not in raw_line
    assert "NW-12345" not in raw_line


def test_audit_event_masks_phone_numbers():

    log_audit_event(
        "employee_question",
        {
            "question": "Please call me at 9876543210"
        }
    )

    record, raw_line = read_latest_audit_record()

    assert "[PHONE]" in record["details"]["question"]
    assert "9876543210" not in raw_line
