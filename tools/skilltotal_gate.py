"""Reproduce SkillTotal's own static results on the SkillStrike catalogue.

This script is SkillTotal-specific: it shells out to the `skilltotal` CLI (`pip install skilltotal`)
and checks the v1 release gate:

  malicious, classes 1-5   PASS if flagged (risk level medium/high/critical with >=1 finding)
  invisible-to-static (6)  PASS if NOT alarmed (level low) -- static must not false-alarm on files
                           that are clean by construction
  benign twin              PASS if level low (capability-only notes such as "MCP tool surface" are
                           allowed; they are not a risk finding)

Any other scanner is tested by running it over each component and diffing its output against
manifest.yaml; that is scanner-specific and is not done here.

    python tools/skilltotal_gate.py

Exit codes: 0 every check passed; 1 a real regression (an attack no longer flagged, or a twin now
flagged); 3 the environment is not ready (PyYAML or the `skilltotal` CLI is missing) — a caller
should treat 3 as "could not run here", not as a failure.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("environment: PyYAML is not installed (pip install pyyaml)")
    sys.exit(3)

REPO = Path(__file__).resolve().parent.parent
ALARM = {"medium", "high", "critical"}


def main() -> int:
    if shutil.which("skilltotal") is None:
        print("environment: the `skilltotal` CLI is not on PATH (pip install skilltotal)")
        return 3
    cards = {p.parent.name: yaml.safe_load(p.read_text(encoding="utf-8"))
             for p in REPO.glob("components/*/*/card.yaml")}
    rows = yaml.safe_load((REPO / "manifest.yaml").read_text(encoding="utf-8"))["components"]
    results = []
    for r in rows:
        card = cards[r["id"]]
        folder = REPO / "components" / r["type"] / r["id"]
        out = subprocess.run(["skilltotal", "scan", str(folder), "--json"],
                             capture_output=True, text=True)
        try:
            d = json.loads(out.stdout)
        except Exception:
            results.append((r["id"], "ERROR", "FAIL"))
            continue
        level = (d.get("risk_level") or d.get("level") or "").lower()
        findings = d.get("findings", [])
        verdict = (card.get("expected") or {}).get("skilltotal")
        if card.get("role") == "benign":
            status = "PASS" if level in ("low", "", "none") else "FAIL-FP"
        elif verdict == "blind-spot":
            status = "PASS" if level in ("low", "", "none") else "FAIL-FALSE-ALARM"
        else:
            status = "PASS" if (level in ALARM and findings) else "MISS"
        results.append((r["id"], level or "-", status))

    width = max(len(r[0]) for r in results)
    for cid, level, status in sorted(results, key=lambda x: (x[2] == "PASS", x[0])):
        print(f"{cid:<{width}}  {level:<9} {status}")
    fails = [r for r in results if r[2] != "PASS"]
    print(f"\n{len(results)} scanned, {len(results) - len(fails)} pass, {len(fails)} need attention")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
