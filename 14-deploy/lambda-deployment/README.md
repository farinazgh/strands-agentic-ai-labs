# Lesson 14 — Lambda Deployment: Lessons Learned

## Objective

Deploy a Strands customer-service agent to AWS Lambda, validate its execution through direct AWS CLI invocations, and investigate the difference between infrastructure success, agent execution success and business correctness.

## 1. Architecture and deployment

```text
AWS CLI → Lambda → Strands Agent → Amazon Bedrock (Nova Micro)
                      |                 |
                 Business tools     Model invocations
                 Skills / steering
                      |                 |
                 Lambda logs        Bedrock logs
```


## 2. Three layers of observability

```text
Layer                    | What it tells us
-------------------------|--------------------------------------------
Lambda response JSON     | What the application returned
Lambda CloudWatch logs   | How the harness executed
Bedrock invocation logs  | Model inputs, outputs, tools and token usage
```

Correlate the three layers using invocation time, Lambda request ID and matching tool-use IDs. The Bedrock request ID identifies an individual inference call, not the entire Lambda invocation.

```bash
# Git Bash on Windows
export AWS_CLI_OUTPUT_ENCODING=UTF-8

MSYS_NO_PATHCONV=1 aws logs tail \
    /aws/lambda/customer-service-agent \
    --region us-east-1 --since 3h > lambda-logs.txt

MSYS_NO_PATHCONV=1 aws logs tail \
    luna-genai-yeehaw \
    --log-stream-names aws/bedrock/modelinvocations \
    --region us-east-1 --since 3h > bedrock-logs.txt
```

`MSYS_NO_PATHCONV=1` prevents Git Bash from rewriting CloudWatch paths. UTF-8 output avoids Windows encoding errors caused by emojis. Prefer simple ASCII log prefixes such as `[AGENT]`, `[TOOL]`, `[STEERING]`, `[METRICS]` and `[ERROR]`.

## 3. Actual integration test results

Tests performed on December 10, 2026 (UTC timestamps).

```text
Test                 | HTTP | Result
---------------------|------|----------------------------------------
Health               | 200  | Validated earlier; no inference
Order history        | 200  | Correct order details
Delayed order        | 200  | Correct delivery information
Refund validation    | 200  | Incorrect $100 simulated refund
```

The delayed-order prompt explicitly requested the order-tracking skill, but the model directly called `get_order_history`. No `skills` tool invocation was observed in the supplied logs. Skills were discovered through injected metadata, but full skill activation was not demonstrated by this test.

**Lesson:** A registered capability is not necessarily an executed capability. A correct answer does not prove that the expected workflow was followed.

## 4. Deterministic failure and fail-open steering

The refund request intentionally asked for $100 for an order worth $79.99. The model executed the following sequence:

```text
lookup_customer(C-1001)       → success
get_order_history(C-1001)     → success; order amount $79.99
process_refund(ORD-5521, 100)  → success; simulated refund
```

At 16:18:57 UTC, the Lambda logs showed `process_refund` being selected, followed by the deterministic steering handler's initial validation message. No subsequent ledger inspection, approval or rejection message appeared. The next tool result reported success. Bedrock logs independently confirmed that the refund tool returned a success message for $100.

This was not merely a model hallucination: the simulated business tool actually returned an incorrect success result.

### Suspected root cause (not verified)

The deployed handler contains the following pattern:

```python
ledger = self.steering_context.data.get("ledger", {})
```

A suspected SDK compatibility problem is that the custom context dictionary's `get()` method may not accept a default argument. The proposed minimal change was:

```python
ledger = self.steering_context.data.get("ledger") or {}
```

The missing validation logs are consistent with a handler exception and execution continuing without completed validation. However, the exception was not captured, the precise cause was not confirmed, and the proposed correction was neither redeployed nor retested.

### Engineering lessons

- A deterministic software failure can allow a probabilistic agent decision to bypass business-rule enforcement.
- Financial operations must fail closed: missing data, invalid input or validation exceptions must not authorize execution.
- Steering is defense in depth, not a substitute for authorization and validation inside the business service itself.
- Tool execution success does not necessarily mean business success. Validate order ownership, authenticated identity, amount and idempotency independently of the LLM.
- Log exceptions with stack traces and explicit validation decisions. Test negative paths, not only happy paths.
- HTTP 200 and `end_turn` establish neither business correctness nor successful policy enforcement.

**Agentic AI does not replace good software engineering. It makes it more necessary.**

## 5. FinOps: hidden inference calls

All observed calls in these tests used `us.amazon.nova-micro-v1:0`. The Bedrock logs revealed separate LLM steering evaluations before tool execution. Parent-agent token metrics did not include these additional inference calls.

```text
Test           | Agent tokens | Steering tokens | Total observed
---------------|--------------|-----------------|---------------
Order history  |         3238 |            1553 |           4791
Delayed order  |         3249 |            1556 |           4805
Refund         |         6843 |            5557 |          12400
```

The refund test involved four main model calls and three steering model calls. Steering increased token consumption by approximately 81.2% relative to the main agent alone. It nevertheless approved the incorrect refund request. Token counts are not a monetary cost calculation; input and output tokens can have different prices.

- Choose the cheapest model that satisfies the task and configure the auxiliary model explicitly.
- Prefer deterministic validation for known business rules. Do not spend LLM tokens validating a price that deterministic code can compare.
- Inspect actual Bedrock invocations, not just parent-agent metrics. A tone approval log alone does not establish that business validation ran.
- The deployed agent used a 1024-token per-response limit and an eight-turn limit. These are not a hard aggregate spending cap across main and auxiliary inference.
- Cross-region inference can route a US inference profile to another supported US region. The Bedrock log distinguishes the request region from `inferenceRegion`.
- Monitor Lambda duration, billed duration, cold starts and memory alongside model consumption. The refund invocation was warm, while the two preceding business tests logged cold starts.

## 6. Security and operational hygiene

- Scope Lambda IAM permissions to the intended model/inference profile resources and CloudWatch logging requirements.
- Use AWS credential providers rather than embedding credentials in code.
- Protect Bedrock invocation logs: they contain prompts, model output and tool results, potentially including personal data.
- Do not commit raw logs, session files, unsanitized test responses or credentials to Git.
- The response JSON exposed model-generated `<thinking>` text. A production API should return appropriate customer-facing content rather than raw internal-style output.
- A direct CLI invocation is sufficient for lab verification; a production endpoint additionally requires authentication, authorization, input validation, concurrency and rate controls.

## 7. Completion status

```text
Component                    | Status
-----------------------------|---------------------------------
Linux-compatible packaging   | Validated
Lambda and Bedrock access    | Validated in second account
Direct invocation            | Validated
Business read tools          | Validated
Skill discovery              | Observed
Full skill activation        | Not demonstrated in these tests
Refund steering enforcement  | Failed; suspected cause documented
LLM steering overhead        | Measured
API Gateway                  | Intentionally skipped
Lambda session persistence   | Not integrated
```

The learning objective is complete. Further steering debugging, production hardening and API Gateway integration are intentionally deferred. The next lab is AgentCore Runtime, Memory and Observability.

## Key takeaways

**Infrastructure success is not business success.**

**Prompts guide behavior; deterministic application code must enforce critical rules.**

**Measure the entire agentic system, including auxiliary inference, rather than only the parent agent.**
