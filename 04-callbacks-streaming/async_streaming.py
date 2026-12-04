"""Demonstrate asynchronous consumption of agent events."""

import asyncio

from strands import Agent, tool
from strands.models import BedrockModel

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

# Use an inexpensive model for educational experiments.
model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=512,
)


# ---------------------------------------------------------
# 2. CUSTOM TOOL
# ---------------------------------------------------------


@tool
def calculator(a: float, b: float, operation: str = "add") -> str:
    """Perform a mathematical operation on two numbers."""
    print(f"Calculator called with a={a}, b={b}, operation={operation}")
    if operation == "add":
        result = a + b
    elif operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result = a * b
    elif operation == "divide":
        result = a / b if b != 0 else "Error: division by zero"
    elif operation == "power":
        result = a**b
    else:
        result = f"Unknown operation: {operation}"

    return str(result)


# ---------------------------------------------------------
# 3. ASYNCHRONOUS STREAMING
# ---------------------------------------------------------


async def demo_async_streaming() -> None:
    """Consume and process agent events asynchronously."""

    print("\n" + "=" * 60)
    print("ASYNCHRONOUS STREAMING")
    print("=" * 60)

    # Disable callbacks to avoid duplicate output.
    # The application consumes events through an async iterator.
    agent = Agent(
        model=model,
        tools=[calculator],
        callback_handler=None,
    )

    last_tool_printed = None

    # Execute the agent and consume events as they become available.
    # Await new events without blocking the asyncio event loop.
    async for event in agent.stream_async("What is 256 + 256?"):

        # Display incremental text chunks.
        if "data" in event:
            print(event["data"], end="", flush=True)

        # Display tool selection events.
        elif "current_tool_use" in event and event["current_tool_use"].get("name"):
            tool_name = event["current_tool_use"]["name"]

            # Suppress consecutive announcements of the same tool.
            if tool_name != last_tool_printed:
                last_tool_printed = tool_name
                print(f"\n🔧 [{tool_name}]", end=" ", flush=True)

        # Detect completion of the agent invocation.
        elif "result" in event:
            print("\n✅ Stream complete")


# ---------------------------------------------------------
# 4. MAIN FUNCTION
# ---------------------------------------------------------


async def main() -> None:
    """Execute the asynchronous streaming demonstration."""

    await demo_async_streaming()


if __name__ == "__main__":

    # Create, run and close the asyncio event loop.
    asyncio.run(main())
