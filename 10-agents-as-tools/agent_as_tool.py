"""Demonstrate hierarchical multi-agent composition using agents as tools.
Delegation allows an orchestrator agent to invoke a specialist agent as a tool.
            Writer (Orchestrator)
              |              ↑
              | Delegate     | Return result
              ↓              |
            Research Assistant
Writer retains control of the overall task.
Researcher executes a delegated subtask.
Researcher returns its findings.
Writer synthesizes the final response.
"""

from strands import Agent, ToolContext, tool
from strands.models import BedrockModel
from strands.tools.executors import SequentialToolExecutor

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

# Use inexpensive models for both agents.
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
# 2. RESEARCH ASSISTANT TOOL as A SPECIALIST AGENT and Delegation
# ---------------------------------------------------------


@tool(context=True)
async def research_assistant(query: str, tool_context: ToolContext) -> str:
    """Research a topic using supplied reference material.

    Args:
        query: The research question.
    """
    print("[SPECIALIST] Research agent invocation started delegation.")
    # Create a research specialist agent to handle the query.
    research_agent = Agent(
        name="researcher",
        model=specialist_model,
        system_prompt=(
            "You are a research specialist. "
            "Extract relevant facts from the supplied reference material. "
            "Return concise factual findings."
        ),
        callback_handler=None,
    )

    # Share the orchestrator's invocation budget with the specialist.
    response = await research_agent.invoke_async(
        query,
        invocation_context=tool_context.invocation_context,
        limits={"turns": 1},
    )

    print("[SPECIALIST] Stop reason:", response.stop_reason)
    print("[SPECIALIST] Usage:", response.metrics.accumulated_usage)

    # Return the specialist's findings as an ordinary tool result.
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
            "You are a technical writer. "
            "Use the research_assistant tool once to extract facts "
            "from the supplied reference material. "
            "Write a concise three-sentence summary."
        ),
        tools=[research_assistant],
        tool_executor=SequentialToolExecutor(),
        callback_handler=None,
    )

    prompt = """
    Summarize the following reference material using the research assistant.

    Reference material:
    Strands Agents is an open-source SDK for building AI agents.
    It supports tool calling, lifecycle hooks and streaming.
    Agents can delegate tasks to specialized agents.
    """

    # Bound model execution across the orchestrator and specialist.
    result = writer(
        prompt,
        limits={
            "turns": 3,
            "total_tokens": 4000,
        },
    )

    print("\n[ORCHESTRATOR] Final response:")
    print(result)

    print("\n[ORCHESTRATOR] Stop reason:", result.stop_reason)
    print("[ORCHESTRATOR] Usage:", result.metrics.accumulated_usage)


if __name__ == "__main__":
    main()
