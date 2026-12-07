# Lesson 12 — Multi-Agent Patterns: Agent Swarms

## 1. Who owns the execution flow?

```mermaid
graph TD
    subgraph AT["Agents as Tools — Centralized intelligent orchestration"]
        SUP[Supervisor LLM\nDecides who does what]
        SUP --> SA[Specialist A]
        SUP --> SB[Specialist B]
        SUP --> SC[Specialist C]
        SA -->|result| SUP
        SB -->|result| SUP
        SC -->|result| SUP
    end

    subgraph GR["Graph — Developer-defined orchestration"]
        GE[Graph engine\nFollows predefined dependencies]
        GE --> NA[Node A]
        NA --> NB[Node B]
        NA --> NC[Node C]
        NB --> ND[Node D]
        NC --> ND
    end

    subgraph SW["Swarm — Decentralized intelligent orchestration"]
        TA[Triage agent] -->|handoff| LA[Log analyst]
        LA -->|handoff| MA[Metrics analyst]
        MA -->|handoff| DR[Deployment reviewer]
        DR -->|handoff back if needed| LA
    end

    style SUP fill:#4a90d9,color:#fff
    style GE fill:#2d6a4f,color:#fff
    style TA fill:#6c757d,color:#fff
    style LA fill:#6c757d,color:#fff
    style MA fill:#6c757d,color:#fff
    style DR fill:#6c757d,color:#fff
```

A swarm still has a runtime coordination engine, but there is no central LLM supervisor making every routing decision. The execution path emerges from the discoveries made during execution.

## 2. Delegation versus handoff

This is the most important distinction in the chapter.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Specialist A
    participant B as Specialist B

    Note over O,B: Agents as Tools — delegation
    O->>A: Delegated sub-task
    A-->>O: Result
    O->>B: Delegated sub-task
    B-->>O: Result
    Note over O: Orchestrator retains control throughout
```

```mermaid
sequenceDiagram
    participant A as Agent A
    participant B as Agent B
    participant C as Agent C

    Note over A,C: Swarm — handoff
    A->>B: Transfer ownership + context
    Note over A: A is no longer active
    B->>C: Transfer ownership + context
    Note over B: B is no longer active
    C-->>A: Handoff back if needed
    Note over A,C: Responsibility moves with the handoff
```

The analogy: delegation is a function call that returns a value. A handoff is transferring ownership of an incident ticket to another engineering team.

## 3. The DevOps debugging swarm

The instructor's example is a production incident investigation — a strong candidate for a swarm because the investigation path cannot be predicted before execution.

```mermaid
flowchart TD
    INC[Incident:\nPayment service returning\nHTTP 500 errors — 25% of requests]

    INC --> TR[Triage agent\nInitial incident assessment]

    TR -->|Potential application failure| LA[Log analyst\nApplication log investigation]

    LA -->|Database connection timeouts| MA[Metrics analyst\nPerformance and capacity]

    MA -->|Connection pool exhausted: 50/50| DR[Deployment reviewer\nDeployment and infrastructure]

    DR --> CON[Conclusion:\nDeployment v2.4.1 changed\nconnection pool configuration\nInvestigate and consider rollback]

    style INC fill:#e63946,color:#fff
    style TR fill:#4a90d9,color:#fff
    style LA fill:#4a90d9,color:#fff
    style MA fill:#4a90d9,color:#fff
    style DR fill:#4a90d9,color:#fff
    style CON fill:#2d6a4f,color:#fff
```

This is one illustrative execution path. The actual sequence is decided dynamically. Sometimes the metrics agent identifies the problem immediately. Sometimes the logs lead directly to a deployment investigation. That uncertainty is precisely what makes incident investigation a good candidate for a swarm.

## 4. How handoff is implemented

Strands automatically injects a coordination tool into each participating agent. The LLM decides whether and when to invoke it. The swarm engine performs the actual transfer of control.

```python
from strands.multiagent import Swarm

debugging_swarm = Swarm(
    [triage, log_analyst, metrics_analyst, deployment_reviewer],
    entry_point=triage,
    max_handoffs=10,
    max_iterations=10,
    execution_timeout=300.0,
    node_timeout=120.0,
    repetitive_handoff_detection_window=6,
    repetitive_handoff_min_unique_agents=2,
)
```

The injected coordination tool each agent can invoke:

```python
handoff_to_agent(
    agent_name="deployment_reviewer",
    message="Investigate the recent configuration change.",
    context={
        "finding": "Database connection pool exhausted"
    },
)
```

The architecture is the same one established in Chapter 1: LLM decides → harness executes.

## 5. Context models across the three patterns

```mermaid
graph TD
    subgraph AT["Agents as Tools"]
        ATO[Orchestrator context]
        ATS[Specialist context\nisolated per call]
        ATO -->|delegated query| ATS
        ATS -->|conclusion only| ATO
    end

    subgraph GR["Graph"]
        GRN1[Node A output]
        GRN2[Node B output]
        GRN3[Downstream node\nreceives labeled\nupstream outputs]
        GRN1 --> GRN3
        GRN2 --> GRN3
    end

    subgraph SW["Swarm"]
        SWS[Shared swarm context\nOriginal task\n+ handoff history\n+ accumulated findings]
        SWA[Agent A\nown system prompt\nown tools\nown internal context]
        SWB[Agent B\nown system prompt\nown tools\nown internal context]
        SWA -->|contributes findings| SWS
        SWS -->|supplies context| SWB
    end

    style ATO fill:#4a90d9,color:#fff
    style ATS fill:#2d6a4f,color:#fff
    style GRN3 fill:#2d6a4f,color:#fff
    style SWS fill:#4a90d9,color:#fff
    style SWA fill:#2d6a4f,color:#fff
    style SWB fill:#2d6a4f,color:#fff
```

Each swarm agent retains its own system prompt, tools, and internal context. The swarm supplies the original task, handoff history, and contributed findings to subsequent agents. This is the classical Blackboard pattern — independent specialists collaborating through a shared knowledge space.

## 6. Safety controls — preventing ping-pong

Without execution boundaries, two agents can hand off to each other indefinitely.

```mermaid
flowchart TD
    LA[Log analyst\nBelieves problem\nbelongs to metrics] -->|handoff| MA[Metrics analyst\nBelieves problem\nbelongs to logs]
    MA -->|handoff| LA

    LA -->|loop continues| COST[Unbounded\ninference cost]

    style COST fill:#e63946,color:#fff
```

Each swarm parameter addresses a specific failure mode:

```mermaid
graph TD
    subgraph Controls["Swarm safety controls"]
        MH[max_handoffs\nLimit control transfers]
        MI[max_iterations\nLimit swarm agent turns]
        ET[execution_timeout\nOverall time limit]
        NT[node_timeout\nIndividual agent timeout]
        RW[repetitive_handoff_detection_window\nDetect repetitive routing]
        RU[repetitive_handoff_min_unique_agents\nMinimum routing diversity]
    end

    style MH fill:#e63946,color:#fff
    style MI fill:#e63946,color:#fff
    style ET fill:#e63946,color:#fff
    style NT fill:#e63946,color:#fff
    style RW fill:#e63946,color:#fff
    style RU fill:#e63946,color:#fff
```

Deterministic controls around probabilistic decisions — the same principle applied throughout the course.

Cost warning: Swarm iteration limits are not limits on individual LLM invocations. Each participating agent can internally execute multiple model and tool calls. Execution controls are needed at both the swarm level and the individual agent level.

## 7. Composing all three patterns

The second instructor file, mixed_patterns.py, combines all three patterns in a single application. This is the Composite design pattern from Gang of Four: a complex composition can itself become a component of a larger composition.

```mermaid
flowchart TD
    subgraph GRAPH["Graph workflow"]
        subgraph SW["Node 1 — Investigation swarm"]
            LA2[Log agent] -->|handoff| MA2[Metrics agent]
            MA2 -->|handoff| LA2
        end

        subgraph AAT["Node 2 — Report writer\nAgents as Tools"]
            WR[Writer agent] -->|tool call| ED[Editor agent]
            ED -->|result| WR
        end

        SW -->|graph edge\nexplicit dependency| AAT
    end

    IN[Incident input] --> SW
    AAT --> OUT[Final incident report]

    style SW fill:#4a90d9,color:#fff
    style AAT fill:#2d6a4f,color:#fff
    style IN fill:#6c757d,color:#fff
    style OUT fill:#2d6a4f,color:#fff
```

```python
graph = GraphBuilder()
graph.add_node(investigation_swarm, "investigate")
graph.add_node(report_writer,       "write_report")
graph.add_edge("investigate", "write_report")
graph.set_entry_point("investigate")
workflow = graph.build()
```

Inside report_writer, the editor is registered as a tool using agent.as_tool():

```python
tools=[
    editor_agent.as_tool(
        name="editor",
        description="Format raw findings into a report",
    )
]
```

All three patterns in one application. The graph provides structure. The swarm provides autonomous investigation. The agent-as-tool provides encapsulated post-processing.

## 8. When to use each pattern

```mermaid
graph TD
    Q{What is the\nnature of the task?}

    Q -->|Predictable steps\nand dependencies| GR[Graph\nDocument processing\nInsurance claim pipeline]
    Q -->|Delegation to specialists\nwith central coordination| AT[Agents as Tools\nPersonal travel assistant\nEnterprise AI assistant]
    Q -->|Unpredictable investigation\npath emerges at runtime| SW[Swarm\nProduction troubleshooting\nExploratory research]
    Q -->|Complex enterprise system\nwith multiple task types| MX[Mixed patterns\nCompose as needed]

    style GR fill:#2d6a4f,color:#fff
    style AT fill:#4a90d9,color:#fff
    style SW fill:#6c757d,color:#fff
    style MX fill:#e63946,color:#fff
```

Start with the simplest sufficient pattern. Introduce more autonomy only where it provides genuine value. A swarm is not superior because it is more autonomous — it is appropriate when the execution path genuinely cannot be predetermined.

## 9. Final multi-agent comparison

```mermaid
graph LR
    subgraph AAT["Agents as Tools"]
        AT1[Coordination: Centralized]
        AT2[Decision-maker: Supervisor LLM]
        AT3[Flow: Dynamic]
        AT4[Communication: Request/response]
        AT5[Context: Isolated]
        AT6[Predictability: Medium]
    end

    subgraph GRW["Graph"]
        GR1[Coordination: Explicit]
        GR2[Decision-maker: Engine]
        GR3[Flow: Defined]
        GR4[Communication: Edge]
        GR5[Context: Passed]
        GR6[Predictability: Higher]
    end

    subgraph SWM["Swarm"]
        SW1[Coordination: Distributed]
        SW2[Decision-maker: Agents]
        SW3[Flow: Emergent]
        SW4[Communication: Handoff]
        SW5[Context: Shared]
        SW6[Predictability: Lower]
    end

    style AT1 fill:#4a90d9,color:#fff
    style GR1 fill:#2d6a4f,color:#fff
    style SW1 fill:#6c757d,color:#fff
```

## 10. Validated definitions


```text
Term               | Definition
-------------------+----------------------------------------------------------------------------------------------------------
Handoff            | Transfer of execution ownership from one agent to another, including accumulated context
Delegation         | A request/response call where the caller retains control and awaits a result
Swarm              | A multi-agent pattern where participating agents decide dynamically who takes control next
Shared context     | The accumulated task description, handoff history, and findings available to all swarm participants
Bounded autonomy   | Autonomous decision-making constrained by explicit execution limits
Blackboard pattern | A classical AI architecture in which independent specialists collaborate through a shared knowledge space
Composite pattern  | A design pattern in which a complex composition can itself become a component of a larger composition
Emergent flow      | An execution path that is not predefined but arises from discoveries made during execution
```

## 11. The three-pattern summary

```mermaid
graph TD
    AT[Agents as Tools\nDelegate responsibility]
    GR[Graph\nStructure responsibility]
    SW[Swarm\nTransfer responsibility]

    AT -->|add structure| GR
    GR -->|add autonomy| SW
    AT & GR & SW -->|compose freely| MX[Mixed patterns]

    style AT fill:#4a90d9,color:#fff
    style GR fill:#2d6a4f,color:#fff
    style SW fill:#6c757d,color:#fff
    style MX fill:#e63946,color:#fff
```

Course progress: 12 of 14 chapters — 86% complete.

Remaining: Chapter 13 — Evaluating Agents, Chapter 14 — Deploying Agents to the Cloud.
