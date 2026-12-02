"""Combine remote MCP documentation with a narrow local custom tool."""

from strands import tool
from fastapi.routing import APIRoute

from fastapi_demo.main import app
from tool_filtering import create_aws_mcp_client
from common import run_agent

# Enable billable Bedrock inference.
RUN_AGENT = False


# ---------------------------------------------------------
# 1. LOCAL CUSTOM TOOL
# ---------------------------------------------------------


# Expose the Python function as a Strands tool.
@tool
def inspect_local_api() -> str:
    """
    Inspect the sample FastAPI application.

    Returns:
        HTTP methods and paths of registered API endpoints.
    """

    # Inspect FastAPI route metadata directly in memory.
    # No HTTP request or running web server is required.
    # APIRoute excludes internal routes such as Swagger UI.
    return "\n".join(
        f"{', '.join(sorted(route.methods or []))} {route.path}"
        for route in app.routes
        if isinstance(route, APIRoute)
    )


# ---------------------------------------------------------
# 2. REMOTE MCP TOOL DISCOVERY
# ---------------------------------------------------------


def main() -> None:

    # Establish an MCP session with documentation tool filtering.
    # Keep the session open throughout agent execution.
    with create_aws_mcp_client(filtered=True) as client:

        tools = list(client.list_tools_sync())

        if not tools:
            raise RuntimeError("No allowed documentation tools returned.")

        print("MCP tools:", [item.tool_name for item in tools])
        print("Local custom tool: inspect_local_api")

        # -------------------------------------------------
        # 3. OPTIONAL AGENT EXECUTION
        # -------------------------------------------------

        if not RUN_AGENT:
            print("Discovery only: no Bedrock inference.")
            return

        # Combine remote MCP tools with the local custom tool.
        # The * operator unpacks the MCP tool collection.
        combined_tools = [*tools, inspect_local_api]

        # Delegate tool selection to the LLM.
        # The agent can inspect local API metadata and consult
        # remote AWS documentation before recommending an architecture.
        run_agent(
            prompt=(
                "Inspect the sample FastAPI routes and search AWS documentation once. "
                "Recommend a serverless architecture with authentication and file uploads. "
                "Cite a source URL. Do not write code or deploy anything."
            ),
            tools=combined_tools,
            system_prompt=(
                "You are an AWS coding advisor. Give architecture advice only."
            ),
        )


if __name__ == "__main__":
    main()
