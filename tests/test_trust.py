
from services.trust import evaluate_retrieval


def test_high_confidence():

    chunks = [
        {
            "similarity_score": 0.7844,
            "authority_level": "official_policy",
            "text": "Employees receive annual leave according to the official company policy."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "high"


def test_medium_confidence():

    chunks = [
        {
            "similarity_score": 0.6143,
            "authority_level": "official_policy",
            "text": "Employees must change their passwords every 90 days under the IT security policy."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "medium"


def test_low_confidence():

    chunks = [
        {
            "similarity_score": 0.4103,
            "authority_level": "official_policy",
            "text": "Employees receive annual leave according to the official company policy."
        }
    ]

    result = evaluate_retrieval(
        chunks,
        question="Does the company provide health insurance?"
    )

    assert result["confidence"] == "low"


def test_no_retrieved_chunks():

    result = evaluate_retrieval([])

    assert result["confidence"] == "low"


def test_multiple_chunks():

    chunks = [
        {
            "similarity_score": 0.4103,
            "authority_level": "official_policy",
            "text": "Employees receive annual leave according to the official company policy."
        },
        {
            "similarity_score": 0.6595,
            "authority_level": "official_policy",
            "text": "Employees can work from home up to two days per week with approval."
        },
        {
            "similarity_score": 0.5187,
            "authority_level": "official_information",
            "text": "The company provides laptops to eligible employees."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "medium"


def test_title_only_chunks_are_low_confidence():

    chunks = [
        {
            "similarity_score": 0.6682,
            "authority_level": "official_policy",
            "text": "Northwind Logistics Pvt. Ltd. Travel and Reimbursement Policy"
        },
        {
            "similarity_score": 0.5848,
            "authority_level": "official_policy",
            "text": "Northwind Logistics Pvt. Ltd. Work From Home Policy"
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "low"


def test_unofficial_documents_are_rejected():

    chunks = [
        {
            "similarity_score": 0.8500,
            "authority_level": "unofficial",
            "text": "Employees receive 30 days of annual leave according to an unofficial FAQ."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "low"


def test_relevant_informal_question():

    chunks = [
        {
            "similarity_score": 0.4103,
            "authority_level": "official_policy",
            "text": "Employees receive 21 days of paid annual leave per calendar year."
        }
    ]

    result = evaluate_retrieval(
        chunks,
        question="How many annual leaves do I get?"
    )

    assert result["confidence"] == "medium"
