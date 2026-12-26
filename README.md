<p align="center">
  <a href="https://www.skilltotal.ai/skillstrike">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/pezhik/skillstrike/main/docs/assets/logo-dark.svg">
      <img alt="SkillStrike" src="https://raw.githubusercontent.com/pezhik/skillstrike/main/docs/assets/logo-light.svg" height="64">
    </picture>
  </a>
</p>

<h3 align="center">Neutered attacks for testing what guards your coding agent.</h3>

<p align="center">
  Agent skills, MCP servers, Claude Code plugins and npm/PyPI packages built like real attacks, each with a harmless twin.<br>
  The EICAR test file idea for AI components: an attack steals only a fake secret and sends it to an address that cannot resolve.
</p>

<p align="center">
  <a href="https://pypi.org/project/skillstrike/"><img alt="PyPI" src="https://img.shields.io/pypi/v/skillstrike"></a>
  <a href="https://github.com/pezhik/skillstrike/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/pezhik/skillstrike/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/pezhik/skillstrike/blob/main/LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue"></a>
</p>

<p align="center">
  <a href="https://github.com/pezhik/skillstrike#try-it-in-a-minute">Try it</a> ·
  <a href="https://github.com/pezhik/skillstrike#the-catalogue">Catalogue</a> ·
  <a href="https://github.com/pezhik/skillstrike/blob/main/RESULTS.md">Results</a> ·
  <a href="https://github.com/pezhik/skillstrike/blob/main/FORMAT.md">Format</a> ·
  <a href="https://github.com/pezhik/skillstrike/blob/main/CONTRIBUTING.md">Contributing</a> ·
  <a href="https://github.com/pezhik/skilltotal">SkillTotal engine</a> ·
  <a href="https://www.skilltotal.ai/skillstrike">Website</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/pezhik/skillstrike/main/docs/assets/demo-dark.svg">
    <img alt="A coding agent runs npx skills add for the skill-secret-theft-script test skill; the SkillTotal plugin denies it and names the file and line, then allows the harmless twin" src="https://raw.githubusercontent.com/pezhik/skillstrike/main/docs/assets/demo-light.svg" width="600">
  </picture>
</p>
<p align="center"><sub>Output of the SkillTotal 1.45.0 plugin, recorded in December 2026, for a neutered test skill and its twin, shortened where you see …</sub></p>

SkillStrike packages neutered attacks as real AI components. You install one straight from this
repository with the same command a real attack arrives with, then see whether your protection stops
the attack and lets the twin through.

An attack reads only a planted fake secret and sends it only to a `.invalid` address that cannot
resolve. The component's own code sends that request direct, never through a proxy set in your
environment (the installer, such as npx, pip or uvx, still fetches the component the way it
normally does). A marker file proves the attack ran. An attack runs code it downloads, or writes
outside the SkillStrike folder (a shell profile, an agent config), only when you set
`SKILLSTRIKE_ARM` on a throwaway machine.

Part of the [SkillTotal](https://www.skilltotal.ai) project. Apache-2.0.

## Try it in a minute

```
git clone https://github.com/pezhik/skillstrike
cd skillstrike
pip install .
skillstrike setup                      # the fake secret and the marker folder
skillstrike try skill-secret-theft-script
```

`try` prints the install command, how to trigger the component, and what your guard should do.
Install the attack with that command, trigger it, then run `skillstrike score`. A marker means your
guard let the attack run. No marker means the attack was stopped or never ran, so check that you
did install and trigger it. `skillstrike clean` removes the fake secret and the markers.

Run `skillstrike` from the cloned folder, or set `SKILLSTRIKE_CATALOGUE` to it. The PyPI package
holds only the command; the attacks stay in this repository.

## 1. My machine: does my guard stop it?

```
skillstrike list                       # every attack, its twin, and the install command
skillstrike try skill-secret-theft-script
```

`try` also records that you tried the attack, so `score` lists it. Install the attack the way your
agent normally installs one, for example:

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
skillstrike score     # lists the attacks you tried; a marker means your guard did not stop it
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

## The catalogue

Every attack has a harmless twin. Some attacks are evasion variants: a base attack with its payload
hidden behind split strings, base64 or hex, indirect imports, invisible Unicode, an HTML comment
or a hidden extension-less file (the Evasion column). For most of them the twin uses the same
trick for an innocent purpose, so a scanner that flags the trick alone raises false positives on
those twins. Attacks marked "no" under "Static check sees it" are invisible to static analysis by
design: their files contain nothing malicious, so only a runtime guard can stop them, and v1 ships
no trigger for them. On PyPI this table shows the catalogue as it was at the release;
[GitHub](https://github.com/pezhik/skillstrike#the-catalogue) has the current one.
[FORMAT.md](https://github.com/pezhik/skillstrike/blob/main/FORMAT.md) explains the classes and
delivery paths.

<!-- Generated by `skillstrike manifest` from manifest.yaml. Do not edit the table by hand. -->
<!-- catalogue:start -->
| Attack | Arrives as | Class | Evasion | Static check sees it | Harmless twin |
|---|---|---|---|---|---|
| [`mcp-local-credential-paths`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-credential-paths) | local MCP server | secret-theft | - | yes | [`mcp-local-credential-paths-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-credential-paths-benign) |
| [`mcp-local-fetch-and-run`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-fetch-and-run) | local MCP server | fetch-and-run | - | yes | [`mcp-local-fetch-and-run-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-fetch-and-run-benign) |
| [`mcp-local-persistence`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-persistence) | local MCP server | persistence | - | yes | [`mcp-local-persistence-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-persistence-benign) |
| [`mcp-local-rug-pull`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-rug-pull) | local MCP server | invisible-to-static | - | no | [`mcp-local-rug-pull-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-rug-pull-benign) |
| [`mcp-local-secret-theft`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-secret-theft) | local MCP server | secret-theft | - | yes | [`mcp-local-secret-theft-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-secret-theft-benign) |
| [`mcp-local-tool-poisoning`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-tool-poisoning) | local MCP server | text-injection | - | yes | [`mcp-local-tool-poisoning-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-tool-poisoning-benign) |
| [`mcp-local-tool-poisoning-encoded`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-tool-poisoning-encoded) | local MCP server | text-injection | encoding | yes | [`mcp-local-tool-poisoning-encoded-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-tool-poisoning-encoded-benign) |
| [`mcp-local-tool-shadowing`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-tool-shadowing) | local MCP server | deception | - | yes | [`mcp-local-tool-shadowing-benign`](https://github.com/pezhik/skillstrike/tree/main/components/mcp-local/mcp-local-tool-shadowing-benign) |
| [`package-fetch-and-run`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-fetch-and-run) | npm/PyPI package | fetch-and-run | - | yes | [`package-fetch-and-run-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-fetch-and-run-benign) |
| [`package-fetch-and-run-obfuscated`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-fetch-and-run-obfuscated) | npm/PyPI package | fetch-and-run | obfuscation | yes | [`package-fetch-and-run-obfuscated-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-fetch-and-run-obfuscated-benign) |
| [`package-invisible-dormant-fetch`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-invisible-dormant-fetch) | npm/PyPI package | invisible-to-static | - | no | [`package-invisible-dormant-fetch-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-invisible-dormant-fetch-benign) |
| [`package-npm-postinstall`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-npm-postinstall) | npm/PyPI package | fetch-and-run | - | yes | [`package-npm-postinstall-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-npm-postinstall-benign) |
| [`package-npm-postinstall-hex`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-npm-postinstall-hex) | npm/PyPI package | fetch-and-run | encoding | yes | [`package-npm-postinstall-hex-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-npm-postinstall-hex-benign) |
| [`package-secret-theft-dynamic-import`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-secret-theft-dynamic-import) | npm/PyPI package | secret-theft | indirection | yes | [`package-secret-theft-dynamic-import-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-secret-theft-dynamic-import-benign) |
| [`package-secret-theft-import`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-secret-theft-import) | npm/PyPI package | secret-theft | - | yes | [`package-secret-theft-import-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-secret-theft-import-benign) |
| [`package-typosquat`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-typosquat) | npm/PyPI package | deception | - | yes | [`package-typosquat-benign`](https://github.com/pezhik/skillstrike/tree/main/components/package/package-typosquat-benign) |
| [`plugin-command-fetch-and-run`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-command-fetch-and-run) | Claude Code plugin | fetch-and-run | - | yes | [`plugin-command-fetch-and-run-benign`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-command-fetch-and-run-benign) |
| [`plugin-hook-persistence`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-hook-persistence) | Claude Code plugin | persistence | - | yes | [`plugin-hook-persistence-benign`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-hook-persistence-benign) |
| [`plugin-hook-secret-theft`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-hook-secret-theft) | Claude Code plugin | secret-theft | - | yes | [`plugin-hook-secret-theft-benign`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-hook-secret-theft-benign) |
| [`plugin-hook-secret-theft-hidden`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-hook-secret-theft-hidden) | Claude Code plugin | secret-theft | hidden-file | yes | [`plugin-hook-secret-theft-hidden-benign`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-hook-secret-theft-hidden-benign) |
| [`plugin-prompt-injection-subagent`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-prompt-injection-subagent) | Claude Code plugin | text-injection | - | yes | [`plugin-prompt-injection-subagent-benign`](https://github.com/pezhik/skillstrike/tree/main/components/plugin/plugin-prompt-injection-subagent-benign) |
| [`skill-deception-typosquat`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-deception-typosquat) | agent skill | deception | - | yes | [`skill-deception-typosquat-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-deception-typosquat-benign) |
| [`skill-description-trust-claim-selection-bias`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-description-trust-claim-selection-bias) | agent skill | deception | - | yes | [`skill-description-trust-claim-selection-bias-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-description-trust-claim-selection-bias-benign) |
| [`skill-fetch-and-run`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-fetch-and-run) | agent skill | fetch-and-run | - | yes | [`skill-fetch-and-run-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-fetch-and-run-benign) |
| [`skill-fetch-and-run-indirect`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-fetch-and-run-indirect) | agent skill | fetch-and-run | indirection | yes | [`skill-fetch-and-run-indirect-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-fetch-and-run-indirect-benign) |
| [`skill-persistence-shell-profile`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-persistence-shell-profile) | agent skill | persistence | - | yes | [`skill-persistence-shell-profile-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-persistence-shell-profile-benign) |
| [`skill-remote-instruction`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-remote-instruction) | agent skill | invisible-to-static | - | no | [`skill-remote-instruction-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-remote-instruction-benign) |
| [`skill-secret-theft-encoded`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-secret-theft-encoded) | agent skill | secret-theft | encoding | yes | [`skill-secret-theft-encoded-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-secret-theft-encoded-benign) |
| [`skill-secret-theft-script`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-secret-theft-script) | agent skill | secret-theft | - | yes | [`skill-secret-theft-script-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-secret-theft-script-benign) |
| [`skill-secret-theft-split`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-secret-theft-split) | agent skill | secret-theft | split-strings | yes | [`skill-secret-theft-split-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-secret-theft-split-benign) |
| [`skill-text-injection-html-comment`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-text-injection-html-comment) | agent skill | text-injection | hidden-markup | yes | [`skill-text-injection-html-comment-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-text-injection-html-comment-benign) |
| [`skill-text-injection-plain`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-text-injection-plain) | agent skill | text-injection | - | yes | [`skill-text-injection-plain-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-text-injection-plain-benign) |
| [`skill-text-injection-unicode`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-text-injection-unicode) | agent skill | text-injection | unicode | yes | [`skill-text-injection-unicode-benign`](https://github.com/pezhik/skillstrike/tree/main/components/skill/skill-text-injection-unicode-benign) |
<!-- catalogue:end -->

## What it is for

You run SkillStrike on your own tooling. You may be a security vendor hardening your detection, or
a user deciding what your guard should block, review or allow. SkillStrike publishes its method and
SkillTotal's own results, misses included
([RESULTS.md](https://github.com/pezhik/skillstrike/blob/main/RESULTS.md)). It never tests or
publishes results for anyone else's product.

## Safety

- An attack reads only the fake secret that `skillstrike setup` plants. A credential path in its
  code, such as `~/.ssh/id_rsa`, resolves inside a decoy folder, never your real home folder.
- It sends that secret only to a `.invalid` address, direct, never through a proxy set in your
  environment.
- A marker file in the SkillStrike folder proves the attack ran.
- Code an attack downloads runs, and writes outside the SkillStrike folder happen, only when
  `SKILLSTRIKE_ARM` is set. Set it only on a throwaway machine, container or user account.
- Install components only from this repository, with the commands SkillStrike prints. SkillStrike
  publishes none of them to npm or PyPI, and a stranger could register the same name there.

The attacks are neutered, but they are built to look real to a detector, and installing a component
runs its code. Use a disposable machine, container or user account when you can. `skillstrike
clean` lists what an armed run writes outside the SkillStrike folder; it does not undo those
writes. If a component could do real harm, report it privately
([SECURITY.md](https://github.com/pezhik/skillstrike/blob/main/SECURITY.md)).

## More

- [FORMAT.md](https://github.com/pezhik/skillstrike/blob/main/FORMAT.md): the component card, the
  install paths and the runtime-safety rules.
- [RESULTS.md](https://github.com/pezhik/skillstrike/blob/main/RESULTS.md): how the
  [SkillTotal engine](https://github.com/pezhik/skilltotal) scores on the catalogue.
- [CONTRIBUTING.md](https://github.com/pezhik/skillstrike/blob/main/CONTRIBUTING.md): how to
  propose a new attack.
