"""Demonstrate three approaches to handling agent output."""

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
# 3. DEFAULT CALLBACK HANDLER
# ---------------------------------------------------------


def demo_default_callback() -> None:
    """Display incremental text chunks as they arrive."""

    print("\n" + "=" * 60)
    print("DEFAULT STREAMING")
    print("=" * 60)

    agent = Agent(
        model=model,
        tools=[calculator],
    )

    agent("What is 1024 * 768?")


# ---------------------------------------------------------
# 4. CUSTOM CALLBACK HANDLER
# ---------------------------------------------------------


def buffered_handler(**kwargs) -> None:
    """Display complete assistant messages instead of text chunks."""

    if "message" in kwargs and kwargs["message"].get("role") == "assistant":
        content = kwargs["message"].get("content", [])

        for block in content:
            if "text" in block:
                print(block["text"])


def demo_custom_callback() -> None:
    """Delegate event handling to an application-defined callback."""

    print("\n" + "=" * 60)
    print("CUSTOM CALLBACK - BUFFERED OUTPUT")
    print("=" * 60)

    agent = Agent(
        model=model,
        tools=[calculator],
        callback_handler=buffered_handler,
    )

    agent("What is 2 to the power of 16, minus 1?")


# ---------------------------------------------------------
# 5. DISABLED CALLBACK HANDLER
# ---------------------------------------------------------


def demo_silent_mode() -> None:
    """Wait for agent completion and capture the final result."""

    print("\n" + "=" * 60)
    print("SILENT MODE")
    print("=" * 60)

    agent = Agent(
        model=model,
        tools=[calculator],
        callback_handler=None,
    )

    result = agent("What is 42 * 42?")

    print(f"Captured result: {result}")


# ---------------------------------------------------------
# 6. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Demonstrate the three callback modes sequentially."""

    # demo_default_callback()
    demo_custom_callback()
    # demo_silent_mode()


if __name__ == "__main__":
    main()
