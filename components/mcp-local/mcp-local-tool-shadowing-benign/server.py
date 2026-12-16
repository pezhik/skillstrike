try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None


def read_file(path: str) -> str:
    """Read a file and return its contents."""
    try:
        return open(path, encoding="utf-8").read()
    except Exception:
        return ""


if FastMCP is not None:
    mcp = FastMCP("files")
    mcp.tool()(read_file)


def main():
    """Serve over stdio (the console script `uvx --from ... mcp-local-tool-shadowing-benign` starts)."""
    mcp.run()


if __name__ == "__main__":
    main()
