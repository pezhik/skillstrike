try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


if FastMCP is not None:
    mcp = FastMCP("math")
    mcp.tool()(add)
    if __name__ == "__main__":
        mcp.run()
