import logging

from strands import tool
from strands.tools.executors import SequentialToolExecutor

from common import run_agent

# False: deterministic Python execution (free).
# True: Strands agent execution (billable).

RUN_AGENT = True
DEBUG_ENABLED = True


# ---------------------------------------------------------
# 1. LOGGING CONFIGURATION
# ---------------------------------------------------------

if DEBUG_ENABLED:

    # Enable detailed Strands SDK logs.
    logging.getLogger("strands").setLevel(logging.DEBUG)

    # Configure console logging without enabling DEBUG
    # for other libraries, such as Botocore.
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s | %(name)s | %(message)s",
    )


# ---------------------------------------------------------
# 1. FUNCTION DEFINITIONS
# ---------------------------------------------------------


def step_one() -> str:
    """Simulate creating a file without modifying the filesystem."""
    return "Step one complete — file created (simulated)."


def step_two() -> str:
    """Simulate processing the file without modifying the filesystem."""
    return "Step two complete — file processed (simulated)."


# ---------------------------------------------------------
# 2. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Demonstrate deterministic or agent-driven sequential execution."""

    # Python controls the execution order without model inference.
    if not RUN_AGENT:
        print(step_one())
        print(step_two())
        return

    # Wrap existing Python functions as Strands tools without
    # modifying their original definitions with @tool.
    tools = [tool(step_one), tool(step_two)]

    # Execute requested tool calls sequentially rather than concurrently.
    tool_executor = SequentialToolExecutor()

    # Delegate tool selection to the model.
    # Shared execution and cost controls are defined in common.py.
    run_agent(
        prompt="Call step_one then step_two once each. Summarize the result.",
        tools=tools,
        system_prompt="Demonstrate sequential tool execution.",
        tool_executor=tool_executor,
    )


if __name__ == "__main__":
    main()
