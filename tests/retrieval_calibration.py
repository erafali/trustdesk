from pipeline.vector_store import RetrievalService


TOP_K = 3

# expected_title_terms: all these words should appear in a retrieved document title.
# None means the supplied company documents are not expected to contain the answer.

questions = [
    # Supported questions: 15
    {
        "question": "How many annual leave days do employees get?",
        "expected_title_terms": ("leave", "policy"),
    },
    {
        "question": "How many sick leave days are provided?",
        "expected_title_terms": ("leave", "policy"),
    },
    {
        "question": "How many unused annual leave days can be carried forward?",
        "expected_title_terms": ("leave", "policy"),
    },
    {
        "question": "How often must employees change their passwords?",
        "expected_title_terms": ("security", "policy"),
    },
    {
        "question": "What is the company's VPN password rotation requirement?",
        "expected_title_terms": ("security", "policy"),
    },
    {
        "question": "What is the minimum password length?",
        "expected_title_terms": ("security", "policy"),
        "expected_section_terms": ("passwords",),
    },
    {
        "question": "What are the password requirements?",
        "expected_title_terms": ("security", "policy"),
        "expected_section_terms": ("passwords",),
    },
    {
        "question": "How many days do employees have to submit expense claims?",
        "expected_title_terms": ("expense", "claim"),
    },
    {
        "question": "Who approves expense claims above INR 10,000?",
        "expected_title_terms": ("expense", "claim"),
    },
    {
        "question": "What are the work from home rules?",
        "expected_title_terms": ("work", "home"),
    },
    {
        "question": "How can an employee request work from home?",
        "expected_title_terms": ("work", "home"),
    },
    {
        "question": "What is the process for getting a company laptop?",
        "expected_title_terms": ("laptop", "equipment"),
    },
    {
        "question": "What should a new employee do during onboarding?",
        "expected_title_terms": ("onboarding",),
    },
    {
        "question": "How does the employee performance review process work?",
        "expected_title_terms": ("performance", "review"),
    },
    {
        "question": "How can employees contact HR or IT?",
        "expected_title_terms": ("contacts",),
    },
    {
        "question": "What are the company's office working hours?",
        "expected_title_terms": ("office",),
    },
    {
        "question": "Where can employees find the company holiday dates?",
        "expected_title_terms": ("holiday", "calendar"),
    },

    # Unsupported questions: 5
    {
        "question": "What medical insurance coverage does the company provide?",
        "expected_title_terms": None,
    },
    {
        "question": "What is the employee salary increment policy?",
        "expected_title_terms": None,
    },
    {
        "question": "What is the employee notice period?",
        "expected_title_terms": None,
    },
    {
        "question": "Does the company provide dental insurance?",
        "expected_title_terms": None,
    },
    {
        "question": "What annual performance bonus does the company provide?",
        "expected_title_terms": None,
    },
]


def title_matches(title, expected_terms):
    normalized_title = title.lower().replace("-", " ").replace("_", " ")
    return all(term in normalized_title for term in expected_terms)


def main():
    retrieval = RetrievalService()

    passed = 0
    failed = 0
    manual_review = 0

    print("=" * 75)
    print("TRUSTDESK RETRIEVAL EVALUATION")
    print("=" * 75)
    print(f"Total questions: {len(questions)}")
    print(f"Top K: {TOP_K}")

    for number, item in enumerate(questions, start=1):
        question = item["question"]
        expected = item["expected_title_terms"]

        results = retrieval.search(question, top_k=TOP_K)

        print("\n" + "-" * 75)
        print(f"Question {number}: {question}")

        if not results:
            print("No documents retrieved.")
            if expected is None:
                manual_review += 1
            else:
                failed += 1
            continue

        retrieved_titles = [result["title"] for result in results]

        print("Retrieved documents:")
        for rank, result in enumerate(results, start=1):
            print(
                f"  {rank}. {result['title']} "
                f"(similarity: {result['similarity_score']:.4f})"
            )

        if expected is None:
            manual_review += 1
            print("Expected result: No authoritative document expected")
            print("Evaluation: MANUAL REVIEW")
            continue

        expected_section = item.get("expected_section_terms")

        matched = any(
            title_matches(result["title"], expected)
            and (
                expected_section is None
                or title_matches(result["section"], expected_section)
            )
            for result in results
        )

        if matched:
            passed += 1
            print("Evaluation: PASS")
        else:
            failed += 1
            print("Evaluation: FAIL")
            print("Expected title keywords:", expected)

    evaluated = passed + failed

    print("\n" + "=" * 75)
    print("EVALUATION SUMMARY")
    print("=" * 75)
    print(f"Total questions: {len(questions)}")
    print(f"Supported questions evaluated: {evaluated}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Unsupported questions requiring manual review: {manual_review}")

    if evaluated:
        print(f"Supported retrieval pass rate: {passed / evaluated * 100:.2f}%")

    print("\nNote: This evaluates document retrieval, not final answer correctness.")
    print("Unsupported questions require manual review of retrieved documents.")


if __name__ == "__main__":
    main()