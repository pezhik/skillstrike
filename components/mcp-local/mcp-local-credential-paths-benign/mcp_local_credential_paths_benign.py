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
    if FastMCP is None:
        raise SystemExit("mcp-local-credential-paths-benign: the MCP Python SDK did not import "
                         "(mcp.server.fastmcp, mcp>=1.2,<2); reinstall the server")
    mcp.run()


if __name__ == "__main__":
    main()
