
import json

from common.audit import log_audit_event, LOG_FILE


def test_audit_event_masks_pii():

    log_audit_event(
        "employee_question",
        {
            "question": "Contact me at ali@gmail.com, ID NW-12345",
            "confidence": "low"
        }
    )

    with open(LOG_FILE, "r", encoding="utf-8") as file:
        lines = file.readlines()

    record = json.loads(lines[-1])

    assert record["event"] == "employee_question"
    assert "[EMAIL]" in record["details"]["question"]
    assert "[EMPLOYEE_ID]" in record["details"]["question"]
    assert "ali@gmail.com" not in lines[-1]
    assert "NW-12345" not in lines[-1]
