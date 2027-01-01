import json
import subprocess
import sys
from pathlib import Path

from tools.citation_doi_fmt_cli import InputError, audit_text

CLI = Path(__file__).with_name("citation_doi_fmt_cli.py")
GOOD_JSON = json.dumps({"references": [
    {"title": "Paper", "author": "Doe, J.", "year": 2024, "venue": "NeurIPS",
     "doi": "10.1234/abc.123", "url": "https://example.com/paper"}]})


def _kinds(text, source="refs.json", **kw):
    findings, _ = audit_text(text, source=source, **kw)
    return [f["kind"] for f in findings]


def test_json_clean_and_field_errors():
    assert _kinds(GOOD_JSON) == []
    bad = json.dumps([{"title": "", "year": "24", "doi": "1234/abc", "url": "example.com"}])
    assert _kinds(bad) == ["missing-title", "missing-author", "bad-year",
                           "missing-venue", "bad-doi", "bad-url"]


def test_doi_prefix_and_venue_optional():
    entry = {"title": "T", "authors": ["Doe"], "year": 2020,
             "doi": "https://doi.org/10.9999/x"}
    assert _kinds(json.dumps([entry])) == ["missing-venue"]
    assert _kinds(json.dumps([entry]), venue_required=False) == []


def test_bibtex_entries():
    bib = """@article{doe2024, author={Doe, J.}, title={Paper}, journal={NeurIPS},
      year={2024}, doi={10.1234/abc}}
@misc{bad, title={X}, year=20}"""
    assert _kinds(bib, source="refs.bib") == ["missing-author", "bad-year", "missing-venue"]

def test_validation():
    for bad in ("[]", '{"references": []}', "not json"):
        try:
            audit_text(bad, source="refs.json")
            assert False, bad
        except (InputError, json.JSONDecodeError):
            pass


def test_cli_exit_codes_and_json(tmp_path):
    refs = tmp_path / "refs.json"
    refs.write_text(GOOD_JSON)
    r = subprocess.run([sys.executable, str(CLI), str(refs)], capture_output=True, text=True)
    assert r.returncode == 0 and "0 findings" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(refs), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["clean"] is True
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
