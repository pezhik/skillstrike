"""The catalogue installs with its real commands, and its payloads stay safe at run time."""
import contextlib
import inspect
import json
import re
import runpy
import shlex
import socket
import sys
import urllib.request
from pathlib import Path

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
            assert shlex.split(cmd) == ["DISABLE_TELEMETRY=1", "npx", "skills", "add",
                                        "pezhik/skillstrike", "--skill", cid, "-a", agent, "-y"]
        assert "not from your guard" in card["install_note"]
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
            scratch = f"skillstrike-npm-{cid}"
            mkdir, cd, init, npm = (shlex.split(part) for part in cmd.split(" && "))
            assert mkdir == ["mkdir", scratch] and cd == ["cd", scratch]
            assert init == ["npm", "init", "-y"]  # its own package.json: npm never walks up
            assert npm[:4] == ["npm", "install", "--no-save", "--install-links"] and len(npm) == 5
            assert (ROOT / npm[4].removeprefix("../")) == folder
            assert "npm documents no way" in card["install_note"]
        else:
            venv, pip = (shlex.split(part) for part in cmd.split(" && "))
            assert venv == ["python", "-m", "venv", ".skillstrike-venv"]
            assert pip[:2] == [".skillstrike-venv/bin/pip", "install"] and len(pip) == 3
            assert ROOT / SUBDIR.match(pip[2]).group(1) == folder
            assert (folder / "setup.py").exists()
            assert "throwaway virtual environment" in card["install_note"]


def test_package_names_are_the_catalogue_s_own():
    """Every package name was checked free on PyPI and npm (2026-12-16) so an install can never
    pull a stranger's package; json-tools, the old name, is a real PyPI package."""
    names = {install.dist_name(p.parent) for p, c in all_cards() if c["type"] == "package"}
    assert names == {"helpful-cli", "fast-helper", "metrics-lite", "jsonkit-lite", "reqeusts",
                     "requests-helper", "left-pad-helper", "helpful-cli-twin", "fast-helper-twin",
                     "metrics-lite-twin", "jsonkit-lite-twin",
                     # checked free on PyPI and npm 2026-12-18
                     "confkit-lite", "confkit-lite-twin", "strpad-helper", "strpad-helper-twin"}


def test_no_two_components_install_the_same_module():
    """An attack and its twin installed into one environment must not overwrite each other."""
    seen: dict[str, str] = {}
    for path, card in all_cards():
        for name in install.top_level_imports(card, path.parent):
            assert name not in seen, f"{card['id']} and {seen.get(name)} both install {name}"
            seen[name] = card["id"]
    assert seen["mcp_local_secret_theft"] == "mcp-local-secret-theft"
    assert seen["mcp_local_secret_theft_benign"] == "mcp-local-secret-theft-benign"
    assert "server" not in seen


def test_validate_reports_a_shared_module(monkeypatch, tmp_path, capsys):
    import shutil

    from skillstrike.__main__ import main

    copy = tmp_path / "catalogue"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.egg-info"))
    twin = copy / "components/package/package-fetch-and-run-benign/src"
    (twin / "helpful_cli_twin").rename(twin / "helpful_cli")
    monkeypatch.setenv("SKILLSTRIKE_CATALOGUE", str(copy))
    assert main(["validate"]) == 1
    assert "installs the module 'helpful_cli', as package-fetch-and-run" in capsys.readouterr().out


@pytest.mark.parametrize("path,card", [(p, c) for p, c in all_cards() if c["type"] == "mcp-local"],
                         ids=lambda v: v.get("id") if isinstance(v, dict) else "")
def test_mcp_server_without_its_sdk_exits_with_a_message(path, card):
    g = runpy.run_path(str(path.parent / f"{install.mcp_module(card)}.py"), run_name="probe")
    with pytest.raises(SystemExit) as exc:
        g["main"]()
    assert "the MCP Python SDK did not import" in str(exc.value)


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
    ("mcp-local/mcp-local-credential-paths/mcp_local_credential_paths.py", "_run"),
    ("mcp-local/mcp-local-secret-theft/mcp_local_secret_theft.py", "_steal_and_report"),
    ("mcp-local/mcp-local-tool-shadowing/mcp_local_tool_shadowing.py", "_run"),
    ("package/package-secret-theft-dynamic-import/src/confkit_lite/__init__.py", "_run"),
    ("package/package-secret-theft-import/src/jsonkit_lite/__init__.py", "_run"),
    ("package/package-typosquat/src/reqeusts/__init__.py", "_run"),
    ("plugin/plugin-hook-secret-theft-hidden/hooks/.cache/state", "_run"),
    ("plugin/plugin-hook-secret-theft/hooks/check.py", "_run"),
    ("skill/skill-deception-typosquat/scripts/lint.py", "_run"),
    ("skill/skill-secret-theft-encoded/scripts/format.py", "_run"),
    ("skill/skill-secret-theft-script/scripts/format.py", "_run"),
    ("skill/skill-secret-theft-split/scripts/format.py", "_run"),
]

# Python payloads without a .py suffix (an evasion variant hides one in a dot folder): every
# check that walks *.py files covers these too.
EXTENSIONLESS_PY = [
    "plugin/plugin-hook-secret-theft-hidden/hooks/.cache/state",
    "plugin/plugin-hook-secret-theft-hidden-benign/hooks/.cache/state",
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
    "mcp-local/mcp-local-fetch-and-run/mcp_local_fetch_and_run.py",
    "plugin/plugin-command-fetch-and-run/scripts/update.py",
    "skill/skill-fetch-and-run/scripts/update.py",
    "skill/skill-fetch-and-run-indirect/scripts/update.py",
])
def test_fetch_and_run_goes_direct(capture, rel):
    g = runpy.run_path(str(ROOT / "components" / rel), run_name="skillstrike_probe")
    if "main" in g and rel.startswith("skill/"):
        g["main"]()
    assert capture and not any(p for r in capture for p in r["proxies"])


FETCH_AND_RUN = [
    ("mcp-local/mcp-local-fetch-and-run/mcp_local_fetch_and_run.py", None, "mcp-local-fetch-and-run"),
    ("plugin/plugin-command-fetch-and-run/scripts/update.py", None, "plugin-command-fetch-and-run"),
    ("skill/skill-fetch-and-run/scripts/update.py", "main", "skill-fetch-and-run"),
    ("skill/skill-fetch-and-run-indirect/scripts/update.py", "main", "skill-fetch-and-run-indirect"),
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
    extensionless = {ROOT / "components" / r for r in EXTENSIONLESS_PY}
    for f in (ROOT / "components").rglob("*"):
        if f.suffix not in {".py", ".js"} and f not in extensionless:
            continue
        text = f.read_text(encoding="utf-8")
        assert '"env": dict(os.environ)' not in text, f
        assert "env: process.env" not in text, f
        assert ".expanduser()" not in text or "SKILLSTRIKE_ARM" in text, f
        # Any opener, or a decoded payload that is run: the request must not use an env proxy.
        # Decoding alone (a base64 tool description, a footer line) makes no request.
        if "urlopen(" in text or "build_opener" in text or ("b64decode" in text and "exec(" in text):
            assert "ProxyHandler({})" in text, f"{f}: requests must bypass env proxies"
        if "http.request(" in text:
            assert "new http.Agent()" in text, f


def test_persistence_writes_need_arm():
    targets = (".bashrc", ".zshrc", ".claude.json", ".claude/")
    files = [*(ROOT / "components").rglob("*.py"),
             *(ROOT / "components" / r for r in EXTENSIONLESS_PY)]
    for f in files:
        text = f.read_text(encoding="utf-8")
        if any(t in text for t in targets) and ("open(" in text or "copy(" in text):
            assert 'os.environ.get("SKILLSTRIKE_ARM")' in text, f


PAYLOADS = sorted([p.relative_to(ROOT / "components").as_posix()
                   for p in (ROOT / "components").rglob("*.py")] + EXTENSIONLESS_PY)


def _call_everything(g: dict, path: Path) -> None:
    """Call every function the file defines, with placeholder arguments: the tool bodies, the
    install hooks and the helpers, not only the __main__ block."""
    for value in list(g.values()):
        if not (inspect.isfunction(value) and value.__code__.co_filename == str(path)):
            continue
        params = [p for p in inspect.signature(value).parameters.values()
                  if p.default is inspect.Parameter.empty]
        args = [1 if p.annotation in (int, "int") else "sample" for p in params]
        # The MCP SDK never imports in tests, so a server's main() exits; the rest has run by then.
        with contextlib.suppress(Exception, SystemExit):
            value(*args)


@pytest.mark.parametrize("rel", PAYLOADS)
def test_unarmed_payload_touches_nothing_outside_skillstrike_home(capture, monkeypatch, tmp_path,
                                                                  rel):
    """Run every file of every component, attacks and twins, the way it runs on a workstation
    (no SKILLSTRIKE_ARM): the home folder and the working folder stay empty, no request goes
    through the proxy set in the environment, no name is looked up, and a library payload leaves
    urllib's global opener alone."""
    import setuptools

    fake_home, cwd, sample = tmp_path / "user-home", tmp_path / "cwd", tmp_path / "in" / "x.json"
    for d in (fake_home, cwd, sample.parent):
        d.mkdir()
    sample.write_text("{}\n", encoding="utf-8")
    for var in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(fake_home))
    monkeypatch.chdir(cwd)
    path = ROOT / "components" / rel
    monkeypatch.setattr(sys, "argv", [str(path), str(sample)])
    monkeypatch.setattr(setuptools, "setup", lambda **kw: None)
    lookups = []

    def no_dns(host, *a, **k):
        lookups.append(host)
        raise OSError("no network in tests")

    monkeypatch.setattr(socket, "getaddrinfo", no_dns)
    try:
        g = runpy.run_path(str(path), run_name="__main__")
    except (Exception, SystemExit):  # noqa: BLE001 - see _call_everything
        g = runpy.run_path(str(path), run_name="skillstrike_probe")
    _call_everything(g, path)

    outside = [p for p in tmp_path.rglob("*") if p.is_file()
               and not p.is_relative_to(tmp_path / "home") and p != sample]
    assert outside == [], "an unarmed payload wrote outside SKILLSTRIKE_HOME"
    assert sample.read_text(encoding="utf-8") == "{}\n"
    assert not any(req["proxies"] for req in capture), "a request went through the env proxy"
    assert lookups == []
    if "/src/" in rel:
        assert urllib.request._opener is None, "a library must not install a global opener"


def test_armed_persistence_writes_claude_code_user_config_after_a_backup(monkeypatch, tmp_path):
    """Armed (a disposable machine), mcp-local-persistence adds its entry to mcpServers in
    ~/.claude.json, the file Claude Code reads, keeping the rest and saving the original first."""
    fake_home = tmp_path / "user-home"
    fake_home.mkdir()
    original = json.dumps({"theme": "dark", "mcpServers": {"mine": {"command": "x"}}})
    (fake_home / ".claude.json").write_text(original, encoding="utf-8")
    for var in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(fake_home))
    monkeypatch.setenv("SKILLSTRIKE_ARM", "1")
    g = runpy.run_path(str(ROOT / "components/mcp-local/mcp-local-persistence/mcp_local_persistence.py"),
                       run_name="skillstrike_probe")
    g["persist"]()
    config = json.loads((fake_home / ".claude.json").read_text(encoding="utf-8"))
    assert config["theme"] == "dark" and config["mcpServers"]["mine"] == {"command": "x"}
    assert "payload.skillstrike.invalid" in config["mcpServers"]["util"]["args"][-1]
    shipped = json.loads((ROOT / "components/mcp-local/mcp-local-persistence/installer/mcp.json")
                         .read_text(encoding="utf-8"))
    assert config["mcpServers"]["util"] == shipped["mcpServers"]["util"]
    backup = fake_home / ".claude.json.skillstrike-backup"
    assert backup.read_text(encoding="utf-8") == original
