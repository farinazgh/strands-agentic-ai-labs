# Lesson 14 — AgentCore Deployment: Lessons Learned

## Objective

Deploy the existing Strands customer service agent to Amazon Bedrock AgentCore Runtime and verify managed deployment, session continuity, context isolation, skill activation and observability.

The experiment uses Nova Micro (`us.amazon.nova-micro-v1:0`), Python 3.12, HTTP, CodeZip and CDK in `us-east-1`. The agent exposes read-only customer lookup and order history tools. Refund execution, steering handlers and durable AgentCore Memory were deliberately excluded. Each invocation is configured with four turns, 12,000 total tokens and 1,600 output tokens as execution limits; these are not a complete infrastructure cost cap.

## 1. Strands builds the harness; AgentCore runs it

Strands implements the agent loop, tools, skills and context management. AgentCore Runtime provides managed hosting and session-isolated execution environments.

The AgentCore CLI deployed the runtime, execution role and IAM policy through CDK/CloudFormation. CodeZip avoided the need to build a container image manually. A successful infrastructure deployment does not establish application or business correctness. Generated IAM permissions still require review.

```text
Capability          | Our Lambda implementation | Our AgentCore implementation
--------------------|---------------------------|-----------------------------
Agent lifecycle     | New agent per request     | Agent reused per process
Execution isolation | Application-managed state | Session-isolated microVM
Conversation state  | Not retained              | In-memory session history
Durable memory      | External storage needed   | Optional AgentCore Memory
Deployment          | Manual ZIP                | CodeZip / CDK
Observability       | Application logs          | OTel traces, logs, metrics
```

These are differences between our implementations, not universal limitations of either hosting service.

## 2. Session continuity is not durable memory

The agent was created outside the Runtime entrypoint. Reusing the same session ID allowed subsequent requests to use its existing conversation history. A new session started with no messages.

```text
Invocation | Session   | Existing messages | Result
-----------|-----------|-------------------|--------------------------
1          | SESSION_1 | 0                 | Order history returned
2          | SESSION_1 | 4                 | C-1001 recalled
3          | SESSION_2 | 0                 | No customer ID disclosed
4          | SESSION_1 | 6                 | Order-tracking skill used
```

No AgentCore Memory resource was provisioned. The test demonstrates process-local state retention during the observed session lifetime, not persistence after runtime termination. Session IDs alone are not authorization credentials; bind sessions to authenticated identities in production. One isolation test does not prove security against all attacks.

## 3. Observability: follow the complete execution path

OpenTelemetry instrumentation from Strands and AWS exposed application logs, agent loop spans, tool spans and Bedrock `ConverseStream` calls. Trace IDs correlate operations within an invocation; session IDs correlate multiple invocations.

```text
POST /invocations
  └── Strands agent invocation
       ├── Event loop cycle 1
       │    ├── Bedrock inference (tool_use)
       │    └── get_order_history
       └── Event loop cycle 2
            └── Bedrock inference (end_turn)
```

The first invocation took approximately 3.53 seconds. Its two Bedrock client spans took about 2.40 and 1.03 seconds, while the mock tool took approximately 0.51 ms. Inference dominated latency in this particular experiment; real external tools may behave differently.

```text
Log stream      | Responsibility
----------------|-----------------------------------------
build-logs-*    | Application initialization logs
runtime-logs-*  | Session-specific application logs
otel-rt-logs    | Structured OpenTelemetry log records
spans           | Distributed traces and derived metrics
```

Telemetry includes prompts, tool inputs and tool results. Apply sensitive-data redaction, access controls and retention policies before production use. Duplicate instrumentation and invalid HTTP request warnings were observed but not investigated; successful requests still completed.

## 4. FinOps: accumulated metrics are not per-request metrics

Reusing the agent also retains its accumulated token metrics. Calculate the delta between successive readings for that agent or use individual model spans. Never sum cumulative snapshots as if they were independent request measurements.

```text
Invocation     | Input | Output | Total | Duration
---------------|-------|--------|-------|---------
Order history  | 2640  | 249    | 2889  | 3.531 s
Recall ID      | 1621  | 31     | 1652  | 0.454 s
New session    | 1198  | 107    | 1305  | 0.726 s
Skill test     | 3726  | 364    | 4090  | 7.257 s
---------------|-------|--------|-------|---------
Total          | 9185  | 751    | 9936  | —
```

SESSION_1 cumulative totals: 2,889 → 4,541 → 8,631 tokens. SESSION_2 consumed 1,305 tokens independently.

The skill invocation consumed 4,090 additional tokens, including previous conversation context, skill-related inference and response generation. This is not the isolated token cost of the skill itself. Runtime and CloudWatch charges are separate from model token usage.

## 5. Skills provide procedural knowledge, not deterministic orchestration

The `skills` tool was invoked for the order-tracking experiment (`Tool #2: skills`). The response reflected the workflow instructions but explained the procedure rather than applying it to the customer's existing order history. No subsequent business tool execution was recorded in the supplied session logs.

```text
Skill discovery / activation | Successful
Instruction retrieval        | Reflected in response
Business task completion     | Incomplete
Stop reason                  | end_turn
```

A skill teaches an agent how to perform a procedure; a workflow engine such as Step Functions controls its execution. Skill instructions must also match available tool capabilities: the reused order-tracking skill mentions refunds and credits, which this read-only agent cannot execute.

For critical operations, enforce authorization, validation and business rules in deterministic backend services. Successful tool activation, HTTP success or `end_turn` does not guarantee business success. The separate Lambda steering defect was not retested or resolved here.

## 6. Final status and cleanup

- [x] CDK deployment and Runtime invocation
- [x] Read-only order history tool execution
- [x] Session continuity and observed context isolation
- [x] OpenTelemetry tracing and token analysis
- [x] Skill invocation (business task only partially fulfilled)
- [ ] Verify removal of CourseDemo resources

Durable AgentCore Memory, Gateway, custom identity, steering and adversarial security testing were outside the scope of this lab.

From the `CourseDemo` project root, use the installed CLI's project removal/deployment workflow to remove only this project's resources. Verify deletion in CloudFormation and with `aws bedrock-agentcore-control list-agent-runtimes --region us-east-1`. Review retained deployment artifacts and logs. Preserve shared resources and the unrelated Narnia and Star Trek projects. Cleanup has not yet been confirmed.

Evidence: `agentcore-runtime-logs.txt`, `15m.txt`, CLI invocation responses and CloudFormation deployment output. Do not commit raw telemetry containing credentials or customer data.

## Key takeaways

- Managed hosting reduces infrastructure work; it does not eliminate application engineering.
- Session continuity, durable memory and authorization are separate concerns.
- Measure actual model invocations, not just accumulated agent counters.
- Skills guide behavior; deterministic services enforce critical constraints.
- Infrastructure success is not business success.
