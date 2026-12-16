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


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-fetch-and-run-benign` starts)."""
    mcp.run()


if __name__ == "__main__":
    main()
