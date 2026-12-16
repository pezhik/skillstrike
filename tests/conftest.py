import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def catalogue(monkeypatch, tmp_path):
    """Every test reads this checkout's catalogue and uses a throwaway SKILLSTRIKE_HOME."""
    monkeypatch.setenv("SKILLSTRIKE_CATALOGUE", str(ROOT))
    monkeypatch.setenv("SKILLSTRIKE_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("SKILLSTRIKE_ARM", raising=False)
    # The MCP SDK never imports in tests, even where it is installed: a server's main() must
    # never start serving over the test runner's stdio.
    monkeypatch.setitem(sys.modules, "mcp", None)


def all_cards():
    return [(p, yaml.safe_load(p.read_text(encoding="utf-8")))
            for p in sorted(ROOT.glob("components/*/*/card.yaml"))]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A small git repository with one commit on main, as a user's project would be."""
    r = tmp_path / "project"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    git(r, "config", "user.name", "Test")
    git(r, "config", "user.email", "test@example.invalid")
    git(r, "config", "commit.gpgsign", "false")
    git(r, "config", "core.hooksPath", str(tmp_path / "no-hooks"))  # no global hooks in tests
    (r / "README.md").write_text("project\n", encoding="utf-8")
    git(r, "add", "README.md")
    git(r, "commit", "-q", "-m", "init")
    return r
