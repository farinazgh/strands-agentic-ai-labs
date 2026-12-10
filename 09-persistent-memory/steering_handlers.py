import re

from strands.vended_plugins.steering import (
    SteeringHandler,
    LLMSteeringHandler,
    Proceed,
    Guide,
    ToolSteeringAction,
    LedgerProvider,
)

# ============================================================
# 1. DETERMINISTIC STEERING
# ============================================================


class RefundWorkflowHandler(SteeringHandler):
    """Enforce refund workflow rules before tool execution."""

    name = "refund-workflow"

    def __init__(self):
        # Record tool arguments, results and execution status.
        super().__init__(context_providers=[LedgerProvider()])

    async def steer_before_tool(
        self, *, agent, tool_use, **kwargs
    ) -> ToolSteeringAction:

        if tool_use.get("name") != "process_refund":
            return Proceed(reason="Not a refund operation")

        print("[STEERING] Validating refund workflow")

        ledger = self.steering_context.data.get("ledger", {})
        tool_calls = ledger.get("tool_calls", [])

        print(f"[STEERING] Ledger entries: {len(tool_calls)}")

        customer_lookup = None
        order_history = None

        # Find the latest customer lookup and subsequent order history
        # belonging to the same customer.
        for call in tool_calls:
            if call["tool_name"] == "lookup_customer":
                customer_lookup = call
                order_history = None

            elif (
                call["tool_name"] == "get_order_history"
                and customer_lookup is not None
                and call.get("tool_args", {}).get("customer_id")
                == customer_lookup.get("tool_args", {}).get("customer_id")
            ):
                order_history = call

        # Validate customer lookup.
        if not customer_lookup or customer_lookup["status"] != "success":
            print("[STEERING] BLOCKED: Customer lookup required")
            return Guide(reason="Look up the customer before processing a refund.")

        customer_id = customer_lookup.get("tool_args", {}).get("customer_id")
        customer_result = (customer_lookup.get("result") or [{}])[0].get("text", "")

        # Tool execution success does not guarantee business success.
        if not customer_id or not customer_result.startswith("Customer: "):
            print("[STEERING] BLOCKED: Customer not found")
            return Guide(
                reason="Verify that the customer exists before processing a refund."
            )

        # Validate order history.
        if not order_history or order_history["status"] != "success":
            print("[STEERING] BLOCKED: Order history required")
            return Guide(reason="Retrieve the order history for the same customer.")

        order_result = (order_history.get("result") or [{}])[0].get("text", "")

        refund_order_id = tool_use.get("input", {}).get("order_id", "")
        refund_amount = tool_use.get("input", {}).get("amount", 0)

        if not refund_order_id or not order_result:
            print("[STEERING] BLOCKED: Missing order information")
            return Guide(
                reason="Retrieve valid order information before processing a refund."
            )

        # Extract the amount from the exact order record.
        pattern = rf"^Order {re.escape(refund_order_id)}: [^\n]*? — \$(\d+\.\d{{2}}) \["

        match = re.search(pattern, order_result, re.MULTILINE)

        # Fail closed when order ownership or amount cannot be validated.
        if not match:
            print("[STEERING] BLOCKED: Order validation failed")
            return Guide(
                reason="Verify the order ID and amount using the customer's order history."
            )

        actual_amount = float(match.group(1))

        if refund_amount != actual_amount:
            print("[STEERING] BLOCKED: Incorrect refund amount")
            return Guide(
                reason=f"Use the correct refund amount of ${actual_amount:.2f}."
            )

        print("[STEERING] APPROVED: Refund workflow validated")

        return Proceed(reason="Refund workflow validated")


# ============================================================
# 2. LLM-BASED STEERING
# ============================================================


class ToneGuardrailHandler(LLMSteeringHandler):
    """Evaluate customer-facing responses against communication rules."""

    name = "tone-guardrail"

    def __init__(self, model):

        # Inject the evaluation model explicitly to control inference costs.
        super().__init__(
            model=model,
            system_prompt="""You are evaluating a customer service agent's responses.
Ensure the agent follows these communication guidelines:

- Don't overpromise or guarantee specific timelines beyond what the system confirms
- Don't blame the customer, other departments, or third parties
- Acknowledge the customer's frustration before jumping to solutions
- Don't offer discounts, credits, or compensation beyond what's in the workflow instructions
- Keep responses concise and actionable — no walls of text
- Never share internal system details, error codes, or technical jargon with the customer
- If the agent can't help, it should clearly explain why and offer an alternative

If the agent violates any of these, provide specific guidance on what to fix.""",
        )

    async def steer_before_tool(
        self, *, agent, tool_use, **kwargs
    ) -> ToolSteeringAction:

        # Avoid LLM evaluation before tool execution.
        return Proceed(reason="Tone evaluation is performed after model execution")

    async def steer_after_model(self, **kwargs):

        print("[TONE] Starting LLM evaluation")

        result = await super().steer_after_model(**kwargs)

        print(f"[TONE] Action: {type(result).__name__}")

        return result
