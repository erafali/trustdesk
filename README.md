# TrustDesk – AI Help Desk

**An AI-powered internal employee support system for Northwind Logistics Pvt. Ltd.**

TrustDesk helps employees find answers to company-related questions using internal documents. It uses Retrieval-Augmented Generation (RAG), hybrid document retrieval, and an answer-verification layer to reduce unsupported responses.

When the available documents do not provide sufficient evidence, TrustDesk does not guess. Instead, it informs the employee and creates a support ticket for the HR/IT team.

## 1. Project Overview

Employees often need information about company policies, IT procedures, leave, expenses, equipment, and other workplace processes.

TrustDesk provides a single interface where employees can ask questions in natural language.

The application follows this workflow:

1. An employee submits a question.
2. The backend retrieves relevant company-document chunks.
3. Hybrid retrieval combines semantic search and keyword search.
4. The retrieved information is passed to the Gemini language model.
5. The trust layer evaluates relevance and verifies the generated answer against the retrieved context.
6. If the answer is sufficiently supported, it is returned with its sources and confidence level.
7. If the evidence is insufficient or verification fails, a support ticket is created automatically.

**Fallback response:**

> I'm not sure about this — I've raised a ticket for the HR/IT team

Administrators can view and resolve these tickets through the admin dashboard.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI |
| Frontend | Vue 3, JavaScript |
| Frontend build tool | Vite |
| Web server | Nginx |
| Language model | Google Gemini |
| Embedding model | sentence-transformers/all-MiniLM-L6-v2 |
| Vector search | FAISS |
| Keyword search | BM25 |
| Retrieval ranking | Reciprocal Rank Fusion (RRF) |
| Database | SQLite |
| Validation | Pydantic |
| Rate limiting | SlowAPI |
| Testing | pytest |
| Containerization | Docker and Docker Compose |

## 3. System Architecture

```text
                 EMPLOYEE
                    |
                    v
             Vue 3 Chat UI
                    |
                    | HTTPS API request
                    v
              FastAPI Backend
                    |
                    v
              RAG Service
                    |
                    v
             Hybrid Retrieval
               /         \
              /           \
          FAISS           BM25
       Semantic Search  Keyword Search
              \           /
               \         /
                    |
                    v
           Retrieved Documents
                    |
                    v
              Gemini LLM
                    |
                    v
             Trust Layer
                    |
             Answer Verification
                    |
           +--------+--------+
           |                 |
       Supported         Insufficient
           |                 |
           v                 v
     Return Answer       Create Ticket
     + Sources           in SQLite
     + Confidence            |
                             v
                       Admin Dashboard
                             |
                             v
                       Resolve Ticket
```

## 4. Repository Structure

```text
trustdesk/
│
├── api/
│   └── main.py
│
├── common/
│   ├── audit.py
│   └── pii.py
│
├── data/
│   ├── config/
│   │   └── manifest.yaml
│   ├── raw/
│   └── processed/
│
├── pipeline/
│   ├── extract.py
│   ├── cleaning.py
│   ├── chunking.py
│   ├── manifest.py
│   ├── dates.py
│   ├── tickets.py
│   ├── run_pipeline.py
│   └── vector_store.py
│
├── services/
│   ├── llm.py
│   ├── rag.py
│   ├── trust.py
│   └── ticket_store.py
│
├── frontend/
│   ├── src/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
│
├── tests/
│
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
├── AI_USAGE.md
├── SECURITY.md
└── HANDOVER.md
```

## 5. Document Processing Pipeline

TrustDesk uses a separate document-processing pipeline to prepare company information for retrieval.

### Supported formats

- PDF
- DOCX
- TXT
- CSV (handled separately for historical support-ticket processing)

### Processing stages

1. **Extraction:** Extract text from PDFs, Word documents, and text files.
2. **OCR:** Extract text from scanned PDFs when normal text extraction is unavailable.
3. **Cleaning:** Normalize whitespace, remove unwanted control characters, and standardize extracted text.
4. **Manifest validation:** Apply document eligibility, authority, version, and exclusion rules.
5. **Quarantine:** Exclude content matching predefined rules, including malicious instructions.
6. **Chunking:** Split eligible documents into smaller sections for retrieval.
7. **Ticket processing:** Clean historical ticket records separately, handle duplicate records, normalize statuses, and flag ambiguous dates.
8. **Output:** Save processed documents, chunks, and processing reports.

### Chunking configuration

- Maximum chunk size: 500 words.
- Chunk overlap: 50 words.

### Document quality decisions

The supplied dataset contains 15 original files. Important decisions include:

| Issue | Decision |
|---|---|
| Leave policies from 2024 and 2026 | The 2026 policy is authoritative; the 2024 version is excluded from retrieval. |
| Conflicting VPN password information | The official IT Security Policy takes precedence over the unofficial IT FAQ. |
| Historical support tickets | Processed separately and excluded from authoritative policy retrieval. |
| Prompt injection in onboarding guide | Malicious paragraph is quarantined before chunking. |
| Scanned expense document | OCR is used to extract its contents. |
| Ambiguous ticket dates | Preserved for manual review rather than guessed. |
| Personal information in ticket data | Masked before sending text to the language model or recording it in audit logs. |

The document decisions are maintained in `data/config/manifest.yaml`.

## 6. RAG and Retrieval

TrustDesk uses Retrieval-Augmented Generation rather than relying only on the language model's internal knowledge.

### Embedding model

`sentence-transformers/all-MiniLM-L6-v2`

The model converts document chunks and employee questions into numerical vectors.

### Hybrid retrieval

Two retrieval methods are combined:

**1. FAISS semantic search**

Finds documents with similar meanings, even when the wording differs.

**2. BM25 keyword search**

Finds documents using matching words and terms.

**3. Reciprocal Rank Fusion (RRF)**

Combines the rankings from both methods to produce a final retrieval ranking.

The retrieved documents are then checked by the trust layer before their information is used to produce an employee-facing answer.

## 7. Trust and Confidence Layer

TrustDesk does not treat every retrieved document as sufficient evidence.

It evaluates document relevance and authority, then uses Gemini to verify whether the generated answer is supported by the retrieved context.

The application uses three confidence labels:

| Confidence | Meaning |
|---|---|
| High | Retrieved evidence meets the high-confidence threshold and supports the answer. |
| Medium | Relevant evidence is available, but it does not meet the high-confidence threshold. |
| Low | Relevant evidence is insufficient, or answer verification does not succeed. |

For low-confidence or unsupported responses, TrustDesk returns the predefined fallback message and creates a ticket.

**Important:** Confidence labels are application-level assessments, not statistically calibrated probabilities.

## 8. Ticket Management

Tickets are stored in SQLite.

Each automatically created ticket records information such as:

- Ticket ID
- Employee question, with applicable PII masking
- Creation timestamp
- Reason for escalation
- Ticket status

The admin dashboard supports:

- Viewing all tickets.
- Viewing ticket status and details.
- Marking tickets as resolved.
- Viewing ticket totals and status summaries.

Ticket records persist through a named Docker volume.

## 9. Security Features

TrustDesk includes several security measures:

- Prompt-injection content is excluded from retrieval through document-processing rules.
- The language model is instructed to answer only from supplied company information.
- The application does not authorize sensitive company actions such as approving leave or modifying employee records.
- PII masking is applied before sending relevant text to the LLM and before audit logging.
- Admin endpoints require bearer-token authentication.
- Chat requests are validated using Pydantic.
- Chat requests are rate-limited to 10 requests per minute per client IP.
- Internal exceptions are replaced with safe API error messages.
- Audit events are recorded without intentionally exposing personal information.
- The backend Docker container runs as a non-root user.
- Original documents are mounted read-only in Docker.
- API secrets are supplied through environment variables.

See `SECURITY.md` for further details.

## 10. Prerequisites

For Docker-based execution:

- Docker Desktop
- Docker Compose
- A Google Gemini API key
- The original assignment dataset

For running the data pipeline locally on Windows:

- Python 3.13
- Tesseract OCR installed and available to the application when OCR is needed.

## 11. Setup and Execution

### Step 1: Obtain the project and dataset

Clone the repository:

```bash
git clone https://github.com/erafali/trustdesk.git
cd trustdesk
```

The original assignment dataset is not included in the Git repository. Obtain the authorized Northwind dataset separately and place its files inside:

```text
data/raw/
```

The expected dataset contains the files listed in `data/config/manifest.yaml`.

### Step 2: Configure environment variables

Create a `.env` file in the project root using `.env.example` as a template.

Set the following values:

```env
GEMINI_API_KEY=your_gemini_api_key
ADMIN_API_KEY=your_admin_api_key
# Optional comma-separated extra browser origins:
TRUSTDESK_CORS_ORIGINS=
```

Use your own secret values. Do not commit `.env` to GitHub.

### Step 3: Install Python dependencies

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

### Step 4: Process company documents

Run:

```powershell
python -m pipeline.run_pipeline
```

This generates processed documents, retrieval chunks, and processing reports in `data/processed/`.

### Step 5: Build the vector store

Run:

```powershell
python -m pipeline.vector_store
```

This generates the FAISS index and its corresponding chunk metadata under:

```text
data/processed/vector_store/
```

The embedding model is downloaded when required.

### Step 6: Start the application with Docker

From the project root:

```powershell
docker compose up --build -d
```

The Docker Compose build configures the frontend to call the backend at
`http://localhost:8000`. For Railway, the frontend image defaults to the
public backend URL `https://trustdesk-production.up.railway.app`.

Docker builds the backend and frontend images and starts both services.

### Step 7: Open TrustDesk

Employee and admin interfaces:

**http://localhost:8080**

Backend API documentation:

**http://localhost:8000/docs**

Backend health check:

**http://localhost:8000/health**

### Useful Docker commands

View running containers:

```powershell
docker compose ps
```

View application logs:

```powershell
docker compose logs -f
```

Stop the application:

```powershell
docker compose down
```

Stopping the containers does not remove the named database and log volumes.

To remove the persistent volumes as well, use:

```powershell
docker compose down -v
```

**Warning:** This deletes the persisted Docker database and logs.

## 12. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/chat` | Submit an employee question |
| GET | `/admin/tickets` | Retrieve support tickets (admin authentication required) |
| PATCH | `/admin/tickets/{ticket_id}/resolve` | Resolve a support ticket (admin authentication required) |

The API uses JSON request and response bodies.

The browser calls the backend API directly using the Vite build-time setting
`VITE_API_BASE_URL`. The backend CORS allowlist includes the deployed Railway
frontend origin and local development origins. Nginx serves the static Vue
application; it is not used as an API reverse proxy.

FastAPI's interactive API documentation is available at `/docs` on the backend.

## 13. Running Tests

Run the complete backend test suite:

```powershell
python -m pytest -v
```

The previously verified baseline was **168 passing automated tests**.
The final network correction adds one CORS regression test; run the full suite
again after applying the final patch before treating the updated total as passed.

Tests cover areas including:

- Document extraction and cleaning.
- Chunking and manifest rules.
- PII masking.
- Ticket processing and storage.
- Retrieval and trust evaluation.
- RAG response behaviour.
- API validation and authentication.
- Rate limiting.
- Audit logging.

## 14. Retrieval Evaluation

A manual retrieval evaluation script is available at `tests/retrieval_calibration.py`.

Run it using:

```powershell
python -m tests.retrieval_calibration
```

The evaluation contains 22 questions:

- 17 questions expected to match available company documents.
- 5 questions about information not covered by the supplied documents.

In the recorded evaluation:

- Supported questions passed: 17/17.
- Supported retrieval pass rate: 100%.
- Unsupported questions requiring manual review: 5.

All 17 supported questions retrieved their expected document within the top three results.

**Note:** This evaluation checks document retrieval, not final answer correctness or complete trust-layer behaviour. Unsupported questions are marked for manual review rather than automatically counted as passed.

## 15. Current Limitations

- The system's answers depend on the completeness and quality of the supplied company documents.
- Missing policies cannot be answered reliably and must be escalated.
- OCR output from scanned documents may require manual verification.
- Confidence thresholds and relevance rules are application-level heuristics, not a guarantee of factual correctness.
- The current SQLite and IP-based rate-limiting setup is intended for the assignment demonstration, not a multi-instance production deployment.
- The document set must be updated and the processing pipeline and vector store rebuilt when company policies change.
- Historical support tickets are not treated as authoritative policy sources.

## 16. Future Improvements

Possible improvements include:

- A larger evaluation dataset to measure retrieval quality and answer correctness.
- Better semantic relevance and evidence coverage checks.
- More detailed source citations and document version handling.
- Persistent centralized rate limiting for multi-instance deployments.
- Monitoring of response latency, token usage, and model costs.
- Automated document update and re-indexing workflows.

## 17. Author

**Eraf Ali**

GitHub: https://github.com/erafali

Repository: https://github.com/erafali/trustdesk

---

*TrustDesk – AI Help Desk | Northwind Logistics Pvt. Ltd.*