#!/usr/bin/env python3
"""W515 mm4: deep_dive_link_integrity_cli — card-JSON deep-dive laws.

Offline, tmp_path-only. No network, no clock. Every law is exercised through the
real CLI entrypoint, and every negative case asserts the law is ABSENT, not that
the run merely succeeded.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import deep_dive_link_integrity_cli as cli  # noqa: E402


# --------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------
def page(title: str, body: str = "") -> str:
    return ("<!doctype html><html><body><h1>%s</h1>%s</body></html>"
            % (title, body))


def build_site(tmp_path: Path, pages: dict) -> Path:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    for rel, html in pages.items():
        target = site / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
    return site


def write_manifest(tmp_path: Path, entries, name: str = "cards.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(entries), encoding="utf-8")
    return path


def audit(site: Path, manifest: Path, case_studies: Path = None):
    """Run through main() and read the payload back off --json-out."""
    out = site.parent / ("payload-%s.json" % manifest.stem)
    argv = ["--site", str(site), "--manifest", str(manifest),
            "--json-out", str(out), "--quiet"]
    if case_studies is not None:
        argv += ["--case-studies", str(case_studies)]
    rc = cli.main(argv)
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(payload) -> set:
    return {f["law"].split()[0] for f in payload["findings"]}


# --------------------------------------------------------------------------
# fragment laws
# --------------------------------------------------------------------------
def test_clean_card_resolves_real_id(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P", '<div id="results"></div>')})
    manifest = write_manifest(tmp_path, [{"slug": "a-30s", "deep_dive": "proof.html#results"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert payload["error_total"] == 0
    assert payload["clean"] is True
    assert laws(payload) == set()


def test_unresolved_fragment_is_f1(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P", '<div id="results"></div>')})
    manifest = write_manifest(tmp_path, [{"slug": "a-30s", "deep_dive": "proof.html#nope"}])
    rc, payload = audit(site, manifest)
    assert rc == 1
    assert laws(payload) == {"F1"}
    assert payload["findings"][0]["entry"] == "a-30s"


def test_legacy_anchor_name_resolves(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P", '<a name="legacy"></a>')})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "proof.html#legacy"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert "F1" not in laws(payload)


def test_id_only_in_script_rawtext_is_phantom_f2(tmp_path):
    site = build_site(tmp_path, {
        "proof.html": page("P", '<script>var t = \'<div id="ghost">\';</script>')})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "proof.html#ghost"}])
    rc, payload = audit(site, manifest)
    assert rc == 1
    # the rawtext literal must NOT be counted as a real id, and must not be
    # reported as merely unresolved either.
    assert laws(payload) == {"F2"}


def test_id_only_in_comment_is_phantom_f2(tmp_path):
    site = build_site(tmp_path, {
        "proof.html": page("P", '<!-- <section id="ghost2"> -->')})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "proof.html#ghost2"}])
    rc, payload = audit(site, manifest)
    assert rc == 1
    assert laws(payload) == {"F2"}


def test_real_id_beats_phantom_literal(tmp_path):
    site = build_site(tmp_path, {
        "proof.html": page("P", '<div id="both"></div><script>id="both"</script>')})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "proof.html#both"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert "F2" not in laws(payload)


def test_percent_encoded_fragment_decodes(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P", '<div id="a b"></div>')})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "proof.html#a%20b"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert "F1" not in laws(payload)


def test_bare_hash_is_advisory_not_error(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P")})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "proof.html#"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert laws(payload) == {"A3"}


def test_unresolvable_target_skips_fragment_laws(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P")})
    manifest = write_manifest(tmp_path, [{"slug": "a", "deep_dive": "gone.html#frag"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert laws(payload) == {"A2"}  # A2 only: no F1 is invented for a page we cannot read


def test_hooks_style_relative_target_normalises_to_site_root(tmp_path):
    site = build_site(tmp_path, {"otel.html": page("O", '<div id="trace"></div>')})
    manifest = write_manifest(tmp_path, [{"slug": "h", "deep_dive": "../otel.html#trace"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert laws(payload) == set()


def test_entry_without_deep_dive_is_not_a_finding(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P")})
    manifest = write_manifest(tmp_path, [{"slug": "a"}, {"slug": "b", "deep_dive": "  "}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert payload["findings_total"] == 0


# --------------------------------------------------------------------------
# case-study id laws
# --------------------------------------------------------------------------
def test_case_study_id_missing_is_c1(tmp_path):
    """A card points at a case-study page the index does not know.

    The index dir holds alpha only, so derived={alpha,beta} ⊇ index={alpha}:
    C1 fires for beta and C3 (index minus derived) stays empty.
    """
    site = build_site(tmp_path, {
        "case-studies/alpha.html": page("A"),
        "case-studies/beta.html": page("B"),
    })
    other = tmp_path / "index"
    other.mkdir()
    (other / "alpha.html").write_text(page("A"), encoding="utf-8")
    manifest = write_manifest(tmp_path, [
        {"slug": "alpha-30s", "deep_dive": "case-studies/alpha.html",
         "case_study_id": "alpha"},
        {"slug": "beta-30s", "deep_dive": "case-studies/beta.html",
         "case_study_id": "beta"}])
    rc, payload = audit(site, manifest, case_studies=other)
    assert rc == 1
    assert laws(payload) == {"C1"}
    assert payload["findings"][0]["entry"] == "beta-30s"


def test_case_study_id_drift_is_c2(tmp_path):
    site = build_site(tmp_path, {"case-studies/alpha.html": page("A")})
    manifest = write_manifest(tmp_path, [
        {"slug": "alpha-30s", "deep_dive": "case-studies/alpha.html",
         "case_study_id": "gamma"}])
    rc, payload = audit(site, manifest)
    assert rc == 1
    assert "C2" in laws(payload)
    assert "C1" not in laws(payload)  # the stem itself IS indexed


def test_undeclared_case_study_id_is_advisory_only(tmp_path):
    site = build_site(tmp_path, {"case-studies/alpha.html": page("A")})
    manifest = write_manifest(tmp_path, [
        {"slug": "alpha-30s", "deep_dive": "case-studies/alpha.html"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert laws(payload) == {"A1"}


def test_strict_promotes_advisories(tmp_path):
    site = build_site(tmp_path, {"case-studies/alpha.html": page("A")})
    manifest = write_manifest(tmp_path, [
        {"slug": "alpha-30s", "deep_dive": "case-studies/alpha.html"}])
    out = tmp_path / "p.json"
    rc = cli.main(["--site", str(site), "--manifest", str(manifest),
                   "--json-out", str(out), "--quiet", "--strict"])
    assert rc == 1
    assert json.loads(out.read_text(encoding="utf-8"))["error_total"] == 0


def test_indexed_case_study_without_a_card_is_c3(tmp_path):
    site = build_site(tmp_path, {
        "case-studies/alpha.html": page("A"),
        "case-studies/beta.html": page("B"),
    })
    manifest = write_manifest(tmp_path, [
        {"slug": "alpha-30s", "deep_dive": "case-studies/alpha.html",
         "case_study_id": "alpha"}])
    rc, payload = audit(site, manifest)
    assert rc == 1
    assert "C3" in laws(payload)
    assert [f["entry"] for f in payload["findings"] if f["law"].startswith("C3")] == ["beta"]


def test_manifest_without_case_studies_never_raises_c3(tmp_path):
    site = build_site(tmp_path, {
        "case-studies/alpha.html": page("A"),
        "proof.html": page("P"),
    })
    manifest = write_manifest(tmp_path, [{"slug": "p", "deep_dive": "proof.html"}])
    rc, payload = audit(site, manifest)
    assert rc == 0
    assert "C3" not in laws(payload)


def test_index_unavailable_skips_c1_and_c3(tmp_path):
    site = build_site(tmp_path, {"case-studies/alpha.html": page("A")})
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "no-h1.html").write_text("<html><body><h2>x</h2></body></html>",
                                       encoding="utf-8")
    manifest = write_manifest(tmp_path, [
        {"slug": "alpha-30s", "deep_dive": "case-studies/alpha.html"}])
    rc, payload = audit(site, manifest, case_studies=broken)
    assert rc == 0
    assert "A4" in laws(payload)
    assert not {"C1", "C3"} & laws(payload)


# --------------------------------------------------------------------------
# input handling
# --------------------------------------------------------------------------
def test_missing_manifest_is_advisory(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P")})
    rc, payload = audit(site, tmp_path / "absent.json")
    assert rc == 0
    assert laws(payload) == {"A6"}


def test_banned_tree_is_refused(tmp_path):
    rc = cli.main(["--site", "/home/jonathon/ZWork", "--quiet"])
    assert rc == 3


def test_non_directory_site_is_usage_error(tmp_path):
    rc = cli.main(["--site", str(tmp_path / "nope"), "--quiet"])
    assert rc == 2


def test_dict_manifest_entries_shape_is_read(tmp_path):
    site = build_site(tmp_path, {"proof.html": page("P", '<div id="x"></div>')})
    path = tmp_path / "digest.json"
    path.write_text(json.dumps({"schema": "v1", "entries": [
        {"slug": "a", "deep_dive": "proof.html#x"}]}), encoding="utf-8")
    rc, payload = audit(site, path)
    assert rc == 0
    assert payload["manifests"][0]["entries"] == 1


def test_live_repo_manifests_are_clean_of_errors():
    """The three shipped card manifests must carry no fragment/id ERROR."""
    payload = cli.audit(cli.DEFAULT_SITE, cli.DEFAULT_SITE / "case-studies",
                        [cli.REPO / rel for rel in cli.DEFAULT_MANIFESTS])
    assert payload["schema"] == cli.SCHEMA
    assert payload["error_total"] == 0
    assert {row["path"] for row in payload["manifests"]} == {
        "site/media/videos/manifest.json",
        "site/media/hooks/hooks.json",
        "fixtures/tour-digest.json",
    }
    # every card that points into the case-study tree must resolve to an
    # indexed id — the C1/C3 invariant over the real repo.
    assert not {"C1 case_study_id_missing", "C3 case_study_card_missing"} & {
        f["law"] for f in payload["findings"]}
