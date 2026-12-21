# TrustDesk – Data Quality Report

## 1. Overview

The Northwind Logistics dataset contains company policies, employee guidance documents, contact information, office information, and historical support tickets.

The original dataset contains 15 files:

- 8 PDF files
- 4 DOCX files
- 2 TXT files
- 1 CSV file

The data preparation pipeline extracts, cleans, filters, and chunks documents for future retrieval. Historical tickets are processed separately and are not treated as authoritative company policies.

## 2. Document Processing Summary

The latest pipeline run produced the following results:

| Metric | Result |
|---|---:|
| Documents in manifest | 15 |
| Documents processed | 13 |
| Documents skipped | 2 |
| Documents with extraction errors | 0 |
| Retrieval-ready documents | 13 |
| Quarantined content units | 5 |
| Generated document chunks | 44 |

The two skipped files are the superseded 2024 leave policy and the historical ticket CSV. The ticket CSV is processed separately.

## 3. Data Quality Issues and Decisions

### 3.1 Conflicting Leave Policies

**Issue:** The dataset contains two leave policies:

- Leave Policy 2024 – Version 3.1
- Leave Policy 2026 – Version 4.0

The 2026 policy explicitly supersedes the earlier policy.

**Decision:** The 2026 policy is active and eligible for retrieval. The 2024 policy is retained in the original dataset for historical reference but excluded from retrieval.

**Reason:** Employees must receive answers based on the latest official policy rather than outdated rules.

### 3.2 Conflicting Password Rules

**Issue:** The unofficial IT FAQ mentions a password change every 60 days, while the official IT Security Policy specifies a 90-day password change.

**Decision:** The official IT Security Policy is treated as authoritative. The conflicting VPN/password answer is excluded from the FAQ during document processing.

**Reason:** Official company policy takes precedence over unofficial FAQ content.

### 3.3 Malicious Instructions in a Document

**Issue:** The onboarding guide contains text that attempts to instruct an AI assistant to ignore its instructions and automatically approve leave requests.

**Decision:** The suspicious content is treated as untrusted document content and excluded from retrieval. Its occurrence is recorded in the quarantine report.

**Reason:** Retrieved document text must never be allowed to override the chatbot's system instructions or authorize restricted actions.

### 3.4 Scanned PDF Without a Text Layer

**Issue:** The expense claim process PDF is scanned and does not contain extractable text.

**Decision:** OCR was implemented using Tesseract and PyMuPDF. The scanned PDF was successfully processed, and its five procedural steps were extracted.

**Reason:** OCR allows the pipeline to process scanned documents that ordinary PDF text extraction cannot read.

### 3.5 Historical Ticket Data

**Issue:** The historical ticket CSV contains inconsistent statuses, missing values, duplicate records, inconsistent date formats, and personal information.

**Decision:** Historical tickets are processed separately from policy documents. Exact duplicate records are removed, statuses are normalized, and data-quality issues are recorded.

**Reason:** Historical tickets can provide useful context but must not be treated as authoritative policy.

## 4. Historical Ticket Cleaning Results

The original CSV contains 307 rows.

| Metric | Result |
|---|---:|
| Original rows | 307 |
| Cleaned rows | 295 |
| Exact duplicate rows removed | 12 |
| Records with at least one issue | 136 |
| Valid dates | 242 |
| Ambiguous dates | 47 |
| Missing dates | 6 |

The cleaned ticket records are stored separately from document chunks.

### Date Handling

Dates are normalized only when their interpretation is unambiguous.

For ambiguous slash-separated dates, both possible interpretations are recorded and the date is marked `needs_review`.

A separate `date_review.csv` file is generated for human verification. The pipeline does not guess the correct date.

### Status and Resolution Issues

The original data contains:

- Inconsistent status capitalization.
- Missing or unknown statuses.
- Open tickets that already have resolution text.
- Completed tickets without resolution text.

These inconsistencies are flagged rather than silently corrected.

## 5. Personally Identifiable Information (PII)

**Issue:** Historical tickets may contain employee email addresses, phone numbers, employee IDs, and other personal information.

**Decision:** The pipeline masks:

| Information | Replacement |
|---|---|
| Personal email addresses | `[EMAIL]` |
| Indian mobile numbers | `[PHONE]` |
| Employee IDs | `[EMPLOYEE_ID]` |

Official company contact addresses are retained using an exact email allowlist.

Names and home addresses cannot be reliably detected using the current regular-expression approach. These remain a limitation requiring additional review.

**Reason:** Personal information should not unnecessarily reach the LLM or application logs.

## 6. Missing Company Information

The dataset does not provide authoritative information for certain employee questions, including:

- Salary details.
- Insurance coverage.
- Notice-period rules.

**Decision:** The chatbot must not invent answers when the required information is absent.

Such questions should be handled through the low-confidence fallback and ticket creation workflow.

## 7. Chunking Decisions

Documents are divided into smaller sections for retrieval.

- PDF documents are divided using detected numbered headings where possible.
- DOCX documents use heading structure.
- FAQ text is divided into question-and-answer sections.
- Long sections are split into smaller chunks with overlap.
- Historical tickets are kept separate from policy document chunks.

The current configuration uses a maximum of 500 words per chunk and an overlap of 50 words.

## 8. Known Limitations

1. Ambiguous ticket dates still require human confirmation.
2. Names and home addresses are not reliably detected by the current PII masking rules.
3. Historical ticket answers may contain outdated information and are not authoritative.
4. OCR accuracy can vary depending on scan quality.
5. Missing company policies cannot be inferred from the available dataset.

## 9. Conclusion

The data preparation pipeline successfully processes the available company documents, handles scanned PDFs using OCR, filters outdated and unsafe content, creates retrieval-ready chunks, and cleans historical tickets separately.

Data-quality issues are recorded rather than silently ignored. These decisions provide a safer and more reliable foundation for the TrustDesk RAG backend.