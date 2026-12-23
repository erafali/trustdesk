# TrustDesk Ã¢â‚¬â€œ Employee Help Desk
**Handover Document | Northwind Logistics**

**Prepared for:** HR and IT Management
**Developer:** Eraf Ali
**Repository:** https://github.com/erafali/trustdesk

### 1. Purpose

TrustDesk is an AI-powered internal help desk that helps employees find answers to questions about company policies, leave, IT procedures, expenses, equipment, and other available workplace information.

It searches approved company documents and provides answers with supporting sources and confidence information.

### 2. How It Works

1. Employees open the portal and enter a company-related question.
2. TrustDesk searches the available company documents.
3. If sufficient information is found, it provides an answer with sources and confidence.
4. If information is missing or insufficient, it does not guess. Instead, it displays:

   *"I'm not sure about this Ã¢â‚¬â€ I've raised a ticket for the HR/IT team"*

5. A support ticket is automatically created with the question, timestamp, and reason.

### 3. Administrator Dashboard

Authorized HR/IT administrators can:
- View employee support tickets.
- Review questions and escalation reasons.
- Monitor ticket statuses.
- Mark tickets as resolved after handling them.

### 4. Operating Guidelines

- Keep company policies and documents updated.
- Mark outdated policies as superseded.
- Review newly created tickets regularly.
- Check scanned documents for OCR extraction errors.
- Rebuild the document index after updating company documents.
- Confirm important HR/IT decisions with the responsible team.

### 5. Limitations

- Answers depend on the quality and completeness of available documents.
- Missing policies cannot be answered reliably.
- Administrator authentication currently uses a shared API key rather than individual accounts.
- The current implementation is demonstration-ready, not fully production-hardened.

### 6. Access and Technical Support

For the Docker demonstration, access the portal at:

`http://localhost:8080`

The application requires its backend, document index, database, and Gemini API configuration.

For technical setup and security details, refer to `README.md` and `SECURITY.md`.

**Summary:** TrustDesk provides document-supported employee assistance, avoids unsupported answers, and automatically escalates unanswered questions to HR/IT. It supports employee services but does not replace official company decisions.
