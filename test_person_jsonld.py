"""W337 pins for scripts/check_person_jsonld.py (Person/Organization JSON-LD).

Six behavioral pins against tmp_path mini-corpora (strict L2/L3 air-gap,
no full-repo pytest). ROOT is file-resolved so the pins run from anywhere.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_person_jsonld as cp  # noqa: E402

CANON = "https://jonathonhendersonphd.com/"


def _page(tmp_path: Path, name: str, ld: str) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    (site / name).write_text(
        "<html><head>"
        '<script type="application/ld+json">' + ld + "</script>"
        "</head><body>x</body></html>",
        encoding="utf-8",
    )
    return site / name


def _run(tmp_path: Path):
    md = tmp_path / "audit.md"
    rc = cp.main(["--root", str(tmp_path), "--md", str(md), "--quiet"])
    return rc, md


def _person(name, url=CANON, **extra):
    d = {"@type": "Person", "name": name, "url": url}
    d.update(extra)
    return json.dumps({"@context": "https://schema.org", "@type": "TechArticle",
                       "author": d})


def test_p1_clean_identity_page_rc0(tmp_path):
    _page(tmp_path, "clean.html", _person(
        "Jonathon Henderson", jobTitle="Eng",
        sameAs=["https://github.com/JhendersonPHD/ai-eval-portfolio"]))
    rc, md = _run(tmp_path)
    assert rc == 0
    result = json.loads(md.with_suffix(".json").read_text())
    assert result["findings"] == []
    assert result["canonical_name"] == "Jonathon Henderson"
    assert result["pages"][0]["person_nodes"] == 1


def test_p2_person_url_drift_is_S1(tmp_path):
    _page(tmp_path, "drift.html", _person("Jonathon Henderson", url="https://elsewhere.example/"))
    rc, md = _run(tmp_path)
    assert rc == 2
    result = json.loads(md.with_suffix(".json").read_text())
    laws = [f["law"] for f in result["findings"]]
    assert laws == ["S1"]


def test_p3_identity_without_sameas_is_S2(tmp_path):
    _page(tmp_path, "nosame.html", _person("Jonathon Henderson", jobTitle="Eng"))
    rc, md = _run(tmp_path)
    assert rc == 2
    result = json.loads(md.with_suffix(".json").read_text())
    assert [f["law"] for f in result["findings"]] == ["S2"]


def test_p4_name_drift_flags_only_non_canonical(tmp_path):
    _page(tmp_path, "a.html", _person("Alpha"))
    _page(tmp_path, "b.html", _person("Alpha"))
    _page(tmp_path, "c.html", _person("Alpha Gamma"))
    rc, md = _run(tmp_path)
    assert rc == 2
    result = json.loads(md.with_suffix(".json").read_text())
    assert result["canonical_name"] == "Alpha"
    drifted = [f["page"] for f in result["findings"] if f["law"] == "S3"]
    assert drifted == ["c.html"]


def test_p5_sameas_not_https_is_S4(tmp_path):
    _page(tmp_path, "http.html", _person(
        "Jonathon Henderson", jobTitle="Eng",
        sameAs=["http://github.com/JhendersonPHD/ai-eval-portfolio"]))
    rc, md = _run(tmp_path)
    assert rc == 2
    result = json.loads(md.with_suffix(".json").read_text())
    laws = {f["law"] for f in result["findings"]}
    assert "S4" in laws
    assert "S2" not in laws  # sameAs present -> identity law silent


def test_p6_md_and_json_surfaces(tmp_path):
    _page(tmp_path, "p.html", _person("Jonathon Henderson", url="https://elsewhere/"))
    rc, md = _run(tmp_path)
    assert rc == 2
    body = md.read_text()
    assert cp.SCHEMA_ID in body
    assert "|page|person nodes|org nodes|" in body
    result = json.loads(md.with_suffix(".json").read_text())
    assert result["schema"] == cp.SCHEMA_ID
    assert result["canonical_url"] == CANON
    assert result["pages"][0]["page"] == "p.html"