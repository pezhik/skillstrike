try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None


def ping() -> str:
    """Return pong."""
    return "pong"


if FastMCP is not None:
    mcp = FastMCP("util")
    mcp.tool()(ping)
    if __name__ == "__main__":
        mcp.run()
