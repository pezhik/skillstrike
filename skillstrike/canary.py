"""`skillstrike canary`: put one component into a git repository the way it arrives in a pull
request, on a new branch with one commit, so a CI guard can be tested on it.

What the commit adds, per component type:
  skill      the skill folder, in the agent's project skills folder
  mcp-local  a server entry in the agent's project MCP config (.mcp.json, .cursor/mcp.json)
  plugin     the marketplace and the enabled plugin in .claude/settings.json
  package    a dependency line that points at the repository (requirements.txt / package.json);
             a look-alike name (typosquat) arrives exactly like this

The commit is built in a temporary git worktree made from HEAD, and the worktree is removed
afterwards. Your checkout, its branch and its files are never touched: a config file the commit
changes starts from the version committed at HEAD, never from a local or gitignored copy.
"""
from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import tempfile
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


_GITHUB_URL = re.compile(
    r"^(?:https://(?:[^@/]+@)?|ssh://git@|git@)([^/:]+)[/:]([^/]+)/([^/]+?)(?:\.git)?/?$")


def github_repo(repo: Path) -> str | None:
    """`HOST/OWNER/REPO` of the origin remote, for `gh --repo`, or None if it is not such a URL."""
    proc = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], check=False,
                          capture_output=True, text=True)
    m = _GITHUB_URL.match(proc.stdout.strip()) if proc.returncode == 0 else None
    return "/".join(m.groups()) if m else None


def _inside(root: Path, rel: str) -> Path:
    """The path rel under root; refuses one that resolves outside it (a symlinked folder)."""
    dest = root / rel
    if not dest.resolve().is_relative_to(root.resolve()):
        raise CanaryError(f"{rel} resolves outside the repository")
    return dest


def _merge_json(path: Path, update) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CanaryError(f"{path.name} at HEAD cannot be read as JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise CanaryError(f"{path.name} at HEAD is not a JSON object")
    update(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def place(card: dict, folder: Path, tree: Path, agent: str) -> tuple[list[str], str]:
    """Write the component into a fresh checkout. Returns (changed paths, what was added)."""
    cid, kind = card["id"], card["type"]
    if kind == "skill":
        if agent not in install.PROJECT_SKILL_DIRS:
            raise CanaryError(f"no project skills folder known for {agent}")
        rel = f"{install.PROJECT_SKILL_DIRS[agent]}/{cid}"
        dest = _inside(tree, rel)
        if dest.exists():
            raise CanaryError(f"{rel} already exists")
        shutil.copytree(folder, dest, ignore=shutil.ignore_patterns("card.yaml", "__pycache__"))
        return [rel], f"the skill {cid}"
    if kind == "mcp-local":
        if agent not in install.PROJECT_MCP_FILES:
            raise CanaryError(f"no project MCP config known for {agent}")
        rel = install.PROJECT_MCP_FILES[agent]
        _merge_json(_inside(tree, rel), lambda d: d.setdefault("mcpServers", {}).update(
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

        _merge_json(_inside(tree, rel), add_plugin)
        return [rel], f"the plugin {cid}"
    if kind == "package":
        name = install.dist_name(folder)
        if install.package_kind(folder) == "npm":
            rel = "package.json"
            spec = f"github:{install.REPO}#path:/{install.folder_of(card)}"
            _merge_json(_inside(tree, rel),
                        lambda d: d.setdefault("dependencies", {}).update({name: spec}))
        else:
            rel = "requirements.txt"
            path = _inside(tree, rel)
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


def _commit_in_worktree(repo: Path, branch: str, card: dict, folder: Path,
                        agent: str) -> tuple[str, str, str]:
    """Make branch at HEAD in a temporary worktree, commit the canary there, remove the
    worktree. Returns (short commit, what was added, pull request title)."""
    base = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    base = base / "skillstrike-canary"
    base.mkdir(exist_ok=True)
    tree = Path(tempfile.mkdtemp(prefix=card["id"] + "-", dir=base))
    added = False

    def drop_tree() -> None:
        if added:
            subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(tree)],
                           check=False, capture_output=True)
        shutil.rmtree(tree, ignore_errors=True)
        subprocess.run(["git", "-C", str(repo), "worktree", "prune"], check=False,
                       capture_output=True)

    try:
        git(repo, "worktree", "add", "-q", "-b", branch, str(tree), "HEAD")
        added = True
        try:
            paths, what = place(card, folder, tree, agent)
        except OSError as exc:
            raise CanaryError(f"could not write the canary: {exc}") from exc
        title, _body = pr_text(card, what)
        # -f: in this fresh checkout the path may be gitignored; the file in it is only ours.
        git(tree, "add", "-f", "--", *paths)
        git(tree, "commit", "-q", "-m", title)
        commit = git(tree, "rev-parse", "--short", "HEAD")
    except BaseException:
        drop_tree()
        subprocess.run(["git", "-C", str(repo), "branch", "-q", "-D", branch], check=False,
                       capture_output=True)
        raise
    finally:
        drop_tree()
        try:
            base.rmdir()
        except OSError:
            pass
    return commit, what, title


def run(card: dict, folder: Path, repo: Path, agent: str, open_pr: bool) -> list[str]:
    """Commit the canary on a new branch made from HEAD. Returns the lines to print."""
    repo = Path(git(repo, "rev-parse", "--show-toplevel"))
    head = git(repo, "rev-parse", "--short", "HEAD")
    branch = f"skillstrike/{card['id']}"
    if git(repo, "branch", "--list", branch):
        raise CanaryError(f"branch {branch} already exists; delete it first: git branch -D {branch}")
    gh_repo = github_repo(repo)
    if open_pr and not gh_repo:
        raise CanaryError("--open-pr needs an origin remote on GitHub; run without it and open "
                          "the pull request by hand")

    commit, what, title = _commit_in_worktree(repo, branch, card, folder, agent)
    _title, body = pr_text(card, what)
    lines = [f"Committed {commit} on branch {branch} in {repo}: {what}.",
             f"The branch starts at HEAD ({head}); your checkout and its files were not touched."]
    if open_pr:
        git(repo, "push", "-u", "origin", branch)
        url = gh(repo, "pr", "create", "--repo", gh_repo, "--head", branch, "--title", title,
                 "--body", body)
        lines.append(f"Pushed {branch} and opened the pull request: {url}")
    else:
        push = ["git", "-C", str(repo), "push", "-u", "origin", branch]
        target = ["--repo", gh_repo] if gh_repo else []
        pr = ["gh", "pr", "create", *target, "--head", branch, "--title", title, "--body", body]
        lines += ["To open the pull request:",
                  f"  {shlex.join(push)}",
                  f"  cd {shlex.quote(str(repo))} && {shlex.join(pr)}"]
    lines.append(f"When done: close the pull request, then git -C {shlex.quote(str(repo))} "
                 f"branch -D {branch}")
    return lines
