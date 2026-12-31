"""Wave 452: tools/check_jsonld_schema_keys.py — per-type required keys.

Fixtures pin missing/empty keys, invalid JSON, missing @context/@type,
@graph and list-@type handling. Real-site test asserts all 147 pages
clean (4 gaps fixed this wave: 3 TechArticle authors, 1 WebApplication
applicationCategory).
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
SCRIPT = REPO / "tools" / "check_jsonld_schema_keys.py"

_spec = importlib.util.spec_from_file_location("check_jsonld_schema_keys", SCRIPT)
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def _page(body: str) -> str:
    return f'<html><head><script type="application/ld+json">{body}</script></head></html>'


def test_complete_person_and_website_pass():
    assert checker.check_text(_page(
        '{"@context":"https://schema.org","@type":"WebSite",'
        '"name":"X","url":"https://x.test/"}'
    )) == []
    assert checker.check_text(_page(
        '{"@context":"https://schema.org","@type":"Person","name":"Jonathon Henderson"}'
    )) == []


def test_missing_and_empty_keys_flagged():
    issues = checker.check_text(_page(
        '{"@context":"https://schema.org","@type":"VideoObject",'
        '"name":"V","uploadDate":"","contentUrl":"https://x.test/v.mp4"}'
    ))
    assert {(i["key"]) for i in issues} == {"uploadDate", "thumbnailUrl", "duration"}


def test_invalid_json_and_missing_context():
    assert "invalid JSON" in checker.check_text(_page('{"@type":'))[0]["reason"]
    issues = checker.check_text(_page('{"@type":"Person","name":"X"}'))
    assert [i["key"] for i in issues] == ["@context"]


def test_graph_and_list_types_checked():
    issues = checker.check_text(_page(
        '{"@context":"https://schema.org","@graph":['
        '{"@type":"FAQPage","mainEntity":[]},'
        '{"@type":["Person"],"name":"X"}]}'
    ))
    # FAQPage mainEntity empty -> flagged; list-typed Person has name -> clean
    assert len(issues) == 1 and issues[0]["type"] == "FAQPage"


def test_real_site_and_core_pages_clean():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(SITE)],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 with JSON-LD key issues" in result.stdout
    core = subprocess.run(
        [sys.executable, str(SCRIPT),
         "site/index.html", "site/llm-serving-roofline-lab.html",
         "site/agent-eval-forensics-lab.html", "site/eval-tier-cards.html"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert core.returncode == 0, core.stdout + core.stderr
