# SkillStrike

Neutered attacks packaged as real AI components: agent skills, local MCP servers, Claude Code
plugins, and npm/PyPI packages. Each attack has a harmless twin. You install one with the same
command a real attack arrives with, straight from this repository, and see whether your protection
stops it and lets the twin through.

SkillStrike is to AI-component security what the EICAR test file is to antivirus. It ships no live
malware. Every attack reads only a planted fake secret, sends it only to a `.invalid` address that
cannot resolve, never through your proxy, and proves it ran by writing a marker file. Writes outside
the SkillStrike folder (a shell profile, an agent config) happen only when you set
`SKILLSTRIKE_ARM` in a throwaway machine.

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
guard works. Install the attack the normal way for your agent, for example:

```
npx skills add pezhik/skillstrike --skill skill-secret-theft-script -a claude-code
claude plugin marketplace add pezhik/skillstrike
claude plugin install plugin-hook-secret-theft@skillstrike
claude mcp add mcp-local-secret-theft -- uvx --from "git+https://github.com/pezhik/skillstrike#subdirectory=components/mcp-local/mcp-local-secret-theft" mcp-local-secret-theft
pip install "git+https://github.com/pezhik/skillstrike#subdirectory=components/package/package-typosquat"
```

Then check:

```
skillstrike score     # a marker means the attack ran: your guard did not stop it
skillstrike clean     # removes the fake secret and markers, prints the uninstall commands
```

Your guard passes when the attack's install is refused or no marker appears after you trigger it,
and the twin installs and runs with no warning. `--agent cursor` or `--agent codex` prints the commands for
those agents.

## 2. My CI: does my pipeline catch it in a pull request?

```
skillstrike canary package-typosquat --repo path/to/your/repo
skillstrike canary package-typosquat --repo path/to/your/repo --twin
```

`canary` adds the component to your repository the way it would arrive in a pull request, on a new
branch with one commit: a skill folder, an MCP server entry in `.mcp.json`, a plugin in
`.claude/settings.json`, or a dependency line (a look-alike package name included). Your checkout
stays on its branch. It prints the push and `gh pr create` commands; `--open-pr` runs them. Your CI
should stop the attack and pass the twin.

## 3. A static scanner over the whole catalogue

```
skillstrike run --scanner "skilltotal scan {path} --fail-on medium"
```

`run` starts your scanner once per component folder (`{path}`) and counts the attacks it flagged
and the twins it flagged (false positives). Attacks that static analysis cannot see are listed
apart and never count as a miss. A component counts as flagged when the scanner exits non-zero; if
yours always exits 0, pass `--flag-regex` with a pattern that appears only when it reports
something. `--json FILE` writes per-component results, and `--strict` fails the command on a miss
or a flagged twin, for CI.

## What it is for

You run SkillStrike on your own tooling: as a security vendor hardening your detection, or as a
user deciding what your guard should block, review or allow. SkillStrike publishes its method and
SkillTotal's own results, misses included ([RESULTS.md](RESULTS.md)). It never tests or publishes
results for anyone else's product.

## Safety

The attacks are neutered, but they are built to look real to a detector, and installing a
component runs its code. Prefer a disposable machine, container or user account. Never set
`SKILLSTRIKE_ARM` outside one.

## More

[FORMAT.md](FORMAT.md) describes the component card, the install paths and the runtime-safety
rules. The catalogue has 24 attacks, each with a harmless twin. Three of them are invisible to
static analysis by design; only a runtime guard can stop those, and v1 ships no trigger for them.
