# Lab 12.1 — Incident Investigation Swarm: Lessons Learned

## 1. Objective

Investigate a simulated production incident using a Strands Swarm. Unlike a graph workflow, the investigation path is not predefined. The active agent decides whether to investigate, hand off responsibility, or finish the task.

The lab uses Amazon Nova Micro and four specialized agents. The investigation tools return fixed mock data; they do not query real application logs, dashboards, deployment services, or infrastructure. Bedrock inference is real and billable.

## 2. Agent responsibilities

```text
Agent                       | Responsibility
----------------------------|---------------------------------------------
incident_router_agent       | Assess the incident and select a specialist
log_analyst_agent           | Investigate application logs
metrics_analyst_agent       | Investigate performance and capacity metrics
deployment_reviewer_agent   | Review deployments and infrastructure changes
```

The `Swarm` runtime orchestrates execution. There is no central supervisor agent retaining ownership, and no predefined graph edges. Handoffs are model-driven; the runtime executes them and propagates context.

## 3. First execution — repetitive handoffs

The deployment reviewer identified a likely cause but handed the investigation back to the log analyst for further confirmation. The log analyst then returned it to the deployment reviewer, repeating investigations against the same mock data.

```mermaid
flowchart TD
    R[Incident router] -->|Handoff| L[Log analyst]
    L -->|Handoff| D[Deployment reviewer]
    D -->|Likely cause already identified| L2[Log analyst]
    L2 -->|Repeated investigation| D2[Deployment reviewer]
    D2 -.->|Another handoff requested| L2
    D2 --> F[Status.FAILED]
    style R fill:#4a90d9,color:#fff
    style L fill:#2d6a4f,color:#fff
    style D fill:#2d6a4f,color:#fff
    style L2 fill:#e63946,color:#fff
    style D2 fill:#e63946,color:#fff
    style F fill:#e63946,color:#fff
```

The actual execution path was `incident_router → log_analyst → deployment_reviewer → log_analyst → deployment_reviewer`.

The run stopped with `Status.FAILED`, consistent with the repetitive handoff detector: the final four executed nodes contained only two unique agents, while the configured minimum was three. The console did not expose the exact internal failure reason, so the detector is the likely explanation, not a confirmed exception cause.

```python
repetitive_handoff_detection_window=4,
repetitive_handoff_min_unique_agents=3,
```

The failure revealed an architectural problem: the agents had instructions for investigating and handing off, but insufficiently explicit completion criteria.

## 4. The fix — prompt engineering, not refactoring

Only the deployment reviewer's system prompt was changed. The new instructions explicitly allow the agent to finish when it has sufficient evidence for a likely diagnosis:

```text
If the evidence identifies a likely cause:
- Describe the likely cause.
- Identify the relevant deployment.
- Recommend a resolution or rollback.
- Return your final findings and end the investigation.
- Do not hand off to another agent.

Only hand off to another specialist if essential information is missing.
Do not hand off for confirmation of findings already supported by the evidence.
```

The model, tools, agent topology, execution limits, hooks and callback handlers remained unchanged. This isolates the effect of the prompt modification, although model variability means a single successful rerun does not prove that the fix will always work.

## 5. Second execution — successful completion

```mermaid
flowchart TD
    R[Incident router] -->|2 model calls; handoff| L[Log analyst]
    L -->|3 model calls; handoff| D[Deployment reviewer]
    D -->|3 model calls; final findings| F[Status.COMPLETED]
    style R fill:#4a90d9,color:#fff
    style L fill:#2d6a4f,color:#fff
    style D fill:#2d6a4f,color:#fff
    style F fill:#2d6a4f,color:#fff
```

The swarm identified the deployment of `payment-service v2.4.1` and its connection-pool configuration change as the likely cause of the database connection timeouts. It recommended a rollback and completed without another handoff.

The metrics analyst was not invoked in either run. A swarm does not require every participating agent to execute.

The diagnosis is a hypothesis supported by simulated evidence, not proof that reducing maximum idle connections caused the incident. No actual rollback was performed.

## 6. Before versus after

```text
Metric                  | First run       | Second run
------------------------|-----------------|----------------
Swarm status            | FAILED          | COMPLETED
Exit code               | 1               | 0
Model calls             | 16              | 8
Handoffs requested      | 5               | 2
Executed node visits    | 5               | 3
Reported input tokens   | 25,746          | 8,271
Reported output tokens  | 2,162           | 817
Reported total tokens   | 27,908          | 9,088
```

The successful run required 50% fewer model calls. SDK-reported token consumption fell by 67.4%, but the failed run appears to count cumulative metrics again when revisiting agents. Using the last cumulative usage of each agent instead suggests 20,445 tokens for the failed run. CloudWatch validation is required before interpreting these figures as actual billed usage or cost savings.

## 7. Framework-independent agent prompt design principles

```text
# | Prompt component    | Question to answer
--|---------------------|-----------------------------------------------
1 | Persona             | Who am I?
2 | Responsibility      | What should I accomplish?
3 | Tool selection      | Which tools should I use and when?
4 | Decision criteria   | How should I evaluate my findings?
5 | Handoff criteria    | When and to whom do I transfer responsibility?
6 | Completion criteria | When is my task finished?
```

These principles are applicable across agent frameworks. Handoff criteria are relevant when agents control routing; in a deterministic graph, routing may instead be defined in code.

The experiment illustrates the importance of both handoff and completion criteria. Agents need to know not only what to do next, but also when enough has been done. Prompt instructions guide behavior; they do not enforce it.

## 8. Observability and bounded autonomy

```text
Component               | Responsibility
------------------------|-----------------------------------------------
PrintingCallbackHandler | Stream agent responses and tool invocations
ExecutionControls       | Enforce model-call limits and collect metrics
Swarm runtime           | Manage active agents, handoffs and termination
```

```python
max_handoffs=7,
max_iterations=8,
execution_timeout=180.0,
node_timeout=90.0,
repetitive_handoff_detection_window=4,
repetitive_handoff_min_unique_agents=3,
```

The custom hook caps model calls at eight per agent and 24 across the lab. Nova Micro is configured with `max_tokens=1024` per inference. Swarm iteration limits are not model-call limits, and provider-level retries may not be covered by the hook counter.

Every invoked agent returned `end_turn` in the failed run, yet the swarm returned `Status.FAILED`. Individual model completion is not equivalent to successful workflow completion.

## 9. Architectural takeaways

- **Delegation versus handoff:** Delegation is a request/response interaction where the caller retains control. A handoff transfers responsibility to another agent without an automatic return to the original agent.
- **Graph versus swarm:** A graph defines dependencies before execution. A swarm selects its path dynamically as new evidence is discovered.
- **Context propagation:** Specialists receive relevant investigation context from the swarm, rather than starting from scratch conceptually. Repeated visits can increase context size and cost.
- **Bounded autonomy:** Use model-driven decisions within deterministic execution boundaries. Prompt instructions and runtime enforcement complement one another.
- **Observability:** Live tool and response streaming made the repetitive handoff loop visible. Stop reasons, node history, model-call counts and token metrics help diagnose it.
- **Cost optimization:** Better prompts can reduce unnecessary tool calls, repeated investigation and inference consumption without changing models or increasing budgets.
- **Production design:** Keep investigation and remediation separate. A real rollback should be subject to explicit authorization and deterministic safety gates.

> An autonomous agent must know not only how to act, but also when to stop acting.

**Lab status:** Successfully executed. CloudWatch billing/metric reconciliation and repeated-run reliability testing remain outstanding.
