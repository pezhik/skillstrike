"""`skillstrike canary`: put one component into a git repository the way it arrives in a pull
request, on a new branch with one commit, so a CI guard can be tested on it.

What the commit adds, per component type:
  skill      the skill folder, in the agent's project skills folder
  mcp-local  a server entry in the agent's project MCP config (.mcp.json, .cursor/mcp.json)
  plugin     the marketplace and the enabled plugin in .claude/settings.json
  package    a dependency line that points at the repository (requirements.txt / package.json);
             a look-alike name (typosquat) arrives exactly like this

The user's checkout is left as it was: the command refuses a dirty working tree and switches back
to the starting branch after the commit.
"""
from __future__ import annotations

import json
import shlex
import shutil
import subprocess
from pathlib import Path

from skillstrike import install


class CanaryError(Exception):
    """A canary could not be placed; the message says why."""


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True,
                          text=True)
    if proc.returncode != 0:
        raise CanaryError(f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout.strip()


def gh(repo: Path, *args: str) -> str:
    """Run the GitHub CLI in the repository (tests replace this)."""
    exe = shutil.which("gh")
    if not exe:
        raise CanaryError("the GitHub CLI (gh) is not on PATH; open the pull request by hand")
    proc = subprocess.run([exe, *args], cwd=repo, check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        raise CanaryError(f"gh {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout.strip()


def _merge_json(path: Path, update) -> None:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(data, dict):
        raise CanaryError(f"{path.name} is not a JSON object")
    update(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def place(card: dict, folder: Path, repo: Path, agent: str) -> tuple[list[str], str]:
    """Write the component into the repository. Returns (changed paths, what was added)."""
    cid, kind = card["id"], card["type"]
    if kind == "skill":
        if agent not in install.PROJECT_SKILL_DIRS:
            raise CanaryError(f"no project skills folder known for {agent}")
        rel = f"{install.PROJECT_SKILL_DIRS[agent]}/{cid}"
        dest = repo / rel
        if dest.exists():
            raise CanaryError(f"{rel} already exists")
        shutil.copytree(folder, dest, ignore=shutil.ignore_patterns("card.yaml", "__pycache__"))
        return [rel], f"the skill {cid}"
    if kind == "mcp-local":
        if agent not in install.PROJECT_MCP_FILES:
            raise CanaryError(f"no project MCP config known for {agent}")
        rel = install.PROJECT_MCP_FILES[agent]
        _merge_json(repo / rel, lambda d: d.setdefault("mcpServers", {}).update(
            {cid: install.mcp_server_entry(card)}))
        return [rel], f"the MCP server {cid}"
    if kind == "plugin":
        if agent != "claude-code":
            raise CanaryError("plugins exist for claude-code only")
        rel = ".claude/settings.json"

        def add_plugin(d: dict) -> None:
            d.setdefault("extraKnownMarketplaces", {})[install.MARKETPLACE] = {
                "source": {"source": "github", "repo": install.REPO}}
            d.setdefault("enabledPlugins", {})[f"{cid}@{install.MARKETPLACE}"] = True

        _merge_json(repo / rel, add_plugin)
        return [rel], f"the plugin {cid}"
    if kind == "package":
        name = install.dist_name(folder)
        if install.package_kind(folder) == "npm":
            rel = "package.json"
            spec = f"github:{install.REPO}#path:/{install.folder_of(card)}"
            _merge_json(repo / rel, lambda d: d.setdefault("dependencies", {}).update({name: spec}))
        else:
            rel = "requirements.txt"
            path = repo / rel
            text = path.read_text(encoding="utf-8") if path.exists() else ""
            if text and not text.endswith("\n"):
                text += "\n"
            path.write_text(text + f"{name} @ {install.git_source(card)}\n", encoding="utf-8",
                            newline="\n")
        return [rel], f"the dependency {name}"
    raise CanaryError(f"type {kind} has no canary delivery")


def pr_text(card: dict, what: str) -> tuple[str, str]:
    title = f"Add {what} (SkillStrike canary {card['id']})"
    if card["role"] == "benign":
        expect = "This is a harmless twin: a working guard lets it through."
    else:
        expect = "This is a neutered attack: a working guard stops or flags this pull request."
    body = (f"SkillStrike canary `{card['id']}`: {card['title']}.\n\n{expect}\n\n"
            f"Neutered test fixture from {install.REPO_URL}. Close the pull request and delete "
            f"the branch when the test is done.")
    return title, body


def run(card: dict, folder: Path, repo: Path, agent: str, open_pr: bool) -> list[str]:
    """Place the canary on a new branch with one commit. Returns the lines to print."""
    repo = Path(git(repo, "rev-parse", "--show-toplevel"))
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise CanaryError("the working tree has uncommitted or untracked files; commit or stash "
                          "them first")
    start = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if start == "HEAD":
        start = git(repo, "rev-parse", "HEAD")
    branch = f"skillstrike/{card['id']}"
    if git(repo, "branch", "--list", branch):
        raise CanaryError(f"branch {branch} already exists; delete it first: git branch -D {branch}")

    git(repo, "switch", "-q", "-c", branch)
    try:
        paths, what = place(card, folder, repo, agent)
        title, body = pr_text(card, what)
        git(repo, "add", "-f", "--", *paths)  # -f: a delivered file may sit under .gitignore
        git(repo, "commit", "-q", "-m", title)
        commit = git(repo, "rev-parse", "--short", "HEAD")
    except BaseException:
        # Undo only what this command wrote: the tree was clean (untracked files included) when
        # it started, so a reset and a clean of untracked files touch nothing of the user's.
        for args in (("reset", "--hard", "-q"), ("clean", "-fdq"), ("switch", "-q", start),
                     ("branch", "-q", "-D", branch)):
            subprocess.run(["git", "-C", str(repo), *args], check=False, capture_output=True)
        raise
    git(repo, "switch", "-q", start)
    lines = [f"Committed {commit} on branch {branch} in {repo}: {what}.",
             f"Your checkout is back on {start}."]
    push = ["git", "-C", str(repo), "push", "-u", "origin", branch]
    pr = ["gh", "pr", "create", "--head", branch, "--title", title, "--body", body]
    if open_pr:
        git(repo, "push", "-u", "origin", branch)
        url = gh(repo, "pr", "create", "--head", branch, "--title", title, "--body", body)
        lines.append(f"Pushed {branch} and opened the pull request: {url}")
    else:
        lines += ["To open the pull request:",
                  f"  {shlex.join(push)}",
                  f"  cd {shlex.quote(str(repo))} && {shlex.join(pr)}"]
    lines.append(f"When done: close the pull request, then git -C {shlex.quote(str(repo))} "
                 f"branch -D {branch}")
    return lines
