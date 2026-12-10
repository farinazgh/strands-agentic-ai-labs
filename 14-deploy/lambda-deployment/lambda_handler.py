"""
Each Lambda invocation creates a new Strands agent instance, establishing
a one-to-one relationship between the Lambda request and the agent lifecycle.
Although Lambda may reuse its execution environment across requests, the agent
is recreated to isolate conversation history, context and plugin state.
This prevents unintended state sharing between customers but also means that
the agent has no memory of previous requests. Each request must therefore
contain the necessary conversation context. To support multi-turn conversations
across Lambda invocations, session state must be persisted externally,
for example using DynamoDB or a persistent session manager.
"""

import os
import json
import base64
import logging
import time

from strands import Agent
from strands.models import BedrockModel
from strands.vended_plugins.skills.agent_skills import AgentSkills

from customer_service_tools import lookup_customer, get_order_history, process_refund
from steering_handlers import RefundWorkflowHandler, ToneGuardrailHandler

# ============================================================
# 0. LOGGING CONFIGURATION
# ============================================================

logger = logging.getLogger()
logger.setLevel(logging.INFO)

logger.info("[INIT] Lambda execution environment initializing")


def agent_callback_handler(**kwargs):
    """Log agent lifecycle events without exposing customer data."""

    if kwargs.get("init_event_loop"):
        logger.info("[AGENT] Event loop initialized")

    if kwargs.get("start_event_loop"):
        logger.info("[AGENT] New event loop cycle started")

    if "message" in kwargs:
        message = kwargs["message"]

        logger.info(
            "[AGENT] Message created: role=%s",
            message.get("role"),
        )

        for content in message.get("content", []):

            if "toolUse" in content:
                tool = content["toolUse"]

                logger.info(
                    "[TOOL] Selected: name=%s, tool_use_id=%s",
                    tool.get("name"),
                    tool.get("toolUseId"),
                )

            if "toolResult" in content:
                tool_result = content["toolResult"]

                logger.info(
                    "[TOOL] Result received: tool_use_id=%s, status=%s",
                    tool_result.get("toolUseId"),
                    tool_result.get("status"),
                )

    if kwargs.get("force_stop"):
        logger.warning("[AGENT] Event loop force-stopped")

    if "result" in kwargs:
        logger.info("[AGENT] Final result generated")


# ============================================================
# 1. MODEL CONFIGURATION
# ============================================================

logger.info("[INIT] Configuring Bedrock model")

model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=1024,
)

logger.info(
    "[INIT] Model configured: model_id=%s, region=%s, max_tokens=%s",
    "us.amazon.nova-micro-v1:0",
    "us-east-1",
    1024,
)

SYSTEM_PROMPT = """You are a customer service agent for an online electronics store.
Be helpful, professional, and concise. Use the available tools to look up customer
information and process requests. When a customer needs help, activate the appropriate
skill for step-by-step guidance.

Important guidelines:
- Always ask for the customer ID first if you don't have it.
- Use the data returned by tools to answer questions. Do not ask the customer for
  information that is already available in the tool results.
- Never show internal IDs, system formats, or example data to the customer.
- Be warm but efficient. Customers want their problem solved, not a long conversation."""

SKILLS_DIR = os.path.join(os.path.dirname(__file__), "skills")

logger.info("[INIT] Skills directory: %s", SKILLS_DIR)
logger.info("[INIT] Skills directory exists: %s", os.path.isdir(SKILLS_DIR))
logger.info("[INIT] Model configuration completed")


# ============================================================
# 2. CUSTOMER SERVICE AGENT
# ============================================================


def create_customer_service_agent():
    """Create a customer service agent with request-local conversation and plugin state."""

    logger.info("[AGENT] Creating customer service agent")

    logger.info("[AGENT] Tools: lookup_customer, get_order_history, process_refund")

    logger.info(
        "[AGENT] Plugins: AgentSkills, RefundWorkflowHandler, ToneGuardrailHandler"
    )

    logger.info("[AGENT] Context manager: auto")

    start_time = time.perf_counter()

    customer_service_agent = Agent(
        model=model,
        aux_model=model,
        tools=[lookup_customer, get_order_history, process_refund],
        plugins=[
            AgentSkills(skills=[SKILLS_DIR]),
            RefundWorkflowHandler(),
            ToneGuardrailHandler(),
        ],
        system_prompt=SYSTEM_PROMPT,
        context_manager="auto",
        callback_handler=agent_callback_handler,
    )

    logger.info(
        "[AGENT] Agent created successfully: duration=%.3fs",
        time.perf_counter() - start_time,
    )

    return customer_service_agent


# ============================================================
# 3. LAMBDA ENTRY POINT
# ============================================================


def lambda_handler(event, context):
    """Handle API Gateway HTTP API proxy events."""

    start_time = time.perf_counter()

    logger.info("[LAMBDA] Invocation started")
    logger.info("[LAMBDA] Request ID: %s", context.aws_request_id)
    logger.info("[LAMBDA] Function name: %s", context.function_name)
    logger.info("[LAMBDA] Function version: %s", context.function_version)
    logger.info("[LAMBDA] Memory limit: %s MB", context.memory_limit_in_mb)

    logger.info(
        "[LAMBDA] Remaining execution time: %s ms",
        context.get_remaining_time_in_millis(),
    )

    method = event.get("requestContext", {}).get("http", {}).get("method")
    path = event.get("rawPath")

    logger.info("[API] Incoming request: method=%s, path=%s", method, path)

    if method == "GET" and path == "/health":

        logger.info("[API] Health check requested")

        status_code = 200
        response_body = {"status": "ok"}

    elif method == "POST" and path == "/invoke":

        logger.info("[API] Agent invocation requested")

        # Decode and validate the incoming request body.
        try:
            body = event.get("body") or ""

            logger.info("[API] Request body received: length=%s", len(body))

            if event.get("isBase64Encoded"):
                logger.info("[API] Decoding Base64 request body")
                body = base64.b64decode(body, validate=True)

            body = json.loads(body)

            logger.info("[API] JSON body parsed successfully")

            prompt = body.get("prompt") if isinstance(body, dict) else None

            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError("Missing or invalid prompt")

            logger.info("[API] Prompt validated: length=%s", len(prompt))

        except (ValueError, TypeError) as error:

            logger.warning(
                "[API] Request validation failed: error_type=%s",
                type(error).__name__,
            )

            logger.info("[API] Returning HTTP 400")

            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "A valid prompt is required"}),
            }

        try:

            customer_service_agent = create_customer_service_agent()

            logger.info("[AGENT] Invoking customer service agent")
            logger.info("[AGENT] Execution limit: 8 turns")

            logger.info(
                "[LAMBDA] Remaining execution time: %s ms",
                context.get_remaining_time_in_millis(),
            )

            agent_start_time = time.perf_counter()

            # Limit agent-loop execution per invocation.
            result = customer_service_agent.__call__(
                prompt,
                limits={"turns": 8},
            )

            logger.info(
                "[AGENT] Execution completed: duration=%.3fs",
                time.perf_counter() - agent_start_time,
            )

            # Execution metrics for CloudWatch Logs.
            logger.info("[METRICS] Stop reason: %s", result.stop_reason)
            logger.info("[METRICS] Usage: %s", result.metrics.accumulated_usage)

            status_code = 200
            response_body = {"response": str(result)}

            logger.info(
                "[AGENT] Response generated: length=%s",
                len(response_body["response"]),
            )

        except Exception as error:

            logger.error(
                "[ERROR] Agent execution failed: error_type=%s",
                type(error).__name__,
            )

            logger.error(
                "[ERROR] Remaining execution time: %s ms",
                context.get_remaining_time_in_millis(),
            )

            raise

    else:

        logger.warning("[API] Route not found: method=%s, path=%s", method, path)

        status_code = 404
        response_body = {"error": "Route not found"}

    logger.info("[API] Returning HTTP %s", status_code)

    logger.info(
        "[LAMBDA] Remaining execution time: %s ms",
        context.get_remaining_time_in_millis(),
    )

    logger.info(
        "[LAMBDA] Invocation completed: duration=%.3fs",
        time.perf_counter() - start_time,
    )

    # Return the API Gateway proxy response.
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(response_body),
    }
