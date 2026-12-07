"""Demonstrate manual sequential multi-agent orchestration."""

from strands import Agent
from strands.models import BedrockModel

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
# 4. SEQUENTIAL WORKFLOW
# ---------------------------------------------------------


def sequential_orchestrator(topic: str) -> str:
    """Orchestrates specialized agents sequentially and returns a synthesized report."""

    task = f"""
    Topic: {topic}

    Reference material:
    {REFERENCE_MATERIAL}
    """

    # Step 1: Extract research findings.
    research_results = researcher_agent.__call__(
        task,
        limits={"turns": 1},
    )

    # Step 2: Analyze research findings.
    analysis = analyst_agent.__call__(
        task,
        limits={"turns": 1},
    )
    # Step 3: Summarize the same research findings independently.
    summary = summarizer_agent.__call__(
        f"{task}\nResearch findings:\n{research_results}",
        limits={"turns": 1},
    )

    # Step 4: Combine both upstream results.
    final_report = report_writer_agent.__call__(
        f"{task}\nAnalysis:\n{analysis}\nSummary:\n{summary}",
        limits={"turns": 1},
    )

    # Inspect execution metrics for each participating agent.
    for agent_name, result in [
        ("RESEARCHER", research_results),
        ("ANALYST", analysis),
        ("SUMMARIZER", summary),
        ("REPORT_WRITER", final_report),
    ]:
        print(f"\n[{agent_name}] Stop reason: {result.stop_reason}")
        print(f"[{agent_name}] Usage: {result.metrics.accumulated_usage}")

    return str(final_report)


# ---------------------------------------------------------
# 5. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    result = sequential_orchestrator("AI agent deployment in production")

    print("\n[WORKFLOW] Final report:")
    print(result)


if __name__ == "__main__":
    main()
