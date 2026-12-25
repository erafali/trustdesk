# TrustDesk – Employee Help Desk
**Handover Document | Northwind Logistics**

**Prepared for:** HR and IT Management
**Developer:** Eraf Ali
**Repository:** https://github.com/erafali/trustdesk

## 1. Purpose

TrustDesk is an AI-powered internal help desk that helps employees find answers to questions about company policies, leave, IT procedures, expenses, equipment, and other available workplace information.

It searches approved company documents and provides answers with supporting sources and confidence information.

## 2. How It Works

1. Employees open the portal and enter a company-related question.
2. The Vue frontend sends the request to the FastAPI backend over HTTPS.
3. TrustDesk searches the available company documents using FAISS semantic retrieval and BM25 keyword retrieval, combined with Reciprocal Rank Fusion.
4. Gemini generates an answer from retrieved evidence, and the trust layer checks whether the answer is supported.
5. If information is missing or insufficient, TrustDesk does not guess. It displays a fallback response and creates a support ticket.
6. Supported answers include confidence information and source details.

## 3. Administrator Dashboard

Authorized HR/IT administrators can:
- View employee support tickets.
- Review questions and escalation reasons.
- Monitor ticket statuses.
- Mark tickets as resolved after handling them.

Admin endpoints require a bearer token configured through `ADMIN_API_KEY`.

## 4. Deployment and Configuration

The project contains separate backend and frontend Docker services.

- The backend runs FastAPI on port `8000`.
- The frontend is a Vue application served as static files by Nginx on port `8080`.
- The browser calls the backend API directly using the frontend build-time setting `VITE_API_BASE_URL`.
- The backend CORS allowlist includes the Railway frontend origin and local development origins.
- Railway backend public API: `https://trustdesk-production.up.railway.app`
- Railway frontend: `https://thriving-courtesy-production-18fc2107.up.railway.app`

After deploying a frontend build, verify that the frontend can call `/chat` on the backend and that the browser console contains no CORS or network errors.

For local Docker Compose:
- Employee/admin portal: `http://localhost:8080`
- Backend Swagger UI: `http://localhost:8000/docs`
- Backend health: `http://localhost:8000/health`

## 5. Operating Guidelines

- Keep company policies and documents updated.
- Mark outdated policies as superseded.
- Review newly created tickets regularly.
- Check scanned documents for OCR extraction errors.
- Rebuild the document index after updating company documents.
- Confirm important HR/IT decisions with the responsible team.
- Keep API credentials in environment variables; never commit `.env`.

## 6. Limitations

- Answers depend on the quality and completeness of available documents.
- Missing policies cannot be answered reliably and must be escalated.
- Administrator authentication currently uses a shared API key rather than individual accounts.
- SQLite and IP-based rate limiting are intended for the assignment demonstration, not a horizontally scaled multi-instance production deployment.
- The application does not approve leave or modify employee records.
- The application is a demonstration system and is not a substitute for official company decisions or a fully managed enterprise help desk.

## 7. Technical References

Refer to:
- `README.md` for installation, architecture, and operation.
- `SECURITY.md` for implemented controls and limitations.
- `AI_USAGE.md` for AI-assisted development disclosure.

**Summary:** TrustDesk provides document-supported employee assistance, avoids unsupported answers, and automatically escalates unanswered questions to HR/IT.
