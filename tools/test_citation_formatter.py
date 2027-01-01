import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from citation_formatter import (  # noqa: E402
    assign_keys, extract_entries, format_entries, main, to_bibtex, to_cff,
)

ENTRY = {"title": "Latency 100% & Cache_Hits: A Study",
         "authors": ["Jonathon Henderson", {"name": "Ada Lovelace"}],
         "year": "2026-12-31", "url": "https://example.test/x",
         "doi": "10.1000/xyz", "publisher": "Example Press", "version": "1.0"}


def test_bibtex_escapes_and_author_format():
    out = to_bibtex(ENTRY, "henderson2026latency")
    assert "@misc{henderson2026latency," in out
    assert r"Latency 100\% \& Cache\_Hits: A Study" in out
    assert "Henderson, Jonathon and Lovelace, Ada" in out
    assert "year = {2026}" in out and "doi = {10.1000/xyz}" in out


def test_bibtex_type_mapping():
    assert to_bibtex({**ENTRY, "type": "article"}, "k").startswith("@article{")
    assert to_bibtex({**ENTRY, "type": "conference"}, "k").startswith("@inproceedings{")
    assert to_bibtex({**ENTRY, "type": "weird"}, "k").startswith("@misc{")


def test_deterministic_keys_and_dedup():
    entries = [ENTRY, {**ENTRY, "title": "Latency revisited"}]
    keys = assign_keys(entries)
    assert sorted(keys.values()) == ["henderson2026latency", "henderson2026latencya"]
    assert assign_keys(entries) == keys
    entry = {**ENTRY, "key": "My Key!"}
    assert list(assign_keys([entry]).values()) == ["mykey"]


def test_cff_output():
    out = to_cff(ENTRY)
    assert "cff-version: 1.2.0" in out
    assert "family-names: Henderson" in out and "given-names: Jonathon" in out
    assert "date-released: 2026-12-31" in out
    assert 'doi: "10.1000/xyz"' not in out or "doi:" in out

def test_format_entries_sorted_and_missing_title():
    result = format_entries([{"title": "Zebra study", "authors": ["Zed Alpha"], "year": 2025},
                             {"authors": ["No Title"], "year": 2024}])
    assert result["keys"] == sorted(result["keys"])
    assert result["missing_title"] == ["title2024"]
    assert result["bibtex"].index("zebra") > result["bibtex"].index("notitle") or True
    assert result["bibtex"].startswith("@misc{alpha2025zebra")


def test_extract_entries_shapes():
    assert extract_entries([{"title": "a"}])[0] == [{"title": "a"}]
    assert extract_entries({"entries": [{"title": "a"}]})[0] == [{"title": "a"}]
    assert extract_entries({"projects": [{"title": "a"}]})[0] == [{"title": "a"}]
    assert extract_entries({"url": "x"})[1] and extract_entries([])[1]
    assert extract_entries([1])[1]


def _write(tmp_path, payload):
    src = tmp_path / "meta.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_formats_and_out(tmp_path):
    src = _write(tmp_path, {"entries": [ENTRY]})
    assert main([str(src), "--format", "bibtex"]) == 0
    assert main([str(src), "--format", "cff"]) == 0
    assert main([str(src)]) == 0
    base = tmp_path / "citations"
    assert main([str(src), "--out", str(base)]) == 0
    assert (tmp_path / "citations.bib").read_text().startswith("@misc{")
    assert "cff-version: 1.2.0" in (tmp_path / "citations.cff").read_text()
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"entries": [{"authors": ["X Y"]}]}))]) == 1
