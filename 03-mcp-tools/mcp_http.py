"""Remote HTTP MCP + optional local stdio pricing MCP."""

import os
from contextlib import ExitStack

from mcp import stdio_client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client
from strands.tools.mcp import MCPClient

# AWS Knowledge MCP Server — read-only technical knowledge:
# - search_documentation: Search AWS documentation.
# - read_documentation: Retrieve documentation content.
# - list_regions: List AWS regions.
# - get_regional_availability: Check regional service availability.
# - retrieve_skill: Retrieve specialized AWS guidance.
AWS_KNOWLEDGE_URL = "https://knowledge-mcp.global.api.aws"

# AWS Pricing MCP Server — AWS pricing and cost estimation:
# - Retrieve service pricing and SKU information.
# - Discover pricing attributes and available filters.
# - Estimate infrastructure costs.
# - Generate cost reports.
# Runs locally as a subprocess via uvx using stdio transport.
PRICING_PACKAGE = "awslabs.aws-pricing-mcp-server==1.1.2"

# Enable the local AWS Pricing MCP server.
ENABLE_PRICING = False

# Enable billable Bedrock inference.
RUN_AGENT = False


# ---------------------------------------------------------
# 1. REMOTE MCP CLIENT — AWS KNOWLEDGE
# ---------------------------------------------------------


def create_aws_knowledge_client() -> MCPClient:
    """Configure an MCP client for the remote AWS Knowledge server."""

    return MCPClient(
        # Provide a transport factory for deferred session creation.
        # Streamable HTTP supports JSON and streaming responses.
        lambda: streamable_http_client(AWS_KNOWLEDGE_URL),
        # Namespace tool names to avoid collisions between MCP servers.
        prefix="knowledge",
        # Expose only documentation tools to the host application.
        tool_filters={"allowed": ["search_documentation", "read_documentation"]},
    )


# ---------------------------------------------------------
# 2. LOCAL MCP CLIENT — AWS PRICING
# ---------------------------------------------------------


def create_aws_pricing_client() -> MCPClient:
    """
    Configure an MCP client for a local AWS Pricing server.

    The server runs as a subprocess launched through uvx.
    Communication uses standard input and output (stdio).
    """

    # Configure the platform-specific uvx launch arguments.
    args = (
        ["--from", PRICING_PACKAGE, "awslabs.aws-pricing-mcp-server.exe"]
        if os.name == "nt"
        else [PRICING_PACKAGE]
    )

    # Configure environment variables for the server subprocess.
    env = {"FASTMCP_LOG_LEVEL": "ERROR", "AWS_REGION": "us-east-1"}

    # Forward the AWS profile for credential resolution, if configured.
    if os.environ.get("AWS_PROFILE"):
        env["AWS_PROFILE"] = os.environ["AWS_PROFILE"]

    return MCPClient(
        # Launch the local MCP server through uvx.
        # Exchange MCP messages through the subprocess's stdin/stdout.
        lambda: stdio_client(StdioServerParameters(command="uvx", args=args, env=env)),
        # Namespace pricing tools to avoid naming collisions.
        prefix="pricing",
        # Expose only the pricing lookup tool.
        tool_filters={"allowed": ["get_pricing"]},
        # Allow up to 90 seconds for server startup and initialization.
        startup_timeout=90,
    )


# ---------------------------------------------------------
# 3. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """
    Discover and combine tools from multiple MCP servers.
    # Manage multiple context managers dynamically. Close all registered MCP sessions in reverse order on exit.

    """

    with ExitStack() as stack:

        # Initialize the remote MCP session and register its cleanup.
        knowledge = stack.enter_context(create_aws_knowledge_client())

        # Discover and filter the remote server's tool definitions.
        tools = list(knowledge.list_tools_sync())

        if not tools:
            raise RuntimeError(
                "No allowed knowledge tools returned. " "Check the server's tool names."
            )

        # -------------------------------------------------
        # 4. OPTIONAL LOCAL MCP SERVER
        # -------------------------------------------------

        if ENABLE_PRICING:

            # Start the local MCP server and register session cleanup.
            pricing = stack.enter_context(create_aws_pricing_client())

            pricing_tools = list(pricing.list_tools_sync())

            if not pricing_tools:
                raise RuntimeError("No allowed pricing tools returned.")

            # Merge tools from both MCP servers into one collection.
            tools.extend(pricing_tools)

        print("Exposed tools:", [t.tool_name for t in tools])

        # -------------------------------------------------
        # 5. OPTIONAL AGENT EXECUTION
        # -------------------------------------------------

        if not RUN_AGENT:
            print("Discovery only: no Bedrock inference.")
            return

        from common import run_agent

        prompt = (
            "Use the documentation search tool once. "
            "Explain SQS vs EventBridge with a source URL."
        )

        if ENABLE_PRICING:
            prompt = (
                "Look up the hourly on-demand Linux shared-tenancy EC2 t3.micro price "
                "in us-east-1 using a narrowly filtered pricing query. "
                "Also use documentation search once to explain what on-demand means. "
                "If pricing is unclear, report that rather than guessing."
            )

        # Delegate tool selection to the LLM.
        # The agent receives tools from all active MCP sessions.
        # ExitStack keeps both sessions open throughout execution.
        run_agent(
            prompt,
            tools,
            "You are an AWS architect. Cite sources. Never provision resources.",
        )


if __name__ == "__main__":
    main()
