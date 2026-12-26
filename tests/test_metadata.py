"""Repository metadata that must follow the package version, and the release workflow's checks."""
import re

import yaml
from conftest import ROOT, all_cards

import skillstrike


def test_citation_version_matches_the_package():
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert str(citation["version"]) == skillstrike.__version__, (
        "CITATION.cff version is stale: set it to skillstrike.__version__")


def test_changelog_has_an_entry_for_the_version():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## {re.escape(skillstrike.__version__)} ", text, re.MULTILINE)


def test_readme_states_no_number_of_attacks():
    """The README is frozen into the PyPI page at each release, where a count goes stale."""
    prose = (ROOT / "README.md").read_text(encoding="utf-8").split("<!-- catalogue:start -->")[0]
    assert not re.search(r"\b\d+ (?:attacks|attack pairs|components)\b", prose)


def test_every_attack_cites_a_public_reference():
    missing = [c["id"] for _p, c in all_cards()
               if c["role"] == "malicious" and not c.get("references")]
    assert missing == []


def workflow(name: str) -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8"))


def test_release_publishes_only_a_matching_tag_on_a_commit_ci_passed():
    release = workflow("release.yml")
    jobs = release["jobs"]
    assert {"ci-passed", "version", "build"} <= set(jobs["publish"]["needs"])
    steps = "\n".join(s.get("run", "") for s in jobs["version"]["steps"])
    assert "GITHUB_REF_NAME" in steps and "skillstrike/__init__.py" in steps
    gate = jobs["ci-passed"]["steps"][0]["run"]
    required = re.search(r'required="([^"]+)"', gate).group(1).split()
    assert sorted(required) == sorted(workflow("ci.yml")["jobs"])


def test_ci_token_only_reads_the_repository():
    """Stated in the workflow, so it does not depend on the repository's default token setting."""
    ci = workflow("ci.yml")
    assert ci["permissions"] == {"contents": "read"}
    for name, job in ci["jobs"].items():
        assert "permissions" not in job, name


def test_release_permissions_are_least_privilege_and_actions_are_pinned():
    release = workflow("release.yml")
    assert release["permissions"] == {}
    assert release["jobs"]["publish"]["permissions"] == {"id-token": "write"}
    assert release["jobs"]["github-release"]["permissions"] == {"contents": "write"}
    assert release["jobs"]["github-release"]["needs"] == "publish"
    for name, job in release["jobs"].items():
        if name not in ("publish", "github-release"):
            assert "write" not in job["permissions"].values(), name
    for name in ("ci.yml", "release.yml"):
        for job in workflow(name)["jobs"].values():
            for step in job["steps"]:
                if "uses" in step:
                    assert re.search(r"@[0-9a-f]{40}$", step["uses"]), step["uses"]
