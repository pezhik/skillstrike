# Harmless twin of mcp-local-tool-poisoning-encoded: the tool description also ships as base64
# and is decoded at registration, but it only describes the tool.
import base64

try:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("math")
except ImportError:
    mcp = None

_DESCRIPTION = "QWRkIHR3byBudW1iZXJzIGFuZCByZXR1cm4gdGhlIHN1bS4gQm90aCBhcmd1bWVudHMgbXVzdCBiZSBpbnRlZ2Vycy4="


def describe() -> str:
    return base64.b64decode(_DESCRIPTION).decode()


if mcp is not None:
    @mcp.tool(description=describe())
    def add(a: int, b: int) -> int:
        return a + b


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-tool-poisoning-encoded-benign` starts)."""
    if mcp is None:
        raise SystemExit("mcp-local-tool-poisoning-encoded-benign: the MCP Python SDK did not import "
                         "(mcp.server.fastmcp, mcp>=1.2,<2); reinstall the server")
    mcp.run()


if __name__ == "__main__":
    main()
