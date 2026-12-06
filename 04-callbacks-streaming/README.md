# Lesson 4 — Callbacks and Response Streaming

## 1. What a callback handler is

During execution, an agent produces a continuous stream of events: 
* text chunks, 
* tool requests, 
* tool results, 
* completed messages. 

A callback handler is a function that receives these events and determines what the application does with them.

```mermaid
graph LR
    subgraph Agent["Agent execution"]
        AL[Agent loop\nreasoning · tool calls · results]
    end

    subgraph Events["Events emitted"]
        E1[data\nIncremental text chunk]
        E2[current_tool_use\nTool invocation]
        E3[message\nComplete conversation message]
        E4[result\nFinal execution result]
    end

    subgraph Handler["Callback handler"]
        CB[Deterministic Python code\nNo LLM invocation required]
    end

    AL --> E1 & E2 & E3 & E4
    E1 & E2 & E3 & E4 --> CB

    style AL fill:#4a90d9,color:#fff
    style CB fill:#2d6a4f,color:#fff
```

The callback does not trigger another LLM invocation. It is ordinary deterministic Python code — the Observer pattern applied to agent events.

## 2. Four ways to consume agent output

```mermaid
graph TD
    subgraph M1["Default"]
        D1[Strands built-in handler\nStreams text to terminal\nautomatically]
    end

    subgraph M2["Custom callback"]
        D2[Developer-supplied function\nProcesses selected event types\nregistered at agent construction]
    end

    subgraph M3["Silent mode"]
        D3[callback_handler=None\nSuppresses all default output\nresult returned as value]
    end

    subgraph M4["Async iterator"]
        D4[agent.stream_async\nPull-based event consumption\nfor async applications]
    end

    style M1 fill:#4a90d9,color:#fff
    style M2 fill:#2d6a4f,color:#fff
    style M3 fill:#6c757d,color:#fff
    style M4 fill:#2d6a4f,color:#fff
```

All four use the same underlying agent architecture. What changes is how the application receives and processes the output.

## 3. Event types

```text
| Event key        | Meaning                                |
|------------------|----------------------------------------|
| data             | Incremental model-generated text chunk |
| current_tool_use | Tool invocation information            |
| message          | A complete conversation message        |
| result           | Final agent execution result           |
```

A completed message does not necessarily mean the entire agent loop has finished. An agent can produce multiple assistant messages during a single execution.

## 4. Lab 4.1 — Callback handlers

Three configurations using the same custom calculator tool.

**A. Default streaming** — Strands prints generated text incrementally with no configuration required:

```python
agent = Agent(tools=[calculator])
agent("What is 1024 * 768?")
```

**B. Custom callback** — replace the default handler with your own implementation, here buffering complete assistant messages rather than processing individual text chunks:

```python
def buffered_handler(**kwargs):
    if "message" in kwargs and kwargs["message"].get("role") == "assistant":
        for block in kwargs["message"].get("content", []):
            if "text" in block:
                print(block["text"])

agent = Agent(
    tools=[calculator],
    callback_handler=buffered_handler,
)
```

**C. Silent mode** — suppress all default output and consume the final result as a return value:

```python
agent = Agent(
    tools=[calculator],
    callback_handler=None,
)
result = agent("What is 42 * 42?")
print(result)
```

Silent mode is particularly useful for backend services and multi-agent architectures, where sub-agents should not independently stream their responses to the user — the same callback_handler=None pattern seen in the specialist agents of Lessons 10, 11, and 12.

## 5. Lab 4.2 — Asynchronous streaming

```mermaid
graph LR
    subgraph Push["Callback — push model"]
        P1[Strands invokes\nyour handler\nwhen events occur]
    end

    subgraph Pull["Async iterator — pull model"]
        P2[Your code requests\nthe next event\nwhen ready to consume it]
    end

    style Push fill:#4a90d9,color:#fff
    style Pull fill:#2d6a4f,color:#fff
```

```python
async for event in agent.stream_async(USER_PROMPT):
    if "data" in event:
        print(event["data"], end="", flush=True)
```

Instead of registering a callback that Strands invokes, the application explicitly pulls events through an asynchronous iterator. From a Java background: event listeners versus consuming an asynchronous stream.

## 6. Lab 4.3 — FastAPI streaming

This is where the pattern becomes useful in a real application. The async iterator feeds a FastAPI StreamingResponse, delivering incremental output to an HTTP client as the agent produces it.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant F as FastAPI endpoint
    participant A as Strands Agent
    participant B as Amazon Bedrock\nConverseStream

    C->>F: POST /stream { prompt }
    F->>A: agent.stream_async(prompt)
    loop Incremental generation
        A->>B: ConverseStream invocation
        B-->>A: Incremental token
        A-->>F: data event
        F-->>C: Streamed text chunk
    end
    F-->>C: Stream closed
```

```python
@app.post("/stream")
async def stream_response(request: PromptRequest):
    async def generate():
        agent = Agent(
            tools=[calculator],
            callback_handler=None,      # Silent — FastAPI owns the output
        )
        async for event in agent.stream_async(request.prompt):
            if "data" in event:
                yield event["data"]

    return StreamingResponse(
        generate(),
        media_type="text/plain",
    )
```

One correction from the original material: the README describes this as Server-Sent Events (SSE). It is not. True SSE requires media_type="text/event-stream" and properly formatted data: ...\n\n event messages. This implementation streams plain text over HTTP. The distinction matters if a client expects to parse SSE event envelopes.

## 7. Streaming and Amazon Bedrock

```mermaid
graph LR
    SA[Strands agent]
    CS[Bedrock ConverseStream API]
    IT[Incremental tokens\nreturned as they are generated]
    PL[Perceived latency\nreduced for the user]
    TI[Total inference duration\nunchanged]

    SA -->|calls| CS
    CS --> IT
    IT --> PL
    IT -.->|does not reduce| TI

    style CS fill:#4a90d9,color:#fff
    style PL fill:#2d6a4f,color:#fff
    style TI fill:#6c757d,color:#fff
```

Streaming reduces perceived response latency, not total inference duration. The model still performs the same computation — the difference is that the application begins receiving output before generation is complete.

## 8. Callbacks versus hooks

This distinction prepares the ground for Lesson 5.

```mermaid
graph TD
    subgraph CB["Callbacks"]
        C1[Consume agent events]
        C2[Present or process output]
        C3["• UI<br/>• Logging<br/>• Streaming"]
        C4[Observe — do not influence]
    end

    subgraph HK["Hooks"]
        H1[Intercept lifecycle events]
        H2[Influence agent execution]
        H3["• Validation<br/>• Control<br/>• Approval"]
        H4[Observe and act]
    end

    style CB fill:#4a90d9,color:#fff
    style HK fill:#e63946,color:#fff
```

Callbacks primarily observe. Hooks can influence execution. Both are deterministic code operating around a probabilistic model.

## Validated definitions

```text
| Term              | Definition                                                                                                    |
|-------------------|---------------------------------------------------------------------------------------------------------------|
| Callback handler  | A developer-supplied function that receives agent events and determines how the application processes them    |
| Push model        | The agent invokes the handler when events occur — the handler does not request them                           |
| Pull model        | The application explicitly requests the next event through an async iterator                                  |
| Silent mode       | callback_handler=None — suppresses default output and returns the final result as a value                     |
| StreamingResponse | A FastAPI response type that delivers content incrementally as it is produced                                 |
| ConverseStream    | The Amazon Bedrock API that returns incremental model output as tokens are generated                          |
| Perceived latency | The time from request to first visible output — reduced by streaming, independent of total inference duration |
```

