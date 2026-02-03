from rag_system import RAGSystem
from dataclasses import dataclass


@dataclass
class TestQuestion:
    question: str
    expected_type: str  # "answerable", "partial", "unanswerable"
    notes: str = ""


# Test questions - mix of easy, medium, and hard
TEST_QUESTIONS = [
    # Should be answerable
    TestQuestion(
        "What is the refund policy for electronics?",
        "answerable",
        "Basic factual question"
    ),
    TestQuestion(
        "How can I cancel my order within the first 2 hours?",
        "answerable",
        "Process question"
    ),
    TestQuestion(
        "What are the standard shipping costs for orders under $50?",
        "answerable",
        "Specific pricing"
    ),
    TestQuestion(
        "Who pays for customs duties on international orders?",
        "answerable",
        "International policy"
    ),

    # Partial info available
    TestQuestion(
        "What happens if my order is delayed due to weather?",
        "partial",
        "Limited info in docs"
    ),
    TestQuestion(
        "Can I return a product I bought on sale?",
        "partial",
        "Some coverage but not complete"
    ),

    # Not in docs
    TestQuestion(
        "What is your warranty policy?",
        "unanswerable",
        "Out of scope"
    ),
    TestQuestion(
        "How do I reset my password?",
        "unanswerable",
        "Unrelated question"
    ),
]


def check_answer_quality(question, result):
    answer = result['answer'].lower()
    score = {"accuracy": "?", "has_source": "?", "format": "?"}

    # Check if it has proper structure
    if "**answer:**" in answer or "**source:**" in answer:
        score["format"] = "✓"
    else:
        score["format"] = "✗"

    # Check source citation
    if result['sources']:
        score["has_source"] = "✓"
    else:
        score["has_source"] = "✗"

    # Basic accuracy check
    if question.expected_type == "answerable":
        if len(answer) > 50 and "don't have" not in answer:
            score["accuracy"] = "✓"
        else:
            score["accuracy"] = "⚠"
    elif question.expected_type == "unanswerable":
        if "don't have" in answer or "not available" in answer:
            score["accuracy"] = "✓"
        else:
            score["accuracy"] = "✗"
    else:  # partial
        score["accuracy"] = "⚠"

    return score


def run_evaluation():
    print("=" * 70)
    print("EVALUATION")
    print("=" * 70)

    rag = RAGSystem(data_dir="data")
    rag.load_documents()
    rag.build_index()

    print(f"\nRunning {len(TEST_QUESTIONS)} test questions...\n")

    results = []

    for i, q in enumerate(TEST_QUESTIONS, 1):
        print(f"[{i}/{len(TEST_QUESTIONS)}] {q.expected_type.upper()}")
        print(f"Q: {q.question}")

        result = rag.generate_answer(q.question, top_k=3)
        score = check_answer_quality(q, result)

        print(f"A: {result['answer'][:150]}...")
        print(f"\nScores: Accuracy={score['accuracy']} Source={score['has_source']} Format={score['format']}")
        print(f"Note: {q.notes}")
        print("-" * 70 + "\n")

        results.append({
            "question": q,
            "result": result,
            "score": score
        })

    # Summary
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)

    total = len(results)
    accuracy_pass = sum(1 for r in results if r['score']['accuracy'] == "✓")
    source_pass = sum(1 for r in results if r['score']['has_source'] == "✓")
    format_pass = sum(1 for r in results if r['score']['format'] == "✓")

    print(f"\nResults ({total} questions):")
    print(f"  Accuracy:  {accuracy_pass}/{total} ({accuracy_pass/total*100:.0f}%)")
    print(f"  Sources:   {source_pass}/{total} ({source_pass/total*100:.0f}%)")
    print(f"  Format:    {format_pass}/{total} ({format_pass/total*100:.0f}%)")

    print("\n" + "=" * 70)


def compare_prompts():
    print("=" * 70)
    print("COMPARING PROMPTS V1 vs V2")
    print("=" * 70)

    rag = RAGSystem(data_dir="data")
    rag.load_documents()
    rag.build_index()

    test_q = "What is the refund policy for electronics?"

    print("\n--- V1 (Basic) ---")
    r1 = rag.generate_answer(test_q, version="v1")
    print(r1['answer'])

    print("\n--- V2 (Improved) ---")
    r2 = rag.generate_answer(test_q, version="v2")
    print(r2['answer'])

    print("\n" + "=" * 70)
    print("KEY DIFFERENCES:")
    print("=" * 70)
    print("""
V1: Simple prompt, minimal constraints
V2: Explicit constraints, structured format, better hallucination prevention

Improvements in V2:
- Explicit "ONLY from context" instruction
- Required format (Answer/Source/Note)
- Better handling of missing info
- Bullet points for clarity
    """)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "compare":
        compare_prompts()
    else:
        run_evaluation()
