"""The README's catalogue table is generated from manifest.yaml and kept up to date."""
import yaml
from conftest import ROOT

from skillstrike import __main__ as cli


def manifest_rows() -> list[dict]:
    return yaml.safe_load((ROOT / "manifest.yaml").read_text(encoding="utf-8"))["components"]


def test_readme_catalogue_table_is_up_to_date():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert cli.README_START in readme and cli.README_END in readme
    assert cli.with_readme_table(readme, manifest_rows()) == readme, (
        "README catalogue table is stale: run skillstrike manifest")


def test_table_has_one_row_per_attack_and_marks_the_blind_spots():
    rows = manifest_rows()
    table = cli.catalogue_table(rows).splitlines()[2:]
    attacks = [r for r in rows if r["role"] == "malicious"]
    assert len(table) == len(attacks)
    for line, r in zip(table, attacks):
        assert f"[`{r['id']}`]" in line and f"[`{r['twin']}`]" in line
        cells = line.split(" | ")
        assert cells[3] == ("-" if r["evasion"] == "none" else r["evasion"])
        assert cells[4] == ("no" if r["skilltotal"] == "blind-spot" else "yes")


def test_text_without_markers_is_left_alone():
    assert cli.with_readme_table("# project\n", manifest_rows()) == "# project\n"
