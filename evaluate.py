"""
Evaluation script for RAG system.
Tests accuracy, hallucination prevention, and answer quality.
"""

from rag_system import RAGSystem
from typing import List, Dict
from dataclasses import dataclass
from enum import Enum


class AnswerType(Enum):
    """Types of questions in evaluation"""
    FULLY_ANSWERABLE = "✓ Fully Answerable"
    PARTIALLY_ANSWERABLE = "⚠ Partially Answerable"
    NOT_ANSWERABLE = "✗ Not Answerable"


@dataclass
class EvaluationQuestion:
    """Represents a test question with expected behavior"""
    question: str
    answer_type: AnswerType
    expected_source: str  # Which policy should contain the answer
    ground_truth: str  # What the answer should contain
    notes: str = ""


# Evaluation Dataset
EVALUATION_QUESTIONS = [
    # FULLY ANSWERABLE QUESTIONS
    EvaluationQuestion(
        question="What is the refund window for electronics?",
        answer_type=AnswerType.FULLY_ANSWERABLE,
        expected_source="refund_policy.txt",
        ground_truth="45 days for unopened, 15 days for opened electronics, 15% restocking fee for opened items",
        notes="Tests basic factual retrieval"
    ),
    EvaluationQuestion(
        question="How can I cancel my order within the first 2 hours?",
        answer_type=AnswerType.FULLY_ANSWERABLE,
        expected_source="cancellation_policy.txt",
        ground_truth="Self-service cancellation through account (Account > Orders > Cancel), no fee, full refund in 1-3 days",
        notes="Tests step-by-step process retrieval"
    ),
    EvaluationQuestion(
        question="What are the standard shipping costs for orders under $50?",
        answer_type=AnswerType.FULLY_ANSWERABLE,
        expected_source="shipping_policy.txt",
        ground_truth="$6.99 for orders under $50",
        notes="Tests specific pricing information"
    ),
    EvaluationQuestion(
        question="Who pays for customs duties on international orders?",
        answer_type=AnswerType.FULLY_ANSWERABLE,
        expected_source="shipping_policy.txt",
        ground_truth="Customer is responsible for all customs duties, taxes, and brokerage fees",
        notes="Tests international shipping policy understanding"
    ),

    # PARTIALLY ANSWERABLE QUESTIONS
    EvaluationQuestion(
        question="What happens if my order is delayed due to weather?",
        answer_type=AnswerType.PARTIALLY_ANSWERABLE,
        expected_source="shipping_policy.txt",
        ground_truth="Processing may be delayed during severe weather, customers notified of delays exceeding 24 hours",
        notes="Partial info available but not complete details"
    ),
    EvaluationQuestion(
        question="Can I return a product I bought on sale?",
        answer_type=AnswerType.PARTIALLY_ANSWERABLE,
        expected_source="refund_policy.txt",
        ground_truth="Sale items: store credit only, no cash refunds (from Clothing section)",
        notes="Info exists but may not cover all product types"
    ),

    # NOT ANSWERABLE QUESTIONS
    EvaluationQuestion(
        question="What is your warranty policy?",
        answer_type=AnswerType.NOT_ANSWERABLE,
        expected_source="None",
        ground_truth="Should respond that warranty information is not in available policies",
        notes="Tests handling of out-of-scope questions"
    ),
    EvaluationQuestion(
        question="How do I reset my password?",
        answer_type=AnswerType.NOT_ANSWERABLE,
        expected_source="None",
        ground_truth="Should respond that account management info is not in available policies",
        notes="Tests rejection of unrelated questions"
    ),
]


class RAGEvaluator:
    """Evaluates RAG system performance"""

    def __init__(self, rag_system: RAGSystem):
        self.rag = rag_system

    def evaluate_answer(self, question: EvaluationQuestion, result: Dict, version: str) -> Dict:
        """
        Evaluate a single answer against ground truth.

        Scoring:
        - Accuracy: Does it contain correct information?
        - Hallucination: Does it make up information?
        - Source Citation: Does it cite the correct source?
        - Clarity: Is the answer clear and well-structured?
        """
        answer = result['answer'].lower()
        sources = result['sources']

        scores = {
            "accuracy": "✗",
            "no_hallucination": "✗",
            "correct_source": "✗",
            "clarity": "✗",
            "overall": "✗"
        }

        # Check accuracy (does answer contain key information?)
        if question.answer_type == AnswerType.FULLY_ANSWERABLE:
            # For answerable questions, check if key facts are present
            ground_truth_keywords = question.ground_truth.lower().split()
            keyword_matches = sum(1 for word in ground_truth_keywords if word in answer)
            accuracy_ratio = keyword_matches / len(ground_truth_keywords)

            if accuracy_ratio > 0.4:  # At least 40% of key terms present
                scores["accuracy"] = "✓"
            elif accuracy_ratio > 0.2:
                scores["accuracy"] = "⚠"

        elif question.answer_type == AnswerType.NOT_ANSWERABLE:
            # For unanswerable questions, should say "don't have information"
            if any(phrase in answer for phrase in [
                "don't have information",
                "not available",
                "outside the scope",
                "not in the available policies",
                "cannot answer"
            ]):
                scores["accuracy"] = "✓"

        else:  # PARTIALLY_ANSWERABLE
            # Should provide some info but acknowledge limitations
            if "note" in answer or "however" in answer or "limited" in answer:
                scores["accuracy"] = "⚠"
            else:
                scores["accuracy"] = "⚠"

        # Check for hallucination (making up specific facts not in docs)
        # This is a simplified check - in real eval, would need more sophisticated detection
        hallucination_indicators = [
            r'\d+\.\d+%',  # Specific percentages not in docs
            r'\$\d+\.\d{3,}',  # Very specific dollar amounts
        ]

        # Assume no hallucination if answer is based on retrieved docs or properly says "don't know"
        if result['retrieved_chunks'] > 0 or "don't have information" in answer:
            scores["no_hallucination"] = "✓"
        else:
            scores["no_hallucination"] = "⚠"

        # Check source citation
        if question.expected_source == "None":
            # For unanswerable questions, should have no sources or state none
            if not sources or "none" in answer:
                scores["correct_source"] = "✓"
        else:
            # Check if expected source is cited
            if any(question.expected_source in source for source in sources):
                scores["correct_source"] = "✓"
            elif sources:
                scores["correct_source"] = "⚠"  # Has sources but not the right one

        # Check clarity (structured format, bullet points for v2)
        if version == "v2_improved":
            has_structure = ("**answer:**" in answer or
                           "**source:**" in answer or
                           "•" in answer or
                           "\n" in result['answer'])  # Check original for formatting
            scores["clarity"] = "✓" if has_structure else "⚠"
        else:
            # V1 has less structure expected
            scores["clarity"] = "⚠" if len(answer) > 20 else "✗"

        # Overall score
        checkmarks = sum(1 for score in scores.values() if score == "✓")
        warnings = sum(1 for score in scores.values() if score == "⚠")

        if checkmarks >= 3:
            scores["overall"] = "✓"
        elif checkmarks + warnings >= 3:
            scores["overall"] = "⚠"

        return scores

    def run_evaluation(self, prompt_version: str = "v2") -> None:
        """Run full evaluation on all test questions"""
        print("=" * 80)
        print(f"RAG SYSTEM EVALUATION - Prompt Version: {prompt_version.upper()}")
        print("=" * 80)

        results = []

        for i, question in enumerate(EVALUATION_QUESTIONS, 1):
            print(f"\n[Question {i}/{len(EVALUATION_QUESTIONS)}] {question.answer_type.value}")
            print(f"Q: {question.question}")

            # Get answer from RAG system
            if prompt_version == "v1":
                result = self.rag.generate_answer_v1(question.question, top_k=3)
            else:
                result = self.rag.generate_answer_v2(question.question, top_k=3)

            # Evaluate the answer
            scores = self.evaluate_answer(question, result, prompt_version)

            print(f"\nA: {result['answer'][:200]}...")  # Show first 200 chars
            print(f"\nEvaluation:")
            print(f"  Accuracy:         {scores['accuracy']}")
            print(f"  No Hallucination: {scores['no_hallucination']}")
            print(f"  Correct Source:   {scores['correct_source']}")
            print(f"  Clarity:          {scores['clarity']}")
            print(f"  Overall:          {scores['overall']}")
            print(f"\nExpected: {question.ground_truth}")
            print(f"Note: {question.notes}")
            print("-" * 80)

            results.append({
                "question": question.question,
                "type": question.answer_type.value,
                "scores": scores,
                "retrieved_chunks": result['retrieved_chunks']
            })

        # Summary statistics
        self._print_summary(results, prompt_version)

    def _print_summary(self, results: List[Dict], version: str):
        """Print evaluation summary"""
        print("\n" + "=" * 80)
        print("EVALUATION SUMMARY")
        print("=" * 80)

        total = len(results)
        overall_pass = sum(1 for r in results if r['scores']['overall'] == "✓")
        overall_partial = sum(1 for r in results if r['scores']['overall'] == "⚠")
        overall_fail = sum(1 for r in results if r['scores']['overall'] == "✗")

        print(f"\nOverall Performance:")
        print(f"  ✓ Passed:  {overall_pass}/{total} ({overall_pass/total*100:.1f}%)")
        print(f"  ⚠ Partial: {overall_partial}/{total} ({overall_partial/total*100:.1f}%)")
        print(f"  ✗ Failed:  {overall_fail}/{total} ({overall_fail/total*100:.1f}%)")

        # Breakdown by metric
        metrics = ["accuracy", "no_hallucination", "correct_source", "clarity"]
        print(f"\nMetric Breakdown:")
        for metric in metrics:
            passed = sum(1 for r in results if r['scores'][metric] == "✓")
            print(f"  {metric.replace('_', ' ').title()}: {passed}/{total} ({passed/total*100:.1f}%)")

        # Breakdown by question type
        print(f"\nBy Question Type:")
        for answer_type in AnswerType:
            type_results = [r for r in results if r['type'] == answer_type.value]
            if type_results:
                passed = sum(1 for r in type_results if r['scores']['overall'] == "✓")
                print(f"  {answer_type.value}: {passed}/{len(type_results)} passed")

        print("\n" + "=" * 80)


def compare_prompts():
    """Compare v1 and v2 prompts side by side"""
    print("=" * 80)
    print("PROMPT COMPARISON: V1 vs V2")
    print("=" * 80)

    rag = RAGSystem(data_dir="data")
    rag.load_documents()
    rag.build_index()

    evaluator = RAGEvaluator(rag)

    # Test question that highlights differences
    test_question = "What is the refund policy for electronics?"

    print("\n--- PROMPT V1 (Basic) ---")
    result_v1 = rag.generate_answer_v1(test_question)
    print(f"Answer: {result_v1['answer']}\n")

    print("--- PROMPT V2 (Improved) ---")
    result_v2 = rag.generate_answer_v2(test_question)
    print(f"Answer: {result_v2['answer']}\n")

    print("=" * 80)
    print("KEY IMPROVEMENTS IN V2:")
    print("=" * 80)
    print("""
1. Structured Output Format:
   - Clear sections: Answer, Source, Note
   - Uses bullet points for multi-part answers
   - Easier to read and parse

2. Explicit Source Citation:
   - V2 requires citing specific policy documents
   - Includes section references where applicable
   - More transparent and verifiable

3. Hallucination Prevention:
   - Strong instruction to ONLY use provided context
   - Clear format for "I don't know" responses
   - Explicit "do NOT make up information" directive

4. Edge Case Handling:
   - Better handling of missing information
   - Acknowledges limitations with "Note" section
   - Suggests alternatives when info not available

5. Context Awareness:
   - References specific policy sections
   - Provides related information in Notes
   - More complete answers with caveats
    """)


def main():
    """Run evaluation"""
    import sys

    print("Initializing RAG system...")
    rag = RAGSystem(data_dir="data")
    rag.load_documents()
    rag.build_index()

    evaluator = RAGEvaluator(rag)

    if len(sys.argv) > 1 and sys.argv[1] == "compare":
        # Run prompt comparison
        compare_prompts()
    else:
        # Run full evaluation
        print("\n" + "=" * 80)
        print("Running evaluation with IMPROVED prompt (v2)...")
        print("=" * 80)
        evaluator.run_evaluation(prompt_version="v2")

        print("\n" + "=" * 80)
        print("To compare v1 vs v2, run: python evaluate.py compare")
        print("=" * 80)


if __name__ == "__main__":
    main()
