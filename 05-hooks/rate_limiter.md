# Lab 05 — Hooks: Tool-Call Budget Enforcement

## 1. Hooks and Lifecycle Events

- Hooks provide extension points within the agent execution lifecycle.
- Callbacks are functions registered to handle lifecycle events.
- Hooks can serve two purposes:
  - Observation: logging, auditing and metrics.
  - Intervention: validation, cancellation and policy enforcement.
- BeforeInvocationEvent: reset the tool-call budget.
- BeforeToolCallEvent: validate the budget before executing a tool.
- event.cancel_tool: prevent tool execution and communicate the reason to the model.
- agent.hooks.add_callback(): register callbacks directly without implementing HookProvider.

## 2. Tool-Call Budget Enforcement

- Maintain per-tool counters within a Python closure.
- Allow a maximum of three tool calls per user request.
- Intercept and cancel subsequent attempts.
- Reset counters before each new agent invocation.
- Enforce operational policies independently of model decisions.
- Technically, this is a call-budget limiter, not a time-based rate limiter.

## 3. Runtime State vs. Conversation State

- Runtime state: actual tool-call counters maintained by Python.
- Conversation state: user messages, assistant messages, tool calls and results.
- Resetting runtime state does not reset the model's conversation context.
- Previous cancellation messages may cause the model to incorrectly believe that a tool remains unavailable.
- This is a context-management problem, not an execution-control failure.

## 4. rate_limiter_stateless.py

- Clear conversation history using agent.messages.clear().
- Reset both conversation state and runtime counters for every request.
- Prevent obsolete restrictions from affecting subsequent requests.
- Trade-off: no conversational continuity.

## 5. rate_limiter_stateful.py

- Preserve conversation history across requests.
- Checkpoint messages before each invocation.
- Detect budget violations through a returned closure.
- Restore conversation history when the budget is exceeded.
- Apply the checkpoint-and-rollback pattern to conversation state.
- Trade-off: discard the entire budget-exceeded turn, including successful tool results.
- Rollback affects conversation history, not external operations.

## 6. Traditional Software Engineering Parallels

- Lifecycle events: JUnit @BeforeEach and @AfterEach.
- Lifecycle hooks: Spring bean lifecycle callbacks.
- Execution interception: Spring AOP advice.
- Returned callable: Java Supplier<Boolean>.
- Conversation rollback: transactional checkpoint-and-rollback pattern.
- Hooks implement cross-cutting concerns through event-driven extension points.

## 7. AgentOps Considerations

- Separate deterministic policy enforcement from probabilistic model decisions.
- Keep operational state and model context consistent.
- Protect shared counters when concurrent execution is possible.
- Tool-call budgets do not automatically limit model inference calls.
- Use inexpensive models and explicit inference budgets.
- Context engineering can solve problems without additional prompt engineering.

## 8. Validation

- Original hook implementation: tested successfully.
- Fourth weather API call: successfully prevented.
- Stale conversation context: reproduced and identified.
- Stateless and stateful solutions: implemented; runtime validation pending.