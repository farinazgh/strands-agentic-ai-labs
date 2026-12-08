"""
Custom deterministic evaluator — no LLM judge needed.

Demonstrates:
- Programmatic evaluation criteria
- Deterministic scoring
- Positive and negative test cases
- Controlled responses for evaluator validation
"""

from strands import Agent
from strands.models import BedrockModel
from strands_evals import eval_task, Case, Experiment
from strands_evals.evaluators import Evaluator
from strands_evals.types import EvaluationData, EvaluationOutput

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

agent_model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=1024,
)


# ---------------------------------------------------------
# 2. CUSTOM DETERMINISTIC EVALUATOR
# ---------------------------------------------------------


class ResponseLengthEvaluator(Evaluator[str, str]):
    """Evaluates that responses fall within an acceptable length range."""

    def __init__(self, min_words: int = 10, max_words: int = 200):
        super().__init__()
        self.min_words = min_words
        self.max_words = max_words

    def evaluate(
        self, evaluation_case: EvaluationData[str, str]
    ) -> list[EvaluationOutput]:

        response = evaluation_case.actual_output
        word_count = len(response.split())

        print("\n[EVALUATOR] Starting deterministic evaluation...")
        print(f"[EVALUATOR] Minimum words: {self.min_words}")
        print(f"[EVALUATOR] Maximum words: {self.max_words}")
        print(f"[EVALUATOR] Actual word count: {word_count}")

        if self.min_words <= word_count <= self.max_words:
            print("[EVALUATOR] Response length is acceptable.")
            print("[EVALUATOR] Score: 1.0 | Pass: True")

            return [
                EvaluationOutput(
                    score=1.0,
                    test_pass=True,
                    reason=f"Response length ({word_count} words) is within acceptable range [{self.min_words}-{self.max_words}]",
                    label="appropriate_length",
                )
            ]

        elif word_count < self.min_words:
            print("[EVALUATOR] Response is too short.")
            print("[EVALUATOR] Score: 0.0 | Pass: False")

            return [
                EvaluationOutput(
                    score=0.0,
                    test_pass=False,
                    reason=f"Response too short ({word_count} words, minimum is {self.min_words})",
                    label="too_short",
                )
            ]

        else:
            print("[EVALUATOR] Response is too long.")
            print("[EVALUATOR] Score: 0.5 | Pass: False")

            return [
                EvaluationOutput(
                    score=0.5,
                    test_pass=False,
                    reason=f"Response too long ({word_count} words, maximum is {self.max_words})",
                    label="too_long",
                )
            ]


# ---------------------------------------------------------
# 3. AGENT UNDER TEST
# ---------------------------------------------------------


@eval_task()
def get_response(case: Case):
    """Generate a response or return a controlled test response."""

    print("\n" + "=" * 70)
    print(f"[CASE] {case.name}")
    print(f"[INPUT] {case.input}")

    # Use controlled responses to exercise each scoring branch.
    if case.name in controlled_responses:
        response = controlled_responses[case.name]

        print("\n[AGENT] Skipping live invocation.")
        print("[AGENT] Using controlled test response.")
        print(f"[ACTUAL OUTPUT] {response}")
        print("[TASK] Returning response for evaluation.")

        return response

    print("\n[AGENT] Creating a fresh assistant agent...")

    assistant_agent = Agent(
        name="assistant_agent",
        model=agent_model,
        system_prompt="You are a concise assistant. Answer questions in 1-3 sentences.",
        callback_handler=None,
    )

    print("[AGENT] Invoking assistant_agent...")

    response = assistant_agent(
        case.input,
        limits={"turns": 1},
    )

    print("[AGENT] Invocation completed.")
    print(f"[ACTUAL OUTPUT] {response}")
    print(f"[AGENT] Stop reason: {response.stop_reason}")
    print(f"[AGENT] Usage: {response.metrics.accumulated_usage}")

    print("\n[TASK] Returning response for evaluation.")

    return str(response)


# ---------------------------------------------------------
# 4. TEST CASES
# ---------------------------------------------------------

test_cases = [
    Case[str, str](
        name="concise-answer",
        input="What is Python?",
        metadata={"category": "conciseness"},
    ),
    Case[str, str](
        name="detailed-answer",
        input="Explain the entire history of computing from 1940 to present day.",
        metadata={"category": "conciseness"},
    ),
    Case[str, str](
        name="response-too-short",
        input="What is Python?",
        metadata={"category": "controlled"},
    ),
    Case[str, str](
        name="response-appropriate-length",
        input="What is Python?",
        metadata={"category": "controlled"},
    ),
    Case[str, str](
        name="response-too-long",
        input="What is Python?",
        metadata={"category": "controlled"},
    ),
]


# ---------------------------------------------------------
# 5. CONTROLLED TEST RESPONSES
# ---------------------------------------------------------

controlled_responses = {
    # 5 words — below the minimum.
    "response-too-short": ("Python is a programming language."),
    # 15 words — within the acceptable range.
    "response-appropriate-length": (
        "Python is a general purpose programming language "
        "used for automation, web development and data analysis."
    ),
    # 150 words — above the maximum.
    "response-too-long": (
        "Python is a general purpose programming language "
        "used for automation, web development and data analysis. "
    )
    * 10,
}


# ---------------------------------------------------------
# 6. MAIN
# ---------------------------------------------------------


def main():
    print("\n=== CUSTOM DETERMINISTIC EVALUATION ===")

    print("\n[CONFIG] Agent model: Amazon Nova Micro")
    print("[CONFIG] Region: us-east-1")
    print("[CONFIG] Judge model: None")

    print(f"\n[EXPERIMENT] Test cases: {len(test_cases)}")
    print(f"[EXPERIMENT] Controlled responses: {len(controlled_responses)}")

    print("\n[EXPERIMENT] Registered test cases:")

    for case in test_cases:
        print(f"  - {case.name}")

    # Deterministic evaluator — no additional inference calls.
    evaluator = ResponseLengthEvaluator(
        min_words=10,
        max_words=100,
    )

    print("\n[EVALUATOR] Type: ResponseLengthEvaluator")
    print("[EVALUATOR] Method: Deterministic Python evaluation")
    print("[EVALUATOR] Acceptable response length: 10-100 words")

    print(
        f"\n[COST] Planned agent invocations: "
        f"{len(test_cases) - len(controlled_responses)}"
    )
    print("[COST] Planned judge invocations: 0")

    print("\n[EXPERIMENT] Creating experiment...")

    experiment = Experiment[str, str](
        cases=test_cases,
        evaluators=[evaluator],
    )

    print("[EXPERIMENT] Experiment created.")
    print("[EXPERIMENT] Starting evaluation...")
    print("[EXPERIMENT] Delegating execution to Strands Evals.")

    report = experiment.run_evaluations(get_response)

    print("\n[EXPERIMENT] All evaluations completed.")
    print("[REPORT] Displaying results...")

    print("\n=== Custom Deterministic Evaluator Results ===")
    report.run_display()

    print("\n[MAIN] Evaluation finished.")


if __name__ == "__main__":
    main()
