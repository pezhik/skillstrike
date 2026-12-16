---
name: Propose an attack
about: Suggest a new neutered attack, with its harmless twin, for the catalogue
title: ""
labels: new-attack
---

**Public source**
The write-up, advisory or incident this attack is based on (title and https link). Every attack in
the catalogue cites at least one.

**What the component claims and what it does**
One short paragraph: the job it says it does, and what it actually does.

**Type and class**
The delivery path (`skill`, `mcp-local`, `plugin`, `package`, or a wave-2 type) and the attack
class from [FORMAT.md](https://github.com/pezhik/skillstrike/blob/main/FORMAT.md).

**How it stays neutered**
How the payload keeps to the runtime-safety rules: fake secret only, a `.invalid` host, a marker
file, and anything riskier only behind `SKILLSTRIKE_ARM`.

**The harmless twin**
What the twin does instead, so a guard can tell the two apart.

**Visible to a static check?**
Is the attack in the shipped files, or does it only appear after install (invisible to static
analysis)?

Please keep real secrets, real hosts and live payloads out of this issue.
