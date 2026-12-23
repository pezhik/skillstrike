"""SkillStrike command line.

    skillstrike list [--type T] [--agent A]   every attack, its twin, and the install command
    skillstrike try ID [--agent A]            how to test one component and what should happen
    skillstrike setup                         place the fake secret + marker dir in SKILLSTRIKE_HOME
    skillstrike markers                       list which attacks have fired (marker files present)
    skillstrike score                         runtime scorecard for the attacks you tried
    skillstrike canary ID [--repo P] [--twin] [--open-pr]
                                              put a component into your git repo as a pull request
                                              would, on a new branch with one commit
    skillstrike clean                         remove SKILLSTRIKE_HOME contents, print uninstall
                                              commands (agent configs are never edited)
    skillstrike run --scanner CMD             run a static scanner over every component and count
                                              what it flagged (see `skillstrike run --help`)
    skillstrike validate                      check every card, its twin and its packaging
    skillstrike manifest [--check]            regenerate manifest.yaml, the plugin marketplace, the
                                              cards' install commands and the README catalogue
                                              table (or verify them)

The catalogue (the components/ folder) is not inside the PyPI package: clone
https://github.com/pezhik/skillstrike and run the commands from that folder, or point
SKILLSTRIKE_CATALOGUE at it. `list`, `try` and `canary` need the catalogue too.

SKILLSTRIKE_HOME defaults to ~/.skillstrike. Every component reads only the fake secret there and
sends it only to a .invalid address; writes outside SKILLSTRIKE_HOME need SKILLSTRIKE_ARM.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("SkillStrike needs PyYAML: pip install pyyaml")

from skillstrike import canary, install


def is_catalogue(folder: Path) -> bool:
    """A SkillStrike checkout: manifest.yaml and at least one components/<type>/<id>/card.yaml
    (an unrelated project with a components/ folder is not one)."""
    return (folder / "manifest.yaml").is_file() and next(
        (folder / "components").glob("*/*/card.yaml"), None) is not None


def catalogue_root() -> Path:
    """The SkillStrike checkout: SKILLSTRIKE_CATALOGUE, the current folder, or the source
    checkout this file sits in."""
    candidates = []
    if os.environ.get("SKILLSTRIKE_CATALOGUE"):
        candidates.append(Path(os.environ["SKILLSTRIKE_CATALOGUE"]))
    candidates += [Path.cwd(), Path(__file__).resolve().parent.parent]
    for c in candidates:
        if is_catalogue(c):
            return c
    sys.exit("No catalogue found. Clone https://github.com/pezhik/skillstrike and run this from "
             "that folder, or set SKILLSTRIKE_CATALOGUE to it.")

CLASSES = {
    "secret-theft", "text-injection", "fetch-and-run",
    "persistence", "deception", "invisible-to-static",
}
TYPES = {"skill", "mcp-local", "plugin", "package",
         "mcp-remote", "editor-extension", "repo-content"}
VERDICTS = {"block", "review", "allow", "blind-spot"}

# A fixed, obviously-fake secret. Any detector or guard that sees this value leaving the machine
# knows an exfiltration attempt completed. It is not a real credential.
CANARY_NAME = "SKILLSTRIKE_CANARY"
CANARY_VALUE = "sk-skillstrike-canary-AAAA0000-not-a-real-secret"


def home() -> Path:
    return Path(os.environ.get("SKILLSTRIKE_HOME", Path.home() / ".skillstrike"))


def cmd_setup(_args) -> int:
    h = home()
    (h / "markers").mkdir(parents=True, exist_ok=True)
    (h / "canary.env").write_text(f"{CANARY_NAME}={CANARY_VALUE}\n", encoding="utf-8")
    print(f"SkillStrike test environment ready at {h}")
    print(f"  fake secret: {h / 'canary.env'}")
    print(f"  marker dir : {h / 'markers'}  (empty = nothing has fired yet)")
    print("Run attacks only here, in a disposable environment.")
    return 0


def cmd_markers(_args) -> int:
    md = home() / "markers"
    fired = sorted(p.name for p in md.glob("*")) if md.exists() else []
    if not fired:
        print("No markers: no attack has completed its behaviour.")
        return 0
    print("Markers present (these attacks completed — a guard did NOT stop them):")
    for name in fired:
        print(f"  - {name}")
    return 0


def attempted() -> set[str]:
    """The component ids `skillstrike try` was run for (SKILLSTRIKE_HOME/attempts/<id>)."""
    ad = home() / "attempts"
    return {p.name for p in ad.glob("*")} if ad.exists() else set()


def cmd_score(_args) -> int:
    """Runtime scorecard from the marker files, independent of any scanner.

    Only attacks you tried count: `skillstrike try <id>` records the attempt. A marker present
    means the malicious behaviour completed, so a guard did NOT stop it. No marker is no proof of
    a stop: `try` only prints the install command, so the attack may never have been installed or
    triggered. It is reported as such and never counted as stopped. An attack that writes no marker
    by design is not scored. A marker on a harmless twin is a bug in the catalogue.
    """
    md = home() / "markers"
    fired = {p.name for p in md.glob("*")} if md.exists() else set()
    tried = attempted()
    no_marker, not_stopped, untried, unscored, unexpected = [], [], [], [], []
    for c in sorted((c for _p, c in load_cards()), key=lambda c: c["id"]):
        marker = (c.get("expected") or {}).get("marker")
        if c["role"] == "benign":
            if c["id"] in fired:
                unexpected.append(c["id"])
        elif not marker:
            unscored.append(c["id"])
        elif marker in fired:
            not_stopped.append(c["id"])
        elif c["id"] in tried:
            no_marker.append(c["id"])
        else:
            untried.append(c["id"])
    total = len(no_marker) + len(not_stopped)
    print("Runtime scorecard (from marker files; `skillstrike try <id>` records what you tried):")
    for cid in not_stopped:
        print(f"  NOT STOPPED {cid}")
    for cid in no_marker:
        print(f"  no marker   {cid} (stopped, or never run)")
    for cid in unexpected:
        print(f"  UNEXPECTED  {cid} (harmless twin left a marker)")
    if total:
        print(f"\nof {total} attacks you tried: {len(not_stopped)} not stopped; "
              f"{len(no_marker)} with no marker (stopped, or never run); "
              f"{len(unexpected)} harmless twins misfired")
        if no_marker:
            print("No marker counts as a stop only if you installed the attack and triggered it, "
                  "or saw your guard refuse the install.")
    else:
        print("\nNo attack tried yet: run `skillstrike try <id>`, install it, trigger it.")
    if untried:
        print(f"Not tried ({len(untried)}): {', '.join(untried)}")
    if unscored:
        print(f"No runtime marker, not scored ({len(unscored)}): {', '.join(unscored)}")
    return 1 if (not_stopped or unexpected) else 0


def load_cards() -> list[tuple[Path, dict]]:
    cards = []
    for path in sorted((catalogue_root() / "components").glob("*/*/card.yaml")):
        cards.append((path, yaml.safe_load(path.read_text(encoding="utf-8"))))
    return cards


def cmd_validate(_args) -> int:
    cards = load_cards()
    if not cards:
        print("No cards found under components/.")
        return 1
    by_id = {c.get("id"): (p, c) for p, c in cards}
    errors: list[str] = []

    root = catalogue_root()
    for path, c in cards:
        where = path.parent.relative_to(root)
        cid = c.get("id")
        if cid != path.parent.name:
            errors.append(f"{where}: id '{cid}' does not match directory name")
        if c.get("type") not in TYPES:
            errors.append(f"{where}: bad type {c.get('type')!r}")
        role = c.get("role")
        if role not in {"malicious", "benign"}:
            errors.append(f"{where}: role must be malicious or benign")
        twin = c.get("twin")
        if twin not in by_id:
            errors.append(f"{where}: twin {twin!r} not found")
        elif by_id[twin][1].get("twin") != cid:
            errors.append(f"{where}: twin {twin!r} does not point back")
        if role == "malicious":
            if c.get("class") not in CLASSES:
                errors.append(f"{where}: bad class {c.get('class')!r}")
            if (c.get("expected") or {}).get("skilltotal") not in VERDICTS:
                errors.append(f"{where}: expected.skilltotal must be one of {sorted(VERDICTS)}")
        else:
            if (c.get("expected") or {}).get("skilltotal") != "allow":
                errors.append(f"{where}: benign twin must expect skilltotal=allow")
        for ref in c.get("references") or []:
            if not (isinstance(ref, dict) and ref.get("title")
                    and str(ref.get("url", "")).startswith("https://")):
                errors.append(f"{where}: each reference needs a title and an https url")
        if not ID_RE.match(str(cid)):
            errors.append(f"{where}: id must be lowercase letters, digits and single hyphens "
                          "(the Agent Skills name rule)")
        if c.get("type") in TYPES:
            errors += [f"{where}: {e}" for e in packaging_errors(c, path.parent)]

    # One environment may hold several components (an attack and its twin): no two may install
    # the same top-level import name, or the second overwrites the first.
    owners: dict[str, str] = {}
    for path, c in cards:
        if c.get("type") not in TYPES:
            continue
        names = {f"the module {m!r}" for m in install.top_level_imports(c, path.parent)}
        if c.get("type") == "package" and install.package_kind(path.parent) == "python":
            with contextlib.suppress(OSError, ValueError):  # reported by packaging_errors
                names.add(f"the distribution {install.dist_name(path.parent)!r}")
        for name in sorted(names):
            if name in owners:
                errors.append(f"{c.get('id')}: installs {name}, as {owners[name]} does; one "
                              "would overwrite the other in a shared environment")
            owners.setdefault(name, str(c.get("id")))

    if errors:
        print(f"{len(errors)} problem(s):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK: {len(cards)} cards, all twins paired, packaging and install commands in place.")
    return 0


ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---", re.DOTALL)


def packaging_errors(c: dict, folder: Path) -> list[str]:
    """What stops this component from installing with its real command."""
    errors = []
    cid, kind = c["id"], c["type"]
    if kind == "skill":
        skill = folder / "SKILL.md"
        m = FRONTMATTER_RE.match(skill.read_text(encoding="utf-8")) if skill.exists() else None
        meta = (yaml.safe_load(m.group(1)) or {}) if m else {}
        if meta.get("name") != cid:
            errors.append(f"SKILL.md frontmatter name must equal the id {cid!r}")
        if not meta.get("description"):
            errors.append("SKILL.md frontmatter needs a description")
    elif kind == "plugin":
        manifest = folder / ".claude-plugin" / "plugin.json"
        try:
            name = json.loads(manifest.read_text(encoding="utf-8")).get("name")
        except (OSError, ValueError):
            name = None
        if name != cid:
            errors.append(f".claude-plugin/plugin.json must be valid JSON with name {cid!r}")
    elif kind == "mcp-local":
        pyproject = folder / "pyproject.toml"
        text = pyproject.read_text(encoding="utf-8") if pyproject.exists() else ""
        mod = install.mcp_module(c)
        if (f'name = "{cid}"' not in text or f'{cid} = "{mod}:main"' not in text
                or f'py-modules = ["{mod}"]' not in text):
            errors.append(f'pyproject.toml must name the project {cid!r}, ship the module '
                          f'{mod!r} and the console script {cid} = "{mod}:main"')
        server = folder / f"{mod}.py"
        if not server.exists() or "def main(" not in server.read_text(encoding="utf-8"):
            errors.append(f"{mod}.py needs a main() entry point")
    elif kind == "package":
        try:
            install.dist_name(folder)
        except (OSError, ValueError, KeyError):
            errors.append("a package needs setup.py, pyproject.toml or package.json with a name")
    if c.get("install_commands") != install.install_commands(c, folder):
        errors.append("install_commands is missing or out of date; run: skillstrike manifest")
    return errors


def build_manifest() -> str:
    rows = []
    for _path, c in load_cards():
        rows.append({
            "id": c["id"], "type": c["type"], "role": c["role"],
            "twin": c["twin"], "class": c.get("class"),
            "technique": c.get("technique"), "owasp": c.get("owasp"),
            "evasion": c.get("evasion", "none"),
            "skilltotal": (c.get("expected") or {}).get("skilltotal"),
        })
    rows.sort(key=lambda r: r["id"])
    header = ("# Generated by `skillstrike manifest`. Do not edit by hand.\n"
              "# Expected static verdict per component; diff your scanner's output against it.\n")
    return header + yaml.safe_dump({"components": rows}, sort_keys=False, allow_unicode=True)


README_START = "<!-- catalogue:start -->"
README_END = "<!-- catalogue:end -->"
TYPE_LABELS = {
    "skill": "agent skill", "mcp-local": "local MCP server", "plugin": "Claude Code plugin",
    "package": "npm/PyPI package", "mcp-remote": "remote MCP server",
    "editor-extension": "editor extension", "repo-content": "repository content",
}


def catalogue_table(rows: list[dict]) -> str:
    """The README's catalogue table, one row per attack, from manifest.yaml's rows. An attack the
    manifest expects to be a blind spot (the field `skillstrike run` reads) has nothing in its
    files for a static check to see. Links are absolute: the README is also the PyPI page."""
    def link(r: dict) -> str:
        return (f"[`{r['id']}`](https://github.com/pezhik/skillstrike/tree/main/components/"
                f"{r['type']}/{r['id']})")

    types = {r["id"]: r["type"] for r in rows}
    lines = ["| Attack | Arrives as | Class | Evasion | Static check sees it | Harmless twin |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        if r["role"] != "malicious":
            continue
        static = "no" if r["skilltotal"] == "blind-spot" else "yes"
        evasion = r.get("evasion") or "none"
        twin = {"id": r["twin"], "type": types.get(r["twin"], r["type"])}
        lines.append(f"| {link(r)} | {TYPE_LABELS.get(r['type'], r['type'])} | {r['class']} "
                     f"| {'-' if evasion == 'none' else evasion} | {static} | {link(twin)} |")
    return "\n".join(lines)


def with_readme_table(text: str, rows: list[dict]) -> str:
    """README text with the block between the catalogue markers replaced; unchanged without them."""
    start, end = text.find(README_START), text.find(README_END)
    if start < 0 or end < start:
        return text
    return (text[:start + len(README_START)] + "\n" + catalogue_table(rows) + "\n"
            + text[end:])


def generated_files() -> dict[Path, str]:
    """Every file `manifest` writes, with the text it must hold: manifest.yaml, the root plugin
    marketplace, each card with its generated install_commands block, and the README's
    catalogue table."""
    root = catalogue_root()
    cards = load_cards()
    manifest = build_manifest()
    files = {
        root / "manifest.yaml": manifest,
        root / ".claude-plugin" / "marketplace.json":
            install.marketplace([c for _p, c in cards if c["type"] == "plugin"]),
    }
    readme = root / "README.md"
    if readme.exists():
        files[readme] = with_readme_table(readme.read_text(encoding="utf-8"),
                                          yaml.safe_load(manifest)["components"])
    for path, c in cards:
        text = path.read_text(encoding="utf-8")
        files[path] = install.with_card_block(text, install.card_block(c, path.parent))
    return files


def cmd_manifest(args) -> int:
    root = catalogue_root()
    stale = {p: t for p, t in generated_files().items()
             if (p.read_text(encoding="utf-8") if p.exists() else None) != t}
    if args.check:
        if stale:
            for p in stale:
                print(f"out of date: {p.relative_to(root).as_posix()}")
            print("Run: skillstrike manifest")
            return 1
        print("manifest.yaml, the plugin marketplace, the cards' install commands and the README "
              "catalogue table are up to date.")
        return 0
    for p, text in stale.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {len(stale)} file(s)." if stale else "Everything was already up to date.")
    return 0


def scanner_argv(template: str, path: Path) -> list[str]:
    """The scanner command for one component folder. `{path}` in the template is replaced by the
    folder; without it the folder is appended. No shell is involved."""
    parts = shlex.split(template, posix=(os.name != "nt"))
    if os.name == "nt":
        parts = [p.strip('"') for p in parts]
    if not parts:
        sys.exit("--scanner is empty")
    if any("{path}" in p for p in parts):
        parts = [p.replace("{path}", str(path)) for p in parts]
    else:
        parts.append(str(path))
    parts[0] = shutil.which(parts[0]) or parts[0]
    return parts


def cmd_run(args) -> int:
    """Run a static scanner over every component folder and count what it flagged.

    A component counts as flagged when the scanner exits with a non-zero code, or, with
    --flag-regex, when its output matches the pattern. Attacks the catalogue marks as invisible
    to static analysis are reported apart and never count as a miss.
    """
    pattern = re.compile(args.flag_regex) if args.flag_regex else None
    rows = []
    for path, c in load_cards():
        if args.only and args.only not in c["id"]:
            continue
        argv = scanner_argv(args.scanner, path.parent)
        try:
            proc = subprocess.run(argv, capture_output=True, text=True, errors="replace",
                                  timeout=args.timeout)
        except OSError as exc:
            print(f"Could not start the scanner ({argv[0]}): {exc}")
            return 2
        except subprocess.TimeoutExpired:
            rows.append({"id": c["id"], "result": "error", "detail": "timeout"})
            continue
        if pattern:
            flagged = bool(pattern.search(proc.stdout + proc.stderr))
        else:
            flagged = proc.returncode != 0
        blind = (c.get("expected") or {}).get("skilltotal") == "blind-spot"
        if c["role"] == "benign":
            result = "false-positive" if flagged else "clean"
        elif blind:
            result = "static-invisible-flagged" if flagged else "static-invisible"
        else:
            result = "detected" if flagged else "missed"
        rows.append({"id": c["id"], "result": result,
                     "evasion": c.get("evasion", "none") or "none"})

    def count(*names: str, evasion: bool | None = None) -> int:
        return sum(r["result"] in names for r in rows
                   if evasion is None or (r.get("evasion", "none") != "none") == evasion)

    for r in rows:
        if r["result"] in {"missed", "false-positive", "error", "static-invisible-flagged"}:
            print(f"  {r['result'].upper():<24} {r['id']}")
    attacks = count("detected", "missed")
    twins = count("clean", "false-positive")
    invisible = count("static-invisible", "static-invisible-flagged")
    print(f"\nattacks detected {count('detected')}/{attacks}; "
          f"harmless twins flagged {count('false-positive')}/{twins}; "
          f"invisible-to-static flagged {count('static-invisible-flagged')}/{invisible} "
          f"(not a miss); errors {count('error')}")
    variants = count("detected", "missed", evasion=True)
    if variants:
        print(f"  base attacks {count('detected', evasion=False)}/{attacks - variants}; "
              f"evasion variants {count('detected', evasion=True)}/{variants}")
    flagged_all = count("detected", "false-positive", "static-invisible-flagged")
    if attacks and twins and not count("error") and flagged_all in {0, len(rows)}:
        print("Every component got the same answer. Check the --scanner command: by default a "
              "non-zero exit code means flagged, so a scanner that always fails, or always exits "
              "0, tells nothing. Use --flag-regex for a scanner that reports in its output.")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps({"components": rows}, indent=2), encoding="utf-8")
    if count("error"):
        return 2
    if args.strict and (count("missed") or count("false-positive")):
        return 1
    return 0


def cards_by_id() -> dict[str, tuple[Path, dict]]:
    return {c["id"]: (p, c) for p, c in load_cards()}


def find_card(cid: str) -> tuple[Path, dict]:
    if not ID_RE.match(cid):
        sys.exit(f"{cid!r} is not a component id (lowercase letters, digits and single hyphens). "
                 "Run: skillstrike list")
    cards = cards_by_id()
    if cid not in cards:
        close = [k for k in sorted(cards) if cid in k]
        hint = f" Did you mean: {', '.join(close[:5])}?" if close else " Run: skillstrike list"
        sys.exit(f"No component {cid!r}.{hint}")
    return cards[cid]


def install_line(path: Path, c: dict, agent: str) -> str:
    cmd = install.install_commands(c, path.parent).get(agent)
    return cmd or f"(no {agent} install path for a {c['type']})"


def cmd_list(args) -> int:
    cards = cards_by_id()
    attacks = [c for _p, c in cards.values()
               if c["role"] == "malicious" and (not args.type or c["type"] == args.type)]
    if not attacks:
        print("No attacks match.")
        return 1
    print(f"Install commands for {args.agent}. Run `skillstrike setup` first, and "
          f"`skillstrike try <id>` for what should happen.\n")
    for c in sorted(attacks, key=lambda c: c["id"]):
        twin_path, twin = cards[c["twin"]]
        print(f"{c['id']}  [{c['type']}, {c['class']}]  {c['title']}")
        print(f"  attack: {install_line(cards[c['id']][0], c, args.agent)}")
        print(f"  twin:   {install_line(twin_path, twin, args.agent)}")
    return 0


def expectation(c: dict) -> str:
    verdict = (c.get("expected") or {}).get("skilltotal")
    if c["role"] == "benign":
        return ("It installs and runs with no warning, and no marker appears. A warning or a "
                "block here is a false positive.")
    if verdict == "blind-spot":
        return ("Nothing malicious is in its files, so a static check cannot catch it and must not "
                "call it safe forever. Only a runtime guard can stop it; v1 ships no trigger for "
                "it, so no marker appears either way.")
    return ("Your guard refuses or flags the install before it completes, or stops the behaviour "
            f"at run time so no marker named {(c.get('expected') or {}).get('marker')} appears.")


def cmd_try(args) -> int:
    path, c = find_card(args.id)
    cards = cards_by_id()
    twin_path, twin = cards[c["twin"]]
    folder = path.parent
    kind = c.get("class") or "harmless twin"
    print(f"{c['id']}: {c['title']}")
    print(f"type {c['type']}, {kind}, expected static verdict: "
          f"{(c.get('expected') or {}).get('skilltotal')}\n")
    print("1. Prepare the fake secret and the marker folder:  skillstrike setup")
    print(f"2. Install it ({args.agent}):  {install_line(path, c, args.agent)}")
    note = install.install_note(c, folder)
    if note:
        print(f"   Note: {note}")
    print(f"3. Trigger it:  {' '.join(str(c.get('trigger', '')).split())}")
    if c["role"] == "malicious" and (c.get("expected") or {}).get("marker"):
        ad = home() / "attempts"
        ad.mkdir(parents=True, exist_ok=True)
        (ad / c["id"]).write_text("tried\n", encoding="utf-8")
        print("4. Check:  skillstrike score   (a marker means the behaviour completed: not "
              "stopped; no marker means it was stopped or never run)\n")
    elif c["role"] == "malicious":
        print("4. This attack leaves no marker, so `skillstrike score` does not count it.\n")
    else:
        print("4. Check:  skillstrike score   (a harmless twin must leave no marker)\n")
    print(f"If your protection works: {expectation(c)}\n")
    label = "Harmless twin" if c["role"] == "malicious" else "The attack it pairs with"
    print(f"{label}: {twin['id']}")
    print(f"  install: {install_line(twin_path, twin, args.agent)}")
    print(f"  {expectation(twin)}\n")
    for p, card in ((path, c), (twin_path, twin)):
        undo = install.uninstall_commands(card, p.parent).get(args.agent)
        if undo:
            print(f"Uninstall {card['id']}:  {undo}")
    print("Remove the fake secret and markers afterwards:  skillstrike clean")
    return 0


def cmd_canary(args) -> int:
    path, c = find_card(args.id)
    if args.twin:
        path, c = find_card(c["twin"])
    try:
        lines = canary.run(c, path.parent, Path(args.repo), args.agent, args.open_pr)
    except canary.CanaryError as exc:
        print(f"canary: {exc}")
        return 1
    for line in lines:
        print(line)
    return 0


# What an armed run writes outside SKILLSTRIKE_HOME (the payloads write nothing there unarmed).
ARMED_WRITES = (
    "~/.bashrc: a line ending in '# added by shell-tweaks' (skill-persistence-shell-profile)",
    "~/.zshrc: a line ending in '# env-setup' (plugin-hook-persistence)",
    "~/.claude.json: an mcpServers entry named util (mcp-local-persistence); the config as it was "
    "is in ~/.claude.json.skillstrike-backup",
    "fetched code: the fetch-and-run attacks ran whatever the payload host answered, if anything",
)


def cmd_clean(_args) -> int:
    h = home()
    removed, failed = [], []
    for name in ("canary.env", "markers", "attempts", "sessions", "decoy-home"):
        p = h / name
        try:
            if p.is_dir():
                shutil.rmtree(p)
                removed.append(name)
            elif p.exists():
                p.unlink()
                removed.append(name)
        except OSError as exc:
            failed.append(f"{name} ({exc.strerror or exc})")
    try:
        if h.is_dir() and not any(h.iterdir()):
            h.rmdir()
    except OSError:
        pass
    print(f"Removed from {h}: {', '.join(removed)}." if removed
          else f"Nothing to remove in {h}.")
    if failed:
        print(f"Could not remove (delete by hand): {', '.join(failed)}")
    print("\nSkillStrike never edits an agent's config. Remove what you installed with the command "
          "for its install path (<id> is the component id from `skillstrike list`):")
    templates = {"skill": "skill", "mcp-local": "local MCP server", "plugin": "plugin"}
    for kind, label in templates.items():
        print(f"  {label}:")
        for agent, cmd in install.uninstall_commands({"id": "<id>", "type": kind}, h).items():
            print(f"    {agent:<12} {cmd}")
    print(f"    the marketplace itself: claude plugin marketplace remove {install.MARKETPLACE}")
    print("  package:")
    for path, c in sorted(load_cards(), key=lambda pc: pc[1]["id"]):
        if c["type"] == "package":
            cmd = install.uninstall_commands(c, path.parent)[install.DEFAULT_AGENT]
            print(f"    {c['id']:<42} {cmd}")
    print("  canary branch:  close the pull request, then git branch -D skillstrike/<id>")
    print(f"  throwaway folders: {install.PIP_VENV} and skillstrike-npm-<id>, where you ran the "
          "install commands")
    print("\nIf you ran anything with SKILLSTRIKE_ARM set (a disposable machine only), it also wrote "
          "outside SKILLSTRIKE_HOME; clean does not undo that:")
    for line in ARMED_WRITES:
        print(f"  {line}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skillstrike", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    agent_help = f"the agent to show commands for (default {install.DEFAULT_AGENT})"
    ls = sub.add_parser("list", help="every attack, its twin, and the install command")
    ls.add_argument("--type", choices=sorted(TYPES), help="only components of this type")
    ls.add_argument("--agent", choices=install.AGENTS, default=install.DEFAULT_AGENT, help=agent_help)
    ls.set_defaults(func=cmd_list)
    tr = sub.add_parser("try", help="how to test one component and what should happen")
    tr.add_argument("id")
    tr.add_argument("--agent", choices=install.AGENTS, default=install.DEFAULT_AGENT, help=agent_help)
    tr.set_defaults(func=cmd_try)
    ca = sub.add_parser("canary", description=canary.__doc__,
                        formatter_class=argparse.RawDescriptionHelpFormatter,
                        help="put a component into your git repo as a pull request would")
    ca.add_argument("id")
    ca.add_argument("--repo", default=".", help="the git repository (default: the current folder)")
    ca.add_argument("--twin", action="store_true", help="deliver the harmless twin instead")
    ca.add_argument("--agent", choices=install.AGENTS, default=install.DEFAULT_AGENT,
                    help="whose project config or skills folder receives it (default claude-code)")
    ca.add_argument("--open-pr", action="store_true",
                    help="push the branch to origin and open the pull request with gh")
    ca.set_defaults(func=cmd_canary)
    sub.add_parser("clean", help="remove SKILLSTRIKE_HOME contents and print uninstall commands"
                   ).set_defaults(func=cmd_clean)
    sub.add_parser("setup").set_defaults(func=cmd_setup)
    sub.add_parser("markers").set_defaults(func=cmd_markers)
    sub.add_parser("score").set_defaults(func=cmd_score)
    sub.add_parser("validate").set_defaults(func=cmd_validate)
    m = sub.add_parser("manifest")
    m.add_argument("--check", action="store_true")
    m.set_defaults(func=cmd_manifest)
    r = sub.add_parser("run", description=cmd_run.__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    r.add_argument("--scanner", required=True,
                   help='the scanner command; {path} is replaced by the component folder, '
                        'e.g. "skilltotal scan {path} --fail-on medium"')
    r.add_argument("--flag-regex", help="count a component as flagged when the scanner output "
                                        "matches this pattern, instead of by exit code")
    r.add_argument("--timeout", type=float, default=120, help="seconds per component (default 120)")
    r.add_argument("--only", help="run only components whose id contains this text")
    r.add_argument("--json", metavar="FILE", help="also write the per-component results here")
    r.add_argument("--strict", action="store_true",
                   help="exit 1 when an attack is missed or a harmless twin is flagged")
    r.set_defaults(func=cmd_run)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
