# Lesson 11 — Multi-Agent Patterns: Graph Workflows

## 1. Agents as Tools versus Graph

The fundamental difference between the two patterns is who controls the execution flow.

```mermaid
graph TD
    subgraph AT["Agents as Tools — Lesson 10"]
        LLM[Supervisor LLM\nDecides dynamically\nwhich specialist to invoke]
        LLM --> S1[Specialist A]
        LLM --> S2[Specialist B]
        LLM --> S3[Specialist C]
    end

    subgraph GR["Graph — Lesson 11"]
        GE[Graph engine\nResolves dependencies\ndefined by the developer]
        GE --> N1[Node A]
        GE --> N2[Node B]
        GE --> N3[Node C]
    end

    style LLM fill:#4a90d9,color:#fff
    style GE fill:#2d6a4f,color:#fff
```

```text
| Dimension      | Agents as Tools            | Graph                                 |
|----------------|----------------------------|---------------------------------------|
| Flow control   | LLM controls delegation    | Graph engine controls flow            |
| Execution path | Dynamic                    | Predefined dependencies               |
| Supervisor     | Central supervisor agent   | Not required                          |
| Fan-out        | LLM delegates sequentially | Engine runs nodes concurrently        |
| Fan-in         | LLM aggregates results     | Condition gate or implicit dependency |
| Observability  | Manual instrumentation     | SDK-native metrics                    |
```

In a graph, the developer defines the orchestration. The agents retain intelligence within their individual tasks. This is a hybrid of deterministic software and probabilistic AI.

## 2. Three fundamental graph concepts

```text
| Concept | Responsibility                         |
|---------|----------------------------------------|
| Node    | An execution unit — typically an agent |
| Edge    | A dependency between execution units   |
| Graph   | The complete execution structure       |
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

## 3. Sequential versus graph orchestration — the same pipeline, two implementations

The multilingual report pipeline — summarize in English, translate to French and Swedish, combine into a report — was implemented both ways in this lesson. The comparison makes the three key differences concrete.

### Sequential orchestration

The orchestrator calls each agent in Python one after another. The fan-out to French and Swedish is logical, not concurrent — two back-to-back function calls that happen to receive the same input. The fan-in is manual: the orchestrator assembles the formatted string itself before passing it to the report writer. No observability is built in.

```mermaid
flowchart TD
    TASK[Assembled task prompt\ntopic + reference material] --> SU

    subgraph SU_NODE["1 turn"]
        SU[summarizer_agent\nSummarize into one English sentence]
    end

    SU -->|english_summary| FANOUT{Logical fan-out\ntwo sequential Python calls\nsame input, back-to-back}

    FANOUT -->|str english_summary| FR

    subgraph FR_NODE["1 turn"]
        FR[french_translator_agent\nTranslate to French]
    end

    FANOUT -->|str english_summary| SW

    subgraph SW_NODE["1 turn"]
        SW[swedish_translator_agent\nTranslate to Swedish]
    end

    FR -->|french_translation| FANIN{Manual fan-in\norchestrator assembles\nformatted string}
    SW -->|swedish_translation| FANIN
    SU -->|english_summary| FANIN

    FANIN --> RW

    subgraph RW_NODE["1 turn"]
        RW[report_writer_agent\nCombine into 3-line report]
    end

    RW --> METRICS[Metrics inspected manually\nafter all four agents complete\nstop_reason · accumulated_usage]
    RW --> OUT[Final multilingual report\nLine 1: English\nLine 2: French\nLine 3: Swedish]

    style TASK fill:#4a90d9,color:#fff
    style FANOUT fill:#6c757d,color:#fff
    style FANIN fill:#6c757d,color:#fff
    style OUT fill:#2d6a4f,color:#fff
    style METRICS fill:#e63946,color:#fff
```

### Graph orchestration

The graph engine runs french and swedish concurrently — both receive the summarizer output simultaneously, not sequentially. The fan-in is a condition gate: report_dependencies_complete checks state.results at runtime and only fires the report writer when all three upstream nodes carry Status.COMPLETED. Graph-level observability is collected automatically by the SDK.

```mermaid
flowchart TD
    TASK[Assembled task prompt\ntopic + reference material] --> GE

    GE[GraphBuilder\nentry: summarize\nmax_node_executions: 4\nexecution_timeout: 120s · node_timeout: 60s]

    GE --> SU[summarize\nsummarizer_agent]

    SU -->|Real concurrent fan-out\nboth nodes receive input simultaneously| FR[french\nfrench_translator_agent]
    SU -->|Real concurrent fan-out\nboth nodes receive input simultaneously| SW[swedish\nswedish_translator_agent]

    FR -->|condition gate| COND{report_dependencies_complete\nsummarize AND french AND swedish\nall Status.COMPLETED?}
    SW -->|condition gate| COND
    SU -->|condition gate| COND

    COND -->|No — gate holds| WAIT[Wait\nremaining nodes still executing]
    COND -->|Yes — gate opens| RW[report\nreport_writer_agent]

    RW --> GUARD{graph_result.status\n== Status.COMPLETED?\nreport in results?}
    GUARD -->|No| ERR[RuntimeError\nGraph failed or\nreport node missing]
    GUARD -->|Yes| OUT[Final multilingual report\nLine 1: English\nLine 2: French\nLine 3: Swedish]

    RW --> METRICS[SDK-native metrics\nexecution_order · execution_time\naccumulated_usage · per-node output\nstop_reason · usage]

    style TASK fill:#4a90d9,color:#fff
    style GE fill:#6c757d,color:#fff
    style COND fill:#4a90d9,color:#fff
    style WAIT fill:#6c757d,color:#fff
    style OUT fill:#2d6a4f,color:#fff
    style ERR fill:#e63946,color:#fff
    style METRICS fill:#e63946,color:#fff
```

### The three differences that matter

```text
| Dimension     | Sequential                                                  | Graph                                                                                |
|---------------|-------------------------------------------------------------|--------------------------------------------------------------------------------------|
| Fan-out       | Logical — two back-to-back Python calls with the same input | Real — engine runs both translators simultaneously                                   |
| Fan-in        | Manual — orchestrator assembles the formatted string        | Condition gate — report_dependencies_complete fires when all upstream nodes complete |
| Observability | None built in — inspect manually after all agents complete  | SDK collects execution_order, execution_time, accumulated_usage automatically        |
```

## 4. The instructor's graph implementation

Four specialized agents with fan-out and fan-in applied to a research pipeline:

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

## 5. How context passes between agents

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

## 6. Sequential versus parallel execution — latency

The same four agents, two execution models. Parallel execution reduces latency without reducing inference costs — all four agents still execute, the analyst and summarizer simply run concurrently rather than sequentially.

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

This mirrors the streaming principle from Lesson 4: latency is reduced, total compute is unchanged.

## 7. Graph safety controls

```python
builder.set_max_node_executions(4)   # Prevent uncontrolled node revisits
builder.set_execution_timeout(120)   # Overall graph time limit in seconds
builder.set_node_timeout(60)         # Individual node time limit in seconds
```

And after execution, always validate before consuming the result:

```python
if graph_result.status != Status.COMPLETED:
    raise RuntimeError(f"Graph execution failed: {graph_result.status}")

if "report" not in graph_result.results:
    raise RuntimeError("The report writer did not execute.")
```

Deterministic controls around probabilistic agents — the same principle applied throughout the course.

## 8. Validated definitions

```text
| Term                     | Definition                                                                                                               |
|--------------------------|--------------------------------------------------------------------------------------------------------------------------|
| Node                     | An execution unit in a graph — typically a Strands agent                                                                 |
| Edge                     | A directed dependency between two nodes — the downstream node waits for the upstream node to complete                    |
| Fan-out                  | One node feeding multiple downstream nodes — independent nodes can execute concurrently                                  |
| Fan-in                   | Multiple upstream nodes feeding one downstream node — the downstream node waits for all of them                          |
| Logical fan-out          | Two sequential calls that happen to receive the same input — not true parallelism                                        |
| Real fan-out             | Concurrent execution by the graph engine — both nodes receive input simultaneously                                       |
| Condition gate           | A predicate evaluated by the graph engine that controls whether a downstream node fires                                  |
| Context isolation        | Each agent maintains its own working context — downstream nodes receive labeled outputs, not full conversation histories |
| SDK-native observability | Graph-level metrics collected automatically: execution_order, execution_time, accumulated_usage                          |
```