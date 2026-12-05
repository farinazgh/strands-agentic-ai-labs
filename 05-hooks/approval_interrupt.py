"""
builds an interactive command-line AI file manager
It lets an AI agent list, read, write, and delete files inside a restricted local folder,
while requiring human-in-the-loop approval before any file is deleted.
"""

from pathlib import Path

from strands import Agent, tool
from strands.models import BedrockModel
from strands.hooks import BeforeToolCallEvent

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
# 2. CUSTOM TOOLS
# ---------------------------------------------------------

SANDBOX = Path(__file__).resolve().parent / "sandbox"


def resolve_path(path: str) -> Path:
    """Restrict filesystem access to the sandbox directory.
    Path restriction (resolve_path):
    Creates a sandbox/ directory next to the script and verifies that every requested path resolves inside it.
    If the agent tries to access a path outside sandbox/ (e.g., via ../), it raises a ValueError.
    """

    resolved = (SANDBOX / path).resolve()

    if not resolved.is_relative_to(SANDBOX):
        raise ValueError("Access outside the sandbox is prohibited.")

    return resolved


@tool
def list_files(directory: str) -> str:
    """List files in a directory relative to the sandbox."""

    try:
        entries = list(resolve_path(directory).iterdir())

        if not entries:
            return f"{directory} is empty"

        return "\n".join(entry.name for entry in entries)

    except (OSError, ValueError) as error:
        return str(error)


@tool
def read_file(path: str) -> str:
    """Read a file relative to the sandbox."""

    try:
        return resolve_path(path).read_text(encoding="utf-8")

    except (OSError, ValueError) as error:
        return str(error)


@tool
def write_file(path: str, content: str) -> str:
    """Create or overwrite a file relative to the sandbox."""

    try:
        target = resolve_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

        return f"Wrote {len(content)} characters to {path}"

    except (OSError, ValueError) as error:
        return str(error)


@tool
def delete_file(path: str) -> str:
    """Delete a file relative to the sandbox."""

    try:
        resolve_path(path).unlink()

        return f"Deleted {path}"

    except (OSError, ValueError) as error:
        return str(error)


# ---------------------------------------------------------
# 3. TOOL EXECUTION HOOKS
# ---------------------------------------------------------


def check_delete_approval(event: BeforeToolCallEvent) -> None:
    """Interrupt delete operations and evaluate human approval.
    Pre-Execution Approval Hook (check_delete_approval)
    Runs automatically before any tool call via BeforeToolCallEvent.
    Ignores all tools except delete_file.
    Validates the target path with resolve_path() first; if the path is invalid, it cancels the tool call immediately (event.cancel_tool).
    Calls event.interrupt("delete-approval", reason={"path": path}) to pause agent execution and wait for human input.
    Once resumed, it checks the human's response.
    Any input other than "y" (case-insensitive) cancels the deletion by setting event.cancel_tool = "User denied file deletion".
    """

    name = event.tool_use["name"]

    if name != "delete_file":
        return

    print(f"Checking tool call: {name}")

    path = event.tool_use["input"]["path"]

    try:
        resolve_path(path)
    except ValueError as error:
        event.cancel_tool = str(error)
        return

    # Suspend execution until a human response is received.
    # On resumption, interrupt() returns the supplied response.
    approval = event.interrupt(
        "delete-approval",
        reason={"path": path},
    )

    if approval.strip().lower() != "y":
        event.cancel_tool = "User denied file deletion"


# ---------------------------------------------------------
# 4. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Run an interactive file manager with human approval."""

    SANDBOX.mkdir(parents=True, exist_ok=True)

    agent = Agent(
        model=model,
        tools=[list_files, read_file, write_file, delete_file],
    )

    # Register the approval callback before tool execution.
    agent.hooks.add_callback(BeforeToolCallEvent, check_delete_approval)

    print("File Manager Agent with human approval (type 'quit' to exit)")
    print("-" * 50)

    while True:
        user_input = input("\nYou: ").strip()

        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        print()
        result = agent.__call__(user_input)
        # Resolve pending interrupts before accepting a new request.
        while result.stop_reason == "interrupt":

            responses = []

            for interrupt in result.interrupts:
                approval = input(f"\nDelete '{interrupt.reason['path']}'? (y/N): ")

                # Associate each human decision with its interrupt ID.
                responses.append(
                    {
                        "interruptResponse": {
                            "interruptId": interrupt.id,
                            "response": approval,
                        }
                    }
                )

            # Resume the interrupted agent execution.
            result = agent.__call__(responses)


if __name__ == "__main__":
    main()
