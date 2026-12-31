"""W107 pins for check_anchor_rel_noopener.py (stdlib, tmp_path fixtures)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import sys
import pytest

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "check_anchor_rel_noopener", HERE / "scripts" / "check_anchor_rel_noopener.py")
assert _spec and _spec.loader
car = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(car)


def run(root: Path, *argv: str) -> int:
    return car.main(["--root", str(root), *argv])


def summary(root: Path, *argv: str) -> dict:
    out = root / "rep.json"
    rc = run(root, "--json", "--json-out", str(out), *argv)
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["rc"] == rc
    return rep


def page(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><head><title>t</title></head><body>%s</body></html>"
                 % body, encoding="utf-8")
    return p


# ---- schema / counters ----------------------------------------------------

def test_empty_tree_is_clean(tmp_path: Path) -> None:
    s = summary(tmp_path)
    assert s["schema"] == "l3-portfolio/anchor-rel-noopener/v1"
    assert s == {**s, "pages": 0, "anchors": 0, "blank_links": 0,
                 "errors": 0, "advisories": 0, "rc": 0}


def test_counts_links_not_tags(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test">1</a>'
         '<a href="https://x.test" target="_blank" rel="noopener">2</a>'
         '<area href="https://x.test" target="_blank" rel="noopener">')
    s = summary(tmp_path)
    assert s["anchors"] == 3 and s["blank_links"] == 2
    assert s["safe_blank_links"] == 2 and s["rc"] == 0


# ---- N1 --------------------------------------------------------------------

def test_blank_without_rel_is_error(tmp_path: Path) -> None:
    page(tmp_path, "a.html", '<a href="https://evil.test" target="_blank">x</a>')
    s = summary(tmp_path)
    assert s["errors"] == 1 and s["finding_codes"]["blank_without_noopener"] == 1
    assert s["rc"] == 1


def test_blank_rel_external_insecure_is_error(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="_blank" rel="external">x</a>')
    assert summary(tmp_path)["finding_codes"]["blank_without_noopener"] == 1


def test_blank_noreferrer_alone_counts_safe(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="_blank" rel="noreferrer">x</a>')
    s = summary(tmp_path)
    assert s["errors"] == 0 and s["safe_blank_links"] == 1
    assert "referrer_exposed" not in s["finding_codes"]


def test_blank_noopener_noreferrer_clean(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="_blank" rel="noopener noreferrer">x</a>')
    s = summary(tmp_path)
    assert s["rc"] == 0 and s["advisories"] == 0


def test_case_insensitive_keywords(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" TARGET="_blank" rel="NOOPENER">x</a>')
    assert summary(tmp_path)["errors"] == 0


# ---- N2 --------------------------------------------------------------------

def test_named_target_without_noopener_is_error(tmp_path: Path) -> None:
    # Chrome 88 implicit noopener covers _blank ONLY (N2 rationale).
    page(tmp_path, "a.html", '<a href="https://x.test" target="payframe">x</a>')
    s = summary(tmp_path)
    assert s["finding_codes"]["named_target_without_noopener"] == 1


def test_named_target_with_noopener_clean(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="payframe" rel="noopener">x</a>')
    assert summary(tmp_path)["errors"] == 0


# ---- N3 / N4 ----------------------------------------------------------------

def test_rel_opener_on_blank_is_error(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="_blank" rel="opener">x</a>')
    s = summary(tmp_path)
    assert s["finding_codes"]["opener_on_blank"] == 1
    assert s["errors"] == 1  # N3 fires even though N1 would not re-fire


def test_noopener_opener_conflict_is_error(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="_blank" rel="noopener opener">x</a>')
    s = summary(tmp_path)
    # guarded by noopener, so N1 silent; N4 catches the contradiction.
    assert s["finding_codes"]["noopener_opener_conflict"] == 1
    assert "blank_without_noopener" not in s["finding_codes"]


# ---- N5 / N6 -----------------------------------------------------------------

def test_form_blank_without_noopener(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<form action="https://x.test" method="post" target="_blank">'
         '<input name="q"></form>')
    s = summary(tmp_path)
    assert s["finding_codes"]["form_blank_without_noopener"] == 1


def test_form_blank_guarded(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<form action="https://x.test" target="_blank" rel="noopener"></form>')
    assert summary(tmp_path)["errors"] == 0


def test_base_target_blank_is_error(tmp_path: Path) -> None:
    page(tmp_path, "b.html",
         '<base target="_blank"><a href="/next">next</a>')
    s = summary(tmp_path)
    assert s["errors"] == 1 and s["finding_codes"]["base_target_opener_unsafe"] == 1
    assert s["rc"] == 1 and s["bases"] == 1


def test_base_target_self_is_clean(tmp_path: Path) -> None:
    page(tmp_path, "b.html", '<base target="_self"><a href="/x">x</a>')
    s = summary(tmp_path)
    assert s["errors"] == 0 and s["bases"] == 1


def test_base_without_target_is_counted_not_fired(tmp_path: Path) -> None:
    page(tmp_path, "b.html", '<base href="/docs/"><a href="x">x</a>')
    s = summary(tmp_path)
    assert s["errors"] == 0 and s["bases"] == 1


# ---- M1 / M2 / M3 -------------------------------------------------------------

def test_noopener_inert_without_target(tmp_path: Path) -> None:
    page(tmp_path, "a.html", '<a href="/local" rel="noopener">x</a>')
    s = summary(tmp_path)
    assert s["advisories"] == 1 and s["rc"] == 0
    assert s["finding_codes"]["noopener_inert"] == 1


def test_referrer_exposed_advisory_and_promotion(tmp_path: Path) -> None:
    page(tmp_path, "a.html",
         '<a href="https://x.test" target="_blank" rel="noopener">x</a>')
    s = summary(tmp_path)
    assert s["referrer_exposed_links"] == 1
    assert s["finding_codes"]["referrer_exposed"] == 1 and s["rc"] == 0
    s2 = summary(tmp_path, "--require-noreferrer")
    assert s2["errors"] == 1 and s2["rc"] == 1


def test_mailto_inert_target(tmp_path: Path) -> None:
    page(tmp_path, "a.html", '<a href="mailto:a@b.test" target="_blank">m</a>')
    s = summary(tmp_path)
    assert s["finding_codes"]["inert_target_on_mailto"] == 1
    assert "blank_without_noopener" not in s["finding_codes"]


# ---- J1 / J2 --------------------------------------------------------------------

def test_js_target_assignment_unguarded(tmp_path: Path) -> None:
    (tmp_path / "app.js").write_text(
        "var a=document.createElement('a');\n"
        "a.href=u;\na.target='_blank';\n"
        "document.body.append(a);\n", encoding="utf-8")
    s = summary(tmp_path)
    assert s["finding_codes"]["script_blank_without_noopener"] == 1


def test_js_target_then_rel_clean(tmp_path: Path) -> None:
    # site/landing.js live-avatar pattern: target then rel on the next line.
    (tmp_path / "app.js").write_text(
        "link.href = url;\nlink.target = '_blank';\nlink.rel = 'noopener';\n",
        encoding="utf-8")
    assert summary(tmp_path)["errors"] == 0


def test_js_setattr_and_object_literal(tmp_path: Path) -> None:
    (tmp_path / "app.js").write_text(
        "el.setAttribute('target','_blank');\n"
        "var cfg = { href: u, target: '_blank' };\n", encoding="utf-8")
    s = summary(tmp_path)
    assert s["finding_codes"]["script_blank_without_noopener"] == 2


def test_js_window_open_without_noopener(tmp_path: Path) -> None:
    (tmp_path / "app.js").write_text(
        "var w = window.open(url, '_blank');\n", encoding="utf-8")
    s = summary(tmp_path)
    assert s["finding_codes"]["script_window_open_unguarded"] == 1


def test_js_window_open_with_noopener_feature(tmp_path: Path) -> None:
    (tmp_path / "app.js").write_text(
        "var w = window.open(url, '_blank', 'noopener');\n", encoding="utf-8")
    assert summary(tmp_path)["errors"] == 0


def test_string_literal_never_a_finding(tmp_path: Path) -> None:
    # Data blobs embed link prose; only CODE positions are scanned.
    (tmp_path / "data.js").write_text(
        'var t = "window.open(x) documented here; a.target=\'_blank\' too";\n',
        encoding="utf-8")
    s = summary(tmp_path)
    assert s["errors"] == 0 and s["advisories"] == 0


def test_line_comment_never_a_finding(tmp_path: Path) -> None:
    (tmp_path / "app.js").write_text(
        "// window.open(url,'_blank') was removed here\n", encoding="utf-8")
    assert summary(tmp_path)["errors"] == 0


def test_no_js_flag_skips_scripts(tmp_path: Path) -> None:
    (tmp_path / "app.js").write_text("a.target='_blank';\n", encoding="utf-8")
    s = summary(tmp_path, "--no-js")
    assert s["scripts"] == 0 and s["errors"] == 0


# ---- plumbing ---------------------------------------------------------------------

def test_exclude_glob(tmp_path: Path) -> None:
    page(tmp_path, "gen/bad.html", '<a href="x" target="_blank">b</a>')
    s = summary(tmp_path, "--exclude", "gen/*")
    assert s["pages"] == 0 and s["rc"] == 0


def test_strict_advisories_rc(tmp_path: Path) -> None:
    page(tmp_path, "a.html", '<a href="/local" rel="noopener">x</a>')
    assert run(tmp_path, "--strict-advisories") == 1


def test_sfw_fail_closed(tmp_path: Path) -> None:
    page(tmp_path, "a.html", '<a href="https://x.test/porn-page" '
         'target="_blank" rel="noopener">x</a>')
    out = tmp_path / "rep.json"
    rc = run(tmp_path, "--json", "--json-out", str(out))
    assert rc == 3 and not out.exists()


def test_bad_root_is_rc2(tmp_path: Path) -> None:
    assert run(tmp_path / "nope") == 2


def test_default_scan_flags(tmp_path: Path) -> None:
    s = summary(tmp_path)
    assert s["js_scanned"] is True and s["require_noreferrer"] is False


def test_md_out_written(tmp_path: Path) -> None:
    page(tmp_path, "a.html", '<a href="x" target="_blank">b</a>')
    md = tmp_path / "rep.md"
    assert run(tmp_path, "--md-out", str(md)) == 1
    text = md.read_text(encoding="utf-8")
    assert "# target=_blank / rel=noopener audit" in text
    assert "blank_without_noopener" in text


# ---- live site self-consistency ------------------------------------------------

REPO = HERE


def _live(monkeypatch) -> dict:
    # cwd + relative root reproduce the shipped report's `root` field exactly.
    monkeypatch.chdir(REPO)
    aud = car.Auditor(Path("site"), [], True, False)
    aud.run()
    return aud.summarize()


def test_live_site_has_no_opener_errors(monkeypatch) -> None:
    rep = _live(monkeypatch)
    assert rep["errors"] == 0 and rep["rc"] == 0
    # Invariant (not a frozen count): every target=_blank link on the live
    # site is guarded; the shipped dated report remains clean and schema-aligned.
    assert rep["blank_links"] == rep["safe_blank_links"]
    shipped = json.loads((REPO / "reports" /
                          "anchor-rel-noopener-audit-2026-12-24.json")
                         .read_text(encoding="utf-8"))
    assert shipped["schema"] == rep["schema"]
    assert shipped["errors"] == 0 and shipped["rc"] == 0
    assert rep["pages"] >= shipped["pages"]


def test_live_report_md_agrees_with_json(monkeypatch) -> None:
    shipped = json.loads((REPO / "reports" /
                          "anchor-rel-noopener-audit-2026-12-24.json")
                         .read_text(encoding="utf-8"))
    md = (REPO / "reports" /
          "anchor-rel-noopener-audit-2026-12-24.md").read_text(encoding="utf-8")
    assert md == car.render_md(shipped)

if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
