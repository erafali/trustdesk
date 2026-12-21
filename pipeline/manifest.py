
"""
manifest.py - Step 3 of the TrustDesk data pipeline.

Job: load, validate and look up the document manifest.

The manifest records document versions, status, authority and
whether each document is allowed to answer employee questions.

This module does not extract or process document contents.
"""

import datetime
import re
from pathlib import Path

import yaml


# Default location of manifest.yaml
DEFAULT_MANIFEST_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "config"
    / "manifest.yaml"
)

UNKNOWN = "unknown"


# Fields every document must contain
REQUIRED_FIELDS = (
    "filename",
    "title",
    "doc_type",
    "version",
    "effective_date",
    "status",
    "authority_level",
    "source",
    "retrieval",
)

# Fields that are optional
OPTIONAL_FIELDS = (
    "superseded_by",
    "excluded_content",
    "notes",
)

ALLOWED_DOC_TYPES = {
    "policy",
    "process",
    "memo",
    "calendar",
    "contact_list",
    "faq",
    "guide",
    "info",
    "ticket_log",
}

ALLOWED_STATUSES = {
    "active",
    "superseded",
}

# Lower number means higher authority
AUTHORITY_RANK = {
    "official_policy": 1,
    "official_information": 2,
    "unofficial": 3,
    "historical_record": 4,
}


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def _is_text(value):
    """Check whether a value is a non-empty string."""
    return isinstance(value, str) and value.strip() != ""


def _is_valid_date(value):
    """Check whether a date is valid or marked unknown."""

    if value == UNKNOWN:
        return True

    # PyYAML may automatically convert an unquoted date
    # into a datetime.date object.
    if type(value) is datetime.date:
        return True

    if isinstance(value, str) and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", value
    ):
        try:
            datetime.date.fromisoformat(value)
            return True
        except ValueError:
            return False

    return False


# --------------------------------------------------
# Reading the manifest
# --------------------------------------------------

def read_manifest_file(path):
    """Read the YAML file and return its contents."""

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Manifest file not found: {path}"
        )

    try:
        with open(path, "r", encoding="utf-8") as file:
            return yaml.safe_load(file)

    except yaml.YAMLError as error:
        raise ValueError(
            f"Manifest is not valid YAML ({path.name}): {error}"
        ) from error

    except UnicodeDecodeError as error:
        raise ValueError(
            f"Manifest is not valid UTF-8 text ({path.name}): {error}"
        ) from error


# --------------------------------------------------
# Validating one document entry
# --------------------------------------------------

def _validate_entry(entry, number, known_filenames):
    """Validate one document entry and return its problems."""

    if not isinstance(entry, dict):
        return [
            f"Document #{number}: must be a group of field-value pairs."
        ]

    name = entry.get("filename")

    if _is_text(name):
        label = f"Document #{number} ({name})"
    else:
        label = f"Document #{number}"

    problems = []

    # Check required fields
    for field in REQUIRED_FIELDS:
        if entry.get(field) is None:
            problems.append(
                f"{label}: missing required field '{field}'."
            )

    # Check for unknown fields and possible spelling mistakes
    for field in entry:
        if field not in REQUIRED_FIELDS + OPTIONAL_FIELDS:
            problems.append(
                f"{label}: unknown field '{field}' (possible typo?)."
            )

    # Filename validation
    if entry.get("filename") is not None:
        if (
            not _is_text(name)
            or "/" in name
            or "\\" in name
        ):
            problems.append(
                f"{label}: 'filename' must be a file name only, not a path."
            )

    # Text fields
    for field in ("title", "source"):
        if (
            entry.get(field) is not None
            and not _is_text(entry[field])
        ):
            problems.append(
                f"{label}: '{field}' must be non-empty text."
            )

    # Document type
    if (
        entry.get("doc_type") is not None
        and entry["doc_type"] not in ALLOWED_DOC_TYPES
    ):
        problems.append(
            f"{label}: invalid doc_type '{entry['doc_type']}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_DOC_TYPES))}."
        )

    # Document status
    if (
        entry.get("status") is not None
        and entry["status"] not in ALLOWED_STATUSES
    ):
        problems.append(
            f"{label}: invalid status '{entry['status']}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_STATUSES))}."
        )

    # Authority level
    if (
        entry.get("authority_level") is not None
        and entry["authority_level"] not in AUTHORITY_RANK
    ):
        problems.append(
            f"{label}: invalid authority_level "
            f"'{entry['authority_level']}'. "
            f"Allowed: {', '.join(AUTHORITY_RANK)}."
        )

    # Version must be text
    version = entry.get("version")

    if version is not None and not _is_text(version):
        if (
            isinstance(version, (int, float))
            and not isinstance(version, bool)
        ):
            problems.append(
                f'{label}: version must be text in quotes '
                f'(for example "4.0"), but got {version}.'
            )
        else:
            problems.append(
                f"{label}: 'version' must be text or 'unknown'."
            )

    # Effective date
    effective_date = entry.get("effective_date")

    if (
        effective_date is not None
        and not _is_valid_date(effective_date)
    ):
        problems.append(
            f"{label}: 'effective_date' must be a real date "
            f"like '2026-01-01', or 'unknown'."
        )

    # Retrieval settings
    retrieval = entry.get("retrieval")
    eligible = None

    if retrieval is not None:

        if not isinstance(retrieval, dict):
            problems.append(
                f"{label}: 'retrieval' must contain "
                "'eligible' and 'reason'."
            )

        else:
            eligible = retrieval.get("eligible")

            if not isinstance(eligible, bool):
                problems.append(
                    f"{label}: retrieval 'eligible' must be "
                    "true or false (without quotes)."
                )
                eligible = None

            if not _is_text(retrieval.get("reason")):
                problems.append(
                    f"{label}: retrieval needs a non-empty 'reason'."
                )

            for field in retrieval:
                if field not in ("eligible", "reason"):
                    problems.append(
                        f"{label}: unknown retrieval field '{field}'."
                    )

    # Superseded document rules
    status = entry.get("status")
    superseded_by = entry.get("superseded_by")

    if status == "superseded":

        if not _is_text(superseded_by):
            problems.append(
                f"{label}: is superseded, so it needs "
                "'superseded_by' (the newer file name)."
            )

        elif superseded_by == name:
            problems.append(
                f"{label}: cannot be superseded by itself."
            )

        elif superseded_by not in known_filenames:
            problems.append(
                f"{label}: superseded_by '{superseded_by}' "
                "is not in the manifest."
            )

        if eligible is True:
            problems.append(
                f"{label}: superseded documents must have "
                "retrieval eligible: false."
            )

    elif status == "active" and superseded_by is not None:
        problems.append(
            f"{label}: is active, so 'superseded_by' must be empty."
        )

    # Historical records must not answer policy questions
    if (
        entry.get("authority_level") == "historical_record"
        and eligible is True
    ):
        problems.append(
            f"{label}: historical records must have "
            "retrieval eligible: false."
        )

    # Excluded content rules
    excluded = entry.get("excluded_content")

    if excluded is not None:

        if not isinstance(excluded, list):
            problems.append(
                f"{label}: 'excluded_content' must be a list."
            )

        else:
            for item_number, item in enumerate(excluded, start=1):

                item_label = (
                    f"{label}: excluded_content item {item_number}"
                )

                if not isinstance(item, dict):
                    problems.append(
                        f"{item_label} must have 'match' and 'reason'."
                    )
                    continue

                for field in ("match", "reason"):
                    if not _is_text(item.get(field)):
                        problems.append(
                            f"{item_label} needs a non-empty '{field}'."
                        )

                for field in item:
                    if field not in ("match", "reason", "resolved_by"):
                        problems.append(
                            f"{item_label} has an unknown field '{field}'."
                        )

                resolved_by = item.get("resolved_by")

                if (
                    resolved_by is not None
                    and resolved_by not in known_filenames
                ):
                    problems.append(
                        f"{item_label}: resolved_by '{resolved_by}' "
                        "is not in the manifest."
                    )

    return problems


# --------------------------------------------------
# Validating the complete manifest
# --------------------------------------------------

def validate_manifest(data):
    """Validate all documents and return a list of problems."""

    if not isinstance(data, dict):
        return [
            "The manifest must start with a 'documents:' list."
        ]

    problems = []

    # Only documents is allowed at the top level
    for key in data:
        if key != "documents":
            problems.append(
                f"Unknown top-level field '{key}'."
            )

    documents = data.get("documents")

    if not isinstance(documents, list) or not documents:
        problems.append(
            "'documents' must be a non-empty list."
        )
        return problems

    # Detect duplicate filenames
    first_seen = {}

    for number, entry in enumerate(documents, start=1):

        if (
            isinstance(entry, dict)
            and _is_text(entry.get("filename"))
        ):
            key = entry["filename"].lower()

            if key in first_seen:
                problems.append(
                    f"Duplicate filename '{entry['filename']}' "
                    f"(documents #{first_seen[key]} and #{number})."
                )
            else:
                first_seen[key] = number

    known_filenames = {
        entry["filename"]
        for entry in documents
        if (
            isinstance(entry, dict)
            and _is_text(entry.get("filename"))
        )
    }

    # Validate every document
    for number, entry in enumerate(documents, start=1):
        problems.extend(
            _validate_entry(entry, number, known_filenames)
        )

    return problems


# --------------------------------------------------
# Normalizing entries
# --------------------------------------------------

def _normalize_entry(entry):
    """Return a clean copy with optional fields filled in."""

    tidy = dict(entry)

    if type(tidy["effective_date"]) is datetime.date:
        tidy["effective_date"] = (
            tidy["effective_date"].isoformat()
        )

    tidy["retrieval"] = dict(tidy["retrieval"])

    tidy["superseded_by"] = tidy.get("superseded_by")

    tidy["excluded_content"] = list(
        tidy.get("excluded_content") or []
    )

    tidy["notes"] = tidy.get("notes") or ""

    return tidy


# --------------------------------------------------
# Main loading function
# --------------------------------------------------

def load_manifest(path=DEFAULT_MANIFEST_PATH):
    """
    Load and validate the manifest.

    Returns:
        Dictionary where filename is the key and document
        information is the value.

    Raises:
        FileNotFoundError if the manifest is missing.
        ValueError if YAML or document information is invalid.
    """

    data = read_manifest_file(path)

    problems = validate_manifest(data)

    if problems:
        raise ValueError(
            f"The manifest has {len(problems)} problem(s):\n- "
            + "\n- ".join(problems)
        )

    return {
        entry["filename"]: _normalize_entry(entry)
        for entry in data["documents"]
    }


# --------------------------------------------------
# Looking up documents
# --------------------------------------------------

def get_document(manifest, filename):
    """Find a document using its filename or file path."""

    name = Path(filename).name

    if name not in manifest:
        raise KeyError(
            f"'{name}' is not in the manifest. "
            "Add it to data/config/manifest.yaml."
        )

    return manifest[name]


def is_retrievable(manifest, filename):
    """Check whether a document is allowed for retrieval."""

    document = get_document(manifest, filename)

    return document["retrieval"]["eligible"]


def get_documents_by_status(manifest, status):
    """Return documents having the requested status."""

    return [
        entry
        for entry in manifest.values()
        if entry["status"] == status
    ]


def get_retrievable_documents(manifest):
    """Return all documents allowed for retrieval."""

    return [
        entry
        for entry in manifest.values()
        if entry["retrieval"]["eligible"]
    ]


# --------------------------------------------------
# Checking excluded passages
# --------------------------------------------------

def find_excluded_content(manifest, filename, text):
    """
    Check text against the document's excluded passages.

    Matching ignores capitalization and extra whitespace.

    Returns:
        Matching exclusion rule, or None if no rule matches.
    """

    entry = get_document(manifest, filename)

    if not text:
        return None

    squashed_text = " ".join(text.lower().split())

    for rule in entry["excluded_content"]:

        match_text = " ".join(rule["match"].lower().split())

        if match_text in squashed_text:
            return rule

    return None
