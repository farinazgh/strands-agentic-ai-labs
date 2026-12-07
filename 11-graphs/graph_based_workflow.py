"""Demonstrate graph-based multi-agent orchestration."""

from strands import Agent
from strands.models import BedrockModel
from strands.multiagent import GraphBuilder
from strands.multiagent.base import Status
from strands.multiagent.graph import GraphState

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=1024,
)


# ---------------------------------------------------------
# 2. REFERENCE MATERIAL
# ---------------------------------------------------------

REFERENCE_MATERIAL = """
Production AI agents require observability, security and cost controls.
Specialized agents can perform independent tasks concurrently.
Deterministic workflows provide explicit control over execution order.
Each agent can maintain its own conversation context.
"""


# ---------------------------------------------------------
# 3. SPECIALIZED AGENTS
# ---------------------------------------------------------

summarizer_agent = Agent(
    name="summarizer_agent",
    model=model,
    system_prompt="Summarize the most important facts in the provided material in one English sentence. Return only the summary.",
    callback_handler=None,
)

french_translator_agent = Agent(
    name="french_translator_agent",
    model=model,
    system_prompt="Translate only the English sentence produced by the summarizer into French. Return only the translation.",
    callback_handler=None,
)

swedish_translator_agent = Agent(
    name="swedish_translator_agent",
    model=model,
    system_prompt="Translate only the English sentence produced by the summarizer into Swedish. Return only the translation.",
    callback_handler=None,
)

report_writer_agent = Agent(
    name="report_writer_agent",
    model=model,
    system_prompt="Combine the English summary and the French and Swedish translations into exactly three lines: English first, French second and Swedish third. Do not modify the sentences or add explanations.",
    callback_handler=None,
)


# ---------------------------------------------------------
# 4. GRAPH WORKFLOW
# ---------------------------------------------------------


def report_dependencies_complete(state: GraphState) -> bool:
    """Check whether all three language versions are ready."""

    return all(
        node_id in state.results and state.results[node_id].status == Status.COMPLETED
        for node_id in ["summarize", "french", "swedish"]
    )


def graph_orchestrator(topic: str) -> str:
    """Executes the agent graph and returns a multilingual report."""

    task = f"""
    Topic: {topic}

    Reference material:
    {REFERENCE_MATERIAL}
    """

    builder = GraphBuilder()

    # Register agents as graph nodes.
    builder.add_node(summarizer_agent, "summarize")
    builder.add_node(french_translator_agent, "french")
    builder.add_node(swedish_translator_agent, "swedish")
    builder.add_node(report_writer_agent, "report")

    # Both translators receive the same English summary
    # and execute concurrently.
    builder.add_edge("summarize", "french")
    builder.add_edge("summarize", "swedish")

    # Pass all three language versions to the report writer.
    # Wait until all three upstream agents have completed.
    builder.add_edge(
        "summarize",
        "report",
        condition=report_dependencies_complete,
    )

    builder.add_edge(
        "french",
        "report",
        condition=report_dependencies_complete,
    )

    builder.add_edge(
        "swedish",
        "report",
        condition=report_dependencies_complete,
    )

    builder.set_entry_point("summarize")

    # Limit graph execution and prevent uncontrolled node revisits.
    builder.set_max_node_executions(4)
    builder.set_execution_timeout(120)
    builder.set_node_timeout(60)

    graph = builder.build()

    # The SDK manages execution order and data propagation.
    graph_result = graph(task)

    print(f"\n[GRAPH] Status: {graph_result.status}")
    print(
        f"[GRAPH] Execution order: "
        f"{[node.node_id for node in graph_result.execution_order]}"
    )
    print(f"[GRAPH] Execution time: {graph_result.execution_time} ms")
    print(f"[GRAPH] Usage: {graph_result.accumulated_usage}")

    if graph_result.status != Status.COMPLETED:
        raise RuntimeError(f"Graph execution failed: {graph_result.status}")

    if "report" not in graph_result.results:
        raise RuntimeError("The report writer did not execute.")

    # Collect agent outputs, stop reasons and token usage
    # for observability and cost monitoring.
    for agent_name, node_id in [
        ("SUMMARIZER", "summarize"),
        ("FRENCH_TRANSLATOR", "french"),
        ("SWEDISH_TRANSLATOR", "swedish"),
        ("REPORT_WRITER", "report"),
    ]:
        result = graph_result.results[node_id].result

        print(f"\n[{agent_name}] Output: {result}")
        print(f"[{agent_name}] Stop reason: {result.stop_reason}")
        print(f"[{agent_name}] Usage: {result.metrics.accumulated_usage}")

    return str(graph_result.results["report"].result)


# ---------------------------------------------------------
# 5. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    result = graph_orchestrator("AI agent deployment in production")

    print("\n[WORKFLOW] Final multilingual report:")
    print(result)


if __name__ == "__main__":
    main()
