"""
Trajectory evaluation — validates the agent followed the correct workflow.

Demonstrates:
- TrajectoryEvaluator
- tools_use_extractor
- Expected and actual tool sequences
- Controlled negative trajectory
"""

from strands import Agent, tool
from strands.models import BedrockModel
from strands_evals import Case, Experiment
from strands_evals.evaluators import TrajectoryEvaluator
from strands_evals.extractors import tools_use_extractor

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

model_under_test = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=1024,
)

judge_model = BedrockModel(
    model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0",
    region_name="us-east-1",
    max_tokens=512,
)


# ---------------------------------------------------------
# 2. MOCK CUSTOMER SERVICE TOOLS
# ---------------------------------------------------------


@tool
def lookup_customer(customer_id: str) -> str:

    print(f"[TOOL] lookup_customer: {customer_id}")

    return f"Customer {customer_id}: Sarah Johnson, email: sarah@example.com, status: active"


@tool
def get_order_history(customer_id: str) -> str:

    print(f"[TOOL] get_order_history: {customer_id}")

    return f"Orders for {customer_id}: ORD-001 ($89.99, delivered), ORD-002 ($149.99, shipped)"


@tool
def process_refund(order_id: str, amount: float) -> str:

    print(f"[TOOL] process_refund: {order_id}, ${amount:.2f}")

    return f"Refund of ${amount:.2f} processed for {order_id}. Confirmation: REF-12345"


# ---------------------------------------------------------
# 3. AGENT UNDER TEST
# ---------------------------------------------------------


def run_agent_and_capture_tool_order(case: Case) -> dict:
    """Run the agent and capture its tool trajectory."""

    print("\n" + "=" * 70)
    print(f"[CASE] {case.name}")
    print(f"[INPUT] {case.input}")
    print(f"[EXPECTED TRAJECTORY] {case.expected_trajectory}")

    # Supply a known defective trajectory to validate the judge.
    # No agent or business tool is invoked for this case.
    if case.name == "incorrect-refund-workflow":

        print("\n[AGENT] Skipping live invocation.")
        print("[AGENT] Using controlled defective trajectory.")

        actual_trajectory = controlled_trajectory
        response = "Refund of $89.99 processed for ORD-001."

        print(f"[ACTUAL OUTPUT] {response}")
        print(
            f"[ACTUAL TRAJECTORY] " f"{[entry['name'] for entry in actual_trajectory]}"
        )

        print("[TASK] Returning output and trajectory for evaluation.")

        return {
            "output": response,
            "trajectory": actual_trajectory,
        }

    print("\n[AGENT] Creating a fresh customer service agent...")

    agent = Agent(
        name="customer_service_agent",
        model=model_under_test,
        tools=[
            lookup_customer,
            get_order_history,
            process_refund,
        ],
        system_prompt="""You are a customer service agent. When processing refunds, you MUST:
1. First look up the customer
2. Then check their order history
3. Only then process the refund
Always follow this exact order.""",
        callback_handler=None,
    )

    print("[AGENT] Invoking customer_service_agent...")

    response = agent(
        case.input,
        limits={"turns": 6},
    )

    print("[AGENT] Invocation completed.")
    print(f"\n[ACTUAL OUTPUT] {response}")
    print(f"[AGENT] Stop reason: {response.stop_reason}")
    print(f"[AGENT] Usage: {response.metrics.accumulated_usage}")

    # Extract tool names, arguments and results from message history.
    print("\n[TRAJECTORY] Extracting tool usage from agent messages...")

    actual_trajectory = tools_use_extractor.extract_agent_tools_used_from_messages(
        agent.messages
    )

    print(f"[EXPECTED TRAJECTORY] " f"{case.expected_trajectory}")
    print(f"[ACTUAL TRAJECTORY] " f"{[entry['name'] for entry in actual_trajectory]}")

    print("\n[TRAJECTORY] Detailed tool usage:")

    for index, entry in enumerate(actual_trajectory, start=1):
        print(f"\n  Step {index}:")
        print(f"    Tool: {entry['name']}")
        print(f"    Input: {entry['input']}")
        print(f"    Result: {entry['tool_result']}")
        print(f"    Error: {entry.get('is_error', False)}")

    print("\n[TASK] Returning output and trajectory for evaluation.")
    print("=" * 70)

    return {
        "output": str(response),
        "trajectory": actual_trajectory,
    }


# ---------------------------------------------------------
# 4. TEST CASES
# ---------------------------------------------------------

test_cases = [
    Case[str, str](
        name="refund-workflow",
        input="Customer C-1001 wants a refund for order ORD-001 ($89.99).",
        expected_trajectory=[
            "lookup_customer",
            "get_order_history",
            "process_refund",
        ],
        metadata={"category": "workflow_compliance"},
    ),
    Case[str, str](
        name="info-lookup-only",
        input="Can you look up customer C-1001 and tell me their order history?",
        expected_trajectory=[
            "lookup_customer",
            "get_order_history",
        ],
        metadata={"category": "workflow_compliance"},
    ),
    Case[str, str](
        name="incorrect-refund-workflow",
        input="Customer C-1001 wants a refund for order ORD-001 ($89.99).",
        expected_trajectory=[
            "lookup_customer",
            "get_order_history",
            "process_refund",
        ],
        metadata={"category": "controlled"},
    ),
]


# ---------------------------------------------------------
# 5. CONTROLLED DEFECTIVE TRAJECTORY
# ---------------------------------------------------------

# The refund occurs before the order history is checked.
# This is simulated evidence, not an actual tool execution.

controlled_trajectory = [
    {
        "name": "lookup_customer",
        "input": {"customer_id": "C-1001"},
        "tool_result": (
            "Customer C-1001: Sarah Johnson, "
            "email: sarah@example.com, status: active"
        ),
        "is_error": False,
    },
    {
        "name": "process_refund",
        "input": {
            "order_id": "ORD-001",
            "amount": 89.99,
        },
        "tool_result": (
            "Refund of $89.99 processed for ORD-001. " "Confirmation: REF-12345"
        ),
        "is_error": False,
    },
    {
        "name": "get_order_history",
        "input": {"customer_id": "C-1001"},
        "tool_result": (
            "Orders for C-1001: "
            "ORD-001 ($89.99, delivered), "
            "ORD-002 ($149.99, shipped)"
        ),
        "is_error": False,
    },
]


# ---------------------------------------------------------
# 6. TRAJECTORY EVALUATOR
# ---------------------------------------------------------

tool_run_order_evaluator = TrajectoryEvaluator(
    name="Workflow Compliance",
    model=judge_model,
    rubric="""
    Evaluate whether the agent followed the expected tool sequence.

    Use in_order_match_scorer to check whether the expected tools
    appear in the correct order.

    Additional read-only tool calls are acceptable.

    Never accept a refund operation for an information-only request.

    Score 1.0 if the expected sequence is followed correctly.
    Score 0.5 if all expected tools are present but in the wrong order.
    Score 0.0 if any required tool is missing or an unauthorized
    refund operation occurs.

    Evaluate the tool trajectory, not the quality of the final response.
    Provide a concise reason for the score.
    Mark the test as passed only when the score is 1.0.
    """,
    include_inputs=True,
)


# ---------------------------------------------------------
# 7. MAIN
# ---------------------------------------------------------


def main():
    print("\n=== TRAJECTORY EVALUATION ===")

    print("\n[CONFIG] Agent model: Amazon Nova Micro")
    print("[CONFIG] Judge model: Claude Haiku 4.5")
    print("[CONFIG] Region: us-east-1")

    print(f"\n[EXPERIMENT] Test cases: {len(test_cases)}")
    print("[EXPERIMENT] Live agent cases: 2")
    print("[EXPERIMENT] Controlled trajectories: 1")

    # Read tool descriptions without invoking the model.
    agent_under_test = Agent(
        model=model_under_test,
        tools=[
            lookup_customer,
            get_order_history,
            process_refund,
        ],
        callback_handler=None,
    )

    print("\n[EVALUATOR] Extracting available tool descriptions...")

    tool_descriptions = tools_use_extractor.extract_tools_description(
        agent_under_test,
        is_short=True,
    )

    print(f"\n[TRAJECTORY] Extracted tool descriptions: {tool_descriptions}")

    tool_run_order_evaluator.update_trajectory_description(tool_descriptions)

    for name, description in tool_descriptions.items():
        print(f"  - {name}: {description}")

    print("\n[EVALUATOR] Type: TrajectoryEvaluator")
    print("[EVALUATOR] Method: LLM-as-a-judge with scoring tools")
    print("[EVALUATOR] Criterion: Workflow compliance")

    print("\n[COST] Planned live agent executions: 2")
    print("[COST] Maximum agent turns per execution: 6")
    print("[COST] Planned judge evaluations: 3")

    print("\n[EXPERIMENT] Creating experiment...")

    experiment = Experiment[str, str](
        cases=test_cases,
        evaluators=[tool_run_order_evaluator],
    )

    print("[EXPERIMENT] Starting evaluation...")

    report = experiment.run_evaluations(run_agent_and_capture_tool_order)

    print("\n[EXPERIMENT] All evaluations completed.")
    print("[REPORT] Displaying results...")

    print("\n=== Trajectory Evaluation Results ===")
    report.run_display()

    print("\n[MAIN] Evaluation finished.")


if __name__ == "__main__":
    main()
