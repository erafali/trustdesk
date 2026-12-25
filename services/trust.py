
import re


HIGH_THRESHOLD = 0.70
MEDIUM_THRESHOLD = 0.55
SEMANTIC_FLOOR = 0.35
MINIMUM_WORDS = 10
MAX_SUPPORTING_CHUNKS = 3

STOPWORDS = {
    "how", "many", "much", "what", "when", "where", "which",
    "who", "why", "does", "do", "did", "is", "are", "was",
    "were", "the", "a", "an", "of", "for", "to", "in", "on",
    "at", "and", "or", "can", "could", "would", "should",
    "i", "me", "my", "we", "our", "you", "your", "they",
    "their", "get", "give", "tell", "please", "must", "may",
    "company", "employee", "employees", "policy", "northwind",
    "logistics", "about", "does", "receive", "new"
}

CONTACT_TERMS = {
    "contact", "helpdesk", "email", "phone", "extension", "reach"
}

ADDRESS_TERMS = {
    "address", "location", "office", "head", "located"
}

EQUIPMENT_TERMS = {
    "equipment", "laptop", "device", "accessory", "accessories",
    "monitor", "keyboard", "mouse", "headset"
}


def normalize_words(text):
    """Extract useful words, retaining short business acronyms."""

    words = re.findall(r"\b[a-z]+\b", str(text).lower())
    normalized = set()

    for word in words:
        if word in STOPWORDS:
            continue

        if len(word) < 3 and word not in {"hr", "it", "id"}:
            continue

        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("ied") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("ed") and len(word) > 4:
            word = word[:-2]
        elif word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]

        normalized.add(word)

    return normalized


def get_chunk_words(chunk):
    """Include content and metadata when evaluating relevance."""

    searchable_text = " ".join([
        str(chunk.get("title", "")),
        str(chunk.get("section", "")),
        str(chunk.get("text", ""))
    ])

    return normalize_words(searchable_text)



def detect_question_intent(question):
    """Detect the information requested, not incidental words in the question."""

    text = str(question).lower()
    words = normalize_words(text)

    # Ignore incidental phrases such as "Contact me at..."
    contact_patterns = [
        r"\bwho\b.{0,40}\b(contact|reach|speak to)\b",
        r"\b(contact|helpdesk)\b.{0,30}\b(email|phone|address|details|information)\b",
        r"\b(email|phone|extension)\b.{0,30}\b(contact|address|helpdesk|number)\b",
        r"\bhow\b.{0,30}\b(contact|reach)\b",
    ]

    if any(re.search(pattern, text) for pattern in contact_patterns):
        return "contact"

    if words.intersection(ADDRESS_TERMS):
        return "address"

    if words.intersection(EQUIPMENT_TERMS):
        return "equipment"

    return None



def has_intent_evidence(document_words, intent):
    """Check whether a chunk contains evidence for the requested attribute."""

    if intent == "contact":
        return bool(document_words.intersection(CONTACT_TERMS))

    if intent == "address":
        return bool(document_words.intersection(ADDRESS_TERMS))

    if intent == "equipment":
        return bool(document_words.intersection(EQUIPMENT_TERMS))

    return True


def evaluate_retrieval(retrieved_chunks, question=None):

    if not retrieved_chunks:
        return {
            "confidence": "low",
            "reason": "No relevant company information was retrieved.",
            "supporting_chunks": []
        }

    useful_chunks = [
        chunk for chunk in retrieved_chunks
        if isinstance(chunk, dict)
        and isinstance(chunk.get("text"), str)
        and len(chunk["text"].split()) >= MINIMUM_WORDS
    ]

    if not useful_chunks:
        return {
            "confidence": "low",
            "reason": "Retrieved documents contain no meaningful supporting information.",
            "supporting_chunks": []
        }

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
            "reason": "No authoritative company information was retrieved.",
            "supporting_chunks": []
        }

    if not question:
        supporting_chunks = authoritative_chunks[:MAX_SUPPORTING_CHUNKS]

        best_score = max(
            chunk.get("similarity_score", 0.0)
            for chunk in supporting_chunks
        )

    else:
        question_words = normalize_words(question)
        intent = detect_question_intent(question)

        candidates = []
        topical_chunks = []
        intent_chunks = []

        for chunk in authoritative_chunks:
            document_words = get_chunk_words(chunk)

            overlap = len(question_words.intersection(document_words))
            dense_score = chunk.get("similarity_score", 0.0)

            relevant_chunk = chunk.copy()
            relevant_chunk["keyword_overlap"] = overlap

            if overlap >= 1 or dense_score >= SEMANTIC_FLOOR:
                candidates.append(relevant_chunk)

            if overlap >= 1:
                topical_chunks.append(relevant_chunk)

            if intent and has_intent_evidence(document_words, intent):
                intent_chunks.append(relevant_chunk)

        if intent:
            # The requested attribute must be represented in the evidence.
            if not intent_chunks:
                return {
                    "confidence": "low",
                    "reason": (
                        "The retrieved information does not establish "
                        "the specific information requested."
                    ),
                    "supporting_chunks": []
                }

            # For questions such as parental-leave contacts, retain both
            # the topical policy and the general contact information.
            selected = list(intent_chunks)

            if intent == "contact":
                for chunk in topical_chunks:
                    if chunk not in selected:
                        selected.append(chunk)

            # Keep the original retrieval order.
            selected_ids = {id(chunk) for chunk in selected}
            supporting_chunks = [
                chunk for chunk in candidates
                if id(chunk) in selected_ids
            ][:MAX_SUPPORTING_CHUNKS]

        else:
            supporting_chunks = candidates[:MAX_SUPPORTING_CHUNKS]

        if not supporting_chunks:
            return {
                "confidence": "low",
                "reason": (
                    "Retrieved information does not sufficiently match the question."
                ),
                "supporting_chunks": []
            }

        best_score = max(
            chunk.get("similarity_score", 0.0)
            for chunk in supporting_chunks
        )

    if best_score >= HIGH_THRESHOLD:
        confidence = "high"
        reason = (
            "Strong semantic similarity with authoritative company information."
        )

    elif best_score >= MEDIUM_THRESHOLD:
        confidence = "medium"
        reason = (
            "Moderate semantic similarity with authoritative company information."
        )

    elif question and any(
        chunk.get("keyword_overlap", 0) >= 1
        for chunk in supporting_chunks
    ):
        confidence = "medium"
        reason = (
            "Relevant question terms and requested information "
            "match authoritative company information."
        )

    elif question and detect_question_intent(question):
        confidence = "medium"
        reason = (
            "The requested information is present in authoritative "
            "company information, with moderate retrieval similarity."
        )

    else:
        confidence = "low"
        reason = (
            "Retrieved information does not sufficiently match the question."
        )

    return {
        "confidence": confidence,
        "reason": reason,
        "best_score": best_score,
        "supporting_chunks": supporting_chunks
    }
