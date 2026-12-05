"""Demonstrate hierarchical multi-agent delegation."""

from strands import Agent, tool
from strands.models import BedrockModel
from strands.tools.executors import SequentialToolExecutor

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

orchestrator_model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=256,
)

specialist_model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=256,
)


# ---------------------------------------------------------
# 2. RESEARCH SPECIALIST AS A TOOL
# ---------------------------------------------------------

calls_count = 0


@tool
def research_assistant(query: str) -> str:
    """Ask a research specialist a factual question."""

    global calls_count

    # Allow only one specialist invocation in this experiment.
    if calls_count >= 1:
        return "Research budget exhausted."

    calls_count += 1

    print("\n[TOOL] Research assistant invoked.")
    print(f"[TOOL] Query: {query}")

    research_agent = Agent(
        name="researcher",
        model=specialist_model,
        system_prompt="Answer factual questions in one sentence.",
        callback_handler=None,
    )

    print("[SPECIALIST] Research agent invocation started.")

    response = research_agent(query)

    print("[SPECIALIST] Response:", response)
    print("[SPECIALIST] Stop reason:", response.stop_reason)
    print("[SPECIALIST] Usage:", response.metrics.accumulated_usage)

    return str(response)


# ---------------------------------------------------------
# 3. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Run a writer agent that delegates research to a specialist."""

    writer = Agent(
        name="writer",
        model=orchestrator_model,
        system_prompt=(
            "You are a writer. "
            "Call research_assistant once and summarize its answer."
        ),
        tools=[research_assistant],
        tool_executor=SequentialToolExecutor(),
        callback_handler=None,
    )

    result = writer(
        "Use research_assistant to find the capital of Sweden.",
        limits={"turns": 2},
    )

    print("\n[ORCHESTRATOR] Final response:")
    print(result)

    print("\n[ORCHESTRATOR] Stop reason:", result.stop_reason)
    print("[ORCHESTRATOR] Usage:", result.metrics.accumulated_usage)


if __name__ == "__main__":
    main()
