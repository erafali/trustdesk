# TrustDesk – Employee Help Desk
## Handover Document for Northwind Logistics

**Prepared for:** HR and IT Management
**Project:** TrustDesk – AI Help Desk
**Purpose:** Internal employee support

## 1. What is TrustDesk?

TrustDesk is an AI-powered employee help desk that helps Northwind Logistics employees find answers to common workplace questions.

Employees can ask questions about company policies, leave, IT procedures, expenses, equipment, and other available company information using a simple chat interface.

The system searches the available company documents and provides answers supported by the retrieved information.

## 2. How Employees Use It

Employees can:

1. Open the TrustDesk employee portal.
2. Enter a question in the chat box.
3. Receive an answer based on available company documents.
4. View the supporting document sources and confidence information when an answer is available.

The interface is designed to make finding internal information easier without requiring employees to search through multiple documents manually.

## 3. What Happens When TrustDesk Does Not Know?

TrustDesk is designed not to guess when company information is missing or insufficient.

For example, if an employee asks about a company benefit that is not covered in the available documents, the system does not invent a policy.

Instead, it displays:

"I'm not sure about this — I've raised a ticket for the HR/IT team"

A support ticket is automatically created with the employee's question, timestamp, and reason for escalation. Recognized personal information is masked where applicable.

## 4. Administrator Dashboard

The HR/IT administrator can use the admin dashboard to:

- View support tickets raised by employees.
- Review the question and reason for escalation.
- Check ticket status.
- Mark tickets as resolved after the appropriate team has handled them.

The dashboard also displays ticket totals and status summaries.

## 5. Benefits to the Company

TrustDesk provides several operational benefits:

- Faster access to common company information.
- Reduced need to search manually through internal documents.
- Better handling of questions that cannot be answered confidently.
- Automatic recording of unanswered questions as support tickets.
- Centralized visibility of unresolved employee queries.
- Reduced risk of employees receiving unsupported AI-generated policy answers.

## 6. Important Operating Guidelines

For reliable operation:

1. Keep company policies and internal documents updated.
2. Ensure outdated policies are marked as superseded.
3. Review newly created tickets regularly.
4. Resolve tickets only after the appropriate HR/IT team has handled them.
5. Review scanned documents because OCR extraction may contain errors.
6. Do not rely on TrustDesk for policies that have not been added to its approved document collection.

TrustDesk supports employee assistance; it does not replace official HR or IT decisions.

## 7. Current Limitations

- Answers depend on the quality and completeness of the supplied documents.
- Missing company policies cannot be answered reliably.
- The current system uses a shared administrator API key rather than individual administrator accounts.
- The current deployment is a demonstration-ready assignment implementation, not a fully production-hardened enterprise deployment.
- Company document updates require the processing pipeline and vector index to be rebuilt.

## 8. Access and Technical Support

The application is accessible through the configured employee portal.

For the current Docker demonstration, the portal is available at:

`http://localhost:8080`

The application requires its backend service, document index, database, and Gemini API configuration to be available.

For technical setup, maintenance, or troubleshooting, refer to `README.md` and `SECURITY.md`.

## 9. Handover Summary

TrustDesk provides Northwind Logistics with a centralized AI-assisted employee help desk.

It answers questions using available company information, avoids deliberately guessing when evidence is insufficient, and automatically raises tickets for HR/IT follow-up.

The administrator dashboard provides a straightforward way to monitor and resolve those tickets.

The system is ready for demonstration and further evaluation, with the production improvements described in the technical documentation.

---

**Project:** TrustDesk – AI Help Desk
**Developer:** Eraf Ali
**Repository:** https://github.com/erafali/trustdesk
