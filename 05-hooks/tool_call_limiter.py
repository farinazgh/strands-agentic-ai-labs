"""Reusable tool execution limiter using agent lifecycle hooks."""

from strands import Agent
from strands.hooks import (
    BeforeInvocationEvent,
    BeforeToolCallEvent,
)


class ToolCallLimiter:
    """Enforce a per-tool call budget per agent invocation."""

    def __init__(self, max_calls: int = 3):
        self.max_calls = max_calls
        self.counts: dict[str, int] = {}

    def reset(self, event: BeforeInvocationEvent) -> None:
        """Reset tool counters before each agent invocation."""

        self.counts.clear()
        print("Resetting tool call counts for new invocation.")

    def check(self, event: BeforeToolCallEvent) -> None:
        """Cancel tool execution when its budget is exhausted."""

        name = event.tool_use["name"]
        print(f"Checking tool call: {name}")

        self.counts[name] = self.counts.get(name, 0) + 1

        if self.counts[name] > self.max_calls:
            event.cancel_tool = (
                f"'{name}' hit the {self.max_calls}-call limit. "
                "Do NOT call this tool again."
            )

    def budget_exceeded(self) -> bool:
        """Check whether any tool exceeded its execution budget."""

        return any(count > self.max_calls for count in self.counts.values())

    def register(self, agent: Agent) -> None:
        """Register lifecycle hooks with the agent."""

        print(
            f"Registering tool-call limiter: "
            f"max {self.max_calls} calls per invocation."
        )

        # Register bound methods as lifecycle callbacks.
        agent.hooks.add_callback(BeforeInvocationEvent, self.reset)
        agent.hooks.add_callback(BeforeToolCallEvent, self.check)
