"""
Snapshot Session Manager

Persist conversation history and agent state together as a snapshot,
rather than storing individual message records.

Run twice with the same session ID to verify session restoration.
"""

import time

from botocore.config import Config
from strands import Agent
from strands.hooks import BeforeToolCallEvent
from strands.models import BedrockModel
from strands.session import SnapshotSessionManager
from strands.storage import LocalFileStorage
from strands.vended_plugins.skills.agent_skills import AgentSkills

from customer_service_tools import lookup_customer, get_order_history, process_refund
from steering_handlers import RefundWorkflowHandler

# ============================================================
# 1. MODEL CONFIGURATION AND EXECUTION LIMITS
# ============================================================

MAX_TOOL_CALLS = 3
calls_count = 0

model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=512,
    boto_client_config=Config(
        retries={"total_max_attempts": 1},
        connect_timeout=10,
        read_timeout=60,
    ),
)


def limit_tool_calls(event: BeforeToolCallEvent):
    """Enforce the tool execution budget per invocation."""
    global calls_count

    if calls_count >= MAX_TOOL_CALLS:
        event.cancel_tool = "Tool call limit reached."
        print(f"[TOOL] Blocked: {event.tool_use['name']}")
        return

    calls_count += 1
    print(f"[TOOL] {calls_count}/{MAX_TOOL_CALLS}: {event.tool_use['name']}")


# ============================================================
# 2. SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = """You are a customer service agent for an online electronics store.
Be helpful, professional, and concise. Use the available tools to look up customer
information and process requests. When a customer needs help, activate the appropriate
skill for step-by-step guidance.

You have persistent memory across conversations. If there are previous messages
in the conversation history, use that context to continue helping the customer
without asking them to repeat information they've already provided.

Important guidelines:
- Always ask for the customer ID first if you don't already have it from a previous interaction.
- Use the data returned by tools to answer questions. Do not ask the customer for
  information that is already available in the tool results or conversation history.
- Never show internal IDs, system formats, or example data to the customer.
- Be warm but efficient. Customers want their problem solved, not a long conversation."""


def main():
    global calls_count

    # ============================================================
    # 3. SKILLS AND SESSION PERSISTENCE
    # ============================================================

    skills_plugin = AgentSkills(skills=["./skills"])

    # Persist conversation and agent state together as a snapshot.
    # The unified Storage interface decouples persistence from storage.
    # LocalFileStorage for local development, S3Storage for cloud deployments.
    session_manager = SnapshotSessionManager(
        session_id="customer-session-001",
        storage=LocalFileStorage("./snapshot-sessions"),
    )

    # ============================================================
    # 4. AGENT CONFIGURATION
    # ============================================================

    customer_service_agent = Agent(
        model=model,
        aux_model=model,
        tools=[lookup_customer, get_order_history, process_refund],
        plugins=[
            skills_plugin,
            RefundWorkflowHandler(),
            # LLM-based tone steering disabled to isolate persistence.
        ],
        system_prompt=SYSTEM_PROMPT,
        # SnapshotSessionManager supports automatic context management.
        context_manager="auto",
        session_manager=session_manager,
        retry_strategy=None,
    )

    customer_service_agent.hooks.add_callback(
        BeforeToolCallEvent, limit_tool_calls
    )

    # ============================================================
    # 5. AGENT EXECUTION AND OBSERVABILITY
    # ============================================================

    print("Customer Service Agent with Snapshot Persistence (type 'quit' to exit)")
    print("-" * 60)
    print(f"Session: {session_manager.session_id}")
    print(f"Restored messages: {len(customer_service_agent.messages)}")

    while True:
        user_input = input("\nCustomer: ").strip()

        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        print()

        # Reset the tool budget for each invocation.
        calls_count = 0
        start_time = time.perf_counter()

        result = customer_service_agent.__call__(
            user_input,
            limits={
                "turns": 4,
                "total_tokens": 12000,
                "output_tokens": 1600,
            },
        )

        print(f"[METRICS] Stop reason: {result.stop_reason}")
        print(f"[METRICS] Usage: {result.metrics.accumulated_usage}")
        print(f"[METRICS] Duration: {time.perf_counter() - start_time:.2f}s")
        print(f"[METRICS] Tool calls admitted: {calls_count}")
        print(f"[SESSION] Stored messages: {len(customer_service_agent.messages)}")


if __name__ == "__main__":
    main()