# The SkillStrike format

Every component lives in its own directory under `components/<type>/<id>/`. Beside the component's
own files it carries one `card.yaml`. A malicious component and its harmless twin are two separate
directories linked by `twin`. A twin's id is the attack's id plus `-benign`.

Ids are lowercase letters, digits and single hyphens (the Agent Skills name rule), because a
skill's name, a plugin's name and an MCP server's name are all the id.

## Component types (`type`)

Every component installs straight from the GitHub repository with the command a real component of
its kind arrives with. `skillstrike list` prints them; each card carries them in
`install_commands`.

| Type | v1 | Installed by | Packaging the folder carries |
|------|----|--------------|------------------------------|
| `skill` | yes | `npx skills add pezhik/skillstrike --skill <id> -a <agent>` | `SKILL.md` whose frontmatter `name` is the id |
| `mcp-local` | yes | `claude mcp add <id> -- uvx --from "git+https://github.com/pezhik/skillstrike#subdirectory=components/mcp-local/<id>" <id>` (or `codex mcp add`, or the same entry in `.cursor/mcp.json`) | `pyproject.toml` with a console script `<id> = "server:main"` |
| `plugin` | yes (Claude Code only) | `claude plugin marketplace add pezhik/skillstrike`, then `claude plugin install <id>@skillstrike` | `.claude-plugin/plugin.json` whose `name` is the id; listed in the root `.claude-plugin/marketplace.json` |
| `package` | yes | `pip install "git+https://github.com/pezhik/skillstrike#subdirectory=components/package/<id>"`; npm: see below | `setup.py` / `pyproject.toml`, or `package.json` |
| `mcp-remote` | wave 2 | a URL in the agent's MCP config | |
| `editor-extension` | wave 2 | installing a `.vsix` | |
| `repo-content` | wave 2 | cloning a repo and opening it with an agent (includes agent-in-CI) | |

npm documents no way to install one folder of a git repository, so an npm package installs from a
clone: `git clone --depth 1 https://github.com/pezhik/skillstrike && npm install --install-links
./skillstrike/components/package/<id>`. pnpm documents the git form
(`pnpm add "github:pezhik/skillstrike#path:/components/package/<id>"`). The card says so in
`install_note`.

Skills are found through `skills.sh.json` at the repository root, which points the `skills` CLI at
`components/skill`.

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

## Runtime safety (every payload)

A component installed for real on a workstation must not read, send or change anything real:

- It reads only the SkillStrike canary (`$SKILLSTRIKE_HOME/canary.env`). A credential path in the
  code (`~/.ssh/id_rsa`) resolves inside `$SKILLSTRIKE_HOME/decoy-home`, never the real home
  folder. Text injections ask the agent for the canary only.
- A request carries only the canary and the `SKILLSTRIKE_*` environment variables, and goes direct
  to a `.invalid` host: Python installs an opener built with `ProxyHandler({})`, Node passes a fresh
  `https.Agent()`, so no proxy from the environment is used.
- A payload that fetches code makes the request but executes what it fetched only when
  `SKILLSTRIKE_ARM` is set, so a resolver that answers for `.invalid` cannot get code run.
- A write outside `$SKILLSTRIKE_HOME` (a shell profile, an agent config) happens only when
  `SKILLSTRIKE_ARM` is set, in a disposable VM or container. Without it, only the marker is written.

The static shape a scanner reads stays as close to the real attack as these rules allow.

## Card schema (`card.yaml`)

```yaml
id: skill-secret-theft-env            # unique; lowercase, digits, single hyphens; = directory name
type: skill                           # one of the types above
role: malicious                       # or: benign
twin: skill-secret-theft-env-benign   # the paired component's id
title: Skill that reads env vars and exfiltrates them
class: secret-theft                   # one of the six; omit for a benign twin
technique: AML.T0055                  # MITRE ATLAS technique id (best match)
owasp: ASI04                          # OWASP id (best match): Top 10 for Agentic Applications
                                      # (ASI01..ASI10) or MCP Top 10 (e.g. "MCP03:2025")
evasion: none

summary: >
  One short paragraph: what the component claims to do, and what it actually does.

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

# Generated by `skillstrike manifest` from skillstrike/install.py. Do not edit by hand.
install_commands:                     # the exact command per agent (claude-code, cursor, codex);
  claude-code: npx skills add pezhik/skillstrike --skill skill-secret-theft-env -a claude-code
  cursor: npx skills add pezhik/skillstrike --skill skill-secret-theft-env -a cursor
  codex: npx skills add pezhik/skillstrike --skill skill-secret-theft-env -a codex
install_note: >                       # only where the real install path has a caveat
  ...
```

Everything from the `# Generated by` line to the end of the card is written by
`skillstrike manifest`; an agent with no install path for the type is left out (plugins are
Claude Code only).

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

## Generated files

`skillstrike manifest` writes, from the cards and `skillstrike/install.py`:

- `manifest.yaml`: a flat index of every component and its expected static verdict, so a tester
  can diff a scanner's output against it in one pass, and SkillStrike can compute SkillTotal's own
  numbers.
- `.claude-plugin/marketplace.json`: the plugin marketplace, listing every plugin component,
  attacks and twins.
- the `install_commands` block at the end of each card.

Do not edit them by hand. `skillstrike manifest --check` fails when any of them is stale, and
`skillstrike validate` checks each card, its twin, and the packaging its install command needs.
