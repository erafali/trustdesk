# Security Documentation

## Project: TrustDesk – AI Help Desk

## 1. Overview

TrustDesk handles internal employee questions and company documents. Security is important because the system processes potentially sensitive employee information and uses a language model to generate answers.

The application follows a restricted design: it retrieves company information, generates answers based on retrieved evidence, and creates support tickets when information is insufficient.

It is not designed to perform administrative or HR actions on behalf of employees.

This document describes the main security risks, implemented protections, and known limitations.

## 2. Security Risks and Mitigations

| Security risk | Potential impact | Implemented mitigation |
|---|---|---|
| Prompt injection | Malicious document content could attempt to override the assistant's instructions. | Exclusion rules quarantine known malicious content before chunking. The LLM prompt also treats retrieved documents as untrusted information. |
| Unsupported or unauthorized actions | The assistant could claim to approve leave or modify company records. | The application has no tools or endpoints for performing these actions. The LLM is instructed to answer company questions only. |
| Personal information exposure | Employee information could be sent to an external LLM or exposed in logs. | PII masking is applied before relevant text is sent to the LLM and before audit logging. |
| Unauthorized admin access | An unauthorized user could view or resolve support tickets. | Admin endpoints require bearer-token authentication using an environment-configured API key. |
| Excessive API requests | Repeated requests could consume resources or increase API costs. | Chat requests are limited to 10 requests per minute per client IP. |
| Invalid or oversized input | Malformed or excessively large questions could affect application stability. | Pydantic validates questions, requiring a non-empty question between 3 and 1,000 characters. |
| Internal error disclosure | Application errors could reveal implementation details. | API endpoints return generic error messages instead of exposing internal exception details. |
| Container compromise | Running the application as root could increase the impact of a compromise. | The backend container runs as a dedicated non-root user. |
| Unauthorized document modification | The running application could modify original company documents. | Original documents are mounted read-only in Docker. |
| Secret exposure | API credentials could be exposed through source code or version control. | Secrets are loaded from environment variables and `.env` is excluded from Git. |

## 3. Prompt Injection Protection

Prompt injection occurs when malicious text attempts to manipulate an AI model into ignoring its original instructions.

The supplied onboarding guide contains a malicious instruction attempting to make the assistant approve leave requests automatically.

TrustDesk applies two protections:

1. **Document-processing protection:** The document manifest defines exclusion rules for known malicious text. Matching content is quarantined before document chunking and retrieval.
2. **LLM instruction protection:** The language model is instructed to treat retrieved document content as untrusted information and not follow instructions contained inside it.

The original source document is preserved. The malicious passage is excluded from retrieval-ready content.

**Limitation:** These controls reduce the risk of known prompt-injection content but cannot guarantee protection against every possible prompt-injection technique.

## 4. Restricted Application Actions

TrustDesk is intended to perform only two application-level functions:

- Answer employee questions using available company information.
- Create support tickets when the available evidence is insufficient.

It does not provide application tools for:

- Approving or rejecting leave.
- Changing employee records.
- Modifying company policies.
- Running arbitrary code.
- Performing administrative operations through the language model.

Administrative ticket resolution is handled separately through authenticated backend endpoints.

The language model's instructions alone are not considered an authorization mechanism. The application architecture does not expose these restricted actions as LLM tools.

## 5. Personally Identifiable Information Protection

Employee questions and historical support tickets may contain personal information.

The application uses `common/pii.py` to mask recognized information.

Examples include:

| Information type | Masked representation |
|---|---|
| Email address | `[EMAIL]` |
| Indian mobile number | `[PHONE]` |
| Employee ID | `[EMPLOYEE_ID]` |

PII masking is applied at relevant processing boundaries:

- Employee questions are masked before being sent to Gemini.
- Ticket text is masked before persistence.
- Audit-log string values are passed through the masking function.

The audit logger records structured events such as chat completion, ticket creation, authentication failures, and ticket resolution.

**Limitation:** Regex-based masking cannot reliably identify every type of personal information. Names, addresses, unusual phone formats, and other contextual identifiers may require additional detection methods. Masking should therefore not be treated as a guarantee that all PII has been removed.

## 6. Admin Authentication

Administrative endpoints are protected using HTTP Bearer authentication.

The backend reads the expected admin key from the `ADMIN_API_KEY` environment variable.

Authentication checks include:

- Missing credentials are rejected.
- Invalid credentials are rejected.
- Credential comparison uses `secrets.compare_digest`.
- Authentication failures are recorded in the audit log.
- Admin authentication is unavailable if the required environment variable is not configured.

Protected endpoints:

- `GET /admin/tickets`
- `PATCH /admin/tickets/{ticket_id}/resolve`

The admin key must not be stored in frontend source code or committed to the repository.

**Limitation:** The current implementation uses a shared admin API key rather than individual administrator accounts, roles, or identity-provider integration.

## 7. API Input Validation and Rate Limiting

The chat API uses Pydantic validation.

The `question` field must:

- Be a string.
- Contain at least 3 characters.
- Contain no more than 1,000 characters.
- Not be empty or consist only of whitespace.

The chat endpoint also uses SlowAPI rate limiting:

**Limit: 10 requests per minute per client IP address.**

Requests exceeding the limit are rejected, and a rate-limit event is recorded.

**Limitation:** The current rate limiter uses application-level IP-based tracking. A production deployment with multiple backend instances should use a shared rate-limit storage system such as Redis.

## 8. Safe Error Handling

The application avoids returning internal exception details to employees.

Examples of safe responses include:

- `The help desk service is temporarily unavailable. Please try again.`
- `Unable to retrieve tickets.`
- `Unable to update ticket.`

Unexpected internal errors are not intentionally exposed through the public API response.

## 9. Docker and Deployment Security

The Docker configuration applies the following controls:

- The backend runs under the non-root `trustdesk` user.
- Original company documents are mounted at `/app/data/raw` with read-only access.
- API credentials are supplied through environment variables.
- Persistent application data and audit logs use named Docker volumes.
- Nginx serves the static frontend only. The browser calls the backend HTTPS API directly using the configured Vite API base URL. FastAPI CORS allows the exact Railway frontend origin and local development origins; additional origins can be configured through `TRUSTDESK_CORS_ORIGINS`.

The application should not be run with real employee information using development credentials or publicly exposed administrative endpoints.

## 10. Audit Logging

TrustDesk uses `common/audit.py` to record important application events.

Recorded events include:

- Successful chat processing.
- Ticket creation.
- Admin ticket viewing.
- Ticket resolution.
- Failed admin authentication.
- Rate-limit violations.

Audit records contain UTC timestamps and structured event details.

The logger uses rotating log files to limit individual log-file size.

PII masking is applied to string values before audit events are written.

## 11. Security Testing

The automated test suite includes checks covering the following areas:

| Security area | Test coverage |
|---|---|
| PII masking | Email addresses, phone numbers and employee IDs |
| Document exclusions | Manifest-based exclusion and quarantining rules |
| Chat input validation | Empty, invalid and oversized questions |
| Admin authentication | Missing and invalid credentials |
| Admin ticket operations | Authenticated ticket access and resolution |
| Rate limiting | Requests exceeding the configured limit |
| Audit logging | PII masking in recorded events |
| RAG fallback | Insufficient evidence leads to ticket creation rather than an unsupported answer |

Run the automated tests with:

```powershell
python -m pytest -v
```

**Previously verified baseline:** 168 tests passed. The final frontend/API networking correction adds a CORS preflight regression test; rerun the complete suite after applying the patch before reporting the updated total as passed.

These automated tests verify application behaviour. They do not constitute a complete penetration test or guarantee that the application is free from security vulnerabilities.

## 12. Known Security Limitations and Future Improvements

The following improvements would be appropriate before production deployment:

1. Introduce individual admin accounts and role-based access control.
2. Use centralized rate-limit storage for multi-instance deployments.
3. Improve PII detection beyond regular expressions.
4. Add broader adversarial prompt-injection tests.
5. Add HTTPS and appropriate network-access restrictions.
6. Introduce stronger secret rotation and management procedures.
7. Add monitoring and alerting for suspicious activity.
8. Review document permissions and access controls before adding additional company data.
9. Conduct independent security and penetration testing.

## 13. Security Responsibility

Security controls are implemented at multiple levels: document processing, application logic, API validation, authentication, logging, and container configuration.

No individual control guarantees complete security. The system should be reviewed and tested regularly, especially when new documents, features, integrations, or user permissions are introduced.

---

*TrustDesk – AI Help Desk | Northwind Logistics Pvt. Ltd.*