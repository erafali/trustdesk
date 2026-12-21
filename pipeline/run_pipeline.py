"""
run_pipeline.py - Connect the document extraction and cleaning steps.

Job:
1. Load the document manifest.
2. Extract eligible documents.
3. Clean their text.
4. Quarantine content matching exclusion rules.
5. Save retrieval-ready documents and processing reports.

Original files in data/raw are never modified.
"""

import json
from pathlib import Path

from pipeline.cleaning import clean_text
from pipeline.chunking import create_chunks
from pipeline.extract import extract_document
from pipeline.manifest import (
    find_excluded_content,
    load_manifest,
)

from pipeline.tickets import (
    process_ticket_file,
    write_ticket_outputs,
)

# Project folders
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"


def _write_json(path, data):
    """Save a Python dictionary as a readable JSON file."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def _write_jsonl(path, records):
    """Save one JSON record per line."""
    with open(path, "w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def _filter_parts(manifest, filename, parts, file_type):
    """
    Clean extracted parts and remove units matching exclusion rules.

    DOCX paragraphs and PDF pages are treated as individual units.
    TXT files are checked line by line so one outdated FAQ answer
    does not remove the entire FAQ.
    """
    kept_parts = []
    quarantined = []

    for part_number, part in enumerate(parts, start=1):
        original_text = part.get("text", "")
        cleaned_text = clean_text(original_text)

        if not cleaned_text:
            continue

        # TXT extraction returns the entire file as one part.
        # Check each line separately to preserve unrelated answers.
        if file_type == "txt":
            units = cleaned_text.splitlines()
        else:
            # A DOCX paragraph/table or PDF page is one unit.
            units = [cleaned_text]

        kept_units = []

        for unit_number, unit in enumerate(units, start=1):
            rule = find_excluded_content(manifest, filename, unit)

            if rule:
                quarantined.append({
                    "filename": filename,
                    "part_number": part_number,
                    "unit_number": unit_number,
                    "reason": rule["reason"],
                    "resolved_by": rule.get("resolved_by"),
                })
            elif unit.strip():
                kept_units.append(unit)

        if kept_units:
            updated_part = dict(part)
            updated_part["text"] = "\n".join(kept_units)
            kept_parts.append(updated_part)

    return kept_parts, quarantined


def run_pipeline(
    raw_dir=DEFAULT_RAW_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    manifest_path=None,
):
    """
    Run the document preparation pipeline.

    Returns a summary dictionary after saving the output files.
    """
    raw_dir = Path(raw_dir)
    output_dir = Path(output_dir)

    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw data folder not found: {raw_dir}")

    if manifest_path is None:
        manifest = load_manifest()
    else:
        manifest = load_manifest(manifest_path)

    output_dir.mkdir(parents=True, exist_ok=True)

    documents = []
    chunks = []
    quarantine_records = []

    summary = {
        "total_manifest_documents": len(manifest),
        "processed_documents": 0,
        "skipped_documents": 0,
        "error_documents": 0,
        "retrieval_ready_documents": 0,
        "quarantined_content_units": 0,
        "total_chunks": 0,
        "document_results": [],
    }

    for filename, metadata in manifest.items():

        # Do not process documents forbidden by the manifest.
        if not metadata["retrieval"]["eligible"]:
            summary["skipped_documents"] += 1
            summary["document_results"].append({
                "filename": filename,
                "status": "skipped",
                "reason": metadata["retrieval"]["reason"],
            })
            continue

        # CSV files will be handled by the separate ticket pipeline.
        if Path(filename).suffix.lower() not in {".pdf", ".docx", ".txt"}:
            summary["skipped_documents"] += 1
            summary["document_results"].append({
                "filename": filename,
                "status": "skipped",
                "reason": "Unsupported document type for this pipeline.",
            })
            continue

        file_path = raw_dir / filename

        try:
            result = extract_document(file_path)

            if result["status"] == "error":
                summary["error_documents"] += 1
                summary["document_results"].append({
                    "filename": filename,
                    "status": "error",
                    "reason": result["error"],
                })
                continue

            if result["status"] == "empty":
                summary["skipped_documents"] += 1
                summary["document_results"].append({
                    "filename": filename,
                    "status": "empty",
                    "reason": "No text could be extracted.",
                })
                continue

            kept_parts, quarantined = _filter_parts(
                manifest,
                filename,
                result["parts"],
                result["file_type"],
            )

            cleaned_text = clean_text(
                "\n\n".join(part["text"] for part in kept_parts)
            )

            quarantine_records.extend(quarantined)
            summary["quarantined_content_units"] += len(quarantined)
            summary["processed_documents"] += 1

            if not cleaned_text:
                summary["skipped_documents"] += 1
                summary["document_results"].append({
                    "filename": filename,
                    "status": "empty_after_filtering",
                    "reason": "No content remained after exclusions.",
                })
                continue

            # Store only retrieval-eligible content.
            documents.append({
                "filename": filename,
                "title": metadata["title"],
                "doc_type": metadata["doc_type"],
                "version": metadata["version"],
                "effective_date": metadata["effective_date"],
                "authority_level": metadata["authority_level"],
                "source": metadata["source"],
                "extraction_details": result["details"],
                "warnings": result["warnings"],
                "parts": kept_parts,
                "text": cleaned_text,
            })

            document = documents[-1]

            document_chunks = create_chunks(document)

            chunks.extend(document_chunks)
            summary["total_chunks"] = len(chunks)

            summary["retrieval_ready_documents"] += 1
            summary["document_results"].append({
                "filename": filename,
                "status": "processed",
                "characters": len(cleaned_text),
                "quarantined_units": len(quarantined),
            })

        except Exception as error:
            # An unexpected error in one document should not stop the others.
            summary["error_documents"] += 1
            summary["document_results"].append({
                "filename": filename,
                "status": "error",
                "reason": f"{type(error).__name__}: {error}",
            })


    
    # Process historical tickets separately from RAG documents.
    ticket_file = raw_dir / "past_tickets.csv"
    ticket_metadata = manifest.get("past_tickets.csv")

    if (
        ticket_file.exists()
        and ticket_metadata is not None
        and ticket_metadata.get("authority_level") == "historical_record"
        and not ticket_metadata["retrieval"]["eligible"]
    ):
        cleaned_tickets, ticket_summary = process_ticket_file(
            ticket_file
        )

        write_ticket_outputs(
            cleaned_tickets,
            output_dir,
        )

    else:
        ticket_summary = {
            "status": "skipped",
            "reason": "Historical ticket processing not applicable.",
        }

    summary["ticket_processing"] = ticket_summary

    # Save all three output files.
    _write_jsonl(output_dir / "documents.jsonl", documents)
    _write_jsonl(output_dir / "chunks.jsonl", chunks)

    _write_json(output_dir / "quarantine_report.json", {
        "total_quarantined_units": len(quarantine_records),
        "records": quarantine_records,
    })
    _write_json(output_dir / "run_summary.json", summary)

    return summary


if __name__ == "__main__":
    result = run_pipeline()

    print("\nTrustDesk document pipeline completed.")
    print(f"Manifest documents: {result['total_manifest_documents']}")
    print(f"Processed: {result['processed_documents']}")
    print(f"Skipped: {result['skipped_documents']}")
    print(f"Errors: {result['error_documents']}")
    print(f"Retrieval-ready: {result['retrieval_ready_documents']}")
    print(f"Quarantined units: {result['quarantined_content_units']}")
    if result.get("ticket_processing"):
        print("\nHistorical ticket processing:")
        print(result["ticket_processing"])

