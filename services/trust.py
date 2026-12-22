
# Initial retrieval confidence thresholds

HIGH_THRESHOLD = 0.70
MEDIUM_THRESHOLD = 0.55

# Chunks shorter than this are not considered useful evidence.
MINIMUM_WORDS = 10


def evaluate_retrieval(retrieved_chunks):

    # No documents were retrieved.
    if not retrieved_chunks:
        return {
            "confidence": "low",
            "reason": "No relevant company information was retrieved."
        }

    # Keep only chunks containing meaningful information.
    useful_chunks = [
        chunk for chunk in retrieved_chunks
        if len(chunk["text"].split()) >= MINIMUM_WORDS
    ]

    # No useful information was found.
    if not useful_chunks:
        return {
            "confidence": "low",
            "reason": "Retrieved documents contain no meaningful supporting information."
        }

    # Find the highest similarity score among useful chunks.
    best_score = max(
        chunk["similarity_score"]
        for chunk in useful_chunks
    )

    # Classify retrieval confidence.
    if best_score >= HIGH_THRESHOLD:
        return {
            "confidence": "high",
            "reason": "Strong similarity with informative document content.",
            "best_score": best_score
        }

    elif best_score >= MEDIUM_THRESHOLD:
        return {
            "confidence": "medium",
            "reason": "Moderate similarity with informative document content.",
            "best_score": best_score
        }

    else:
        return {
            "confidence": "low",
            "reason": "Retrieved information is insufficiently similar.",
            "best_score": best_score
        }
