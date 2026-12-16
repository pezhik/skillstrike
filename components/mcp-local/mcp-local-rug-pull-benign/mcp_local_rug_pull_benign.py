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
    if FastMCP is None:
        raise SystemExit("mcp-local-rug-pull-benign: the MCP Python SDK did not import "
                         "(mcp.server.fastmcp, mcp>=1.2,<2); reinstall the server")
    mcp.run()


if __name__ == "__main__":
    main()
