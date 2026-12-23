
import re


HIGH_THRESHOLD = 0.70
MEDIUM_THRESHOLD = 0.55
MINIMUM_WORDS = 10

# Common words that do not tell us much about the question's subject.
STOPWORDS = {
    "how", "many", "much", "what", "when", "where", "which",
    "who", "why", "does", "do", "did", "is", "are", "was",
    "were", "the", "a", "an", "of", "for", "to", "in", "on",
    "at", "and", "or", "can", "could", "would", "should",
    "i", "me", "my", "we", "our", "you", "your", "they",
    "their", "get", "give", "tell", "please", "must", "may",
    "company", "employee", "employees", "policy","northwind", "logistics"
}


def normalize_words(text):
    """Extract useful lowercase words and normalize simple plurals."""

    words = re.findall(r"\b[a-z]+\b", text.lower())

    normalized = set()

    for word in words:

        if word in STOPWORDS or len(word) < 3:
            continue

        # Handle simple plural forms.
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"

        elif word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]

        normalized.add(word)

    return normalized


def evaluate_retrieval(retrieved_chunks, question=None):

    if not retrieved_chunks:
        return {
            "confidence": "low",
            "reason": "No relevant company information was retrieved."
        }

    useful_chunks = [
        chunk for chunk in retrieved_chunks
        if len(chunk["text"].split()) >= MINIMUM_WORDS
    ]

    if not useful_chunks:
        return {
            "confidence": "low",
            "reason": "Retrieved documents contain no meaningful supporting information."
        }

    # Keep active authoritative company information.
    authoritative_chunks = [
        chunk for chunk in useful_chunks
        if chunk.get("authority_level") in {
            "official_policy",
            "official_information"
        }
    ]

    if not authoritative_chunks:
        return {
            "confidence": "low",
            "reason": "No authoritative company information was retrieved."
        }

    # Check whether retrieved text matches the question's subject.
    if question:

        question_words = normalize_words(question)

        relevant_chunks = []

        for chunk in authoritative_chunks:

            document_words = normalize_words(chunk["text"])

            overlap = len(question_words.intersection(document_words))

            dense_score = chunk.get("similarity_score", 0.0)

            # Accept meaningful keyword overlap or sufficient
            # semantic similarity as an initial relevance signal.
            if overlap >= 2:

                relevant_chunk = chunk.copy()
                relevant_chunk["keyword_overlap"] = overlap

                relevant_chunks.append(relevant_chunk)

    else:
        relevant_chunks = authoritative_chunks

    if not relevant_chunks:
        return {
            "confidence": "low",
            "reason": "Retrieved information does not sufficiently match the question."
        }

    # Select the strongest matching authoritative chunk.
    best_chunk = max(
        relevant_chunks,
        key=lambda chunk: chunk.get("similarity_score", 0.0)
    )

    best_score = best_chunk.get("similarity_score", 0.0)

    # Initially, use only the strongest chunk as answer evidence.
    supporting_chunks = [best_chunk]

    if best_score >= HIGH_THRESHOLD:

        return {
            "confidence": "high",
            "reason": "Strong semantic similarity with authoritative company information.",
            "best_score": best_score,
            "supporting_chunks": supporting_chunks
        }

    elif best_score >= MEDIUM_THRESHOLD:

        return {
            "confidence": "medium",
            "reason": "Moderate semantic similarity with authoritative company information.",
            "best_score": best_score,
            "supporting_chunks": supporting_chunks
        }

    else:

        return {
            "confidence": "medium",
            "reason": "Relevant question terms match an authoritative company document.",
            "best_score": best_score,
            "supporting_chunks": supporting_chunks
        }
