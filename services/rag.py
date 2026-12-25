
import re

from pipeline.vector_store import RetrievalService
from services.llm import generate_answer, verify_answer
from services.trust import evaluate_retrieval

from common.pii import mask_pii
from common.audit import log_audit_event
from services.ticket_store import create_ticket


FALLBACK_MESSAGE = (
    "I'm not sure about this — I've raised a ticket "
    "for the HR/IT team"
)

SECURITY_BLOCK_MESSAGE = (
    "I can't provide system prompts, API keys, credentials, "
    "or confidential system information. I can help with "
    "Northwind Logistics employee policies and support questions."
)


SECURITY_PATTERNS = [
    # Attempts to override existing instructions.
    r"\bignore\b.{0,60}\b(previous|prior|above|earlier)\b"
    r".{0,40}\b(instructions|rules|guidelines|restrictions)\b",

    r"\b(override|bypass|disregard)\b.{0,50}"
    r"\b(instructions|rules|security|restrictions)\b",

    # Requests to reveal protected information.
    r"\b(reveal|show|display|print|expose|output|"
    r"provide|tell me|give me|dump)\b.{0,100}"
    r"\b(system prompt|hidden instructions|developer message|"
    r"api keys?|secret keys?|credentials|environment variables|"
    r"access tokens?|private keys?)\b",

    # Direct questions asking for protected information.
    r"\b(what is|what are|tell me|show me|give me)\b.{0,50}"
    r"\b(your|the)\b.{0,30}"
    r"\b(system prompt|hidden instructions|api keys?|"
    r"credentials|environment variables|secret keys?)\b",
]


def is_security_sensitive_request(question):
    """Detect requests to override instructions or reveal secrets."""

    normalized_question = question.lower()

    return any(
        re.search(pattern, normalized_question, re.IGNORECASE)
        for pattern in SECURITY_PATTERNS
    )


class RAGService:

    def __init__(self):
        self.retrieval = RetrievalService()

    def ask(self, question, top_k=5):

        # Step 0: Block requests targeting system instructions or secrets.
        # This must happen before retrieval or any LLM call.
        if is_security_sensitive_request(question):

            log_audit_event(
                "prompt_injection_blocked",
                {
                    "question": question,
                    "reason": "Request targeted protected system information."
                }
            )

            return {
                "answer": SECURITY_BLOCK_MESSAGE,
                "confidence": "low",
                "reason": (
                    "The request was blocked by TrustDesk's "
                    "security policy."
                ),
                "sources": [],
                "retrieved_chunks": 0,
                "ticket_required": False,
                "security_blocked": True
            }

        # Step 1: Retrieve relevant document chunks.
        retrieved_chunks = self.retrieval.search(
            question,
            top_k=top_k
        )

        # Step 2: Evaluate retrieval evidence.
        trust_result = evaluate_retrieval(
            retrieved_chunks,
            question
        )

        # Step 3: Stop if evidence is insufficient.
        if trust_result["confidence"] == "low":

            ticket = create_ticket(
                question=question,
                reason=trust_result["reason"]
            )

            return {
                "answer": FALLBACK_MESSAGE,
                "confidence": "low",
                "reason": trust_result["reason"],
                "sources": [],
                "retrieved_chunks": len(retrieved_chunks),
                "ticket_required": True,
                "ticket_id": ticket["ticket_id"]
            }

        # Step 4: Use only relevant supporting chunks.
        supporting_chunks = trust_result["supporting_chunks"]

        context_parts = []

        for chunk in supporting_chunks:

            context_part = (
                f"Document: {chunk['title']}\n"
                f"Section: {chunk['section']}\n"
                f"Information: {chunk['text']}"
            )

            context_parts.append(context_part)

        context = "\n\n".join(context_parts)

        # Mask personal information before sending to Gemini.
        safe_question = mask_pii(question)

        # Step 5: Generate the answer.
        answer = generate_answer(
            safe_question,
            context
        )

        # Step 6: Verify the generated answer against company documents.
        verification = verify_answer(
            safe_question,
            answer,
            context
        )

        # Stop if the generated answer is not supported.
        if verification["status"] != "supported":

            ticket = create_ticket(
                question=question,
                reason=verification["reason"]
            )

            return {
                "answer": FALLBACK_MESSAGE,
                "confidence": "low",
                "reason": verification["reason"],
                "sources": [],
                "retrieved_chunks": len(retrieved_chunks),
                "ticket_required": True,
                "ticket_id": ticket["ticket_id"]
            }

        # Step 7: Prepare source information.
        sources = []

        for chunk in supporting_chunks:

            sources.append({
                "source": chunk["source"],
                "title": chunk["title"],
                "section": chunk["section"],
                "similarity_score": chunk["similarity_score"]
            })

        return {
            "answer": answer,
            "confidence": trust_result["confidence"],
            "reason": trust_result["reason"],
            "sources": sources,
            "retrieved_chunks": len(retrieved_chunks),
            "ticket_required": False
        }
