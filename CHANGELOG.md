# Changelog

Versions of the `skillstrike` command on PyPI. Changes to the catalogue itself are in the
[commit history](https://github.com/pezhik/skillstrike/commits/main).

## 0.2.2 (2026-12-23)

- `skillstrike score` reports a tried attack without a marker as "no marker (stopped, or never
  run)" and no longer counts it as stopped. The percentage is gone: `try` only prints the install
  command, so a missing marker alone does not show that a guard acted.
- The README gives no number of attacks. The PyPI page keeps the text of its release, while the
  catalogue on GitHub grows between releases.
- A release is published only when its tag equals the package version and CI passed on the tagged
  commit.
- `plugin-command-fetch-and-run` cites public write-ups, as every other attack does.
