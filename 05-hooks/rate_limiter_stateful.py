"""Stateful weather agent with tool execution limits.

Tool counters reset before each invocation.
The first three calls to each tool are allowed.
Conversation history is preserved across invocations.
Conversation history is restored if the tool budget is exceeded.
"""

import urllib.request
import urllib.parse
import json

from strands import Agent, tool
from strands.models import BedrockModel

from tool_call_limiter import ToolCallLimiter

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
# 3. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Run a stateful weather agent with tool limits and rollback."""

    agent = Agent(
        model=model,
        tools=[get_weather],
    )

    # Attach the reusable tool execution policy.
    limiter = ToolCallLimiter(max_calls=3)
    limiter.register(agent)

    print("Stateful Weather Agent (type 'quit' to exit)")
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

        # Restore conversation history if the budget was exceeded.
        if limiter.budget_exceeded():
            agent.messages[:] = previous_messages
            print("\nConversation history restored to checkpoint.")


if __name__ == "__main__":
    main()
