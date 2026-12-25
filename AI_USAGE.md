# AI Usage Documentation

## Project: TrustDesk – AI Help Desk

This document describes how AI tools were used during the development of TrustDesk, including implementation assistance, debugging, testing, mistakes identified, and corrections made.

## 1. AI Tools Used

The following AI tools were used during development:

- **ChatGPT:** Concept explanations, architecture discussions, debugging assistance, code review, testing guidance, and documentation support.
- **Claude.ai:** Code generation, implementation assistance, and debugging.

## 2. How AI Was Used

AI assistance was used in different stages of the project:

- Understanding RAG, embeddings, vector databases, retrieval, and confidence-based answer verification.
- Designing the document extraction, cleaning, and chunking pipeline.
- Implementing backend services and API endpoints.
- Reviewing retrieval relevance and trust-layer behaviour.
- Debugging Docker configuration and database permissions.
- Writing and reviewing automated tests.
- Preparing project documentation.

AI-generated suggestions and code were reviewed before being incorporated. Changes were tested to check their behaviour and compatibility with the existing application.

## 3. AI Mistakes and Corrections

The following examples describe issues identified during development and how they were corrected.

### Example 1: Incorrect test setup for unsupported file formats

**Problem:**

An initial test for unsupported file formats used a file path that did not exist. The extractor therefore returned a file-not-found error instead of reaching the unsupported-format validation.

**Correction:**

The test was updated to create a temporary file using pytest's `tmp_path` fixture. This allowed the extractor to check the actual file extension and return the expected error.

**Learning:**

Test data must satisfy the conditions required to reach the specific code path being tested.

### Example 2: Irrelevant document retrieval for an insurance question

**Problem:**

During retrieval testing, the question "Does Northwind Logistics provide health insurance to employees?" retrieved unrelated company documents.

The company name contributed to keyword overlap, even though the retrieved documents did not contain insurance information.

**Correction:**

The relevance-checking logic was improved by excluding generic company-name terms such as "Northwind" and "Logistics" from keyword matching.

The question was tested again. The retrieved documents had no meaningful keyword overlap, so the trust layer correctly classified the question as low confidence and raised a support ticket.

**Learning:**

A document should not be considered relevant simply because it mentions the company. Retrieval relevance must be evaluated against the actual subject of the question.

### Example 3: Docker database volume permission issue

**Problem:**

The backend container ran as a non-root user, but the mounted database volume was owned by root. The application could not write to the database and returned an error when attempting to create a ticket.

**Correction:**

The database directory ownership was corrected using Docker's `chown` command. The Dockerfile was also updated to prepare the writable application directories with the correct ownership.

The application was rebuilt, write permissions were tested, and an existing ticket was verified after rebuilding the backend.

**Learning:**

Running containers as non-root users improves security, but writable mounted volumes must also have appropriate permissions.

## 4. Human Review and Responsibility

AI tools were used as development assistants, not as substitutes for understanding or verification.

The following practices were followed:

- Reviewed generated code before accepting changes.
- Tested important functions and application behaviour.
- Investigated unexpected results rather than assuming AI suggestions were correct.
- Checked security-related changes, especially PII masking, authentication, and document handling.
- Avoided placing API keys and other secrets directly in source code.
- Maintained responsibility for the final implementation and project decisions.

## 5. Development Log

| Date | Development activity | AI assistance | Review status |
|---|---|---|---|
| 2026-12-21 | Initial project setup and document extraction | Code generation, explanations and debugging | Implemented and tested |
| 2026-12-21 | Data cleaning, manifest and chunking pipeline | Implementation guidance and code review | Implemented and tested |
| 2026-12-22 | RAG backend, retrieval and trust layer | Architecture guidance and debugging | Implemented and tested |
| 2026-12-22 | FastAPI, Vue frontend and admin dashboard | Implementation and debugging assistance | Implemented and manually verified |
| 2026-12-22 | Docker configuration and database persistence | Debugging and configuration review | Rebuilt and manually verified |
| 2026-12-23 | Backend tests and final integration checks | Test guidance and debugging | 168 automated tests passed |
| 2026-12-25 | Railway frontend/backend connectivity investigation | Log interpretation, network-path review, and regression-test design | Direct HTTPS API path and CORS regression test prepared; deployment verification pending |

## 6. Final Statement

AI assistance helped accelerate development and improve understanding of unfamiliar technologies. During the Railway deployment review, Nginx logs showed 504 connection timeouts on the private-network proxy path while the backend public Swagger endpoint returned successful chat responses. A correction was prepared so the browser calls the backend public HTTPS API directly, with an explicit CORS allowlist and a frontend request timeout. This correction must be deployed and smoke-tested before it is described as operationally verified. However, generated suggestions were not treated as automatically correct.

Issues were investigated, corrections were made, and the application was tested before considering the implementation complete.