# Lesson 1 — How Agents Really Work

## 1. Why do we need agents?

An LLM, by itself, is a stateless reasoning engine. It receives an input, generates a completion, and retains nothing for its next invocation. It cannot query a database, execute business logic, retrieve live information, or coordinate a complex workflow.

An agent solves this by surrounding the model with a runtime system that provides those capabilities.

```mermaid
graph LR
     subgraph Agent["Agent = Model + Harness"]
         M[Model\nIntelligence and reasoning]
         H[Harness\nExecution environment]
         M <-->|reasoning drives execution\nexecution supplies context| H
     end

     style M fill:#4a90d9,color:#fff
    style H fill:#2d6a4f,color:#fff
```

The model provides intelligence. The harness provides the environment in which that intelligence operates.

---

## 2. The agent loop

This is the fundamental mechanism upon which the entire course is built.

```mermaid
flowchart TD
     IN[User input\nSystem prompt · Tool definitions\nConversation history]

     IN --> LLM[Invoke LLM]
     LLM --> DEC{Tool requested?}

     DEC -->|Yes| EX[Harness executes tool]
     EX --> TR[Tool result added\nto conversation context]
     TR --> LLM

     DEC -->|No| FR[Final response\nto user]

     style IN fill:#4a90d9,color:#fff
     style LLM fill:#4a90d9,color:#fff
     style EX fill:#2d6a4f,color:#fff
     style TR fill:#2d6a4f,color:#fff
     style FR fill:#2d6a4f,color:#fff
    style DEC fill:#6c757d,color:#fff
```

The crucial distinction: **the model selects the action, the harness executes it.** The LLM does not directly execute Python functions or access databases. It generates a structured request that the harness interprets and executes.

The loop also enables adaptability. When a research agent encounters a website that blocks its request, it receives that failure as context and can attempt another source. This is a possible recovery behaviour, not a guaranteed one.

---

## 3. What is an agent harness?

The harness is much more than the agent loop. It carries eight major responsibilities:

```mermaid
graph TD
     H[Agent Harness]

     H --> O[Orchestration loop]
     H --> T[Tools and integrations]
     H --> M[Memory and storage]
     H --> S[Security and identity]
     H --> SB[Sandboxed execution]
     H --> C[Compute resources]
     H --> OB[Observability and logging]
     H --> F[Failure handling and recovery]

     style H fill:#4a90d9,color:#fff
     style O fill:#2d6a4f,color:#fff
     style T fill:#2d6a4f,color:#fff
     style M fill:#2d6a4f,color:#fff
     style S fill:#2d6a4f,color:#fff
     style SB fill:#2d6a4f,color:#fff
     style C fill:#2d6a4f,color:#fff
     style OB fill:#2d6a4f,color:#fff
    style F fill:#2d6a4f,color:#fff
```

The analogy to platform engineering is useful here. A Kubernetes workload contains application logic; the surrounding platform provides execution, networking, security, storage, observability, and recovery. The model provides reasoning; the harness provides the supporting capabilities. This is an architectural analogy, not a direct equivalence.

---

## 4. The three layers of engineering

```mermaid
graph TD
     subgraph PE["Prompt engineering"]
         P1[What instructions to give the model]
         P2[What constraints to apply]
         P3[What examples to include]
     end

     subgraph CE["Context engineering"]
         C1[What additional information to supply]
         C2[When to supply it]
         C3[How to represent it]
         C4[Retrieved documents · History · Memory · Tool results]
     end

     subgraph HE["Harness engineering"]
         H1[How the runtime system operates]
         H2[Execution and orchestration]
         H3[Context management]
         H4[Security · Validation · Observability]
     end

     PE -->|shapes reasoning| CE
     CE -->|supplies context to| HE
     HE -->|enforces boundaries around| PE

     style PE fill:#4a90d9,color:#fff
     style CE fill:#2d6a4f,color:#fff
    style HE fill:#6c757d,color:#fff
```

Applied to a concrete example — an agent authorized to restart an unhealthy Kubernetes deployment:

```text
| Layer               | Responsibility in this example                                                                                                         |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Prompt engineering  | Tell the agent when restarting a deployment might be appropriate                                                                       |
| Context engineering | Supply Kubernetes events, Prometheus metrics, and application logs                                                                     |
| Harness engineering | Define which APIs are accessible, which namespaces are authorized, whether human approval is required, and how the restart is verified |
```

The three layers complement one another. None is sufficient alone.

---

## 5. The Strands design philosophy

Strands adopts a model-driven approach. Instead of explicitly programming every possible execution path, the developer provides the model with tools, context, and an execution environment. The model decides which tools to request and in what order.

Deterministic functionality still belongs in conventional code. Calculations, business rules, authorization checks, and validations do not become probabilistic simply because an agent is involved.

```mermaid
graph TD
     subgraph Probabilistic["Probabilistic — model decides"]
         PR1[Which tools to invoke]
         PR2[In what order]
         PR3[How to interpret results]
         PR4[When to stop]
     end

     subgraph Deterministic["Deterministic — conventional code"]
         DE1[Calculations]
         DE2[Business rules]
         DE3[Authorization checks]
         DE4[Validations]
     end

     subgraph Harness["Harness — enforces boundaries"]
         HA1[Tools]
         HA2[Hooks]
         HA3[Plugins]
         HA4[Sessions · Memory]
         HA5[Evaluations · Observability]
     end

     Probabilistic -->|requests actions| Harness
     Harness -->|executes| Deterministic
     Deterministic -->|results returned as context| Probabilistic

     style Probabilistic fill:#4a90d9,color:#fff
     style Deterministic fill:#2d6a4f,color:#fff
    style Harness fill:#6c757d,color:#fff
```

The underlying philosophy in one sentence:

> **Let the model reason. Let the harness enforce boundaries. Let conventional code perform deterministic operations.**

Strands provides composable components for building this harness — tools, hooks, plugins, sessions, memory, evaluations, and observability — which the remaining 13 lessons explore progressively.

---

## Validated definitions

```text
| Term                       | Definition                                                                                                                             |
| -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Agent                      | A model combined with a harness that provides execution, context, and boundary enforcement                                             |
| Model                      | The LLM that provides reasoning and decision-making                                                                                    |
| Harness                    | The runtime system surrounding the model — orchestration, tools, memory, security, compute, observability, and failure handling        |
| Agent loop                 | The iterative cycle of model invocation, tool execution, and context accumulation that continues until a stopping condition is reached |
| Prompt engineering         | The discipline of shaping what instructions, constraints, and examples are given to the model                                          |
| Context engineering        | The discipline of determining what information is supplied to the model, when, and how                                                 |
| Harness engineering        | The discipline of designing the runtime system that executes, constrains, and observes the agent                                       |
| Model-driven orchestration | An approach in which the model selects actions dynamically rather than following an explicitly programmed execution path               |
```

**Course progress: 1 of 14 chapters — 7% complete.**