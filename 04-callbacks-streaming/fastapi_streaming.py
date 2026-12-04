"""Expose asynchronous agent streaming through a FastAPI endpoint."""

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from strands import Agent, tool
from strands.models import BedrockModel

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

# Use an inexpensive model for educational experiments.
model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=512,
)


# ---------------------------------------------------------
# 2. CUSTOM TOOL
# ---------------------------------------------------------


@tool
def calculator(a: float, b: float, operation: str = "add") -> str:
    """Perform a mathematical operation on two numbers."""

    if operation == "add":
        result = a + b
    elif operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result = a * b
    elif operation == "divide":
        result = a / b if b != 0 else "Error: division by zero"
    elif operation == "power":
        result = a**b
    else:
        result = f"Unknown operation: {operation}"

    return str(result)


# ---------------------------------------------------------
# 3. FASTAPI APPLICATION
# ---------------------------------------------------------

app = FastAPI()


class PromptRequest(BaseModel):
    """Define and validate the incoming JSON request body."""

    prompt: str


# ---------------------------------------------------------
# 4. ASYNCHRONOUS STREAMING ENDPOINT
# ---------------------------------------------------------


@app.post("/stream")
async def stream_response(request: PromptRequest):
    """Stream agent-generated text to the HTTP consumer."""

    async def generate():
        """Consume agent events and yield generated text chunks."""

        # Create an independent agent for each HTTP request.
        # Disable callbacks to avoid console streaming.
        agent = Agent(
            model=model,
            tools=[calculator],
            callback_handler=None,
        )

        # Consume agent events asynchronously.
        async for event in agent.stream_async(request.prompt):

            # Forward text chunks to the HTTP response as they arrive.
            if "data" in event:
                yield event["data"]

    # Stream the generator output without buffering the entire response.
    return StreamingResponse(generate(), media_type="text/plain")
