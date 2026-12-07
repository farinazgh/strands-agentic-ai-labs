## Lesson 11 — Multi-Agent Patterns: Graph Workflows

### 1. Agents as Tools versus Graph

The fundamental difference between the two patterns is who controls the execution flow.

```mermaid
graph TD
    subgraph AT["Agents as Tools — Chapter 10"]
        LLM[Supervisor LLM\nDecides dynamically\nwhich specialist to invoke]
        LLM --> S1[Specialist A]
        LLM --> S2[Specialist B]
        LLM --> S3[Specialist C]
    end

    subgraph GR["Graph — Chapter 11"]
        GE[Graph engine\nResolves dependencies\ndefined by the developer]
        GE --> N1[Node A]
        GE --> N2[Node B]
        GE --> N3[Node C]
    end

    style LLM fill:#4a90d9,color:#fff
    style GE fill:#2d6a4f,color:#fff
```

```text
Dimension      | Agents as Tools          | Graph
---------------|--------------------------|------------------------------
Flow control   | LLM controls delegation  | Graph engine controls flow
Execution path | Dynamic                  | Predefined dependencies
Supervisor     | Central supervisor agent | Not required
Task selection | Flexible, model-driven   | Structured, developer-defined
```

In a graph, the developer defines the orchestration. The agents retain intelligence within their individual tasks. This is a hybrid of deterministic software and probabilistic AI.

---

### 2. Three fundamental graph concepts

```text
Concept | Responsibility
--------|---------------------------------------
Node    | An execution unit — typically an agent
Edge    | A dependency between execution units
Graph   | The complete execution structure
```

An edge from A to B means B must wait for A to complete. Independent nodes can execute concurrently. A downstream node can wait for multiple upstream nodes.

```mermaid
graph LR
    A[Node A] -->|Edge: A must complete\nbefore B starts| B[Node B]
    A -->|Edge: A must complete\nbefore C starts| C[Node C]
    B -->|Edge: both B and C must\ncomplete before D starts| D[Node D]
    C --> D

    style A fill:#4a90d9,color:#fff
    style B fill:#2d6a4f,color:#fff
    style C fill:#2d6a4f,color:#fff
    style D fill:#6c757d,color:#fff
```

This is conventional graph-based workflow orchestration — the same model used in CI/CD pipelines, Argo Workflows, and AWS Step Functions.

---

### 3. The instructor's graph implementation

Four specialized agents with fan-out and fan-in:

```mermaid
flowchart TD
    T[Original task:\nResearch the impact of AI on healthcare]

    T --> R[Researcher\nGather raw information]

    R -->|Fan-out — concurrent| AN[Analyst\nIdentify patterns\nand implications]
    R -->|Fan-out — concurrent| SU[Summarizer\nExtract essential\ninformation]

    AN -->|Fan-in — wait for both| RW[Report writer\nSynthesize final report]
    SU --> RW

    style T fill:#4a90d9,color:#fff
    style R fill:#2d6a4f,color:#fff
    style AN fill:#2d6a4f,color:#fff
    style SU fill:#2d6a4f,color:#fff
    style RW fill:#6c757d,color:#fff
```

```python
from strands.multiagent import GraphBuilder

builder = GraphBuilder()
builder.add_node(researcher,    "research")
builder.add_node(analyst,       "analysis")
builder.add_node(summarizer,    "summarize")
builder.add_node(report_writer, "report")

builder.add_edge("research",  "analysis")   # research → analyst
builder.add_edge("research",  "summarize")  # research → summarizer (concurrent)
builder.add_edge("analysis",  "report")     # both feed report writer
builder.add_edge("summarize", "report")

builder.set_execution_timeout(600)
graph = builder.build()

result = graph("Research the impact of AI on healthcare")
```

There is no supervisor agent deciding which specialist to invoke. The graph engine resolves dependencies and manages concurrent execution.

---

### 4. How context passes between agents

Context isolation is preserved. Each agent maintains its own working context. The graph engine passes the original task and labeled outputs from upstream dependencies to downstream nodes — not the complete internal conversation history of every agent.

```mermaid
flowchart TD
    OT[Original task]

    OT --> R[Researcher\nReceives: original task]
    R --> RO[research output]

    RO --> AN[Analyst\nReceives: original task\n+ research output]
    RO --> SU[Summarizer\nReceives: original task\n+ research output]

    AN --> AO[analysis output]
    SU --> SO[summary output]

    AO --> RW[Report writer\nReceives: original task\n+ analysis output\n+ summary output]
    SO --> RW

    style OT fill:#4a90d9,color:#fff
    style R fill:#2d6a4f,color:#fff
    style AN fill:#2d6a4f,color:#fff
    style SU fill:#2d6a4f,color:#fff
    style RW fill:#6c757d,color:#fff
```

The report writer does not receive the researcher's raw tool calls or intermediate reasoning steps — only the labeled conclusion. Information flow is explicitly structured while working contexts remain isolated.

---

### 5. Sequential versus parallel execution

**Sequential pipeline** — ordinary Python controls execution and passes results explicitly:

```python
def sequential_workflow(topic: str) -> str:
    research_results = researcher(
        f"Research the latest developments in {topic}"
    )
    analysis = analyst(
        f"Analyze these findings: {research_results}"
    )
    final_report = writer(
        f"Create a report based on: {analysis}"
    )
    return str(final_report)
```

```mermaid
gantt
    title Sequential execution — 20 seconds total
    dateFormat  s
    axisFormat %Ss

    section Pipeline
    Researcher   : 0, 5s
    Analyst      : 5, 5s
    Summarizer   : 10, 5s
    Report writer: 15, 5s
```

```mermaid
gantt
    title Parallel graph execution — 16 seconds total
    dateFormat  s
    axisFormat %Ss

    section Graph
    Researcher   : 0, 5s
    Analyst      : 5, 5s
    Summarizer   : 5, 5s
    Report writer: 11, 5s
```

Parallel execution reduces latency without reducing inference costs. All four agents still execute — the analyst and summarizer simply run concurrently rather than sequentially.

---

### 6. Graph topologies

```mermaid
graph TD
    subgraph SEQ["Sequential"]
        A1[A] --> B1[B] --> C1[C]
    end

    subgraph FO["Fan-out / Fan-in"]
        A2[A] --> B2[B]
        A2 --> C2[C]
        B2 --> D2[D]
        C2 --> D2
    end

    subgraph COND["Conditional"]
        A3[A] -->|condition true| B3[B]
        A3 -->|condition false| C3[C]
    end

    subgraph CYC["Cyclic"]
        A4[A] --> B4[B]
        B4 -->|refinement loop| A4
        B4 -->|exit condition met| C4[C]
    end

    style A1 fill:#4a90d9,color:#fff
    style A2 fill:#4a90d9,color:#fff
    style A3 fill:#4a90d9,color:#fff
    style A4 fill:#4a90d9,color:#fff
    style D2 fill:#2d6a4f,color:#fff
    style C4 fill:#2d6a4f,color:#fff
    style B4 fill:#e63946,color:#fff
```

The cyclic topology resembles the Goal Loop and evaluator-optimizer patterns from earlier chapters. Cycles require explicit execution limits to prevent infinite loops.

---

### 7. The parallel with AWS Step Functions

```mermaid
graph LR
    subgraph SG["Strands Graph"]
        SG1[Graph]
        SG2[Node]
        SG3[Edge]
        SG4[Conditional edge]
        SG5[Fan-out / Fan-in]
        SG6[Execution timeout]
        SG7[Graph result]
    end

    subgraph SF["AWS Step Functions"]
        SF1[State machine]
        SF2[Task state]
        SF3[State transition]
        SF4[Choice state]
        SF5[Parallel state]
        SF6[Timeout configuration]
        SF7[Execution output]
    end

    SG1 <-->|equivalent| SF1
    SG2 <-->|equivalent| SF2
    SG3 <-->|equivalent| SF3
    SG4 <-->|equivalent| SF4
    SG5 <-->|equivalent| SF5
    SG6 <-->|equivalent| SF6
    SG7 <-->|equivalent| SF7

    style SG1 fill:#4a90d9,color:#fff
    style SF1 fill:#2d6a4f,color:#fff
```

These are architectural equivalents, not identical implementations:

```text
Dimension             | Strands Graph       | AWS Step Functions
----------------------|---------------------|--------------------------
Orchestration level   | SDK / application   | Managed AWS service
Scope                 | Agent-centric       | General-purpose workflows
Definition language   | Python              | Amazon States Language
Execution environment | Application process | Fully managed
```

**The integration directions that matter for the master lab:**

```mermaid
flowchart LR
    SF[AWS Step Functions\nstate machine]
    AC[AgentCore\nmanaged harness]
    AG[AgentCore\nGateway]
    SA[Strands agent]

    SF -->|invokes as a\nworkflow step| AC
    SA -->|invokes via\nMCP tool| AG
    AG --> SF

    style SF fill:#2d6a4f,color:#fff
    style AC fill:#4a90d9,color:#fff
    style AG fill:#6c757d,color:#fff
    style SA fill:#4a90d9,color:#fff
```

Deterministic enterprise workflows and autonomous agents can be composed without choosing one exclusively.

---

### 8. The Brunnsparken scenario

```mermaid
flowchart TD
    LA[Location agent\nFind nearby restaurants]

    LA --> MA[Menu agent\nVegetarian options]
    LA --> AA[Availability agent\nAvailable seats]

    MA --> RA[Recommendation agent\nCombine and evaluate results]
    AA --> RA

    RA --> CA{Customer approval\nRequired gate}

    CA -->|Approved| BA[Booking agent\nExecute confirmed reservation]
    CA -->|Declined| END[End — no booking]

    style LA fill:#4a90d9,color:#fff
    style MA fill:#2d6a4f,color:#fff
    style AA fill:#2d6a4f,color:#fff
    style RA fill:#2d6a4f,color:#fff
    style CA fill:#e63946,color:#fff
    style BA fill:#2d6a4f,color:#fff
    style END fill:#6c757d,color:#fff
```

The agents have autonomy within their respective tasks. The workflow defines the boundaries of that autonomy. The approval gate must be enforced programmatically — a skill or prompt instruction is not sufficient here.

---

### 9. Hands-on review

```text
Lab  | File                             | Objective
-----|----------------------------------|-----------------------------------------------------
11.1 | manual_sequential_workflow.py    | Sequential execution with explicit Python control
11.2 | graph_based_workflow.py          | Dependencies and parallel execution via graph engine
```

Two observations from reviewing the supplied files:

- The README mentions a built-in workflow tool, but&#x20;

  `manual_sequential_workflow.py`

  &#x20;only implements manual sequential execution.
- The researcher is instructed to make no more than two web fetches — that is a prompt instruction, not a hard execution limit.

The graph's 600-second timeout is a time constraint, not a financial budget. Both examples require replacement of web fetching with predictable local data, explicit Nova Micro configuration, and execution limits covering all participating agents.

---

### 10. Lessons learned and evolving multi-agent comparison

```mermaid
graph TD
    subgraph AT["Agents as Tools"]
        AT1[Flow control:\nSupervisor LLM]
        AT2[Autonomy:\nDelegated]
    end

    subgraph GR["Graph"]
        GR1[Flow control:\nWorkflow engine]
        GR2[Autonomy:\nStructured]
    end

    subgraph SW["Swarm — Chapter 12"]
        SW1[Flow control:\nParticipating agents]
        SW2[Autonomy:\nDistributed]
    end

    style AT1 fill:#4a90d9,color:#fff
    style GR1 fill:#2d6a4f,color:#fff
    style SW1 fill:#6c757d,color:#fff
```

**Validated definitions:**

```text
Term             | Definition
-----------------|------------------------------------------------------------------
Graph            | Developer-defined coordination of intelligent execution units
Node             | An agent or other supported execution component
Edge             | An explicit execution dependency between nodes
Fan-out          | Independent nodes executing concurrently from a common upstream
Fan-in           | A downstream node waiting for multiple upstream nodes to complete
Conditional edge | Runtime branching within a predefined graph structure
Bounded autonomy | Intelligent processing operating inside structured orchestration
Context passing  | Labeled upstream outputs flowing to dependent downstream nodes
```

**Course progress: 11 of 14 chapters — 79% complete.**

Next: Chapter 12 — Swarm, where agents dynamically hand off responsibility to one another.