
from pipeline.vector_store import RetrievalService
from services.llm import generate_answer, verify_answer
from services.trust import evaluate_retrieval

from common.pii import mask_pii
from services.ticket_store import create_ticket


FALLBACK_MESSAGE = (
    "I'm not sure about this — I've raised a ticket "
    "for the HR/IT team"
)


class RAGService:

    def __init__(self):
        self.retrieval = RetrievalService()

    def ask(self, question, top_k=5):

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

        # Prepare context for Gemini.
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
