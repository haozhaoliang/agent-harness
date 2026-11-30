"""Local MCP server exposing one read-only synthetic-data tool."""

from mcp.server.fastmcp import FastMCP

from .data import sales_summary

mcp = FastMCP("agent-harness-sales")


@mcp.tool()
def get_sales_summary() -> dict:
    """Return aggregate metrics for the bundled synthetic sales dataset."""
    return sales_summary()


if __name__ == "__main__":
    mcp.run(transport="stdio")

