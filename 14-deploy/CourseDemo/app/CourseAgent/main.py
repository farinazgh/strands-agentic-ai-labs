import logging
from pathlib import Path

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands import Agent, AgentSkills
from strands.models import BedrockModel

from customer_service_tools import lookup_customer, get_order_history

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = BedrockAgentCoreApp()

SKILLS_DIR = str(Path(__file__).parent / "skills")

SYSTEM_PROMPT = """
You are a customer service agent for an online electronics store.
Help customers look up their accounts and order history.
Remember information provided in previous messages.
Do not perform refunds or modify customer data.
"""

# 1. Configure the model

model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=512,
)

# 2. Create the agent once per runtime process

customer_service_agent = Agent(
    model=model,
    aux_model=model,
    tools=[
        lookup_customer,
        get_order_history,
    ],
    plugins=[
        AgentSkills(skills=[SKILLS_DIR]),
    ],
    system_prompt=SYSTEM_PROMPT,
    context_manager="auto",
)

# 3. Expose the AgentCore Runtime entrypoint

@app.entrypoint
def invoke(payload, context):

    logger.info("[RUNTIME] Session ID: %s", context.session_id)
    logger.info(
        "[AGENT] Existing messages: %s",
        len(customer_service_agent.messages),
    )

    prompt = payload.get("prompt")

    if not isinstance(prompt, str) or not prompt.strip():
        return {"error": "A valid prompt is required"}

    result = customer_service_agent.__call__(
        prompt,
        limits={
            "turns": 4,
            "total_tokens": 12000,
            "output_tokens": 1600,
        },
    )

    logger.info("[METRICS] Stop reason: %s", result.stop_reason)
    logger.info("[METRICS] Usage: %s", result.metrics.accumulated_usage)

    return {"response": str(result)}


def main():
    app.run()


if __name__ == "__main__":
    main()