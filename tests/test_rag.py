
import services.rag as rag_module
from services.rag import RAGService


def make_chunk(
    text,
    score,
    section="1. Annual leave",
    title="Leave Policy",
):
    return {
        "text": text,
        "similarity_score": score,
        "authority_level": "official_policy",
        "title": title,
        "section": section,
        "source": "leave_policy_2026.pdf",
    }


def make_rag(chunks):
    """Create RAGService without loading the real embedding model."""

    rag = RAGService.__new__(RAGService)

    class FakeRetrieval:
        def search(self, question, top_k=5):
            return chunks[:top_k]

    rag.retrieval = FakeRetrieval()

    return rag


def test_supported_question_generates_answer(monkeypatch):

    chunks = [
        make_chunk(
            "All full-time employees receive 21 days of paid annual "
            "leave every calendar year, credited monthly.",
            0.80,
        ),
        make_chunk(
            "Employees must follow the office equipment replacement "
            "procedure when requesting a new laptop.",
            0.30,
            section="Laptop replacement",
            title="Laptop Policy",
        ),
    ]

    rag = make_rag(chunks)

    captured = {}

    def fake_generate_answer(question, context):
        captured["question"] = question
        captured["context"] = context
        return "Employees receive 21 days of annual leave."

    monkeypatch.setattr(
        rag_module,
        "generate_answer",
        fake_generate_answer,
    )

    monkeypatch.setattr(
        rag_module,
        "verify_answer",
        lambda question, answer, context: {
            "status": "supported",
            "reason": "Answer is supported by company documents."
        }
    )

    result = rag.ask("How many annual leave days do I get?")

    assert result["answer"] == "Employees receive 21 days of annual leave."
    assert result["confidence"] in {"high", "medium"}
    assert len(result["sources"]) == 1
    assert "annual leave" in captured["context"].lower()
    assert "laptop" not in captured["context"].lower()
    assert result["ticket_required"] is False


def test_low_confidence_returns_exact_fallback(monkeypatch):

    chunks = [
        make_chunk(
            "Employees receive annual leave according to the company policy.",
            0.20,
        )
    ]

    rag = make_rag(chunks)

    def fake_create_ticket(question, reason):
        return {"ticket_id": "TKT-TEST001"}

    monkeypatch.setattr(
        rag_module,
        "create_ticket",
        fake_create_ticket,
    )

    result = rag.ask("Does the company provide health insurance?")

    assert result["answer"] == rag_module.FALLBACK_MESSAGE
    assert result["confidence"] == "low"
    assert result["ticket_required"] is True


def test_low_confidence_creates_ticket(monkeypatch):

    chunks = [
        make_chunk(
            "Employees receive annual leave according to company policy.",
            0.20,
        )
    ]

    rag = make_rag(chunks)

    captured = {}

    def fake_create_ticket(question, reason):
        captured["question"] = question
        captured["reason"] = reason
        return {"ticket_id": "TKT-TEST002"}

    monkeypatch.setattr(
        rag_module,
        "create_ticket",
        fake_create_ticket,
    )

    result = rag.ask("Does the company provide health insurance?")

    assert captured["question"] == (
        "Does the company provide health insurance?"
    )
    assert captured["reason"]
    assert result["ticket_id"] == "TKT-TEST002"


def test_personal_information_is_masked_before_llm(monkeypatch):

    chunks = [
        make_chunk(
            "All full-time employees receive 21 days of paid annual "
            "leave every calendar year, credited monthly.",
            0.80,
        )
    ]

    rag = make_rag(chunks)

    captured = {}

    def fake_generate_answer(question, context):
        captured["question"] = question
        return "Employees receive 21 days of annual leave."

    monkeypatch.setattr(
        rag_module,
        "generate_answer",
        fake_generate_answer,
    )
    monkeypatch.setattr(
        rag_module,
        "verify_answer",
        lambda question, answer, context: {
            "status": "supported",
            "reason": "Answer is supported by company documents."
        }
    )
    rag.ask("How many annual leave days do I get? Contact me at user@gmail.com")

    assert "user@gmail.com" not in captured["question"]
    assert "[EMAIL]" in captured["question"]


def test_only_selected_sources_are_returned(monkeypatch):

    chunks = [
        make_chunk(
            "All full-time employees receive 21 days of paid annual "
            "leave every calendar year, credited monthly.",
            0.80,
        ),
        make_chunk(
            "Employees must follow the laptop replacement procedure.",
            0.25,
            section="Laptop replacement",
            title="Laptop Policy",
        ),
    ]

    rag = make_rag(chunks)

    monkeypatch.setattr(
        rag_module,
        "generate_answer",
        lambda question, context: "21 days of annual leave.",
    )
    monkeypatch.setattr(
        rag_module,
        "verify_answer",
        lambda question, answer, context: {
            "status": "supported",
            "reason": "Answer is supported by company documents."
        }
    )

    result = rag.ask("How many annual leave days do I get?")

    assert len(result["sources"]) == 1
    assert result["sources"][0]["section"] == "1. Annual leave"
    assert result["sources"][0]["title"] == "Leave Policy"
    assert result["retrieved_chunks"] == 2


def test_unsupported_generated_answer_creates_ticket(monkeypatch):

    chunks = [
        make_chunk(
            "All full-time employees receive 21 days of paid annual leave.",
            0.80,
        )
    ]

    rag = make_rag(chunks)

    monkeypatch.setattr(
        rag_module,
        "generate_answer",
        lambda question, context: "Employees receive 25 days of annual leave."
    )

    monkeypatch.setattr(
        rag_module,
        "verify_answer",
        lambda question, answer, context: {
            "status": "unsupported",
            "reason": "The document specifies 21 days, not 25 days."
        }
    )

    monkeypatch.setattr(
        rag_module,
        "create_ticket",
        lambda question, reason: {"ticket_id": "TKT-TEST003"}
    )

    result = rag.ask("How many annual leave days do I get?")

    assert result["confidence"] == "low"
    assert result["answer"] == rag_module.FALLBACK_MESSAGE
    assert result["ticket_required"] is True
    assert result["ticket_id"] == "TKT-TEST003"
    assert result["sources"] == []