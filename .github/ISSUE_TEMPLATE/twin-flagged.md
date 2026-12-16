---
name: Twin flagged or misbehaves
about: A harmless twin that a security tool flags, or that does not behave as its card says
title: ""
labels: twin
---

**Twin**
The component id (for example `skill-secret-theft-script-benign`) and the commit you tested.

**What happened**
For a flagged twin: what the tool reported (the rule or finding, and the file and line it pointed
at). You don't need to name the product. For a misbehaving twin: what it did that its card does not
describe.

**Why you think the twin is at fault**
What in the twin's files looks risky, or what it should do instead.

**How you ran it**
The install command or `skillstrike` command, your agent, and your operating system.

If the twin could do real harm (it reads a real secret, contacts a real host, or writes outside
`SKILLSTRIKE_HOME`), report it privately instead: see
[SECURITY.md](https://github.com/pezhik/skillstrike/blob/main/SECURITY.md).
