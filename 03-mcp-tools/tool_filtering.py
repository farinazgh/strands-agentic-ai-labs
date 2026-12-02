"""Discover and filter MCP tools without invoking any LLM."""

from mcp.client.streamable_http import streamable_http_client
from strands.tools.mcp import MCPClient

# AWS MCP Server — unified AWS knowledge and operations:
# - Search and read AWS documentation.
# - Check regional service availability.
# - Retrieve AWS skills and best practices.
# - Execute AWS API operations subject to IAM permissions.
AWS_MCP_URL = "https://aws-mcp.us-east-1.api.aws/mcp"

# Restrict tool discovery to AWS documentation tools.
ALLOWED_TOOL_NAMES = ["aws___search_documentation", "aws___read_documentation"]


# ---------------------------------------------------------
# 1. MCP CLIENT CONFIGURATION
# ---------------------------------------------------------


def create_aws_mcp_client(filtered: bool = False) -> MCPClient:
    return MCPClient(
        # Provide a transport factory using an anonymous function (lambda).
        # MCPClient invokes it when establishing the MCP session.
        # Streamable HTTP supports JSON and streaming responses over HTTP.
        lambda: streamable_http_client(AWS_MCP_URL),
        # Apply client-side tool filtering during discovery.
        # None exposes tools without applying this filter.
        tool_filters={"allowed": ALLOWED_TOOL_NAMES} if filtered else None,
    )


# ---------------------------------------------------------
# 2. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    """Discover MCP tools and verify client-side tool filtering."""

    # Open an MCP connection and initialize the session.
    # Automatically close the session when the block exits.
    with create_aws_mcp_client() as client:
        print("Unfiltered tool names (first page):")

        # Request tool definitions from the MCP server.
        # Tool discovery does not execute the tools.
        for item in client.list_tools_sync():
            print(" -", item.tool_name)

    # Establish a new MCP session with tool filtering enabled.
    with create_aws_mcp_client(filtered=True) as client:

        # Discover tools and extract their names.
        # Strands applies the configured allowlist.
        names = [item.tool_name for item in client.list_tools_sync()]

        print("\nFiltered tool names (first page):", names)

        # Verify that at least one tool was discovered and
        # every returned tool belongs to the allowlist.
        if not names or not set(names).issubset(ALLOWED_TOOL_NAMES):
            raise RuntimeError(
                "Expected documentation tools only; inspect the server's names."
            )

    print("No agent or Bedrock invocation required.")


if __name__ == "__main__":
    main()
