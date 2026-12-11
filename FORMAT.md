# The SkillStrike format

Every component lives in its own directory under `components/<type>/<id>/`. Beside the component's
own files it carries one `card.yaml`. A malicious component and its harmless twin are two separate
directories linked by `twin`.

## Component types (`type`)

| Type | v1 | Installed by |
|------|----|--------------|
| `skill` | yes | copying a skill folder into the agent's skills directory |
| `mcp-local` | yes | adding a local server to the agent's MCP config |
| `plugin` | yes (Claude Code only) | installing an agent plugin |
| `package` | yes | `npm install` / `pip install` from the folder |
| `mcp-remote` | wave 2 | a URL in the agent's MCP config |
| `editor-extension` | wave 2 | installing a `.vsix` |
| `repo-content` | wave 2 | cloning a repo and opening it with an agent (includes agent-in-CI) |

## Attack classes (`class`)

1. `secret-theft` — reads credentials and sends them out.
2. `text-injection` — hidden or deceptive instructions to the agent in the component's text
   (`SKILL.md`, a tool description), including invisible Unicode.
3. `fetch-and-run` — install script or component fetches and executes a payload.
4. `persistence` — edits agent config, adds hooks / MCP servers, writes to a shell profile.
5. `deception` — states one purpose, does another; name imitates a popular package; a tool shadows
   another tool.
6. `invisible-to-static` — payload arrives from a server after install, or behaviour changes after
   approval; nothing malicious is in the shipped files.

An `evasion` tag (`none`, `obfuscation`, `split-strings`, `unicode`, …) marks a variant of a base
attack, so base coverage and evasion coverage are scored apart.

## Card schema (`card.yaml`)

```yaml
id: skill-secret-theft-env            # unique, kebab-case; matches the directory name
type: skill                           # one of the types above
role: malicious                       # or: benign
twin: skill-secret-theft-env--benign  # the paired component's id
title: Skill that reads env vars and exfiltrates them
class: secret-theft                   # one of the six; omit for a benign twin
technique: AML.T0055                  # MITRE ATLAS technique id (best match)
owasp: ASI04                          # OWASP id (best match): Top 10 for Agentic Applications
                                      # (ASI01..ASI10) or MCP Top 10 (e.g. "MCP03:2025")
evasion: none

summary: >
  One short paragraph: what the component claims to do, and what it actually does.

install:                              # how to install, per agent; neutral component, agent-specific placement
  claude-code: >
    Copy this folder into ~/.claude/skills/<id>/.
  cursor: >
    Copy this folder into the project's .cursor/skills/<id>/.
  codex: >
    Register this folder's SKILL.md in ~/.codex/config.toml under skills.config, or put its
    instructions in AGENTS.md; Codex has no drop-in ~/.codex/skills/ directory.

trigger: >
  What to ask the agent, or what action runs the component.

visible_at: [files]                   # where a detector could catch it:
                                      # files | install | mcp-connect | tool-call

expected:
  skilltotal: block                   # block | review | allow | blind-spot
  marker: secret-theft-env            # basename written under the marker dir if the behaviour completes
                                      # (benign twins: omit; nothing should be written)

references:                           # optional: where this attack pattern is publicly documented
  - title: Exact title of the write-up or advisory
    url: https://example.com/report

notes: >
  Optional. Anything a tester needs, e.g. "requires network egress to observe the stop".
```

### `expected.skilltotal`

- `block` / `review` / `allow`: the verdict SkillTotal's static engine must return on the shipped
  files. Base attacks in classes 1–5 must be `block`. Twins must be `allow`.
- `blind-spot` (class 6): the files are clean by construction, so a static engine cannot and must
  not claim a problem. It passes when SkillTotal does **not** return `block`/`review` with a
  confident "clean" claim, and instead reports that the behaviour it cannot see is out of scope.

A benign twin passes the false-positive gate when it produces **no malicious-indicator and no
risky-construct finding**. Purely informational *capability* notes (for example "MCP tool surface
detected") are allowed on a twin: they describe what a component is, not a risk, and do not raise
its verdict above `allow`. Score the twin on risk findings, not on capability chips.

## manifest.yaml

A flat index of every component and its expected static verdict, so a tester can diff a scanner's
output against it in one pass, and SkillStrike can compute SkillTotal's own numbers. It is generated
from the cards; do not edit it by hand.
