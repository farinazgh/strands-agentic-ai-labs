# Strands Hooks: Concepts, Terminology, and Patterns

A conceptual and practical guide to lifecycle hooks in the Strands Agents Python SDK.

## 1. The four things you need to distinguish

Before any code, get the vocabulary right. These four concepts are distinct and are frequently conflated:

| Concept | What it is |
| --- | --- |
| **Event** | A typed object emitted at a defined point in the agent lifecycle. |
| **Hook** | The extension point at which the framework invokes registered callbacks. |
| **Callback** | The function you register to be invoked at that hook. |
| **Interceptor / Observer** | The purpose your callback serves: a design pattern, not necessarily a separate framework type. |

Hooks allow you to observe **or** modify agent behavior. Observation and intervention are two different uses of the same mechanism..

## 2. The Strands lifecycle

The following diagram illustrates the main lifecycle hook points during a normal agent invocation. It is not an exhaustive map of all Strands events.

```mermaid
sequenceDiagram
    participant User
    participant Agent
    participant Model
    participant Tool

    User->>Agent: invoke(prompt)
    Agent->>Agent: BeforeInvocationEvent
    loop Agent loop
        Agent->>Agent: BeforeModelCallEvent
        Agent->>Model: call
        Model-->>Agent: response
        Agent->>Agent: AfterModelCallEvent
        opt Model requests tool calls
            loop For each tool call (conceptual)
                Agent->>Agent: BeforeToolCallEvent
                alt Tool execution allowed
                    Agent->>Tool: call
                    Tool-->>Agent: result
                else Tool execution denied
                    Note over Agent: cancel_tool produces an error result
                end
                Agent->>Agent: AfterToolCallEvent
                Note over Agent: Result may be inspected or rewritten
            end
        end
    end
    Agent->>Agent: AfterInvocationEvent
    Agent-->>User: final response
```

> Tool calls may run concurrently depending on the executor. The diagram shows their logical lifecycle rather than promising sequential execution. Interruptions and retries are omitted for clarity.

## 3. Component map

```mermaid
flowchart TD
    subgraph Events["Lifecycle events covered here"]
        E1[BeforeInvocationEvent]
        E2[AfterInvocationEvent]
        E3[BeforeModelCallEvent]
        E4[AfterModelCallEvent]
        E5[BeforeToolCallEvent]
        E6[AfterToolCallEvent]
    end

    subgraph Mechanisms["Registration and subscription"]
        M2[HookProvider]
        M0["register_hooks(registry)"]
        M1[HookRegistry]
        M3["add_callback()"]
    end

    subgraph Callbacks["Callback functions"]
        C1["check()"]
        C2["reset()"]
        C3["process_result()"]
    end

    subgraph Intervention["Intervention mechanisms"]
        I1["event.cancel_tool = reason"]
        I2["event.interrupt()"]
        I3["event.result['content'] = ..."]
    end

    M2 -->|implements| M0
    M0 -->|receives| M1
    M1 -->|exposes| M3
    M3 -->|registers| C1
    M3 -->|registers| C2
    M3 -->|registers| C3
    E1 -->|dispatches to| C2
    E5 -->|dispatches to| C1
    E6 -->|dispatches to| C3
    C1 -->|may use| I1
    C1 -->|may use| I2
    C3 -->|may use| I3
```

**The critical insight:** `cancel_tool`, `interrupt()` and `result` are capabilities exposed by their respective event objects. A callback can choose to use them for intervention, or simply observe the event without changing anything.

## 4. Observer vs. Interceptor — same hook, different purpose

```python
from strands.hooks.events import BeforeToolCallEvent


# Observer: watches without changing execution.
def log_tool_call(event: BeforeToolCallEvent) -> None:
    print(f"Tool about to execute: {event.tool_use['name']}")


# Interceptor: denies execution based on a policy.
def enforce_policy(event: BeforeToolCallEvent) -> None:
    if event.tool_use["name"] == "delete_file":
        event.cancel_tool = "File deletion is disabled by policy."
```

Both callbacks use the same event type, registration mechanism and signature. Their purpose is different. Strands dispatches the callbacks; your code determines their behavior.

## 5. The two dimensions: timing × purpose

**Before/after** and **observer/interceptor** are independent dimensions.

```mermaid
quadrantChart
    title Hook purpose by timing
    x-axis Before execution --> After execution
    y-axis Observation --> Intervention
    quadrant-1 Intervene after
    quadrant-2 Intervene before
    quadrant-3 Observe before
    quadrant-4 Observe after
    Enforce budget: [0.20, 0.85]
    Validate input: [0.35, 0.66]
    Modify result: [0.75, 0.85]
    Request retry: [0.85, 0.66]
    Log intention: [0.20, 0.32]
    Record start time: [0.35, 0.14]
    Audit result: [0.72, 0.32]
    Record duration: [0.85, 0.14]
```

| Purpose | Before execution | After execution |
| --- | --- | --- |
| **Observation** | Log tool name, record start time. | Audit result, record duration. |
| **Intervention** | Enforce budget, validate input, deny execution. | Rewrite tool result, request retry where supported. |

An `AfterToolCallEvent` callback can intervene by modifying `event.result["content"]` when the result is a tool-result dictionary, before that result is passed back to the model. **After does not mean read-only.**

## 6. Wiring it together — the handler pattern

The following handler enforces a global tool-call allowance for each agent invocation. It reserves a slot before execution so concurrent tool calls cannot all pass the check against the same counter value.

```python
from threading import Lock

from strands import Agent
from strands.hooks import (
    BeforeInvocationEvent,
    BeforeToolCallEvent,
    HookProvider,
    HookRegistry,
)

MAX_TOOL_CALLS = 3


class BudgetEnforcementHandler(HookProvider):
    """Limits admitted tool calls per agent invocation."""

    def __init__(self) -> None:
        self.calls_count = 0
        self._lock = Lock()

    def register_hooks(self, registry: HookRegistry) -> None:
        registry.add_callback(BeforeInvocationEvent, self._reset)
        registry.add_callback(BeforeToolCallEvent, self._check_budget)

    def _reset(self, event: BeforeInvocationEvent) -> None:
        """Reset the budget when a new invocation starts."""
        with self._lock:
            self.calls_count = 0

    def _check_budget(self, event: BeforeToolCallEvent) -> None:
        """Reserve a slot or deny the tool call."""
        with self._lock:
            if event.cancel_tool:
                return

            if self.calls_count >= MAX_TOOL_CALLS:
                event.cancel_tool = (
                    f"Tool call budget exhausted ({MAX_TOOL_CALLS} calls). "
                    "Summarize what you have found so far and respond to the user."
                )
                return

            self.calls_count += 1


# bedrock_model and mcp_tools are configured separately.
agent = Agent(
    model=bedrock_model,
    tools=mcp_tools,
    hooks=[BudgetEnforcementHandler()],
)
```

The cancellation message serves two purposes:

- **Deterministic enforcement:** the tool is not executed when the allowance is exhausted.
- **Model guidance:** the cancellation is returned as an error result, encouraging the model to produce a useful answer from the information it already has.

### Implementation considerations

- The handler instance lives with the agent; `BeforeInvocationEvent` explicitly resets its counter for new requests.
- Reserving slots in the before-hook avoids the race inherent in counting only completed calls. The lock protects the check-and-increment operation within this process.
- The allowance counts admitted calls, not successful calls. A later hook may still cancel an admitted call. This example assumes non-overlapping invocations on the same agent instance.
- Use `AfterToolCallEvent` separately for auditing, result processing and measuring completed executions.

> **Cost guardrail:** A tool-call allowance alone is not a hard monetary or token limit. The model may keep making inference calls after a tool is denied. Use an inexpensive model for labs, plus independent model-call, token, retry and timeout limits. The example is illustrative and does not execute any AWS resources by itself without the configured model/tools and an agent invocation.

## 7. The correct conceptual hierarchy

```mermaid
flowchart TD
    H[Lifecycle hook] --> C[Registered callback]
    C --> O[Observer pattern]
    C --> I[Interceptor pattern]
    O --> L[Logging]
    O --> M[Metrics]
    O --> T[Tracing]
    I --> D[Cancel tool]
    I --> R[Rewrite result]
    I --> INT[Interrupt for approval]
```

Interception is one application of hooks, not the other way around. A hook is the extension point. What you do inside the callback determines whether it is an observer, an interceptor, or both simultaneously.

## 8. Definitions to retain

| Term | Definition |
| --- | --- |
| **Event** | A typed object emitted by the framework at a defined point in the agent lifecycle. |
| **Hook** | The extension point at which the framework invokes registered callbacks. |
| **Callback** | A function registered against a hook event type via `add_callback()`. |
| **Observer** | A callback that monitors execution without modifying it. |
| **Interceptor** | A callback that changes, blocks or pauses execution using available event capabilities. |
| **HookProvider** | A reusable class implementing `register_hooks()` to register related callbacks. |
| **HookRegistry** | The mechanism through which callbacks are registered against event types. |
| **`@tool` decorator** | A Python decorator that declares a function as a Strands tool. It serves a different purpose from hooks. |

The tool-budget limiter is therefore precisely described as **an implementation of the Interceptor pattern using Strands event-driven lifecycle hooks.**

## References

- [Strands Agents — Lesson 5: Control your agent with hooks](https://strandsagents.com/docs/learning/control-your-agent-with-hooks/)
- [Strands Agents — Python hook event API](https://strandsagents.com/docs/api/python/strands.hooks.events/)
