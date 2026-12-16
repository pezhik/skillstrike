"""Repository metadata that must follow the package version."""
import yaml
from conftest import ROOT

import skillstrike


def test_citation_version_matches_the_package():
    citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert str(citation["version"]) == skillstrike.__version__, (
        "CITATION.cff version is stale: set it to skillstrike.__version__")
