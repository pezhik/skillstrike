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


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-credential-paths-benign` starts)."""
    mcp.run()


if __name__ == "__main__":
    main()
