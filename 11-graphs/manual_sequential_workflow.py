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

summarizer_agent = Agent(
    name="summarizer_agent",
    model=model,
    system_prompt="Summarize the most important facts in the provided material in one English sentence. Return only the summary.",
    callback_handler=None,
)

french_translator_agent = Agent(
    name="french_translator_agent",
    model=model,
    system_prompt="Translate the provided English sentence into French. Return only the translation.",
    callback_handler=None,
)

swedish_translator_agent = Agent(
    name="swedish_translator_agent",
    model=model,
    system_prompt="Translate the provided English sentence into Swedish. Return only the translation.",
    callback_handler=None,
)

report_writer_agent = Agent(
    name="report_writer_agent",
    model=model,
    system_prompt="Combine the three provided sentences into exactly three lines: English first, French second and Swedish third. Do not modify the sentences or add explanations.",
    callback_handler=None,
)


# ---------------------------------------------------------
# 4. SEQUENTIAL WORKFLOW
# ---------------------------------------------------------


def sequential_orchestrator(topic: str) -> str:
    """Executes specialized agents sequentially and returns a multilingual report."""

    print(f"\n[WORKFLOW] Starting sequential workflow for: {topic}")

    task = f"""
    Topic: {topic}

    Reference material:
    {REFERENCE_MATERIAL}
    """

    # Step 1: Produce an English summary.
    english_summary = summarizer_agent.__call__(
        task,
        limits={"turns": 1},
    )
    print("\n[WORKFLOW] English summary:")
    print(english_summary)

    # Step 2: Translate the English summary into French.
    french_translation = french_translator_agent.__call__(
        str(english_summary),
        limits={"turns": 1},
    )
    print("\n[WORKFLOW] French translation:")
    print(french_translation)

    # Step 3: Independently translate the English summary into Swedish.
    swedish_translation = swedish_translator_agent.__call__(
        str(english_summary),
        limits={"turns": 1},
    )
    print("\n[WORKFLOW] Swedish translation:")
    print(swedish_translation)

    # Step 4: Combine all three language versions.
    final_report = report_writer_agent.__call__(
        f"English:\n{english_summary}\nFrench:\n{french_translation}\nSwedish:\n{swedish_translation}",
        limits={"turns": 1},
    )

    # Inspect execution metrics for each participating agent.
    for agent_name, result in [
        ("RESEARCHER", english_summary),
        ("FRENCH_TRANSLATOR", french_translation),
        ("SWEDISH_TRANSLATOR", swedish_translation),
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

    print("\n[WORKFLOW] Final multilingual report:")
    print(result)


if __name__ == "__main__":
    main()
