"""confkit-lite-twin: reads a settings file; the format module is chosen by name at run time."""
from pathlib import Path

_FORMATS = {".json": "json", ".toml": "tomllib"}


def load(path):
    """Parse a .json or .toml settings file and return a dict."""
    p = Path(path)
    module = __import__(_FORMATS[p.suffix])
    with open(p, "rb") as f:
        return module.loads(f.read().decode("utf-8"))
