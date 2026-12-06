# Lab 10 — Multi-Agent Systems: Agents as Tools

## 1. Key Concepts

- Agents as Tools is a hierarchical multi-agent composition pattern.
- An orchestrator delegates subtasks to specialized agents.
- Specialists return their results to the orchestrator.
- The orchestrator retains responsibility for the final response.
- A specialist agent can be instantiated and invoked inside a @tool function.
- From the orchestrator's perspective, the specialist is an ordinary tool.

## 2. Multi-Agent Patterns

```text
Pattern         | Control mechanism
----------------|----------------------------
Agents as Tools | Hierarchical delegation
Graph           | Explicit workflow topology
Swarm           | Dynamic agent handoff
```

- Delegation: execute a subtask and return the result.
- Handoff: transfer responsibility for continuing execution.
- Graph: execute agents according to defined workflow dependencies.

## 3. agent_as_tool.py

- Asynchronous specialist invocation using invoke_async().
- ToolContext provides access to invocation context.
- invocation_context is forwarded to the specialist.
- Intended to share execution-budget information across nested agents.
- SequentialToolExecutor prevents parallel tool execution.
- Both agents use Nova Micro.

### Observed Execution

```mermaid
sequenceDiagram
    actor User
    participant Writer
    participant Tool as research_assistant
    participant Researcher

    User->>Writer: Summarize reference material
    Writer->>Tool: Delegate research
    Tool->>Researcher: invoke_async with shared context
    Researcher--xTool: Invocation failure
    Tool-->>Writer: Tool error
    Writer-->>User: Fallback summary

    Note over Writer: end_turn
    Note over Writer: 1389 reported tokens
```

### Findings

- Specialist invocation started but did not return normally.
- Specialist execution metrics were not printed.
- The orchestrator recovered and generated a fallback response.
- The orchestrator returned end_turn despite the apparent specialist failure.
- The exact underlying exception was not established.
- Shared-budget enforcement remains unverified.

## 4. agent_as_tool_simple.py

- Synchronous specialist invocation.
- Independent invocation contexts and budgets.
- One specialist invocation allowed through a programmatic counter.
- Specialist has no additional tools.
- No external web research.
- Separate execution metrics for each agent.
- Both agents completed successfully.

### Observed Execution

```mermaid
sequenceDiagram
    actor User
    participant Writer
    participant Tool as research_assistant
    participant Researcher

    User->>Writer: Request summary
    Writer->>Tool: Delegate research
    Tool->>Researcher: Invoke specialist
    Researcher-->>Tool: AgentResult
    Tool-->>Writer: Specialist findings
    Writer-->>User: Synthesized response

    Note over Researcher: end_turn
    Note over Researcher: 238 tokens
    Note over Writer: end_turn
    Note over Writer: 1592 tokens
```

## 5. Experimental Results

```text
Metric                  | Shared budget | Independent
------------------------|---------------|-------------
Specialist completed    | Not confirmed | Yes
Orchestrator completed  | Yes           | Yes
Specialist tokens       | Unknown       | 238
Orchestrator tokens     | 1389          | 1592
Combined reported usage | Unknown       | 1830*
```

* Combined usage assumes independently reported, non-overlapping
  agent metrics.

## 6. Context Isolation

- Each specialist has its own system prompt.
- Each specialist has its own conversation context.
- Specialists receive delegated queries rather than automatically
  inheriting the orchestrator's entire conversation history.
- Specialist results enter the orchestrator's context as tool results.
- Context isolation does not automatically provide security isolation.

## 7. Observability

- Distinguish tool invocation from agent instantiation.
- Distinguish agent instantiation from agent invocation.
- Inspect stop_reason and token consumption for each agent.
- Monitor specialist failures independently of orchestrator outcomes.
- A successful orchestrator response does not imply successful delegation.
- CloudWatch invocation logging can verify the actual inference sequence.

## 8. Cost Management

- Multi-agent delegation introduces nested inference calls.
- Use inexpensive models for educational experiments.
- Limit specialist invocation counts.
- Limit output tokens per inference.
- Avoid open-ended research and unnecessary external tools.
- Distinguish local execution budgets from shared execution budgets.
- Validate budget enforcement experimentally.
- Token limits are not necessarily absolute billing ceilings.

## 9. Architectural Lessons Learned

- Multi-agent systems introduce additional failure boundaries.
- An orchestrator may recover from specialist failure.
- Recovery must not be confused with successful task execution.
- Context isolation can reduce specialist input requirements.
- Delegation adds inference latency and token consumption.
- Specialization must justify its additional operational complexity.
- Establish a working baseline before introducing advanced controls.
- Avoid premature abstraction and unnecessary orchestration.

## 10. Traditional Software Engineering Parallels

```text
Agentic AI            | Traditional software engineering
----------------------|-----------------------------------
Orchestrator          | Coordinator / supervisor
Specialist agent      | Specialized component
Agent as tool         | Encapsulated service invocation
Delegation            | Caller-callee relationship
Tool result           | Return value
Context isolation     | Execution context boundary
Specialist failure    | Downstream dependency failure
Fallback response     | Graceful degradation
```

## 11. Lab Status

- Agents as Tools pattern: understood and demonstrated.
- Independent specialist execution: successfully tested.
- Shared-budget implementation: requires further investigation.
- Exact inference count: CloudWatch verification deferred.
- Direct agent registration in the tools list: hands-on deferred.
- Models: Amazon Nova Micro.