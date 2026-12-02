# Lab 03 — MCP and Tool Management

## 1. tool_executor

- Tool calls ≠ LLM calls. Multiple tools can be selected in one inference call.
- Sequential execution ≠ sequential inference. Strands can execute two tools sequentially and return both results together to the LLM.
- Context accumulates. The second LLM request includes the previous messages, tool definitions and tool results. This is precisely why uncontrolled agent loops can become expensive.

## 2. What changed and why

- Explicit Nova Micro, US inference profile and region; 512 output tokens per model request.
- Four turns, 12,000 total tokens and 1,600 output tokens per invocation. Three actual tool executions maximum; large tool results trimmed before they enter the context.
- Disabled automatic context management for short labs: no automatic LLM summarization. Disabled SDK model retries and botocore retries. No `web_fetch` or nested analyst agent.
- Discovery/filtering do not need an LLM; direct Python is enough for a known execution order. Optional agent mode demonstrates `SequentialToolExecutor`.
- Replaced unrestricted shell and file editing with a read-only custom tool that inspects the supplied FastAPI routes. This is MCP + custom tools rather than the original MCP + vended tools example.
- Only documentation tools and the single pricing lookup tool are exposed; package version pinned, Windows launcher fixed.
- Print token usage, tool names and stop reason. No cloud resources are provisioned by these examples.

## 3. Production-readiness lessons

- Use the cheapest suitable model; bound iterations, tokens, tool calls and retries.
- Separate discovery, deterministic execution and LLM judgment.
- MCP is a protocol, not a guarantee of tool safety. Review and pin server implementations; use least-privilege IAM and isolation.
- Expose only necessary tools. Treat external results as data, not instructions; prompts are not security boundaries.
- Limit data entering the model; truncation can lose evidence, so acknowledge missing data.
- Sequential execution does not enforce business dependencies. Use code for known workflows.
- Check the stop reason and tool results, not just successful process exit.

**Cost note:** At illustrative Nova Micro rates of $0.035/M input and $0.14/M output tokens, 12k total tokens including 1.6k output costs about $0.00059 per invocation. This is an estimate, not a hard dollar cap: token checks occur between turns, so an invocation can overshoot. Remote server internals are not audited here. Verify account pricing and billing. The local MCP package is not a sandbox; run it with restricted credentials. No live AWS calls were executed in preparing this lab.

References: [Strands Lesson 3](https://strandsagents.com/docs/learning/give-your-agent-tools-using-mcp/), [Invocation limits](https://strandsagents.com/docs/user-guide/sdk/agents/lifecycle-controls/), [AWS Pricing MCP](https://awslabs.github.io/mcp/servers/aws-pricing-mcp-server), [AWS Knowledge MCP](https://awslabs.github.io/mcp/servers/aws-knowledge-mcp-server), [AWS MCP tools](https://docs.aws.amazon.com/agent-toolkit/latest/userguide/understanding-mcp-server-tools.html).
