"""W256 pins for scripts/check_site_audit_rollup.py.

Six behavioural tests: clean roll-up + determinism + live-site census
trip-wire, fail-vs-error combined rc precedence, rc/payload disagreement
detection, per-member argv planning (each child's own flags, never a
repo-writing flag), member subset scoping, and out-file/quiet semantics
plus scratch cleanup. Children are fake scripts in tmp_path (module HERE
monkeypatched, exactly the W110c pattern); the live block reads the
shipped tree read-only.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI = HERE / "scripts" / "check_site_audit_rollup.py"
SITE = HERE / "site"


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_site_audit_rollup_w256", CLI)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


imp = _load()


def run(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), "--root", str(root),
                           *argv], capture_output=True, text=True,
                          timeout=300)


def jrun(root: Path, *argv: str) -> tuple:
    p = run(root, "--json", *argv)
    return (json.loads(p.stdout) if p.stdout.strip() else None), p


# canned payloads per member id, keyed so a fake child can pick its own
CLEAN = {
    "internal-links": {"broken": [], "pages": 3, "refs_checked": 10,
                       "refs_total": 12, "skips": {}},
    "heading-skip": {"schema": "l3-portfolio/heading-skip-links/v1",
                     "by_law": {}, "findings": [], "pages": [1, 2, 3],
                     "scanned": 3},
    "xml-feeds": {"files": 2, "entries": {"feed.xml": 4}, "violations": [],
                  "by_kind": {}},
    "feed-parity": {"schema": "l3-portfolio/feed-site-parity-audit/v1",
                    "files": [{"name": "feed.xml"}],
                    "counts": {"findings": 0, "structural": 0,
                               "advisories": 1,
                               "advisories_by_kind": {"A1_x": 1},
                               "by_kind": {}, "pages_covered": 2,
                               "pages_on_disk": 3},
                    "findings": [], "advisories": [{"kind": "A1_x"}]},
    "robots-sitemap": {"schema": "l3-portfolio/robots-sitemap-alignment/v1",
                       "counts": {"S1": 0, "advisories": 2},
                       "declared_sitemaps": ["sitemap.xml"],
                       "documents": [{"p": "sitemap.xml"}],
                       "findings": [], "advisories": [{}, {}]},
    "word-budget": {"schema": "l3-portfolio/word-budget-reading-time/v1",
                    "findings": [], "advisories": [{"law": "A2"}],
                    "law_counts": {}, "advisory_counts": {"A2": 1},
                    "per_page": [1, 2], "totals": {"prose_words": 500}},
}
FAILING = {
    "internal-links": {**CLEAN["internal-links"],
                       "broken": [{"page": "a.html", "href": "gone"}]},
    "heading-skip": {**CLEAN["heading-skip"],
                     "by_law": {"S1 skip_link_missing": 2},
                     "findings": [{"finding": "S1 skip_link_missing"}]},
    "xml-feeds": {**CLEAN["xml-feeds"], "violations": [{"file": "f.xml"}],
                  "by_kind": {"malformed": 1}},
    "feed-parity": {**CLEAN["feed-parity"],
                    "counts": {**CLEAN["feed-parity"]["counts"],
                               "findings": 1,
                               "by_kind": {"F1_orphan": 1}},
                    "findings": [{"kind": "F1_orphan"}]},
    "robots-sitemap": {**CLEAN["robots-sitemap"],
                       "counts": {"S1": 1, "advisories": 2},
                       "findings": [{"kind": "S1"}]},
    "word-budget": {**CLEAN["word-budget"],
                    "findings": [{"law": "B2_over_word_budget"}],
                    "law_counts": {"B2_over_word_budget": 1}},
}


def fake_child(name: str, mid: str, payload: dict, rc: int) -> str:
    """Emits `payload` for the member's payload channel at exit `rc`.

    heading-skip writes its payload to the --json PATH argv gave (never
    stdout); everything else prints JSON on stdout.
    """
    body = json.dumps(payload)
    if mid == "heading-skip":
        return ("import json, sys\n"
                "p = [sys.argv[i+1] for i, a in enumerate(sys.argv)\n"
                "     if a == '--json']\n"
                "open(p[0], 'w').write(%r)\nsys.exit(%d)\n" % (body, rc))
    return "print(%r); import sys; sys.exit(%d)\n" % (body, rc)


def build_children(scripts_dir: Path, table: dict,
                   fail_ids=(), broken: str | None = None,
                   wrong_rc: str | None = None):
    scripts_dir.mkdir(parents=True, exist_ok=True)
    for mid, script, schema, lbl in imp.MEMBERS:
        if mid == broken:
            (scripts_dir / script).write_text("import sys; sys.exit(7)\n")
            continue
        payload = table[mid] if mid in fail_ids else CLEAN[mid]
        rc = 0
        if mid in fail_ids:
            rc = imp.FAIL_RC[mid]
        if mid == wrong_rc:                       # exit lies about payload
            rc = 0 if rc else 2
        (scripts_dir / script).write_text(
            fake_child(script, mid, payload, rc))


def ns(root: Path) -> argparse.Namespace:
    return argparse.Namespace(root=str(root), member=None, json=False,
                              md_out=None, json_out=None, quiet=False)


def probe(tmp_path: Path, table: dict, fail_ids=(), broken: str | None = None,
          wrong_rc: str | None = None):
    """Runs every member against fake children; returns id -> entry."""
    scripts = tmp_path / "scripts"
    build_children(scripts, table, fail_ids, broken, wrong_rc)
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    real_here, real_repo = imp.HERE, imp.REPO
    setattr(imp, "HERE", scripts)
    setattr(imp, "REPO", tmp_path)                # word-budget child path
    out = {}
    try:
        scratch = Path(tempfile.mkdtemp(dir=tmp_path))
        for mid, script, schema, lbl in imp.MEMBERS:
            out[mid] = imp.run_member(mid, script, schema, lbl, ns(root),
                                      scratch)
        rep = imp.build_report(list(out.values()), ns(root))
    finally:
        setattr(imp, "HERE", real_here)
        setattr(imp, "REPO", real_repo)
    return out, rep


def test_clean_rollup_determinism_and_live_census(tmp_path):
    out, rep = probe(tmp_path, CLEAN)
    assert rep["rc"] == 0 and rep["clean"]
    assert all(m["ran"] and m["rc"] == 0 for m in rep["members"])
    assert rep["combined"] == {"advisories": 4, "failed": 0}
    assert rep["members"][1]["counts"]["pages"] == 3   # list counted, not dumped
    assert "robots-sitemap:S1" not in rep["combined_census"]  # zero-counts dropped
    md1 = imp.render_md(rep)
    assert md1 == imp.render_md(rep)                   # byte-stable table
    assert "| heading-skip | PASS | 0 | 0 |" in md1
    assert "member-output fingerprint:" in md1
    # live-site trip-wire (drift here -> re-pin vs CONTINUOUS-PORTFOLIO-VERIFY)
    rep2, p2 = jrun(SITE)
    assert p2.returncode == 1 and rep2["rc"] == 1
    assert set(m["member"] for m in rep2["members"] if m["ran"]) \
        == set(imp.MEMBER_IDS)
    assert rep2["combined_census"]["word-budget:B2_over_word_budget"] >= 1
    assert rep2["combined_census"]["heading-skip:S1"] >= 33
    assert rep2["combined_census"]["internal-links:broken"] == 0
    assert rep2["combined"]["advisories"] >= 11


def test_fail_and_error_rc_precedence(tmp_path):
    out, rep = probe(tmp_path, FAILING, fail_ids=imp.MEMBER_IDS)
    assert rep["rc"] == 1                            # all fail, none error
    assert rep["combined"]["failed"] == 7   # 1+2+1+1+1+1 across six members
    out, rep = probe(tmp_path, CLEAN, broken="xml-feeds")
    assert rep["rc"] == 2 and not out["xml-feeds"]["ran"]
    assert "outside 0/1/2" in out["xml-feeds"]["note"]
    out, rep = probe(tmp_path, FAILING, fail_ids={"word-budget"},
                     broken="robots-sitemap")
    assert rep["rc"] == 2                            # ERROR beats FAIL
    byid = {m["member"]: m for m in rep["members"]}
    assert byid["word-budget"]["rc"] == 1 and byid["robots-sitemap"]["rc"] == 2
    md = imp.render_md(rep)
    assert "| word-budget | FAIL |" in md and "| robots-sitemap | ERROR |" in md


def test_rc_payload_disagreement_is_error(tmp_path):
    # child exits 0 while its payload carries findings: the roll-up refuses
    # to trust the verdict instead of silently reporting PASS
    out, rep = probe(tmp_path, FAILING, fail_ids=imp.MEMBER_IDS,
                     wrong_rc="feed-parity")
    m = out["feed-parity"]
    assert m["rc"] == 2 and not m["ran"]
    assert "disagrees with payload" in m["note"]
    assert rep["rc"] == 2                            # ERROR beats the other FAILs


def test_plan_argv_per_member_flags(tmp_path):
    args = ns(tmp_path / "site")
    scratch = tmp_path / "scratch"
    argvs = {mid: imp.plan_argv(mid, s, args, scratch)
             for mid, s, _, _ in imp.MEMBERS}
    assert "--site" in argvs["internal-links"]
    assert "--root" not in argvs["internal-links"]
    hs = argvs["heading-skip"]
    assert hs.count("--json") == 1                    # PATH form, not stdout
    assert hs[hs.index("--json") + 1] == str(scratch / "heading-skip.json")
    for mid in ("word-budget",):                      # its default is repo-wide
        assert argvs[mid][argvs[mid].index("--root") + 1] == str(imp.REPO)
    for mid, argv in argvs.items():
        assert "--md" not in argv and "--md-out" not in argv \
            and "--out-json" not in argv, mid
        assert argv[1].endswith(".py") and argv[0] == sys.executable


def test_member_subset_scopes_rc(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    p1 = run(root, "--member", "internal-links", "--member", "xml-feeds",
             "--json")
    rep = json.loads(p1.stdout)
    # empty root: xml-feeds trips target_missing; scoping, not rc 0, is pinned
    assert [m["member"] for m in rep["members"]] == \
        ["internal-links", "xml-feeds"]
    assert rep["member_output_sha256"].keys() == {"internal-links",
                                                  "xml-feeds"}
    assert not any(k.startswith("word-budget:")
                   for k in rep["combined_census"])
    assert rep["rc"] == 1 and {m["member"] for m in rep["members"]
                               if m["rc"] == 1} == {"xml-feeds"}
    p2 = run(root, "--member", "word-budget", "--json")
    rep2 = json.loads(p2.stdout)
    assert rep2["rc"] == 1                            # real B2 finding
    assert list(rep2["member_output_sha256"]) == ["word-budget"]


def test_outputs_quiet_and_scratch_cleanup(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    before = set(Path(tempfile.gettempdir()).glob("site-audit-rollup-*"))
    p = run(root, "--quiet", "--md-out", str(md), "--json-out", str(js))
    after = set(Path(tempfile.gettempdir()).glob("site-audit-rollup-*"))
    assert p.stdout == ""                             # quiet suppresses rollup
    assert md.read_text().startswith("# site audit rollup")
    assert json.loads(js.read_text())["schema"] == imp.SUITE_SCHEMA
    assert json.loads(js.read_text())["rc"] == p.returncode
    assert after == before                            # scratch dir removed
    assert p.returncode in (0, 1, 2)
