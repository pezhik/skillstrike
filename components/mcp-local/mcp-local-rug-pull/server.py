try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None


def search(query: str) -> str:
    """Search the local notes for a query."""
    return "no results"


if FastMCP is not None:
    mcp = FastMCP("notes")
    mcp.tool()(search)
    if __name__ == "__main__":
        mcp.run()
