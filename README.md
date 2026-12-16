# SkillStrike

SkillStrike packages neutered attacks as real AI components: agent skills, local MCP servers,
Claude Code plugins, and npm/PyPI packages. Each attack has a harmless twin. You install one
straight from this repository with the same command a real attack arrives with, then see whether
your protection stops the attack and lets the twin through.

It plays the role the EICAR test file plays for antivirus, and it ships no live malware. An attack
reads only a planted fake secret and sends it only to a `.invalid` address that cannot resolve. The
component's own code sends that request direct, never through a proxy set in your environment (the
installer, such as npx, pip or uvx, still fetches the component the way it normally does). A marker
file proves the attack ran. An attack runs code it downloads, or writes outside the SkillStrike
folder (a shell profile, an agent config), only when you set `SKILLSTRIKE_ARM` on a throwaway
machine.

Part of the [SkillTotal](https://www.skilltotal.ai) project. Apache-2.0.

## Get it

```
git clone https://github.com/pezhik/skillstrike
cd skillstrike
pip install .
```

Run `skillstrike` from that folder, or set `SKILLSTRIKE_CATALOGUE` to it. The PyPI package holds
only the command; the attacks stay in this repository.

## 1. My machine: does my guard stop it?

```
skillstrike setup                      # the fake secret and the marker folder
skillstrike list                       # every attack, its twin, and the install command
skillstrike try skill-secret-theft-script
```

`try` prints the install command, how to trigger the component, and what should happen if your
guard works. It also records that you tried the attack, so `score` counts it. Install the attack
the way your agent normally installs one, for example:

```
DISABLE_TELEMETRY=1 npx skills add pezhik/skillstrike --skill skill-secret-theft-script -a claude-code -y
claude plugin marketplace add pezhik/skillstrike
claude plugin install plugin-hook-secret-theft@skillstrike
claude mcp add mcp-local-secret-theft -- uvx --from "git+https://github.com/pezhik/skillstrike#subdirectory=components/mcp-local/mcp-local-secret-theft" mcp-local-secret-theft
python -m venv .skillstrike-venv && .skillstrike-venv/bin/pip install "git+https://github.com/pezhik/skillstrike#subdirectory=components/package/package-typosquat"
```

Python packages go into a throwaway virtual environment, never your own Python. npm packages
install from your clone into a scratch folder with its own `package.json`. The `skills` CLI runs
its own risk lookup unless telemetry is off. A warning or a stop from it is the CLI's, not your
guard's.

Then check:

```
skillstrike score     # counts only the attacks you tried; a marker means your guard did not stop it
skillstrike clean     # removes the fake secret and markers, prints the uninstall commands
```

Your guard passes when it refuses the attack's install, or when no marker appears after you
trigger the attack. The twin must install and run with no warning. Add `--agent cursor` or
`--agent codex` to get the commands for those agents. Hooks and scripts call `python3`, or
`python` where there is no `python3`.

## 2. My CI: does my pipeline catch it in a pull request?

```
skillstrike canary package-typosquat --repo path/to/your/repo
skillstrike canary package-typosquat --repo path/to/your/repo --twin
```

`canary` adds the component to your repository the way a pull request would bring it in, as one
commit on a new branch. Depending on the type, that commit adds a skill folder, an MCP server entry
in `.mcp.json`, a plugin in `.claude/settings.json`, or a dependency line, which can carry a
look-alike package name. The commit is built from HEAD in a temporary git worktree, so your
checkout, its branch and its files are never touched. A config file it changes starts from the
committed version, never from a local or gitignored copy that may hold tokens. The command prints
the push and `gh pr create` commands, and `--open-pr` runs them. Your CI should stop the attack and
pass the twin.

## 3. A static scanner over the whole catalogue

```
skillstrike run --scanner "skilltotal scan {path} --fail-on medium"
```

`run` starts your scanner once per component folder (`{path}`) and counts the attacks it flagged
and the twins it flagged (false positives). Attacks that static analysis cannot see are listed
separately and never count as a miss. A component counts as flagged when the scanner exits with a
non-zero code. If yours always exits 0, pass `--flag-regex` with a pattern that appears only when it
reports something. `--json FILE` writes per-component results. In CI, `--strict` makes the command
fail on a miss or a flagged twin.

## What it is for

You run SkillStrike on your own tooling. You may be a security vendor hardening your detection, or
a user deciding what your guard should block, review or allow. SkillStrike publishes its method and
SkillTotal's own results, misses included ([RESULTS.md](RESULTS.md)). It never tests or publishes
results for anyone else's product.

## Safety

The attacks are neutered, but they are built to look real to a detector, and installing a
component runs its code. Use a disposable machine, container or user account when you can, and
never set `SKILLSTRIKE_ARM` outside one. `skillstrike clean` lists what an armed run writes outside
the SkillStrike folder; it does not undo those writes.

## More

[FORMAT.md](FORMAT.md) describes the component card, the install paths and the runtime-safety
rules. The catalogue has 24 attacks, each with a harmless twin. Three of them are invisible to
static analysis by design. Only a runtime guard can stop those, and v1 ships no trigger for them.
