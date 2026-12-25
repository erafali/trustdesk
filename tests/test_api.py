
import pytest
from fastapi.testclient import TestClient

import api.main as api


client = TestClient(api.app)


# 1. Health endpoint
def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["application"] == "TrustDesk"


# 2. Railway frontend can call the public backend API.
def test_railway_frontend_cors_preflight():
    response = client.options(
        "/chat",
        headers={
            "Origin": "https://thriving-courtesy-production-18fc2107.up.railway.app",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type"
        }
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "https://thriving-courtesy-production-18fc2107.up.railway.app"
    )

    local_response = client.options(
        "/chat",
        headers={
            "Origin": "http://localhost:8080",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type"
        }
    )
    assert local_response.status_code == 200
    assert local_response.headers["access-control-allow-origin"] == (
        "http://localhost:8080"
    )


# 3. Valid employee question

def test_valid_chat(monkeypatch):
    audit_events = []

    class FakeRAGService:
        def ask(self, question):
            return {
                "answer": "Employees receive 21 annual leave days.",
                "confidence": "medium",
                "sources": ["Leave Policy"],
                "ticket_required": False
            }

    monkeypatch.setattr(api, "rag_service", FakeRAGService())

    monkeypatch.setattr(
        api,
        "log_audit_event",
        lambda event, details=None: audit_events.append(event)
    )

    response = client.post(
        "/chat",
        json={"question": "How many annual leaves do I get?"}
    )

    assert response.status_code == 200
    assert response.json()["confidence"] == "medium"
    assert "chat_completed" in audit_events



# 4. Empty question rejected
def test_empty_question_rejected():
    response = client.post(
        "/chat",
        json={"question": "   "}
    )

    assert response.status_code == 422


# 5. Question shorter than minimum length rejected
def test_short_question_rejected():
    response = client.post(
        "/chat",
        json={"question": "Hi"}
    )

    assert response.status_code == 422


# 6. Question exceeding maximum length rejected
def test_long_question_rejected():
    response = client.post(
        "/chat",
        json={"question": "A" * 1001}
    )

    assert response.status_code == 422


# 7. Admin cannot access tickets without authentication

def test_admin_access_without_token(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "correct-test-key")

    audit_events = []

    monkeypatch.setattr(
        api,
        "log_audit_event",
        lambda event, details=None: audit_events.append(event)
    )

    response = client.get("/admin/tickets")

    assert response.status_code == 401
    assert "admin_auth_failed" in audit_events



# 8. Admin cannot access tickets with an invalid token

def test_admin_access_with_invalid_token(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "correct-test-key")

    audit_events = []

    monkeypatch.setattr(
        api,
        "log_audit_event",
        lambda event, details=None: audit_events.append(event)
    )

    response = client.get(
        "/admin/tickets",
        headers={"Authorization": "Bearer wrong-test-key"}
    )

    assert response.status_code == 401
    assert "admin_auth_failed" in audit_events



# 9. Authorized admin can view tickets
def test_admin_can_view_tickets(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "correct-test-key")

    monkeypatch.setattr(
        api,
        "get_tickets",
        lambda: [
            {
                "ticket_id": "TKT-12345678",
                "status": "Open"
            }
        ]
    )

    response = client.get(
        "/admin/tickets",
        headers={"Authorization": "Bearer correct-test-key"}
    )

    assert response.status_code == 200
    assert response.json()["total_tickets"] == 1


# 10. Invalid ticket ID rejected
def test_invalid_ticket_id_rejected(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "correct-test-key")

    response = client.patch(
        "/admin/tickets/INVALID-ID/resolve",
        headers={"Authorization": "Bearer correct-test-key"}
    )

    assert response.status_code == 422


# 11. Authorized admin can resolve a ticket
def test_admin_can_resolve_ticket(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "correct-test-key")

    monkeypatch.setattr(
        api,
        "resolve_ticket",
        lambda ticket_id: {
            "ticket_id": ticket_id,
            "status": "Resolved"
        }
    )

    response = client.patch(
        "/admin/tickets/TKT-12345678/resolve",
        headers={"Authorization": "Bearer correct-test-key"}
    )

    assert response.status_code == 200
    assert response.json()["ticket"]["status"] == "Resolved"


# 12. Rate limit blocks excessive chat requests

def test_chat_rate_limit(monkeypatch):
    audit_events = []

    class FakeRAGService:
        def ask(self, question):
            return {
                "answer": "Test answer",
                "confidence": "medium",
                "ticket_required": False
            }

    monkeypatch.setattr(api, "rag_service", FakeRAGService())

    monkeypatch.setattr(
        api,
        "log_audit_event",
        lambda event, details=None: audit_events.append(event)
    )

    rate_client = TestClient(
        api.app,
        client=("192.0.2.10", 12345)
    )

    responses = []

    for _ in range(11):
        response = rate_client.post(
            "/chat",
            json={"question": "How many annual leaves do I get?"}
        )
        responses.append(response.status_code)

    assert responses[:10] == [200] * 10
    assert responses[10] == 429

    assert "rate_limit_exceeded" in audit_events
