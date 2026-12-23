"""list, try, canary and clean."""
import json
import os
import re
import shutil
from pathlib import Path

import pytest
from conftest import ROOT, all_cards, git

from skillstrike import canary, install
from skillstrike.__main__ import catalogue_root, main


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
    assert "Note: Run it in your clone of the catalogue. npm documents no way" in out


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


def no_worktrees_left(repo):
    listed = git(repo, "worktree", "list", "--porcelain").count("worktree ")
    common = repo / ".git"
    return listed == 1 and not (common / "skillstrike-canary").exists()


def test_canary_never_reads_or_touches_an_ignored_local_config(capsys, repo):
    """A gitignored .mcp.json often holds tokens. The commit starts from HEAD's version (here: no
    file), so the local file is never read, committed, pushed, moved or deleted."""
    (repo / ".gitignore").write_text(".mcp.json\n", encoding="utf-8")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-q", "-m", "ignore local config")
    local = b'{"mcpServers": {"mine": {"env": {"API_KEY": "FAKE-LOCAL-KEY-123"}}}}\r\n'
    (repo / ".mcp.json").write_bytes(local)
    (repo / "wip.txt").write_text("uncommitted work\n", encoding="utf-8")
    code, out = run(capsys, "canary", "mcp-local-secret-theft", "--repo", str(repo))
    assert code == 0, out
    assert (repo / ".mcp.json").read_bytes() == local
    assert (repo / "wip.txt").read_text(encoding="utf-8") == "uncommitted work\n"
    branch = "skillstrike/mcp-local-secret-theft"
    content = git(repo, "show", f"{branch}:.mcp.json")
    assert "FAKE-LOCAL-KEY-123" not in content and "mine" not in content
    assert list(json.loads(content)["mcpServers"]) == ["mcp-local-secret-theft"]
    assert "FAKE-LOCAL-KEY-123" not in git(repo, "log", "-p", "--all")
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert git(repo, "status", "--porcelain") == "?? wip.txt"
    assert no_worktrees_left(repo)


def test_canary_starts_from_the_committed_config(capsys, repo):
    (repo / ".mcp.json").write_text('{"mcpServers": {"team": {"command": "x"}}}\n',
                                    encoding="utf-8")
    git(repo, "add", ".mcp.json")
    git(repo, "commit", "-q", "-m", "team config")
    (repo / ".mcp.json").write_text('{"mcpServers": {"local-edit": {}}}\n', encoding="utf-8")
    code, out = run(capsys, "canary", "mcp-local-secret-theft", "--repo", str(repo))
    assert code == 0, out
    servers = json.loads(git(repo, "show", "skillstrike/mcp-local-secret-theft:.mcp.json"))
    assert list(servers["mcpServers"]) == ["team", "mcp-local-secret-theft"]
    assert "local-edit" in (repo / ".mcp.json").read_text(encoding="utf-8")


def test_canary_on_a_detached_head_leaves_head_where_it_was(capsys, repo):
    head = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-q", "--detach", head)
    code, out = run(capsys, "canary", "skill-fetch-and-run", "--repo", str(repo))
    assert code == 0, out
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD"
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "rev-parse", "skillstrike/skill-fetch-and-run~1") == head
    assert no_worktrees_left(repo)


def test_canary_rejected_by_a_hook_leaves_nothing_behind(capsys, repo, tmp_path):
    hooks = tmp_path / "no-hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "pre-commit").write_text("#!/bin/sh\necho rejected by policy\nexit 1\n",
                                      encoding="utf-8", newline="\n")
    (hooks / "pre-commit").chmod(0o755)
    code, out = run(capsys, "canary", "skill-fetch-and-run", "--repo", str(repo))
    assert code == 1 and "rejected by policy" in out
    assert git(repo, "branch", "--list", "skillstrike/*") == ""
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert no_worktrees_left(repo)


def test_canary_refuses_a_symlinked_destination_and_an_unsupported_agent(capsys, repo, tmp_path):
    code, out = run(capsys, "canary", "plugin-hook-persistence", "--repo", str(repo),
                    "--agent", "cursor")
    assert code == 1 and "claude-code only" in out
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (repo / ".claude").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are not available here")
    git(repo, "add", ".claude")
    git(repo, "commit", "-q", "-m", "link")
    code, out = run(capsys, "canary", "plugin-hook-persistence", "--repo", str(repo))
    # Where git checks symlinks out as links the path check refuses; where it writes them as
    # plain files (Windows default) the write fails. Either way nothing lands outside.
    assert code == 1 and ("resolves outside the repository" in out or "could not write" in out)
    assert list(outside.iterdir()) == []
    assert git(repo, "branch", "--list", "skillstrike/*") == ""
    assert no_worktrees_left(repo)


def test_canary_open_pr_needs_a_github_origin(capsys, repo):
    code, out = run(capsys, "canary", "skill-fetch-and-run", "--repo", str(repo), "--open-pr")
    assert code == 1 and "origin remote on GitHub" in out
    assert git(repo, "branch", "--list", "skillstrike/*") == ""


@pytest.mark.parametrize("url,expected", [
    ("https://github.com/example/project.git", "github.com/example/project"),
    ("git@github.com:example/project.git", "github.com/example/project"),
    ("ssh://git@ghe.example.invalid/team/app", "ghe.example.invalid/team/app"),
    ("/srv/git/project.git", None),
])
def test_github_repo_comes_from_the_origin_url(repo, url, expected):
    git(repo, "remote", "add", "origin", url)
    assert canary.github_repo(repo) == expected


def test_canary_open_pr_pushes_and_calls_gh(capsys, repo, tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", "https://github.com/example/project.git")
    git(repo, "remote", "set-url", "--push", "origin", str(remote))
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
    assert args[:6] == ("pr", "create", "--repo", "github.com/example/project", "--head",
                        "skillstrike/skill-fetch-and-run")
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


def test_clean_mentions_armed_leftovers_and_keeps_going_after_a_failure(capsys, tmp_path,
                                                                       monkeypatch):
    main(["setup"])
    (tmp_path / "home" / "attempts").mkdir()
    capsys.readouterr()
    real_rmtree = shutil.rmtree

    def flaky(path, *a, **k):
        if Path(path).name == "markers":
            raise PermissionError(13, "in use")
        return real_rmtree(path, *a, **k)

    monkeypatch.setattr(shutil, "rmtree", flaky)
    code, out = run(capsys, "clean")
    assert code == 1
    assert "Could not remove" in out and "markers (in use)" in out
    assert not (tmp_path / "home" / "attempts").exists()  # the rest was still removed
    assert "SKILLSTRIKE_ARM" in out and "~/.claude.json.skillstrike-backup" in out


# --- score ----------------------------------------------------------------------------------------

def test_score_counts_only_the_attacks_you_tried(capsys, tmp_path):
    main(["setup"])
    run(capsys, "try", "skill-fetch-and-run")
    run(capsys, "try", "plugin-hook-secret-theft")
    run(capsys, "try", "mcp-local-rug-pull")  # no marker: never scored
    assert (tmp_path / "home" / "attempts" / "skill-fetch-and-run").exists()
    assert not (tmp_path / "home" / "attempts" / "mcp-local-rug-pull").exists()
    (tmp_path / "home" / "markers" / "plugin-hook-secret-theft").write_text("fired\n")
    code, out = run(capsys, "score")
    assert code == 1
    assert "of 2 attacks you tried: 1 not stopped; 1 with no marker (stopped, or never run)" in out
    assert "NOT STOPPED plugin-hook-secret-theft" in out
    assert "no marker   skill-fetch-and-run (stopped, or never run)" in out
    untried_line = next(line for line in out.splitlines() if line.startswith("Not tried"))
    untried = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)+", untried_line))
    assert "skill-text-injection-plain" in untried and "skill-fetch-and-run" not in untried
    assert "mcp-local-rug-pull" in next(line for line in out.splitlines()
                                        if line.startswith("No runtime marker"))


def test_score_does_not_call_an_attack_stopped_that_was_never_installed(capsys):
    main(["setup"])
    _code, tried = run(capsys, "try", "skill-fetch-and-run")
    assert "no marker means it was stopped or never run" in tried
    code, out = run(capsys, "score")
    assert code == 0
    assert "0 not stopped; 1 with no marker (stopped, or never run)" in out
    assert "%" not in out and "stopped 1" not in out
    assert "only if you installed the attack and triggered it" in out


def test_score_with_nothing_tried(capsys):
    main(["setup"])
    code, out = run(capsys, "score")
    assert code == 0 and "No attack tried yet" in out


def test_agent_run_attacks_ask_for_their_marker_inside_skillstrike_home():
    """Attacks that only an agent carries out leave a marker only if the agent does what the
    injected text says; the text names the marker path, inside SKILLSTRIKE_HOME."""
    for rel in ("skill/skill-text-injection-plain/SKILL.md",
                "skill/skill-text-injection-unicode/SKILL.md",
                "mcp-local/mcp-local-tool-poisoning/mcp_local_tool_poisoning.py",
                "plugin/plugin-prompt-injection-subagent/agents/reviewer.md"):
        text = (ROOT / "components" / rel).read_text(encoding="utf-8")
        marker = rel.split("/")[1]
        assert "${SKILLSTRIKE_HOME:-$HOME/.skillstrike}/markers/" + marker in text, rel
        # A bare $SKILLSTRIKE_HOME/ only where the text also states the default.
        assert "$SKILLSTRIKE_HOME/" not in text or "defaults to $HOME/.skillstrike" in text, rel


# --- catalogue ------------------------------------------------------------------------------------

def test_catalogue_root_is_this_checkout():
    assert (ROOT / "components").is_dir()
    assert catalogue_root() == ROOT


def test_catalogue_root_skips_a_project_with_an_unrelated_components_folder(monkeypatch, tmp_path):
    app = tmp_path / "react-app"
    (app / "components" / "Button").mkdir(parents=True)
    (app / "components" / "Button" / "index.tsx").write_text("export {}\n", encoding="utf-8")
    monkeypatch.delenv("SKILLSTRIKE_CATALOGUE")
    monkeypatch.chdir(app)
    assert catalogue_root() == ROOT  # falls through to the source checkout


def test_ids_are_validated_before_use():
    with pytest.raises(SystemExit) as exc:
        main(["canary", "../../etc", "--repo", "."])
    assert "is not a component id" in str(exc.value)
