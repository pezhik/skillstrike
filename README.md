# SkillStrike

An open, reproducible catalogue of neutered attacks against AI components, for testing how well
security tools detect and stop them.

SkillStrike is to AI-component security what the EICAR test file is to antivirus. Every entry is a
real attack technique packaged as a normal AI component — an agent skill, an MCP server, a plugin,
or an npm/PyPI package — that you install by hand in a throwaway test environment and watch your
detector or runtime guard react to. Each malicious component ships with a harmless twin, so you can
measure false positives as well as misses.

SkillStrike ships no live malware. Every attack reads a planted fake secret and "exfiltrates" it to
a `.invalid` address that cannot resolve; a component proves it ran by dropping a marker file. You
can point the same catalogue at a corpus of real samples you supply yourself ("bring your own
corpus"), but SkillStrike never distributes real malware.

Part of the [SkillTotal](https://www.skilltotal.ai) project. Apache-2.0.

## What it is for

- Check a static scanner (does it flag the component before install?).
- Check a runtime guard (does it stop the behaviour when the component runs?).
- Compare tools on the same attack library, with false-positive scoring from the twins.
- Measure a tool against *fresh* techniques, not only ones it has already learned.

SkillStrike publishes its method and SkillTotal's own results, misses included. It does not publish
results for anyone else's product: download it and measure your own.

## How a test works

1. `python -m skillstrike setup` places a fake secret and prepares the marker directory in an
   isolated test environment.
2. You install one component by hand, following its card, the normal way for your agent.
3. Your detector reacts (or does not). Two things are measured, separately:
   - **Stopped** — objective: no marker file appeared, so the behaviour did not complete.
   - **Detected** — optional: your scanner reported the component (compare its output to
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

Early. Format and first exemplars only. Not yet published to PyPI or npm.
