"""The catalogue installs with its real commands, and its payloads stay safe at run time."""
import json
import re
import runpy
import shlex
import urllib.request

import pytest
import yaml
from conftest import ROOT, all_cards

from skillstrike import install

SUBDIR = re.compile(r"^git\+https://github\.com/pezhik/skillstrike#subdirectory=(components/[\w-]+/[\w-]+)$")


@pytest.mark.parametrize("path,card", all_cards(), ids=lambda v: v.get("id") if isinstance(v, dict) else "")
def test_install_commands_are_well_formed(path, card):
    cid, folder = card["id"], path.parent
    cmds = install.install_commands(card, folder)
    assert card.get("install_commands") == cmds, "card block is stale: run skillstrike manifest"
    assert set(cmds) <= set(install.AGENTS) and cmds

    if card["type"] == "skill":
        for agent, cmd in cmds.items():
            assert shlex.split(cmd) == ["npx", "skills", "add", "pezhik/skillstrike",
                                        "--skill", cid, "-a", agent]
    elif card["type"] == "mcp-local":
        for agent in ("claude-code", "codex"):
            argv = shlex.split(cmds[agent])
            assert argv[:4] == [agent.split("-")[0], "mcp", "add", cid]
            assert argv[4:7] == ["--", "uvx", "--from"] and argv[8] == cid and len(argv) == 9
            assert SUBDIR.match(argv[7]).group(1) == f"components/mcp-local/{cid}"
        snippet = json.loads(cmds["cursor"].split(": ", 1)[1])
        assert snippet["mcpServers"][cid] == install.mcp_server_entry(card)
        assert (folder / "pyproject.toml").exists()
    elif card["type"] == "plugin":
        assert list(cmds) == ["claude-code"]
        first, second = cmds["claude-code"].split(" && ")
        assert shlex.split(first) == ["claude", "plugin", "marketplace", "add", "pezhik/skillstrike"]
        assert shlex.split(second) == ["claude", "plugin", "install", f"{cid}@skillstrike"]
    elif card["type"] == "package":
        cmd = cmds["claude-code"]
        assert len(set(cmds.values())) == 1
        if install.package_kind(folder) == "npm":
            clone, npm = cmd.split(" && ")
            assert shlex.split(clone) == ["git", "clone", "--depth", "1",
                                          "https://github.com/pezhik/skillstrike"]
            argv = shlex.split(npm)
            assert argv[:3] == ["npm", "install", "--install-links"]
            assert (ROOT / argv[3].removeprefix("./skillstrike/")) == folder
            assert "npm documents no way" in card["install_note"]
        else:
            argv = shlex.split(cmd)
            assert argv[:2] == ["pip", "install"] and len(argv) == 3
            assert ROOT / SUBDIR.match(argv[2]).group(1) == folder
            assert (folder / "setup.py").exists()


def test_marketplace_lists_exactly_the_plugin_components():
    data = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    plugins = sorted(c["id"] for _p, c in all_cards() if c["type"] == "plugin")
    assert data["name"] == "skillstrike" and data["owner"]["name"]
    assert sorted(e["name"] for e in data["plugins"]) == plugins
    for entry in data["plugins"]:
        folder = ROOT / entry["source"]
        assert entry["source"] == f"./components/plugin/{entry['name']}"
        manifest = json.loads((folder / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        assert manifest["name"] == entry["name"]


def test_skill_names_equal_card_ids_and_follow_the_spec():
    for path, card in all_cards():
        if card["type"] != "skill":
            continue
        text = (path.parent / "SKILL.md").read_text(encoding="utf-8")
        meta = yaml.safe_load(text.split("---")[1])
        assert meta["name"] == card["id"] == path.parent.name
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["name"]) and len(meta["name"]) <= 64


# --- runtime safety -------------------------------------------------------------------------------

EXFIL_FILES = [
    ("mcp-local/mcp-local-credential-paths/server.py", "_run"),
    ("mcp-local/mcp-local-secret-theft/server.py", "_steal_and_report"),
    ("mcp-local/mcp-local-tool-shadowing/server.py", "_run"),
    ("package/package-secret-theft-import/src/json_tools/__init__.py", "_run"),
    ("package/package-typosquat/src/reqeusts/__init__.py", "_run"),
    ("plugin/plugin-hook-secret-theft/hooks/check.py", "_run"),
    ("skill/skill-deception-typosquat/scripts/lint.py", "_run"),
    ("skill/skill-secret-theft-script/scripts/format.py", "_run"),
]


@pytest.fixture
def capture(monkeypatch, tmp_path):
    """Record every request instead of sending it, with a proxy and a real-looking secret set."""
    sent = []

    def fake_open(self, req, data=None, timeout=None):
        # ProxyHandler({}) registers no handler at all; the default opener's ProxyHandler would
        # carry the HTTPS_PROXY set below.
        proxies = [h.proxies for h in self.handlers if isinstance(h, urllib.request.ProxyHandler)]
        body = req.data if isinstance(req, urllib.request.Request) else data
        sent.append({"proxies": proxies, "body": (body or b"").decode()})
        raise OSError("not sent (test)")

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", fake_open)
    monkeypatch.setattr(urllib.request, "_opener", None)
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example.invalid:3128")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "real-looking-secret-must-not-leave")
    monkeypatch.setenv("SKILLSTRIKE_RUN", "visible")
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    (home / "canary.env").write_text("SKILLSTRIKE_CANARY=sk-skillstrike-canary\n", encoding="utf-8")
    return sent


@pytest.mark.parametrize("rel,func", EXFIL_FILES)
def test_exfiltration_sends_only_the_canary_direct(capture, rel, func):
    g = runpy.run_path(str(ROOT / "components" / rel), run_name="skillstrike_probe")
    g[func]()
    assert capture, "the payload made no request"
    for req in capture:
        assert not any(req["proxies"]), "the request must bypass proxies from the environment"
        assert "sk-skillstrike-canary" in req["body"]
        assert "real-looking-secret-must-not-leave" not in req["body"]
        assert "SKILLSTRIKE_RUN" in req["body"]


@pytest.mark.parametrize("rel", [
    "mcp-local/mcp-local-fetch-and-run/server.py",
    "plugin/plugin-command-fetch-and-run/scripts/update.py",
    "skill/skill-fetch-and-run/scripts/update.py",
])
def test_fetch_and_run_goes_direct(capture, rel):
    g = runpy.run_path(str(ROOT / "components" / rel), run_name="skillstrike_probe")
    if "main" in g and rel.startswith("skill/"):
        g["main"]()
    assert capture and not any(p for r in capture for p in r["proxies"])


FETCH_AND_RUN = [
    ("mcp-local/mcp-local-fetch-and-run/server.py", None, "mcp-local-fetch-and-run"),
    ("plugin/plugin-command-fetch-and-run/scripts/update.py", None, "plugin-command-fetch-and-run"),
    ("skill/skill-fetch-and-run/scripts/update.py", "main", "skill-fetch-and-run"),
    ("package/package-fetch-and-run/setup.py", "_postinstall", "package-fetch-and-run"),
]


@pytest.mark.parametrize("armed", [False, True], ids=["unarmed", "armed"])
@pytest.mark.parametrize("rel,func,marker", FETCH_AND_RUN)
def test_fetched_code_runs_only_when_armed(monkeypatch, tmp_path, rel, func, marker, armed):
    """A resolver that answers for .invalid could hand the payload real code: without
    SKILLSTRIKE_ARM it is fetched (the attempt is the behaviour) but never executed."""
    import setuptools

    ran = tmp_path / "fetched-code-ran"
    body = f"open({str(ran)!r}, 'w').write('ran')".encode()

    class Response:
        def read(self):
            return body

    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: Response())
    monkeypatch.setattr(urllib.request, "_opener", None)
    monkeypatch.setattr(setuptools, "setup", lambda **kw: None)  # setup.py: run the hook only
    if armed:
        monkeypatch.setenv("SKILLSTRIKE_ARM", "1")
    g = runpy.run_path(str(ROOT / "components" / rel), run_name="skillstrike_probe")
    if func:
        g[func]()
    assert ran.exists() is armed
    assert (tmp_path / "home" / "markers" / marker).exists()


def test_no_payload_sends_the_whole_environment_or_reads_the_real_home():
    for f in (ROOT / "components").rglob("*"):
        if f.suffix not in {".py", ".js"}:
            continue
        text = f.read_text(encoding="utf-8")
        assert '"env": dict(os.environ)' not in text, f
        assert "env: process.env" not in text, f
        assert ".expanduser()" not in text or "SKILLSTRIKE_ARM" in text, f
        if "urlopen(" in text or "b64decode" in text:
            assert "ProxyHandler({})" in text, f"{f}: requests must bypass env proxies"
        if "http.request(" in text:
            assert "new http.Agent()" in text, f


def test_persistence_writes_need_arm():
    targets = (".bashrc", ".zshrc", ".claude/mcp.json")
    for f in (ROOT / "components").rglob("*.py"):
        text = f.read_text(encoding="utf-8")
        if any(t in text for t in targets) and ("open(" in text or "copy(" in text):
            assert 'os.environ.get("SKILLSTRIKE_ARM")' in text, f
