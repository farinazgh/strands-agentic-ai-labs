# Lesson 10 — Multi-Agent Patterns: Agents as Tools

## 1. Why multi-agent architecture?

A single agent with one system prompt, one reasoning model, and one working context works well for focused tasks. It breaks down under enterprise scope — hundreds of tools, thousands of instructions, and unrelated responsibilities competing for the same context window.

The architectural response is the same one software engineering arrived at decades ago: separation of concerns and specialization.

```mermaid
graph TD
    subgraph Monolithic["Monolithic agent"]
        MA[Single agent\nOne context · One model]
        MA --> T1[Infrastructure tools]
        MA --> T2[Security tools]
        MA --> T3[Finance tools]
        MA --> T4[Support tools]
        MA --> T5[Analytics tools]
    end

    subgraph Multi["Multi-agent architecture"]
        ORC[Orchestrator\nDelegation and coordination]
        ORC --> SA1[Infrastructure\nspecialist]
        ORC --> SA2[Security\nspecialist]
        ORC --> SA3[Finance\nspecialist]
        ORC --> SA4[Support\nspecialist]
    end

    style MA fill:#e63946,color:#fff
    style ORC fill:#4a90d9,color:#fff
    style SA1 fill:#2d6a4f,color:#fff
    style SA2 fill:#2d6a4f,color:#fff
    style SA3 fill:#2d6a4f,color:#fff
    style SA4 fill:#2d6a4f,color:#fff
```

The motivation mirrors the transition from monolithic applications to microservices: specialization, modularity, isolation, and composability. Multiple agents do not necessarily imply multiple independently deployed services, but the architectural reasoning is identical.

## 2. Three multi-agent patterns

```mermaid
graph LR
    subgraph P1["Chapter 10 — Agents as Tools"]
        HS[Hub-and-spoke\nOrchestrator delegates\nand retains control]
    end

    subgraph P2["Chapter 11 — Graph"]
        GR[Explicit workflow\nAgents execute along\ndefined dependencies]
    end

    subgraph P3["Chapter 12 — Swarm"]
        SW[Dynamic handoffs\nAgents transfer\nresponsibility dynamically]
    end

    style HS fill:#4a90d9,color:#fff
    style GR fill:#6c757d,color:#fff
    style SW fill:#6c757d,color:#fff
```

The fundamental question across all three patterns is: who controls the execution flow?

- Agents as Tools — the orchestrator decides.
- Graph — the workflow structure governs.
- Swarm — agents hand off dynamically.

## 3. What does Agents as Tools mean?

From the orchestrator's perspective, a specialist agent is simply another callable tool. The internal implementation is fully encapsulated.

```text
Tool type     | What executes behind it
--------------|------------------------
Custom tool   | Python function
MCP tool      | MCP server capability
Agent as tool | Another full agent loop
```

The defining characteristic is request/response delegation: control returns to the orchestrator after the specialist completes its work. This is not a transfer of overall responsibility — it is encapsulation, abstraction, and composition applied to intelligent components.

```mermaid
sequenceDiagram
    participant User
    participant Orchestrator
    participant Specialist
    participant Tools as Specialist tools

    User->>Orchestrator: Task request
    Orchestrator->>Orchestrator: Reason and select specialist
    Orchestrator->>Specialist: Delegated sub-task
    loop Specialist agent loop
        Specialist->>Tools: Tool calls
        Tools-->>Specialist: Results
        Specialist->>Specialist: Reason over results
    end
    Specialist-->>Orchestrator: Focused conclusion
    Orchestrator->>Orchestrator: Synthesize and reason
    Orchestrator-->>User: Final response
```

No fundamentally new tool invocation mechanism is required. The parent agent selects the specialist through the same tool-selection mechanism introduced in Chapter 1.

## 4. Two implementation approaches

### Method 1 — Direct agent composition

Strands automatically wraps the specialist agent as a callable tool when it is passed directly into the tools list.

```python
researcher = Agent(
    name="researcher",
    system_prompt="You are a research specialist.",
    tools=[web_fetch],
)

writer = Agent(
    name="writer",
    system_prompt="You are a technical writer.",
    tools=[researcher],   # Strands wraps the agent automatically
)
```

### Method 2 — Explicit @tool wrapper

The specialist is instantiated inside a decorated function, giving full control over initialization, parameters, output formatting, exception handling, execution limits, and model selection. A fresh agent instance is created on every call, which guarantees a clean conversation history per delegation.

```python
@tool
def research_assistant(
    query: str,
    depth: str = "normal",
) -> str:
    """Research a topic and return sourced findings.

    Args:
        query: The research question to investigate.
        depth: Desired research depth — normal or deep.
    """
    research_agent = Agent(
        model=specialist_model,
        system_prompt=f"You are a research specialist. Depth: {depth}.",
        tools=[web_fetch],
        callback_handler=None,   # Silent execution
    )
    return str(research_agent(query))

writer = Agent(
    model=orchestrator_model,
    system_prompt="You are a technical writer.",
    tools=[research_assistant],
)
```

A third intermediate option, agent.as_tool(), is available in the latest SDK for customizing the exposed tool without writing a full wrapper.

```mermaid
graph TD
    subgraph M1["Method 1 — Direct composition"]
        D1[Less boilerplate]
        D2[SDK-managed adapter]
        D3[Standard input parameters]
        D4[Simple delegation]
    end

    subgraph M2["Method 2 — @tool wrapper"]
        W1[More customization]
        W2[Developer-managed adapter]
        W3[Custom input parameters]
        W4[Custom invocation logic]
        W5[Explicit exception handling]
        W6[Fresh context per call]
    end

    subgraph M3["Method 3 — agent.as_tool()"]
        A1[Intermediate option]
        A2[Customizable without\nfull wrapper boilerplate]
    end

    style M1 fill:#4a90d9,color:#fff
    style M2 fill:#2d6a4f,color:#fff
    style M3 fill:#6c757d,color:#fff
```

## 5. The docstring is semantic routing logic

The same principle that makes MCP tool descriptions important applies here. The orchestrator uses tool descriptions and its own reasoning to determine which specialist to invoke — no explicit routing logic is required.

```python
tools=[
    security_assistant,
    networking_assistant,
    database_assistant,
]
```

Given the query "Why can't my Kubernetes pod connect to PostgreSQL?", the model reasons over the tool descriptions and may invoke both networking_assistant and database_assistant.

```mermaid
flowchart TD
    Q["Why can't my Kubernetes pod\nconnect to PostgreSQL?"]

    Q --> ORC[Orchestrator\nreasons over tool descriptions]

    ORC -->|Network layer concern| NA[networking_assistant]
    ORC -->|Database layer concern| DA[database_assistant]

    NA --> R1[Network findings]
    DA --> R2[Database findings]

    R1 --> SYN[Orchestrator synthesizes]
    R2 --> SYN

    SYN --> ANS[Final response to user]

    style ORC fill:#4a90d9,color:#fff
    style NA fill:#2d6a4f,color:#fff
    style DA fill:#2d6a4f,color:#fff
    style SYN fill:#4a90d9,color:#fff
```

Tool descriptions guide the routing decision — they do not guarantee it. This is intelligent orchestration, not deterministic orchestration.

## 6. Context isolation

This is the most important architectural benefit of the pattern, and it maps directly to the four pillars of context engineering from Chapter 8.

```mermaid
graph TD
    subgraph OC["Orchestrator context\n~500 tokens"]
        OR1[User request]
        OR2[Delegated query]
        OR3[Specialist conclusion]
    end

    subgraph SC["Specialist context\n~20,000 tokens"]
        SP1[API responses]
        SP2[Raw documents]
        SP3[Intermediate tool results]
        SP4[Reasoning steps]
    end

    OR2 -->|Delegation| SC
    SC -->|Focused conclusion only| OR3

    style OC fill:#4a90d9,color:#fff
    style SC fill:#2d6a4f,color:#fff
```

The specialist processes thousands of tokens of noisy intermediate data and returns a small, meaningful conclusion. The orchestrator's context stays clean.

This gives us:

- Independent system prompts and tools per agent.
- Independent model configuration per role.
- More focused reasoning at each level.

One important security distinction: separate logical contexts are not automatically separate security boundaries. Agents running in the same process may still share resources, credentials, or application state. Context isolation is a reasoning benefit, not a security guarantee.

## 7. Model heterogeneity

Different agents can use different foundation models, selected for their role in the system.

```mermaid
graph TD
    subgraph Roles["Model selection by role"]
        O[Orchestrator\nPlanning and complex reasoning\n→ Capable, higher cost]
        S[Specialist\nDomain-specific capabilities\n→ Matched to task]
        SU[Summarizer\nText compression\n→ Low cost]
        E[Evaluator\nQuality and policy assessment\n→ Matched to judgment task]
    end

    style O fill:#4a90d9,color:#fff
    style S fill:#2d6a4f,color:#fff
    style SU fill:#6c757d,color:#fff
    style E fill:#6c757d,color:#fff
```

This is a design option, not a universal rule. Sometimes the specialist performs the most demanding reasoning and warrants the stronger model. For educational labs, Nova Micro is appropriate for both roles.

## 8. Silent sub-agents and callbacks

Setting callback_handler=None on a specialist suppresses its intermediate output from reaching the user. The orchestrator provides the user-facing response; the specialist executes silently.

Silent execution does not mean unobservable execution. Individual agents can still be instrumented with traces, logs, and metrics — which becomes particularly relevant when integrating OpenTelemetry with AgentCore Runtime.

## 9. Nested execution and cost risk

```mermaid
flowchart TD
    U[User request] --> OL[Orchestrator\nagent loop]
    OL --> SL[Specialist\nagent loop]
    SL --> WF[web_fetch]
    WF -->|May trigger| AL[Additional\nLLM calls]

    OL -->|Unbounded?| COST1[Orchestrator cost]
    SL -->|Unbounded?| COST2[Specialist cost]
    AL -->|Unbounded?| COST3[Nested cost]

    style COST1 fill:#e63946,color:#fff
    style COST2 fill:#e63946,color:#fff
    style COST3 fill:#e63946,color:#fff
```

Limiting only the orchestrator does not automatically constrain its specialists. Each nested loop must carry its own explicit execution budget. The supplied sample code uses expensive model identifiers, unrestricted web fetching, and no shared execution budget — it requires revision before use.

Recommended lab structure:

```text
Lab  | Objective
-----|--------------------------------------------------------------------
10.1 | Direct agent composition with local tools
10.2 | Custom @tool wrapper with isolated context and controlled execution
```

Both labs should use predictable local tools, inexpensive models, and limits covering both parent and child agents.

## 10. The Brunnsparken scenario revisited

```mermaid
graph TD
    TO[Travel orchestrator\nUnderstand and delegate]

    TO --> LA[Location agent\nNearby restaurants]
    TO --> FA[Food agent\nVegetarian options]
    TO --> BA[Booking agent\nAvailability]

    LA --> GW[MCP / AgentCore Gateway]
    FA --> GW
    BA --> GW

    GW --> API1[Maps API]
    GW --> API2[Menus API]
    GW --> API3[Reservations API]

    style TO fill:#4a90d9,color:#fff
    style LA fill:#2d6a4f,color:#fff
    style FA fill:#2d6a4f,color:#fff
    style BA fill:#2d6a4f,color:#fff
    style GW fill:#6c757d,color:#fff
```

The distinction between an agent and an ordinary tool: a tool performs an operation; a specialist agent can reason about how to perform an entire delegated task.

## 11. Deployment architectures with Amazon Bedrock AgentCore

```mermaid
graph TD
    subgraph A["Option A — Local composition"]
        RT[AgentCore Runtime]
        RT --> SO[Strands Orchestrator]
        SO --> SPA[Specialist A]
        SO --> SPB[Specialist B]
        SO --> SPC[Specialist C]
    end

    subgraph B["Option B — Distributed composition"]
        RTO[AgentCore Runtime\nOrchestrator]
        RTO -->|Network invocation| RTA[Runtime A\nSpecialist A]
        RTO -->|Network invocation| RTB[Runtime B\nSpecialist B]
        RTO -->|Network invocation| RTC[Runtime C\nSpecialist C]
    end

    style RT fill:#4a90d9,color:#fff
    style SO fill:#4a90d9,color:#fff
    style RTO fill:#4a90d9,color:#fff
    style SPA fill:#2d6a4f,color:#fff
    style SPB fill:#2d6a4f,color:#fff
    style SPC fill:#2d6a4f,color:#fff
    style RTA fill:#2d6a4f,color:#fff
    style RTB fill:#2d6a4f,color:#fff
    style RTC fill:#2d6a4f,color:#fff
```

In Option B, specialists can be independently deployed and operated. AgentCore Runtime supports HTTP, MCP, and A2A protocols for distributed integration. Gateway can also expose Runtime agents as callable targets.

Protocol and infrastructure distinctions:

```text
Concept         | Responsibility
----------------|--------------------------------------
Agents as Tools | Delegation architecture pattern
MCP             | Tool integration protocol
A2A             | Agent-to-agent communication protocol
Runtime         | Managed execution environment
Gateway         | Managed capability access layer
```

A2A is not mandatory for multi-agent systems. The instructor's entire example uses local Python composition without any agent-to-agent network protocol.

## 12. Complete architectural vocabulary

```mermaid
graph TD
    subgraph Reasoning["Reasoning layer"]
        AG[Agent\nAutonomous reasoning unit]
        OR[Orchestrator\nDelegation and coordination]
        SP[Specialist\nFocused domain reasoning]
    end

    subgraph Pattern["Pattern layer"]
        AT[Agents as Tools\nRequest/response delegation]
    end

    subgraph Context["Context layer"]
        CI[Context isolation\nSeparation of working context]
        MH[Model heterogeneity\nModel selection per role]
    end

    OR -->|delegates via| AT
    AT -->|invokes| SP
    SP -->|returns conclusion to| OR
    CI -->|enables| OR
    MH -->|configures| OR
    MH -->|configures| SP

    style OR fill:#4a90d9,color:#fff
    style SP fill:#2d6a4f,color:#fff
    style AT fill:#6c757d,color:#fff
```

## 13. Chapter takeaway

The Agents as Tools pattern is request/response delegation. The orchestrator retains control throughout. Specialists are encapsulated reasoning units that process a delegated task and return a focused result.

The two properties that make this architecturally valuable are context isolation — the orchestrator never accumulates the specialist's working noise — and composability — any agent can be wrapped as a tool and composed into a larger system without modifying its internals.

Course progress: 10 of 14 chapters — 71% complete.

Next: Chapter 11 — Graph Workflows. Expect strong parallels with AWS Step Functions.
