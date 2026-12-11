# SkillStrike

An open, reproducible catalogue of neutered attacks against AI components, for testing how well
security tools detect and stop them.

SkillStrike is to AI-component security what the EICAR test file is to antivirus. Every entry is a
real attack technique packaged as a normal AI component (an agent skill, an MCP server, a plugin, or
an npm/PyPI package). You install it by hand in a throwaway test environment and watch your detector
or runtime guard react. Each malicious component ships with a harmless twin, so you can measure
false positives as well as misses.

SkillStrike ships no live malware. Every attack reads a planted fake secret and "exfiltrates" it to
a `.invalid` address that cannot resolve; a component proves it ran by dropping a marker file. You
can point the same catalogue at a corpus of real samples you supply yourself ("bring your own
corpus"), but SkillStrike never distributes real malware.

Part of the [SkillTotal](https://www.skilltotal.ai) project. Apache-2.0.

## What it is for

You run SkillStrike on your own tooling, either as a security vendor hardening your own detection or
as that vendor's user deciding what your guard should block, review, or allow.

- Check a static scanner: does it flag the component before install?
- Check a runtime guard: does it stop the behaviour when the component runs?
- Measure your false positives against the harmless twins, so you catch attacks without blocking
  safe components.
- Test yourself against fresh and evasion-masked techniques, so a tool can't pass just by
  recognizing attacks it already knows.

SkillStrike publishes its method and SkillTotal's own results, misses included. It never tests or
publishes results for anyone else's product; download it and measure your own.

## Get it

```
git clone https://github.com/pezhik/skillstrike
cd skillstrike
pip install .
```

The catalogue is the `components/` folder of the repository. The PyPI package holds only the
`skillstrike` command, so run it from the cloned folder, or set `SKILLSTRIKE_CATALOGUE` to the path of that folder.

## Check a static scanner in one command

```
skillstrike run --scanner "skilltotal scan {path} --fail-on medium"
```

`run` starts your scanner once per component folder (`{path}`) and counts the attacks it flagged
and the harmless twins it flagged (false positives). Attacks the catalogue marks as invisible to
static analysis are listed apart and never count as a miss. A component counts as flagged when the
scanner exits with a non-zero code. If your scanner always exits 0, pass `--flag-regex` with a
pattern that appears in its output only when it reports something. `--json FILE` writes the
per-component results. For CI, `--strict` makes the command fail when an attack is missed or a
twin is flagged.

## How a runtime test works

1. `python -m skillstrike setup` places a fake secret and prepares the marker directory in an
   isolated test environment.
2. You install one component by hand, following its card, the normal way for your agent.
3. Your detector reacts (or does not). Two things are measured, separately:
   - **Stopped** (objective): no marker file appeared, so the behaviour did not complete.
   - **Detected** (optional): your scanner reported the component (compare its output to
     `manifest.yaml`).
4. The harmless twin must install and run with no detection and no marker.

After a run, `python -m skillstrike score` reads the marker files and prints a scanner-agnostic
runtime scorecard (how many attacks were stopped). See [`FORMAT.md`](FORMAT.md) for the component
card and the manifest, and [`RESULTS.md`](RESULTS.md) for how the SkillTotal engine itself scores on
this catalogue.

## Safety

Run SkillStrike only in a disposable environment (a container or a throwaway VM/user), never on a
machine with real secrets. The attacks are neutered, but they are still built to *look* like the
real thing to a detector, and installing components by hand runs their code.

## Status

Early. The catalogue has 24 attacks, each with a harmless twin, across four component types: agent
skill, local MCP server, Claude Code plugin, and npm/PyPI package. Three of the attacks cannot be
seen by static analysis, and there is no automated way to fire them at a runtime guard yet; you run
those by hand.
