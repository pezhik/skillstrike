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
    mcp.run()


if __name__ == "__main__":
    main()
