
import json
import logging

from datetime import datetime, timezone
from pathlib import Path
from logging.handlers import RotatingFileHandler

from common.pii import mask_pii


# Create logs directory
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / "audit.log"


# Configure a dedicated audit logger
logger = logging.getLogger("trustdesk.audit")
logger.setLevel(logging.INFO)
logger.propagate = False

# Avoid adding duplicate handlers
if not logger.handlers:
    handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8"
    )
    logger.addHandler(handler)


def log_audit_event(event, details=None):
    """Record an application event with PII masking."""

    if not isinstance(event, str) or not event.strip():
        raise ValueError("Audit event must be a non-empty string.")

    if details is None:
        details = {}

    if not isinstance(details, dict):
        raise TypeError("Audit details must be a dictionary.")

    # Mask personal information in all string values
    safe_details = {}

    for key, value in details.items():
        if isinstance(value, str):
            safe_details[key] = mask_pii(value)
        else:
            safe_details[key] = value

    # Create structured audit record
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": mask_pii(event),
        "details": safe_details
    }

    logger.info(json.dumps(record, ensure_ascii=False))
