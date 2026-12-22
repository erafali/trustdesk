
from services.trust import evaluate_retrieval


def test_high_confidence():

    chunks = [
        {
            "similarity_score": 0.7844,
            "text": "Employees receive annual leave according to the official company policy."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "high"


def test_medium_confidence():

    chunks = [
        {
            "similarity_score": 0.6143,
            "text": "Employees must change their passwords every 90 days under the IT security policy."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "medium"


def test_low_confidence():

    chunks = [
        {
            "similarity_score": 0.4103,
            "text": "Employees receive annual leave according to the official company policy."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "low"


def test_no_retrieved_chunks():

    result = evaluate_retrieval([])

    assert result["confidence"] == "low"


def test_multiple_chunks():

    chunks = [
        {
            "similarity_score": 0.4103,
            "text": "Employees receive annual leave according to the official company policy."
        },
        {
            "similarity_score": 0.6595,
            "text": "Employees can work from home up to two days per week with approval."
        },
        {
            "similarity_score": 0.5187,
            "text": "The company provides laptops to eligible employees."
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "medium"


def test_title_only_chunks_are_low_confidence():

    chunks = [
        {
            "similarity_score": 0.6682,
            "text": "Northwind Logistics Pvt. Ltd. Travel and Reimbursement Policy"
        },
        {
            "similarity_score": 0.5848,
            "text": "Northwind Logistics Pvt. Ltd. Work From Home Policy"
        }
    ]

    result = evaluate_retrieval(chunks)

    assert result["confidence"] == "low"
