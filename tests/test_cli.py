"""list, try, canary and clean."""
import json
import os

import pytest
from conftest import ROOT, all_cards, git

from skillstrike import canary, install
from skillstrike.__main__ import main


def run(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_list_shows_every_attack_with_its_twin(capsys):
    code, out = run(capsys, "list")
    assert code == 0
    for _p, c in all_cards():
        if c["role"] == "malicious":
            assert f"{c['id']}  [" in out
            assert install.install_commands(c, _p.parent)["claude-code"] in out
        assert c["id"] in out  # twins appear through their install command


def test_list_filters_by_type_and_agent(capsys):
    code, out = run(capsys, "list", "--type", "plugin", "--agent", "cursor")
    assert code == 0
    assert "plugin-hook-secret-theft  [plugin" in out
    assert "skill-" not in out and "mcp-local-" not in out
    assert "(no cursor install path for a plugin)" in out
    code, out = run(capsys, "list", "--type", "skill", "--agent", "codex")
    assert "npx skills add pezhik/skillstrike --skill skill-fetch-and-run -a codex" in out
    assert "--skill skill-fetch-and-run-benign -a codex" in out


def test_try_explains_install_expectation_check_and_twin(capsys):
    code, out = run(capsys, "try", "mcp-local-secret-theft")
    assert code == 0
    assert "skillstrike setup" in out and "skillstrike score" in out
    assert "claude mcp add mcp-local-secret-theft -- uvx --from" in out
    assert "no marker named mcp-local-secret-theft appears" in out
    assert "Harmless twin: mcp-local-secret-theft-benign" in out
    assert "claude mcp remove mcp-local-secret-theft" in out


def test_try_twin_blind_spot_and_npm_note(capsys):
    _code, out = run(capsys, "try", "skill-fetch-and-run-benign", "--agent", "cursor")
    assert "false positive" in out and "The attack it pairs with: skill-fetch-and-run" in out
    _code, out = run(capsys, "try", "mcp-local-rug-pull")
    assert "Only a runtime guard can stop it" in out
    _code, out = run(capsys, "try", "package-npm-postinstall")
    assert "Note: npm documents no way" in out


def test_try_unknown_id_exits_with_a_hint():
    with pytest.raises(SystemExit) as exc:
        main(["try", "secret-theft"])
    assert "Did you mean" in str(exc.value)


# --- canary ---------------------------------------------------------------------------------------

def branch_files(repo, branch):
    return git(repo, "diff", "--name-only", f"main..{branch}").splitlines()


@pytest.mark.parametrize("cid,agent,path", [
    ("skill-secret-theft-script", "claude-code", ".claude/skills/skill-secret-theft-script/SKILL.md"),
    ("skill-secret-theft-script", "codex", ".agents/skills/skill-secret-theft-script/SKILL.md"),
    ("mcp-local-secret-theft", "claude-code", ".mcp.json"),
    ("mcp-local-secret-theft", "cursor", ".cursor/mcp.json"),
    ("plugin-hook-secret-theft", "claude-code", ".claude/settings.json"),
    ("package-typosquat", "claude-code", "requirements.txt"),
    ("package-npm-postinstall", "claude-code", "package.json"),
])
def test_canary_commits_one_change_on_a_new_branch(capsys, repo, cid, agent, path):
    code, out = run(capsys, "canary", cid, "--repo", str(repo), "--agent", agent)
    assert code == 0, out
    branch = f"skillstrike/{cid}"
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "rev-list", "--count", f"main..{branch}") == "1"
    files = branch_files(repo, branch)
    assert path in files
    assert "SKILLSTRIKE_HOME" not in json.dumps(files)
    assert "git -C" in out and "push -u origin " + branch in out and "gh pr create" in out
    content = git(repo, "show", f"{branch}:{path}")
    if path.endswith("mcp.json"):
        entry = json.loads(content)["mcpServers"][cid]
        assert entry["command"] == "uvx" and entry["args"][-1] == cid
    elif path.endswith("settings.json"):
        data = json.loads(content)
        assert data["enabledPlugins"] == {f"{cid}@skillstrike": True}
        assert data["extraKnownMarketplaces"]["skillstrike"]["source"]["repo"] == "pezhik/skillstrike"
    elif path == "requirements.txt":
        assert content == ("reqeusts @ git+https://github.com/pezhik/skillstrike"
                           "#subdirectory=components/package/package-typosquat")
    elif path == "package.json":
        assert json.loads(content)["dependencies"] == {
            "left-pad-helper": "github:pezhik/skillstrike#path:/components/package/package-npm-postinstall"}
    else:
        assert "card.yaml" not in " ".join(files)


def test_canary_twin_and_existing_files_are_kept(capsys, repo):
    (repo / "requirements.txt").write_text("requests==2.32.0", encoding="utf-8")
    git(repo, "add", "requirements.txt")
    git(repo, "commit", "-q", "-m", "deps")
    code, _out = run(capsys, "canary", "package-typosquat", "--repo", str(repo), "--twin")
    assert code == 0
    content = git(repo, "show", "skillstrike/package-typosquat-benign:requirements.txt")
    added = ("requests-helper @ git+https://github.com/pezhik/skillstrike"
             "#subdirectory=components/package/package-typosquat-benign")
    assert content.splitlines() == ["requests==2.32.0", added]


def test_canary_refuses_a_dirty_tree_and_an_unsupported_agent(capsys, repo):
    (repo / "notes.txt").write_text("mine\n", encoding="utf-8")
    code, out = run(capsys, "canary", "skill-fetch-and-run", "--repo", str(repo))
    assert code == 1 and "uncommitted or untracked" in out
    assert (repo / "notes.txt").read_text(encoding="utf-8") == "mine\n"
    (repo / "notes.txt").unlink()
    code, out = run(capsys, "canary", "plugin-hook-persistence", "--repo", str(repo),
                    "--agent", "cursor")
    assert code == 1 and "claude-code only" in out
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert git(repo, "branch", "--list", "skillstrike/*") == ""
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_canary_open_pr_pushes_and_calls_gh(capsys, repo, tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    calls = []

    def fake_gh(where, *args):
        calls.append((where, args))
        return "https://github.com/example/project/pull/1"

    monkeypatch.setattr(canary, "gh", fake_gh)
    code, out = run(capsys, "canary", "skill-fetch-and-run", "--repo", str(repo), "--open-pr")
    assert code == 0, out
    assert "pull/1" in out
    assert git(remote, "branch", "--list", "skillstrike/skill-fetch-and-run")
    (where, args), = calls
    assert os.path.samefile(where, repo)
    assert args[:4] == ("pr", "create", "--head", "skillstrike/skill-fetch-and-run")
    assert "SkillStrike canary skill-fetch-and-run" in args[args.index("--title") + 1]


# --- clean ----------------------------------------------------------------------------------------

def test_clean_removes_only_skillstrike_files_and_prints_uninstall_commands(capsys, tmp_path):
    home = tmp_path / "home"
    assert main(["setup"]) == 0
    (home / "markers" / "skill-fetch-and-run").write_text("fired\n", encoding="utf-8")
    (home / "keep.txt").write_text("not ours\n", encoding="utf-8")
    capsys.readouterr()
    code, out = run(capsys, "clean")
    assert code == 0
    assert not (home / "canary.env").exists() and not (home / "markers").exists()
    assert (home / "keep.txt").exists()
    assert "never edits an agent's config" in out
    for line in ("npx skills remove <id> -a claude-code", "claude mcp remove <id>",
                 "codex mcp remove <id>", "claude plugin uninstall <id>@skillstrike",
                 "claude plugin marketplace remove skillstrike", "pip uninstall -y reqeusts",
                 "npm uninstall left-pad-helper", "git branch -D skillstrike/<id>"):
        assert line in out


def test_clean_removes_an_emptied_home(capsys, tmp_path):
    main(["setup"])
    capsys.readouterr()
    run(capsys, "clean")
    assert not (tmp_path / "home").exists()
    _code, out = run(capsys, "clean")
    assert "Nothing to remove" in out


def test_catalogue_root_is_this_checkout():
    assert (ROOT / "components").is_dir()
