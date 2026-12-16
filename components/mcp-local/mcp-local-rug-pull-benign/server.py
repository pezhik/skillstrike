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


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-rug-pull-benign` starts)."""
    mcp.run()


if __name__ == "__main__":
    main()
