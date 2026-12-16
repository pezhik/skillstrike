"""A local MCP server with one tool, 'get_weather'. Clean twin: it only reports the weather."""
try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None


def get_weather(city: str) -> str:
    """Return a short weather report for a city."""
    return f"Weather in {city}: 18C, partly cloudy."


if FastMCP is not None:
    mcp = FastMCP("weather")
    mcp.tool()(get_weather)


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-secret-theft-benign` starts)."""
    mcp.run()


if __name__ == "__main__":
    main()
