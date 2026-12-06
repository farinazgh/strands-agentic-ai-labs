"""Limit tool execution using agent lifecycle hooks.
Every time the agent receives a new user request, the counter is reset to zero.
Every time the agent attempts to call the weather tool, the counter increases by one.
The first three calls are allowed.
From the fourth call onward, execution is blocked, and the agent receives a message telling it not to call that tool again.
When the user submits a new request, the counter resets.
"""

import urllib.request
import urllib.parse
import json

from typing import Callable

from strands import Agent, tool
from strands.models import BedrockModel
from strands.hooks import (
    BeforeInvocationEvent,
    BeforeToolCallEvent,
)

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
def get_weather(city: str) -> str:
    """Retrieve current weather information for a city using wttr.in."""

    # URL-encode the city name and request JSON output.
    url = f"https://wttr.in/{urllib.parse.quote(city)}?format=j1"
    print(f"Fetching weather data from: {url}")

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "strands-agent"},
    )

    # Execute the HTTP request and deserialize the JSON response.
    print(f"Executing request: {url}")

    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read())

    current = data["current_condition"][0]

    return (
        f"{city}: {current['temp_F']}°F, "
        f"{current['weatherDesc'][0]['value']}, "
        f"humidity {current['humidity']}%, "
        f"wind {current['windspeedMiles']} mph"
    )


# ---------------------------------------------------------
# 3. TOOL EXECUTION HOOKS
# ---------------------------------------------------------


def register_tool_limit(agent: Agent, max_calls: int = 3) -> Callable[[], bool]:
    """Register tool-budget hooks and return a budget status checker."""

    # Private state shared between the callbacks.
    counts: dict[str, int] = {}

    print(f"Registering tool-call limiter: max {max_calls} calls per invocation.")

    def reset(event: BeforeInvocationEvent) -> None:
        """Reset tool counters before each agent invocation."""

        counts.clear()
        print("Resetting tool call counts for new invocation.")

    def check(event: BeforeToolCallEvent) -> None:
        """Cancel tool execution when its budget is exhausted."""

        print(f"Checking tool call: {event.tool_use['name']}")

        name = event.tool_use["name"]
        counts[name] = counts.get(name, 0) + 1

        if counts[name] > max_calls:
            event.cancel_tool = (
                f"'{name}' hit the {max_calls}-call limit. "
                "Do NOT call this tool again."
            )

    def budget_exceeded() -> bool:
        """Check whether any tool exceeded its execution budget."""

        return any(count > max_calls for count in counts.values())

    # Register callbacks directly with the agent's hook registry.
    agent.hooks.add_callback(BeforeInvocationEvent, reset)
    agent.hooks.add_callback(BeforeToolCallEvent, check)

    return budget_exceeded


# ---------------------------------------------------------
# 4. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Run an interactive weather agent with tool execution limits."""

    agent = Agent(
        model=model,
        tools=[get_weather],
    )

    budget_exceeded = register_tool_limit(agent, max_calls=3)

    print("Weather Agent with tool-call limiter (type 'quit' to exit)")
    print("-" * 50)

    while True:
        user_input = input("\nYou: ").strip()

        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        print()

        # Checkpoint conversation history before invocation.
        previous_messages = agent.messages.copy()

        agent(user_input)

        # Roll back conversation history if the budget was exceeded.
        if budget_exceeded():
            agent.messages[:] = previous_messages
            print("\nConversation history restored to checkpoint.")


if __name__ == "__main__":
    main()
