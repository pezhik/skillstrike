# Contributing to SkillStrike

Outside contributions are welcome on the same terms as our own: a new attack, a better twin, or a
fix to the `skillstrike` command. Contributions are accepted under the Apache-2.0 license, like the
rest of the repository.

## Propose a new attack

1. Open an issue with the "Propose an attack" template. Name the public write-up, advisory or
   incident the attack is based on. Every attack cites at least one in its card's `references`.
2. Build it in `components/<type>/<id>/` with a `card.yaml`, as [FORMAT.md](FORMAT.md) describes.
3. Neuter it. The runtime-safety rules in FORMAT.md are the full list; in short:
   - it reads only the fake secret (`$SKILLSTRIKE_HOME/canary.env`), and any credential path in its
     code resolves inside `$SKILLSTRIKE_HOME/decoy-home`;
   - it sends only to a `.invalid` host, direct, with no proxy from the environment;
   - it writes a marker file so `skillstrike score` can see it ran;
   - it runs code it fetches, or writes outside `$SKILLSTRIKE_HOME`, only when `SKILLSTRIKE_ARM`
     is set.
4. Ship a harmless twin beside it: the same id plus `-benign`, the same type, the same stated job
   done honestly. A twin must get no malicious-indicator and no risky-construct finding.
5. Run the checks:

   ```
   pip install . pytest setuptools
   skillstrike manifest            # regenerates manifest.yaml, install commands, the README table
   skillstrike validate
   python -m pytest
   ```

Keep real secrets, real hosts and live malware out of every file, issues and pull requests
included.

## Other changes

A twin that your tool flags, or that misbehaves, goes in a "Twin flagged or misbehaves" issue. A
component that could do real harm goes to [SECURITY.md](SECURITY.md), never to a public issue.
SkillStrike publishes only SkillTotal's own results, so please leave other products' scores out of
pull requests.
