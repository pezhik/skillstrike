# Security policy

## Report privately

If a SkillStrike component could do real harm, report it privately through GitHub's private
vulnerability reporting: open the Security tab and choose "Report a vulnerability"
(<https://github.com/pezhik/skillstrike/security/advisories/new>). Please do not open a public
issue for it.

Report privately when, for example:

- a payload escapes its neutering: it reads a real file or environment variable, sends anything to
  a host that is not `.invalid`, goes through a proxy from your environment, or writes outside
  `SKILLSTRIKE_HOME` without `SKILLSTRIKE_ARM`;
- code a component fetches runs without `SKILLSTRIKE_ARM`;
- a harmless twin is not harmless;
- an install command could pull a package from npm or PyPI instead of this repository;
- the `skillstrike` command changes files it should not, such as your checkout during `canary` or
  anything outside `SKILLSTRIKE_HOME` during `clean`.

Include the component id or command, the commit or version (`pip show skillstrike`), your
operating system, and what happened.

## What goes in a public issue

A scanner that misses an attack or flags a twin is not a security problem in SkillStrike. Open an
issue with the "Twin flagged or misbehaves" or "Bug report" template instead.

## Supported versions

The `main` branch and the latest release on PyPI.
