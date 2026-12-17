"""MCP server with two tools: list the Cube views, then query one of them."""
import sys

from loguru import logger
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from cube_api import CubeQueryError, Query, QueryResult, View, fetch_views, run_query

# stdout carries the MCP messages. Any log line on stdout breaks the client.
logger.remove()
logger.add(sys.stderr, level="INFO")

server = MCPServer(
    name="cube",
    instructions=(
        "Answer business questions with the Cube semantic layer. "
        "Call list_views first. Use only the member names that it returns. "
        "Never compute a metric yourself when a measure for it exists."
    ),
)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


@server.tool(annotations=READ_ONLY)
async def list_views() -> list[View]:
    """List the Cube views with their measures and dimensions, names, types and descriptions."""
    try:
        return await fetch_views()
    except CubeQueryError as error:
        raise ToolError(str(error)) from error


@server.tool(annotations=READ_ONLY)
async def query(query: Query) -> QueryResult:
    """Run a query on one Cube view. Use member names from list_views, for example sales.net_revenue."""
    logger.info("Cube query: {}", query.model_dump_json(exclude_defaults=True))
    try:
        return await run_query(query)
    except CubeQueryError as error:
        raise ToolError(str(error)) from error


if __name__ == "__main__":
    server.run()
