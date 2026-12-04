# Lab 04 — Callbacks and Streaming

## 1. callbacks_streaming.py

- Callbacks decouple agent execution from event consumption and presentation.
- They determine to what extent we keep the consumer informed during agent execution.
- Default callback: display incremental text chunks and tool announcements.
- Custom callback: application-defined event handling. Our implementation displays complete assistant messages.
- Disabled callback (None): suppress intermediate callback output and capture the final result.
- A complete assistant message does not necessarily mean the agent loop has finished.
- Callbacks do not change model inference, tool selection or tool execution.
- Silent mode is useful for sub-agents whose output is consumed by an orchestrator.
- Independent print() statements inside tools are unaffected by callbacks.

## 2. async_streaming.py

- stream_async() exposes agent events through an asynchronous iterator.
- Callback handler: SDK pushes events to a registered function.
- Async iterator: application explicitly consumes events.
- Important event types:
  - data: incremental model-generated text.
  - current_tool_use: tool selection and streamed tool-use information.
  - message: completed conversation message.
  - result: final agent execution result.
- async def defines a coroutine.
- async for consumes an asynchronous iterator.
- await suspends the coroutine until an awaitable is ready.
- asyncio.run() creates, manages and closes the event loop.
- Asynchronous I/O allows other coroutines to execute while waiting for inference.
- Asynchronous execution does not necessarily mean parallel execution.

## 3. fastapi_streaming.py

- Expose the agent through an HTTP endpoint.
- Create an independent agent per HTTP request.
- Replace print(event["data"]) with yield event["data"].
- StreamingResponse delivers text chunks incrementally to the HTTP consumer.
- Uvicorn manages the event loop; asyncio.run() is not required.
- Our implementation streams plain text over HTTP, not structured SSE.
- Same agent, same asynchronous streaming mechanism, different consumer.

## 4. Architectural Takeaways

- Streaming improves perceived latency, not necessarily inference duration.
- Bedrock ConverseStream supports incremental model responses.
- Callbacks are comparable to Java event listeners (Observer pattern).
- Async iterators are comparable to consuming reactive streams.
- Callbacks control event consumption; RETURN_CONTROL delegates tool execution to the application.
- Streaming provides execution visibility but does not replace distributed tracing or OpenTelemetry.
- Model-generated planning text and tool announcements need not be exposed to end users.

## 5. Cost Management

- Explicitly configure Amazon Nova Micro instead of relying on the default model.
- Limit model output to 512 tokens per inference request.
- Streaming and callbacks do not inherently require additional inference calls.
- Multiple inference calls remain possible within a single agent invocation.
- The additional execution budgets from common.py are not applied in these labs.
