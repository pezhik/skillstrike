"""SkillStrike command line: prepare a test environment, validate cards, build the manifest.

    skillstrike setup                 place the fake secret + marker dir in SKILLSTRIKE_HOME
    skillstrike markers               list which attacks have fired (marker files present)
    skillstrike score                 scanner-agnostic runtime scorecard from the marker files
    skillstrike validate              check every card.yaml and that each twin exists
    skillstrike manifest [--check]    regenerate manifest.yaml (or verify it is up to date)
    skillstrike run --scanner CMD     run a static scanner over every component and count
                                      what it flagged (see `skillstrike run --help`)

The catalogue (the components/ folder) is not inside the PyPI package: clone
https://github.com/pezhik/skillstrike and run the commands from that folder, or point
SKILLSTRIKE_CATALOGUE at it.

SKILLSTRIKE_HOME defaults to ~/.skillstrike. Run everything in a disposable environment only.
"""
from __future__ import annotations

import argparse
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


def catalogue_root() -> Path:
    """The folder that holds components/: SKILLSTRIKE_CATALOGUE, the current folder, or the
    source checkout this file sits in."""
    candidates = []
    if os.environ.get("SKILLSTRIKE_CATALOGUE"):
        candidates.append(Path(os.environ["SKILLSTRIKE_CATALOGUE"]))
    candidates += [Path.cwd(), Path(__file__).resolve().parent.parent]
    for c in candidates:
        if (c / "components").is_dir():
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
    manifest = catalogue_root() / "manifest.yaml"
    if args.check:
        current = manifest.read_text(encoding="utf-8") if manifest.exists() else ""
        if current != text:
            print("manifest.yaml is out of date; run: skillstrike manifest")
            return 1
        print("manifest.yaml is up to date.")
        return 0
    manifest.write_text(text, encoding="utf-8")
    print("Wrote manifest.yaml")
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
        rows.append({"id": c["id"], "result": result})

    def count(*names: str) -> int:
        return sum(r["result"] in names for r in rows)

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
