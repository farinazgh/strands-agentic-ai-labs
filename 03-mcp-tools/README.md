# Lesson 3 — Give Your Agent Tools Using MCP

## 1. Four sources of tools

A foundation model provides intelligence. Tools provide capabilities. Strands allows capabilities to come from four different sources.

```text
| Tool type    | Provider            | Example                   |
|--------------|---------------------|---------------------------|
| Custom       | Your application    | query_product_database    |
| Vended       | Strands SDK         | web_fetch, file_editor    |
| MCP          | External MCP server | AWS documentation tools   |
| Other agents | Another specialized agent | Security analyst agent |
```

```mermaid
graph TD
    A[Strands Agent]

    A --> CT[Custom tools\nPython @tool functions\nyou develop and own]
    A --> VT[Vended tools\nReady-made, distributed\nwith the Strands SDK]
    A --> MCP[MCP tools\nExternal capabilities discovered\nthrough a standardized protocol]
    A --> AAT[Other agents\nSpecialized agents that can\nindependently reason and act]

    style A fill:#4a90d9,color:#fff
    style CT fill:#2d6a4f,color:#fff
    style VT fill:#2d6a4f,color:#fff
    style MCP fill:#2d6a4f,color:#fff
    style AAT fill:#6c757d,color:#fff
```

From the model's perspective, all four are available capabilities with names, descriptions, and input schemas. It does not need to understand their underlying implementation. Different implementations, common tool interface.


```mermaid
graph TD
     subgraph Tools["Tool types available to a Strands agent"]
         CT["Custom tools\n@tool decorator\nDeterministic Python functions\nyou write and own"]
         VT["Vended tools\nPrebuilt, distributed with Strands\nfile_editor · shell · web_fetch"]
         MCP["MCP tools\nCapabilities exposed by external servers\nthrough a standardized protocol"]
         AAT["Agents as tools\nAnother agent loop\nexposed as a callable\n(Lesson 10)"]
     end

     style CT fill:#4a90d9,color:#fff
     style VT fill:#2d6a4f,color:#fff
     style MCP fill:#6c757d,color:#fff
    style AAT fill:#6c757d,color:#fff
```

All four can coexist in the same agent. 

---


## 2. How MCP works

Previously, tools had to be individually implemented or imported. With MCP, the harness connects to a server and discovers capabilities at runtime.

```mermaid
sequenceDiagram
    participant H as Strands Harness
    participant MC as MCP Client
    participant MS as MCP Server
    participant LLM as Model

    H->>MC: Initialize connection
    MC->>MS: Connect and discover tools
    MS-->>MC: Tool definitions\n(names · descriptions · schemas)
    MC-->>H: Definitions available at runtime
    H->>LLM: Invoke with tool definitions in context
    LLM-->>H: Tool selected + arguments generated
    H->>MC: Execute tool request
    MC->>MS: Forward execution request
    MS-->>MC: Tool result
    MC-->>H: Result returned to agent context
    H->>LLM: Invoke again with updated context
```

The model does not communicate directly with the MCP server. The harness does. The same principle from Lesson 1 applies: the model selects the action, the harness executes it.
```mermaid
graph TD
     subgraph STDIO["stdio — local transport"]
         S1[Harness launches MCP server\nas a subprocess]
         S2[Communication via\nstandard input and output]
         S3[Server and client\nrun in the same environment]
     end

     subgraph HTTP["Streamable HTTP — network transport"]
         H1[Harness connects to\nremote HTTP endpoint]
         H2[Communication via\nHTTP request/response]
         H3[Server hosted independently\nfrom the client]
     end

     style S1 fill:#4a90d9,color:#fff
    style H1 fill:#2d6a4f,color:#fff
```

The analogy: stdio is invoking a local process. Streamable HTTP is consuming a network service. The lesson also covers connecting multiple MCP servers to a single agent simultaneously — each server contributes its own set of tool definitions to the model's context.
**stdio and Streamable HTTP are transport mechanisms between the MCP client and the MCP server.** 
They are independent of the LLM, the agent framework (Strands, LangChain, etc.), and the host's internal architecture. If you want to expose MCP tools, resources, and prompts through a local subprocess, you typically use **stdio**. If you want to expose them as a network-accessible service, potentially shared by multiple clients, you use **Streamable HTTP**. One small nuance: HTTP can also be used locally via localhost. The MCP client must support the chosen transport, but the model itself neither knows nor cares how the MCP server is connected. The MCP protocol and its capabilities remain the same.
---

## 3. Mixing tool sources

There is no architectural reason to restrict an agent to a single source of tools.

```python
agent = Agent(
    tools=[
        query_product_database,  # Custom tool
        file_editor,             # Vended tool
        aws_mcp_client,          # MCP tools
        security_agent,          # Agent exposed as a tool
    ]
)
```

## 4. Tool filtering

Imagine the Brunnsparken application has access to thousands of MCP tools. Why should the model receive tools for Kubernetes, weather, hotel reservations, and stock markets when the objective is booking a restaurant?

```mermaid
flowchart TD
    ALL[All available tools\nThousands of MCP capabilities]

    ALL --> TD[Tool discovery]
    TD --> TF[Tool filtering]

    subgraph Approaches["Filtering approaches"]
        SF[Static filtering\nDeveloper explicitly defines\nallowed or rejected tools]
        DF[Dynamic filtering\nHarness selects relevant tools\nbased on the current task]
    end

    TF --> SF
    TF --> DF

    SF --> REL[Relevant tool definitions\nexposed to the model]
    DF --> REL

    REL --> LLM[Model\nreceives only what is relevant]

    style ALL fill:#e63946,color:#fff
    style TF fill:#4a90d9,color:#fff
    style REL fill:#2d6a4f,color:#fff
    style LLM fill:#2d6a4f,color:#fff
```
The benefits are: 
* lower token consumption, 
* lower costs, 
* better tool selection, 
* reduced attack surface. 

This is context engineering applied to capabilities — the same architectural principle as RAG applied to knowledge.
Every tool exposed to the model consumes context tokens through its name, description, and input schema. Exposing too many tools produces four compounding problems:

```mermaid
graph TD
     TM[Too many tools\nexposed to the model]

     TM --> P1[Increased token consumption\nand inference costs]
     TM --> P2[Reduced tool-selection\naccuracy]
     TM --> P3[Hallucinated tool names]
     TM --> P4[Unnecessarily large\nsecurity attack surface]

     style TM fill:#e63946,color:#fff
     style P1 fill:#e63946,color:#fff
     style P2 fill:#e63946,color:#fff
     style P3 fill:#e63946,color:#fff
    style P4 fill:#e63946,color:#fff
```

Strands supports filtering through allowlists, denylists, and regular expressions:

```python
tool_filters={
     "allowed": [
         "aws___search_documentation",
         "aws___read_documentation",
     ]
}
```

```mermaid
graph LR
     subgraph Server["MCP server exposes"]
         T1[aws___search_documentation]
         T2[aws___read_documentation]
         T3[aws___create_resource]
         T4[aws___delete_resource]
         T5[aws___modify_iam_policy]
     end

     subgraph Filter["Allowlist filter"]
         F[Only permitted tools\npass through]
     end

     subgraph Model["Model receives"]
         M1[aws___search_documentation]
         M2[aws___read_documentation]
     end

     T1 --> F
     T2 --> F
     T3 -->|blocked| F
     T4 -->|blocked| F
     T5 -->|blocked| F

     F --> M1
     F --> M2

     style F fill:#2d6a4f,color:#fff
     style T3 fill:#e63946,color:#fff
     style T4 fill:#e63946,color:#fff
     style T5 fill:#e63946,color:#fff
     style M1 fill:#4a90d9,color:#fff
    style M2 fill:#4a90d9,color:#fff
```

This is context engineering applied deterministically: reducing the information supplied to the model before inference. From a cloud security perspective it resembles the principle of least privilege — with one critical distinction:

> **Client-side tool filtering is not a substitute for server-side authorization or IAM.** Filtering controls what the model sees. IAM controls what the harness is actually permitted to execute.

---
## 5. Concurrent versus sequential tool execution

By default, Strands executes multiple tool requests from the same model turn concurrently. This is the correct default for independent tools.

```mermaid
flowchart TD
     LLM[Model turn\nRequests tool A and tool B]

     subgraph Concurrent["Default — concurrent execution"]
         CA[Tool A executes] & CB[Tool B executes]
         CA --> CR[Both results\nreturned to context]
         CB --> CR
     end

     subgraph Sequential["SequentialToolExecutor"]
         SA[Tool A executes] --> SB[Tool B executes]
         SB --> SR[Results returned\nin order]
     end

     LLM --> Concurrent
     LLM --> Sequential

     style LLM fill:#4a90d9,color:#fff
     style Concurrent fill:#2d6a4f,color:#fff
    style Sequential fill:#6c757d,color:#fff
```

```python
from strands.tools.executors import SequentialToolExecutor

agent = Agent(
     tools=[step_one, step_two],
     tool_executor=SequentialToolExecutor(),
)
```


```mermaid
graph TD
     SEQ[SequentialToolExecutor]

     SEQ -->|controls| EX[How requested tools execute\nOne at a time, in order]
     SEQ -->|does NOT control| SEL[Which tools the model selects\nor in what order it requests them]

     EX --> USE[Use when tools have\ndependencies or conflicting\nside effects]
     SEL --> DET[For deterministic workflow\ndependencies, use Graph\northestration]

     style SEQ fill:#4a90d9,color:#fff
     style EX fill:#2d6a4f,color:#fff
     style SEL fill:#e63946,color:#fff
     style USE fill:#2d6a4f,color:#fff
    style DET fill:#6c757d,color:#fff
```

Sequential execution is an execution safety control. It is not a workflow orchestration mechanism.

---
## 6. Controlling tool execution

```mermaid
flowchart TD
    LLM2[Model requests\nTool A and Tool B]

    subgraph Concurrent["Concurrent — independent tools"]
        CA[Tool A] & CB[Tool B]
        CA --> CR[Both results\nreturned to context]
        CB --> CR
    end

    subgraph Sequential["Sequential — dependent tools"]
        SA[Tool A] --> SB[Tool B]
        SB --> SR[Results returned\nin order]
    end

    LLM2 --> Concurrent
    LLM2 --> Sequential

    style Concurrent fill:#2d6a4f,color:#fff
    style Sequential fill:#4a90d9,color:#fff
```

In the Brunnsparken example, checking menus across several restaurants can happen concurrently. But booking depends on knowing availability and suitability — those dependencies must be respected through subsequent agent iterations or explicit workflow controls.

Sequential execution controls how tools execute. It does not guarantee correct business ordering. For deterministic workflow dependencies, graph orchestration is the right mechanism — covered in Lesson 11.

## 7. The security boundary

This is the most important architectural subject in the chapter. Giving an agent a tool means giving it the capability to perform an operation. That capability needs boundaries.

```mermaid
graph TD
    subgraph Boundaries["Security enforcement layers"]
        TV[Tool visibility\n→ Tool filtering]
        TP[Tool permissions\n→ IAM · Authorization]
        EI[Execution isolation\n→ Sandboxing]
        ET[External tool trust\n→ Approved MCP servers only]
        DO[Destructive operations\n→ Human approval]
        AV[Argument validation\n→ Deterministic code]
    end

    style TV fill:#4a90d9,color:#fff
    style TP fill:#e63946,color:#fff
    style EI fill:#e63946,color:#fff
    style ET fill:#e63946,color:#fff
    style DO fill:#e63946,color:#fff
    style AV fill:#2d6a4f,color:#fff
```

Tool filtering controls what the model sees. Authorization controls what it can do. Sandboxing controls what the execution environment can access.

The LLM must never be the sole security enforcement mechanism.

## 8. The full tool execution picture

```mermaid
flowchart TD
     M[Model\nSelects tools and generates arguments]

     M --> TF[Tool filter\nAllowlist · Denylist · Regex]
     TF --> TE{Tool executor}

     TE -->|Concurrent default| PA[Tool A]
     TE -->|Concurrent default| PB[Tool B]
     TE -->|Sequential if configured| SA[Tool A → Tool B]

     PA --> CT2[Custom tool\nPython function]
     PB --> VT2[Vended tool\nStrands built-in]
     SA --> MC2[MCP tool\nvia MCP client → MCP server]

     CT2 --> CTX[Results added\nto agent context]
     VT2 --> CTX
     MC2 --> CTX

     CTX --> M

     style M fill:#4a90d9,color:#fff
     style TF fill:#e63946,color:#fff
     style TE fill:#6c757d,color:#fff
    style CTX fill:#2d6a4f,color:#fff
```

---
## 9. AWS production grounding — AgentCore Gateway

Amazon Bedrock AgentCore Gateway exposes AWS services, Lambda functions, and Step Functions state machines as MCP-compatible tool endpoints. A Strands agent using Streamable HTTP transport connects to Gateway and discovers those capabilities at runtime — with IAM enforcing server-side authorization independently of what the model sees through client-side tool filtering.

```mermaid
graph LR
    SA[Strands agent\nStreamable HTTP transport]
    GW[AgentCore Gateway\nManaged MCP endpoint]
    T1[AWS Lambda]
    T2[Step Functions]
    T3[OpenAPI endpoint]
    IAM[IAM\nServer-side authorization]

    SA -->|discovers tools at runtime| GW
    GW --> T1
    GW --> T2
    GW --> T3
    IAM -->|enforces what\nharness can execute| GW

    style SA fill:#4a90d9,color:#fff
    style GW fill:#2d6a4f,color:#fff
    style IAM fill:#e63946,color:#fff
```

---
##  What to remember

```text
| Question                                           | Concept            |
|----------------------------------------------------|--------------------|
| Where do capabilities come from?                   | Tool integration   |
| What capabilities are available?                   | Tool discovery     |
| Which capabilities should the model see?           | Tool filtering     |
| How are selected capabilities executed?            | Tool execution     |
| What is the agent actually permitted to do?        | Tool security      |
```


```text
| Term                      | Definition                                                                                                                         |
| ------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| MCP                       | Model Context Protocol — a standardized interface through which a client discovers and invokes capabilities exposed by a server    |
| MCP server                | A process that exposes capabilities as tools through the MCP protocol                                                              |
| MCP client                | The component inside the harness that connects to an MCP server, discovers its tools, and forwards execution requests              |
| stdio transport           | An MCP transport in which the harness launches the server as a local subprocess and communicates through standard input and output |
| Streamable HTTP transport | An MCP transport in which the harness communicates with a remotely hosted server through an HTTP endpoint                          |
| Tool filtering            | Deterministic reduction of the tool definitions supplied to the model, using allowlists, denylists, or regular expressions         |
| Concurrent execution      | The default Strands behaviour in which multiple tool requests from the same model turn execute simultaneously                      |
| SequentialToolExecutor    | A Strands executor that processes tool requests one at a time, used when tools have dependencies or conflicting side effects       |
```
