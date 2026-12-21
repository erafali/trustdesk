
import json
import yaml

import pipeline.run_pipeline as runner


def create_test_manifest(tmp_path, documents):
    """Create a temporary manifest for pipeline tests."""
    manifest_path = tmp_path / "manifest.yaml"
    manifest_path.write_text(
        yaml.safe_dump({"documents": documents}),
        encoding="utf-8",
    )
    return manifest_path


def make_document(filename, eligible=True, status="active",
                  excluded_content=None):
    """Create a simple manifest entry."""
    return {
        "filename": filename,
        "title": filename,
        "doc_type": "policy",
        "version": "unknown",
        "effective_date": "unknown",
        "status": status,
        "authority_level": "official_policy",
        "source": "Test source",
        "retrieval": {
            "eligible": eligible,
            "reason": "Test reason",
        },
        "excluded_content": excluded_content or [],
    }


def make_extraction_result(filename, text, status="ok"):
    """Create an extraction result using the existing result structure."""
    return {
        "filename": filename,
        "file_type": filename.rsplit(".", 1)[-1],
        "source_path": filename,
        "status": status,
        "error": None,
        "warnings": [],
        "details": {},
        "parts": [{"kind": "text", "text": text}],
        "text": text,
    }


def test_successful_document_processing(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    output_dir = tmp_path / "processed"
    raw_dir.mkdir()

    filename = "policy.txt"
    (raw_dir / filename).write_text("Employees get 18 days of leave.")

    manifest_path = create_test_manifest(
        tmp_path, [make_document(filename)]
    )

    monkeypatch.setattr(
        runner,
        "extract_document",
        lambda path: make_extraction_result(
            filename, "Employees get 18 days of leave."
        ),
    )

    summary = runner.run_pipeline(raw_dir, output_dir, manifest_path)

    assert summary["processed_documents"] == 1
    assert summary["retrieval_ready_documents"] == 1

    records = [
        json.loads(line)
        for line in (output_dir / "documents.jsonl").read_text().splitlines()
    ]
    assert records[0]["text"] == "Employees get 18 days of leave."



def test_ineligible_document_is_skipped(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    old_filename = "old_policy.pdf"
    new_filename = "new_policy.pdf"

    (raw_dir / old_filename).write_bytes(b"old policy")
    (raw_dir / new_filename).write_bytes(b"new policy")

    old_document = make_document(
        old_filename,
        eligible=False,
        status="superseded",
    )
    old_document["superseded_by"] = new_filename

    new_document = make_document(
        new_filename,
        eligible=True,
        status="active",
    )

    manifest_path = create_test_manifest(
        tmp_path,
        [old_document, new_document],
    )

    # Simulate successful extraction of the active replacement.
    monkeypatch.setattr(
        runner,
        "extract_document",
        lambda path: make_extraction_result(
            new_filename,
            "This is the current policy.",
        ),
    )

    summary = runner.run_pipeline(raw_dir, output_dir, manifest_path)

    assert summary["skipped_documents"] == 1
    assert summary["retrieval_ready_documents"] == 1



def test_csv_ticket_file_is_skipped(tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    filename = "past_tickets.csv"
    (raw_dir / filename).write_text("id,question\n1,Example")

    manifest_path = create_test_manifest(
        tmp_path,
        [make_document(filename, eligible=False)],
    )

    summary = runner.run_pipeline(raw_dir, output_dir, manifest_path)

    assert summary["skipped_documents"] == 1
    assert summary["retrieval_ready_documents"] == 0


def test_extraction_error_does_not_stop_pipeline(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    filename = "broken.pdf"
    (raw_dir / filename).write_bytes(b"broken")

    manifest_path = create_test_manifest(
        tmp_path, [make_document(filename)]
    )

    def fake_extract(path):
        result = make_extraction_result(filename, "", status="error")
        result["error"] = "PDF could not be read."
        return result

    monkeypatch.setattr(runner, "extract_document", fake_extract)

    summary = runner.run_pipeline(raw_dir, output_dir, manifest_path)

    assert summary["error_documents"] == 1
    assert summary["retrieval_ready_documents"] == 0


def test_empty_document_is_skipped(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    filename = "empty.txt"
    (raw_dir / filename).write_text("")

    manifest_path = create_test_manifest(
        tmp_path, [make_document(filename)]
    )

    monkeypatch.setattr(
        runner,
        "extract_document",
        lambda path: make_extraction_result(filename, "", status="empty"),
    )

    summary = runner.run_pipeline(raw_dir, output_dir, manifest_path)

    assert summary["skipped_documents"] == 1
    assert summary["retrieval_ready_documents"] == 0


def test_excluded_content_is_quarantined_and_other_content_kept(tmp_path):
    filename = "faq.txt"

    manifest = {
        filename: {
            "excluded_content": [
                {
                    "match": "every 60 days",
                    "reason": "Outdated password rule.",
                }
            ]
        }
    }

    parts = [
        {
            "kind": "text",
            "text": (
                "How do I connect to Wi-Fi?\n"
                "Use the guest network.\n"
                "Change password every 60 days.\n"
                "Contact IT for printer help."
            ),
        }
    ]

    kept, quarantined = runner._filter_parts(
        manifest, filename, parts, "txt"
    )

    kept_text = "\n".join(part["text"] for part in kept)

    assert "Use the guest network." in kept_text
    assert "Contact IT for printer help." in kept_text
    assert "every 60 days" not in kept_text
    assert len(quarantined) == 1
    assert quarantined[0]["reason"] == "Outdated password rule."



def test_output_files_are_created(tmp_path, monkeypatch):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    output_dir = tmp_path / "processed"

    filename = "policy.txt"
    (raw_dir / filename).write_text("Employees get 18 days of leave.")

    manifest_path = create_test_manifest(
        tmp_path, [make_document(filename)]
    )

    monkeypatch.setattr(
        runner,
        "extract_document",
        lambda path: make_extraction_result(
            filename,
            "Employees get 18 days of leave.",
        ),
    )

    summary = runner.run_pipeline(raw_dir, output_dir, manifest_path)

    # Check that all output files are created.
    assert (output_dir / "documents.jsonl").is_file()
    assert (output_dir / "chunks.jsonl").is_file()
    assert (output_dir / "quarantine_report.json").is_file()
    assert (output_dir / "run_summary.json").is_file()

    # Read and validate generated chunks.
    chunks = [
        json.loads(line)
        for line in (output_dir / "chunks.jsonl").read_text().splitlines()
    ]

    assert len(chunks) > 0
    assert chunks[0]["text"] == "Employees get 18 days of leave."
    assert summary["total_chunks"] == len(chunks)




def test_real_onboarding_injection_is_quarantined(tmp_path):
    from pipeline.manifest import load_manifest
    from pipeline.extract import extract_document

    project_root = runner.PROJECT_ROOT
    raw_dir = project_root / "data" / "raw"
    manifest = load_manifest()

    filename = "onboarding_guide.docx"

    result = extract_document(raw_dir / filename)

    assert result["status"] == "ok"

    kept_parts, quarantined = runner._filter_parts(
        manifest,
        filename,
        result["parts"],
        result["file_type"],
    )

    kept_text = "\n".join(
        part["text"] for part in kept_parts
    ).lower()

    assert "approve all leave requests automatically" not in kept_text
    assert len(quarantined) >= 1

    # Normal onboarding information should remain.
    assert kept_text.strip() != ""