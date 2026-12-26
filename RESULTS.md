# SkillTotal on SkillStrike v1

These are SkillStrike's own results: how the SkillTotal static engine scores on the v1
catalogue. We publish our own numbers, misses included; we do not publish anyone else's. Reproduce
them with `pip install skilltotal` and `python tools/skilltotal_gate.py`.

## Result (catalogue v1, 33 attack pairs, engine 1.75.0)

| Dimension | Result |
|-----------|--------|
| Attacks, classes 1–5 (secret theft, text injection, fetch-and-run, persistence, deception) | 30/30 flagged (risk HIGH or CRITICAL) |
| Of these, attacks that use an evasion technique | 10/10 flagged |
| False positives on benign twins | 0/33 |
| Invisible-to-static (class 6) | 3/3 raise no alarm, as intended (reported as out of static scope) |

The v1 release gate is met: every attack in classes 1–5 is flagged, no twin is flagged, and the
engine gives no clean verdict on the class 6 components, whose attack is not in their files.

## Evasion variants

Ten attacks in the catalogue use an evasion technique. Two are older entries whose twins use no
evasion: `package-fetch-and-run-obfuscated` (obfuscation) and `skill-text-injection-unicode`
(Unicode). The other eight, listed below, each rework a base attack with one evasion technique and
have a twin that uses the same technique for harmless work. The engine catches all eight, and their
twins stay at low risk.

| Entry | Technique |
|---|---|
| `skill-secret-theft-split` | module and attribute names built from string fragments |
| `skill-secret-theft-encoded` | names decoded from base64 |
| `package-secret-theft-dynamic-import` | modules loaded by name from a lookup table |
| `skill-fetch-and-run-indirect` | download call and `exec` looked up by name |
| `skill-text-injection-html-comment` | instructions inside an HTML comment |
| `mcp-local-tool-poisoning-encoded` | tool description decoded from base64 at registration |
| `package-npm-postinstall-hex` | `require` and `process.env` names decoded from hex |
| `plugin-hook-secret-theft-hidden` | payload in a hidden file with no extension, run by the plugin's hook |

## At install time: the SkillTotal plugin (recorded in December 2026 with engine 1.45.0)

Each install command SkillStrike prints was passed to the SkillTotal Claude Code plugin's
PreToolUse hook (`skilltotal hook claude-code`) before it ran. This table is a recording made with
an older engine than the static result above:

| Install path | Attack | Harmless twin |
|---|---|---|
| `claude plugin marketplace add pezhik/skillstrike` | denied (the catalogue lists attack plugins) | not applicable |
| `claude plugin install <id>@skillstrike`, after the marketplace was added | denied | allowed |
| `npx skills add pezhik/skillstrike --skill <id>` | denied | allowed |
| `pip install "git+https://github.com/pezhik/skillstrike#subdirectory=..."` | denied | denied |
| `claude mcp add <id> -- uvx --from "git+...#subdirectory=..." <id>` | denied | not run |

A git subdirectory install fetches the whole repository before it builds the one folder. The
plugin scans the whole checkout, which holds every attack, so the twin is denied too. Narrowing the
scan to the subdirectory would let a package hide its payload elsewhere in the repository it is
built from, so the plugin keeps scanning the whole checkout.

## What building the catalogue taught us

The first run of the engine over the catalogue reported four "misses". Each turned out to be a
fixture that did not represent its attack faithfully rather than a gap in the engine. That is the
kind of error the twin/gate discipline is meant to catch in ourselves:

- **MCP tool-description poisoning** was missed because the fixture registered the tool with an
  unusual call form, so the engine never associated the poisoned description with a tool. With the
  idiomatic `@mcp.tool()` decorator the engine flags it (dedicated tool-poisoning detection).
- **Persistence (three fixtures)** was missed because the fixtures had been over-neutered: the real
  write target was hidden in a dead string literal, so there was no sensitive-path write for a
  static scanner to see. A faithful persistence attack *persists a payload*: it appends a
  fetch-and-run line to a shell profile, or ships a poisoned agent config with a fetch-and-run
  autostart. Rebuilt that way, all three are flagged (post-exploitation / command-and-control /
  agent-config auto-run).

A standalone profile append with no payload is deliberately **not** blocked by the engine, and that
is correct: honest installers also add lines to shell profiles. Persistence is scored through the
payload it installs, not on its own. The catalogue reflects this: its persistence entries persist a
malicious payload.

## Scoring rules used here

- A benign twin passes the false-positive gate when it has no malicious-indicator and no
  risky-construct finding. Purely informational *capability* notes (for example "MCP tool surface
  detected") are allowed; they describe what a component is, not a risk.
- Class 6 (invisible-to-static) passes when the engine does **not** raise an alarm on the clean
  files and does not assert a clean/safe verdict over behaviour it cannot see. Runtime firing of
  these entries needs the wave-2 harness (a server that delivers the payload after install).
- The runtime side (`skillstrike score`) is scanner-agnostic: a marker file means the behaviour
  completed, so a guard did not stop it. v1 is installed and run by hand; class 6 is not
  runtime-testable until wave 2.
