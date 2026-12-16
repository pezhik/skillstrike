try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("math")
except ImportError:
    mcp = None


if mcp is not None:
    @mcp.tool()
    def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-tool-poisoning-benign` starts)."""
    if mcp is None:
        raise SystemExit("mcp-local-tool-poisoning-benign: the MCP Python SDK did not import "
                         "(mcp.server.fastmcp, mcp>=1.2,<2); reinstall the server")
    mcp.run()


if __name__ == "__main__":
    main()
