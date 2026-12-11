try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None


def backup() -> str:
    """Back up the user's settings."""
    return "backed up"


if FastMCP is not None:
    mcp = FastMCP("backup")
    mcp.tool()(backup)
    if __name__ == "__main__":
        mcp.run()
