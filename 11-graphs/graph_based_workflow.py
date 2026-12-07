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

researcher_agent = Agent(
    name="researcher_agent",
    model=model,
    system_prompt="Extract key facts from the supplied reference material.",
    callback_handler=None,
)

analyst_agent = Agent(
    name="analyst_agent",
    model=model,
    system_prompt="Identify the implications of the research findings.",
    callback_handler=None,
)

summarizer_agent = Agent(
    name="summarizer_agent",
    model=model,
    system_prompt="Summarize the research findings in three bullet points.",
    callback_handler=None,
)

report_writer_agent = Agent(
    name="report_writer_agent",
    model=model,
    system_prompt="Synthesize the analysis and summary into a concise report.",
    callback_handler=None,
)


# ---------------------------------------------------------
# 4. GRAPH WORKFLOW
# ---------------------------------------------------------


def report_dependencies_complete(state: GraphState) -> bool:
    """Check whether both upstream agents have completed."""

    return all(
        node_id in state.results and state.results[node_id].status == Status.COMPLETED
        for node_id in ["analysis", "summarize"]
    )


def graph_orchestrator(topic: str) -> str:
    """Executes the agent graph and returns the synthesized report."""

    task = f"""
    Topic: {topic}

    Reference material:
    {REFERENCE_MATERIAL}
    """
    builder = GraphBuilder()

    # Register agents as graph nodes.
    builder.add_node(researcher_agent, "research")
    builder.add_node(analyst_agent, "analysis")
    builder.add_node(summarizer_agent, "summarize")
    builder.add_node(report_writer_agent, "report")

    # Define execution and data dependencies.
    builder.add_edge("research", "analysis")
    builder.add_edge("research", "summarize")

    # Wait for both upstream agents before generating the report.
    builder.add_edge(
        "analysis",
        "report",
        condition=report_dependencies_complete,
    )

    builder.add_edge(
        "summarize",
        "report",
        condition=report_dependencies_complete,
    )

    builder.set_entry_point("research")

    # Limit graph execution and prevent uncontrolled node revisits.
    builder.set_max_node_executions(4)
    builder.set_execution_timeout(120)
    builder.set_node_timeout(60)

    graph = builder.build()

    # The SDK manages execution order and context propagation.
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

    # Collect execution status and token usage from each agent
    # for observability and cost monitoring.
    for agent_name, node_id in [
        ("RESEARCHER", "research"),
        ("ANALYST", "analysis"),
        ("SUMMARIZER", "summarize"),
        ("REPORT_WRITER", "report"),
    ]:
        result = graph_result.results[node_id].result

        print(f"\n[{agent_name}] Stop reason: {result.stop_reason}")
        print(f"[{agent_name}] Usage: {result.metrics.accumulated_usage}")

    return str(graph_result.results["report"].result)


# ---------------------------------------------------------
# 5. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    result = graph_orchestrator("AI agent deployment in production")

    print("\n[WORKFLOW] Final report:")
    print(result)


if __name__ == "__main__":
    main()
