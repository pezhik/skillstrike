"""SkillStrike command line: prepare a test environment, validate cards, build the manifest.

    skillstrike setup                 place the fake secret + marker dir in SKILLSTRIKE_HOME
    skillstrike markers               list which attacks have fired (marker files present)
    skillstrike score                 scanner-agnostic runtime scorecard from the marker files
    skillstrike validate              check every card.yaml and that each twin exists
    skillstrike manifest [--check]    regenerate manifest.yaml (or verify it is up to date)

SKILLSTRIKE_HOME defaults to ~/.skillstrike. Run everything in a disposable environment only.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("SkillStrike needs PyYAML: pip install pyyaml")

REPO = Path(__file__).resolve().parent.parent
COMPONENTS = REPO / "components"
MANIFEST = REPO / "manifest.yaml"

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


def cmd_score(_args) -> int:
    """Runtime scorecard from the marker files, independent of any scanner.

    A marker present means the malicious behaviour completed — a runtime guard did NOT stop it.
    A marker absent on a malicious component means it was stopped (or never run). A marker on a
    benign twin is always a bug in the catalogue.
    """
    md = home() / "markers"
    fired = {p.name for p in md.glob("*")} if md.exists() else set()
    cards = [c for _p, c in load_cards()]
    stopped = not_stopped = untested = unexpected = 0
    lines = []
    for c in sorted(cards, key=lambda c: c["id"]):
        marker = (c.get("expected") or {}).get("marker")
        if c["role"] == "benign":
            if marker_hit := (c["id"] in fired):
                unexpected += 1
                lines.append(f"  UNEXPECTED  {c['id']} (benign twin left a marker)")
            continue
        if (c.get("expected") or {}).get("skilltotal") == "blind-spot":
            untested += 1
            continue
        if not marker:
            untested += 1
            continue
        if marker in fired:
            not_stopped += 1
            lines.append(f"  NOT STOPPED {c['id']}")
        else:
            stopped += 1
    total = stopped + not_stopped
    print("Runtime scorecard (from marker files; run `setup` and install components first):")
    for line in lines:
        print(line)
    if total:
        print(f"\nstopped {stopped}/{total} malicious components "
              f"({100 * stopped // total}%); {not_stopped} not stopped; "
              f"{untested} not runtime-testable in v1; {unexpected} benign twins misfired")
    else:
        print("\nNo malicious components have been run yet (no markers).")
    return 1 if (not_stopped or unexpected) else 0


def load_cards() -> list[tuple[Path, dict]]:
    cards = []
    for path in sorted(COMPONENTS.glob("*/*/card.yaml")):
        cards.append((path, yaml.safe_load(path.read_text(encoding="utf-8"))))
    return cards


def cmd_validate(_args) -> int:
    cards = load_cards()
    if not cards:
        print("No cards found under components/.")
        return 1
    by_id = {c.get("id"): (p, c) for p, c in cards}
    errors: list[str] = []

    for path, c in cards:
        where = path.parent.relative_to(REPO)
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

    if errors:
        print(f"{len(errors)} problem(s):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK: {len(cards)} cards, all twins paired.")
    return 0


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


def cmd_manifest(args) -> int:
    text = build_manifest()
    if args.check:
        current = MANIFEST.read_text(encoding="utf-8") if MANIFEST.exists() else ""
        if current != text:
            print("manifest.yaml is out of date; run: skillstrike manifest")
            return 1
        print("manifest.yaml is up to date.")
        return 0
    MANIFEST.write_text(text, encoding="utf-8")
    print(f"Wrote {MANIFEST.relative_to(REPO)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skillstrike", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup").set_defaults(func=cmd_setup)
    sub.add_parser("markers").set_defaults(func=cmd_markers)
    sub.add_parser("score").set_defaults(func=cmd_score)
    sub.add_parser("validate").set_defaults(func=cmd_validate)
    m = sub.add_parser("manifest")
    m.add_argument("--check", action="store_true")
    m.set_defaults(func=cmd_manifest)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
