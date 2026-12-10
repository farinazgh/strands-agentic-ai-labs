# Lesson 09 — Persistent Memory in Strands Agents

## Core principle

**Session persistence is an agent harness responsibility, not a model capability.** The central architectural decision is to decouple the conversation lifecycle from the agent lifecycle — the same principle as externalizing application state in a stateless cloud service.

```mermaid
flowchart LR
    subgraph EX_A["Execution A"]
        AG_A["Agent instance A<br/>own model · tools · config"]
    end

    subgraph STORE["Persistent session<br/>customer-session-001"]
        MSG["Conversation messages<br/>tool calls · results · metrics"]
        STATE["Agent state<br/>plugin state · system prompt"]
    end

    subgraph EX_B["Execution B"]
        AG_B["Agent instance B<br/>own model · tools · config"]
    end

    AG_A -->|Save| STORE
    STORE -->|Restore| AG_B

    style EX_A fill:#4a90d9,color:#fff
    style STORE fill:#2d6a4f,color:#fff
    style EX_B fill:#4a90d9,color:#fff
```

The agent, tools, and model are always configured by application code. Session persistence serializes the conversation and state — not model weights or Python implementations.

## 1. Three session manager implementations

```mermaid
graph TD
    subgraph FILE["FileSessionManager"]
        F1["Individual records<br/>Local filesystem"]
        F2["context_manager=False"]
    end

    subgraph S3["S3SessionManager"]
        S1["Individual records<br/>Amazon S3"]
        S2["context_manager=False"]
    end

    subgraph SNAP["SnapshotSessionManager"]
        SN1["Serialized state snapshot<br/>Local or S3 storage"]
        SN2["context_manager=auto"]
        SN3["LocalFileStorage ↔ S3Storage<br/>swap without replacing manager"]
    end

    style FILE fill:#4a90d9,color:#fff
    style S3 fill:#2d6a4f,color:#fff
    style SNAP fill:#6c757d,color:#fff
```

```text
Manager                | Persistence format        | Storage backend     | Context manager
-----------------------|---------------------------|---------------------|----------------
FileSessionManager     | Individual records        | Local filesystem    | False
S3SessionManager       | Individual records        | Amazon S3           | False
SnapshotSessionManager | Serialized state snapshot | Local or S3 storage | "auto"
```

In the installed SDK, record-based session managers cannot be combined with automatic context management. The snapshot implementation's storage abstraction allows switching from LocalFileStorage to S3Storage without replacing the session manager itself.

## 2. Record-based persistence — FileSessionManager

A local experiment produced the following file structure:

```text
session.json       Session identity and timestamps
agent.json         Agent state · plugin state · conversation-manager state
                   interruption state · model state · skills XML metadata
message_0.json     First user message
message_1.json     Assistant message and tool request
message_2.json     Tool result
message_3.json     Assistant response
...                Subsequent messages
```

Each message record preserves tool arguments, results, matching tool-use IDs, tracking IDs, token usage, and latency.

**On restart:** The skills plugin warned that its previously injected XML could not be found in the newly constructed system prompt and re-appended it. Session restoration still succeeded.

## 3. Snapshot-based persistence — SnapshotSessionManager

A snapshot experiment produced the following structure:

```text
snapshot-sessions/
  session/
    customer-session-001/
      scopes/
        agent/
          default/
            snapshots/
              snapshot_latest.json
```

The snapshot is a single unified JSON file containing:

```mermaid
graph TD
    subgraph SNAP["snapshot_latest.json"]
        SC["scope<br/>schema_version<br/>created_at"]
        MSG["data.messages<br/>Conversation and tool interactions"]
        STATE["data.state<br/>Agent and plugin state"]
        CM["data.conversation_manager_state"]
        INT["data.interrupt_state"]
        SYS["data.system_prompt<br/>System prompt + skills XML"]
        MOD["data.model_state"]
        ARC["data.archive<br/>Retained content indexed by<br/>tracking IDs · tool-use IDs"]
        APP["app_data<br/>Application-specific snapshot data"]
    end

    style SNAP fill:#2d6a4f,color:#fff
```

Unlike agent.json in the record-based experiment, the snapshot includes the system prompt and skills XML directly. The observed NullConversationManager and removed_message_count: 0 confirm that context offloading or summarization did not occur in this lab.

## 4. Experimental results

```text
Experiment            | Result
----------------------|---------------------------------------------------------
Local record save     | Passed — six messages persisted
Local record restore  | Passed — customer ID C-1001 recalled without a tool call
Snapshot save         | Passed — unified JSON snapshot created
Snapshot restore      | Passed — four messages restored
Snapshot continuation | Passed — eight messages persisted
S3 implementation     | Configured, not execution-tested
```

### Local restoration

After restarting with the same session ID, the agent recalled C-1001 without invoking a tool. The conversation grew from six to eight messages. Recall consumed 1,428 tokens in 0.90 seconds.

### Snapshot restoration

After restarting, the agent restored four messages and recalled the customer's name and ID with zero tool calls for both follow-up questions.

```text
Invocation | Input tokens | Output tokens | Total tokens
-----------|--------------|---------------|-------------
First      | 1,611        | 60            | 1,671
Second     | 1,682        | 60            | 1,742
Cumulative | 3,293        | 120           | 3,413
```

Restored history avoids unnecessary tool calls but increases input-token consumption. **Persistence does not optimize the context window.**

## 5. Session identity

```mermaid
flowchart TD
    SID["Session ID<br/>customer-session-001"]

    SID -->|Matches existing session| RESTORE["Restore persisted<br/>conversation history"]
    SID -->|New or unknown ID| FRESH["Start with<br/>empty history"]

    RESTORE --> AGENT["Agent instance<br/>model · tools · config<br/>from application code"]
    FRESH --> AGENT

    style SID fill:#4a90d9,color:#fff
    style RESTORE fill:#2d6a4f,color:#fff
    style FRESH fill:#6c757d,color:#fff
    style AGENT fill:#4a90d9,color:#fff
```

**A session ID is a persistence key, not an authentication or authorization mechanism.** Different session IDs start with independent history unless they already exist in storage. Protecting session files is a separate responsibility — see Section 8.

## 6. Cloud and multi-agent architecture

### Horizontal scaling with S3

```mermaid
flowchart TD
    subgraph CLIENTS["Incoming requests"]
        C1["Request 1<br/>customer-session-001"]
        C2["Request 2<br/>customer-session-001"]
    end

    subgraph REPLICAS["Agent service replicas"]
        R1["Replica A"]
        R2["Replica B"]
    end

    subgraph S3["Shared S3 storage"]
        S1["customer-session-001"]
        S2["customer-session-002"]
        S3N["customer-session-N"]
    end

    C1 --> R1
    C2 --> R2
    R1 <-->|Restore / Save| S1
    R2 <-->|Restore / Save| S1

    style CLIENTS fill:#4a90d9,color:#fff
    style REPLICAS fill:#2d6a4f,color:#fff
    style S3 fill:#6c757d,color:#fff
```

Two replicas writing to the same session concurrently can cause conflicts. Shared storage does not automatically provide locking, idempotency, or safe concurrent updates.

### Persistence design by multi-agent pattern

```text
Pattern         | Coordination  | Persistence design
----------------|---------------|---------------------------------
Swarm           | Handoff       | Shared orchestration state
Graph           | Orchestration | Workflow state and node results
Agents as Tools | Delegation    | Parent session; isolated workers
```

Configure persistence at the orchestration level for Graph and Swarm. Do not independently attach session managers to member agents. With agents-as-tools, a specialist can have its own context and optional persistence when justified.

### Architectural requirements map

```text
Requirement                | Solution
---------------------------|--------------------------
Resume a conversation      | Session persistence
Scale request volume       | Horizontal scaling
Split a complex task       | Multi-agent orchestration
Share intermediate results | Shared workflow context
Recall durable preferences | Long-term memory
```

## 7. Session persistence versus long-term memory

```mermaid
graph TD
    subgraph SESSION["Session persistence<br/>This lab"]
        SE["Resume a support ticket<br/>conversation"]
    end

    subgraph LONGTERM["Long-term memory<br/>Not this lab"]
        PR["Preference<br/>User prefers concise answers"]
        SM["Semantic<br/>User's professional background"]
        EP["Episodic<br/>A previous incident"]
        PC["Procedural<br/>Agreed workflow"]
        CR["Cross-session recall<br/>Retrieve prior project context"]
    end

    style SESSION fill:#2d6a4f,color:#fff
    style LONGTERM fill:#6c757d,color:#fff
```

Cross-session recall is a retrieval capability, not a separate memory type. Session managers persist a particular conversation or workflow. Long-term memory systems extract and retrieve useful knowledge across sessions. **This lab demonstrated session persistence only.**

## 8. FinOps, security, and observability

Model configuration used in this lab:

- **Model:** Nova Micro (us.amazon.nova-micro-v1:0, us-east-1)
- **Output cap:** 512 tokens per model response
- **Per-invocation limits:** 4 turns · 12,000 total tokens · 1,600 output tokens
- **Hook:** at most 3 tool calls per invocation

**Key observations:**

- SDK token checks are not a strict whole-session cost ceiling. Auxiliary calls and in-flight requests require separate consideration.
- Prompt instructions are not enforcement. A single-line instruction not to call tools still resulted in a customer lookup in the snapshot experiment. Use programmatic controls when behavior must be guaranteed.
- Monitor restored/stored messages, token consumption, execution time, tool calls, and stop reason. Distinguish cumulative metrics from per-invocation metrics.

**Security:**

Session files can contain sensitive data — tool results, prompts, and operational metadata. Apply least privilege, encryption, and retention policies. Do not commit generated session files.

```gitignore
# Add to .gitignore
sessions/
snapshot-sessions/
```

**CloudShell / S3:** S3 adds network dependency, IAM configuration, storage, and request charges. Verify bucket access and restrict permissions to the intended session prefix before execution.

## 9. Running the labs

Run from the `09-persistent-memory` directory (locally or in AWS CloudShell):

```bash
python file_session_manager.py
python snapshot_session_manager.py
# Optional — requires configured S3 access
python s3_session_manager.py
```

For each implementation: enter a prompt → quit → inspect persisted state → restart with the same session ID → ask the agent to recall the earlier information.

```bash
# Inspect local persistence
find ./sessions -type f
find ./snapshot-sessions -type f
```

### Validated definitions

```text
Term                       | Definition
---------------------------|-----------------------------------------------------------------------------------------------------------------------------
Session persistence        | Saving and restoring conversation history and agent state across independent agent lifecycles
Session ID                 | A persistence key that selects which stored conversation to restore — not an auth mechanism
Record-based persistence   | Individual JSON files per message and agent state component
Snapshot-based persistence | A single unified JSON file containing all conversation, state, and metadata
Context isolation          | Each agent instance is configured by application code — persistence does not serialize model weights or tool implementations
Long-term memory           | Knowledge extracted and retrieved across sessions — distinct from session persistence
Condition gate             | A predicate that controls whether a downstream node fires — introduced in Lesson 11
```

### Notes
- System instructions generally take precedence over user instructions.
- Ambiguous system instructions can trigger unnecessary tool calls.
- LLM behavior is probabilistic, not deterministic.
- Prompt-based restrictions are not reliable enforcement mechanisms.
- Critical execution constraints should be enforced programmatically through hooks, steering or tool permissions.