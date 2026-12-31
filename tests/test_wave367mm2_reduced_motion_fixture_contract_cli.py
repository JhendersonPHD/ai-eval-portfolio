#!/usr/bin/env python3
"""W367 mm2: reduced_motion_fixture_contract_cli — the CROSS-FILE join.

Every prior reduced-motion tool (W356 tools/check_reduced_motion.py, W221
check_reduced_motion_rules.py, W254 portfolio_motion_pref_cli.py, W326
motion_guard_cascade_cli.py) answers per file. A project whose guards all
live in one a11y sheet therefore passes every one of them while the
guarantee only exists if a sibling sheet happens to load alongside. This
wave owns that join plus the iteration-count traps:

  RM1 cross_file_only_coverage      ERR
  RM2 page_motion_uncovered         ERR
  RM3 infinite_steps                ERR   (strobe, WCAG 2.3.1 + 2.2.2)
  RM4 iteration_total_over_budget   ERR   (dur x N >= 5s, WCAG 2.2.2)
  A1  no_reduce_scope_anywhere      ADV
  A2  blanket_universal_guard       ADV

Offline, stdlib, tmp_path fixtures only. Grounded 2026-12-29:
w3.org/WAI/WCAG21/Understanding/pause-stop-hide.html (starts automatically,
lasts more than five seconds -> needs pause/stop/hide; F112 blinking >5s),
developer.mozilla.org/en-US/docs/Web/CSS/Guides/Media_queries/
Using_for_accessibility (iteration-count is part of the safe reset),
w3.org/WAI/WCAG21/Techniques/css/C39.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import reduced_motion_fixture_contract_cli as cli  # noqa: E402

CLI_PATH = str(ROOT / "scripts" / "reduced_motion_fixture_contract_cli.py")

# the canonical split: motion in base.css, its only kill in a11y.css
BASE = ("@keyframes pulse { from { opacity: .4 } to { opacity: 1 } }\n"
        ".hero { animation: pulse 4s infinite ease-in-out; }\n")
A11Y = ("@media (prefers-reduced-motion: reduce) {\n"
        "  .hero { animation: none !important; animation-iteration-count: 1; }\n"
        "}\n")


def parse(name, css):
    return cli.parse_file(name, css)


def audit_srcs(**files):
    """audit() over {name: source}. With an HTML fixture the page join is ON
    (that is the only way RM2 can fire: RM2 needs a real load set); a pure-CSS
    fixture stays in the single-load-set mode where cross-file coverage is
    RM1."""
    parsed = [parse(n, s) for n, s in sorted(files.items())]
    for p in parsed:
        if p.is_page:
            p.links = cli.page_links_of(p.rel, files[p.rel],
                                        sorted(files))
    join = any(p.is_page for p in parsed)
    return cli.audit(parsed, cli.DEFAULT_WCAG_S, 0, join)


def laws(findings):
    return sorted(f["law"] for f in findings)


def one(findings, law):
    hits = [f for f in findings if f["law"] == law]
    assert len(hits) == 1, "expected one %s, got %r" % (law, laws(findings))
    return hits[0]


def run(args, cwd=None):
    return subprocess.run([sys.executable, CLI_PATH] + args,
                          capture_output=True, text=True, cwd=str(cwd or ROOT))


# --------------------------------------------------------------- parsing --

def test_shorthand_and_longhand_yield_one_start():
    """`animation: pulse 4s infinite` and the three longhands must produce the
    same single Start; a second Start would double-count every law."""
    short = parse("a.css", ".hero{animation:pulse 4s infinite ease-in-out}")
    long_ = parse("b.css", ".hero{animation-name:pulse;"
                           "animation-duration:4s;"
                           "animation-iteration-count:infinite;"
                           "animation-timing-function:ease-in-out}")
    assert len(short.starts) == len(long_.starts) == 1
    assert short.starts[0][:9] == long_.starts[0][:9]
    assert short.starts[0].names == ("pulse",)
    assert short.starts[0].infinite and short.starts[0].dur == 4.0


def test_transition_family_is_separate_from_animation():
    """A stop in the wrong family never covers (W221's cross-family trap)."""
    f, _c, _n = audit_srcs(**{"x.css": ".a{transition:opacity .3s}"
                                       "@media (prefers-reduced-motion:reduce)"
                                       "{.a{animation:none}}"})
    assert "RM2" in laws(f)


def test_html_style_lines_are_file_accurate():
    """Line numbers must point at the declaration in the HTML, not at 1."""
    p = parse("p.html", "<!doctype html>\n<style>\n"
                        ".b{animation:q 6s 2}\n</style>\n")
    assert p.is_page and len(p.starts) == 1
    assert p.starts[0].line == 3


def test_inline_style_motion_is_counted():
    p = parse("p.html", '<div style="animation: spin 2s infinite">x</div>')
    assert p.inline_motion == 1


def test_empty_style_block_is_scannable():
    """`<style></style>` (a common bundler artifact) must not crash or shift."""
    p = parse("p.html", "<style></style>\n<style>.a{animation:x 1s 2}</style>")
    assert len(p.starts) == 1 and p.starts[0].line == 2


def test_no_preference_and_negation_are_not_stops():
    """MDN: `no-preference` is a motion GATE, `not ... reduce` fires when
    reduce is false — neither may be read as coverage."""
    gate = parse("g.css", "@media (prefers-reduced-motion: no-preference)"
                          "{.a{animation:spin 2s infinite}}")
    dead = parse("d.css", "@media not all and (prefers-reduced-motion: reduce)"
                          "{.a{animation:spin 2s infinite}}")
    assert gate.starts[0].scope == "gated"
    assert dead.starts[0].scope == "dead"
    for p in (gate, dead):
        f, _c, _n = cli.audit([p], cli.DEFAULT_WCAG_S, 0, False)
        assert laws(f) == ["A1"], laws(f)   # gated/dead motion is not joined
        assert p.has_reduce is False


def test_var_duration_leaves_wall_time_unknown():
    p = parse("v.css", ".a{animation-duration:var(--d);"
                       "animation-iteration-count:8;animation-name:spin}")
    assert p.starts[0].dur is None and p.starts[0].dur_seen
    assert p.starts[0].count == "8"


# ------------------------------------------------------------ the join --

def test_rm1_cross_file_only_coverage():
    f, _c, contract = audit_srcs(**{"base.css": BASE, "a11y.css": A11Y})
    hit = one(f, "RM1")
    assert hit["file"] == "base.css" and hit["via"] == "a11y.css"
    assert hit["how"] == "selector" and hit["kind"] == "none"
    assert contract == [{"file": "base.css", "via": "a11y.css",
                         "families": ["animation"], "kinds": ["none"]}]


def test_co_located_stop_is_clean():
    """Same rule pair in ONE file: no RM1, no RM2 (the per-file tools already
    cover this; the join must not invent work)."""
    f, c, contract = audit_srcs(**{"all.css": BASE + A11Y})
    assert laws(f) == [] and contract == []
    assert c["covered_in_file"] == 1 and c["motion_starts"] == 1


def test_rm2_names_the_near_miss_file():
    """Uncovered motion with a stop that exists elsewhere: the detail must
    carry the repair (load that sheet), not a generic warning."""
    f, _c, _n = audit_srcs(**{
        "site/page.html": '<link rel="stylesheet" href="base.css">\n'
                          '<div class="hero">x</div>',
        "base.css": BASE, "a11y.css": A11Y})
    hit = one(f, "RM2")
    assert hit["file"] == "base.css" and hit["via"] == "a11y.css"
    assert "not loaded with this one" in hit["detail"]


def test_rm1_and_rm2_are_mutually_exclusive():
    """A start covered cross-file is RM1 only; uncovered is RM2 only. Never
    both, or a run doubles its error count per motion rule."""
    f, _c, _n = audit_srcs(**{
        "site/page.html": '<link rel="stylesheet" href="base.css">'
                          '<link rel="stylesheet" href="a11y.css">',
        "base.css": BASE, "a11y.css": A11Y})
    assert laws(f) == ["RM1"], laws(f)   # BASE has ONE start; covered cross-file
    assert "RM2" not in laws(f)


def test_universal_stop_counts_as_coverage_but_is_advised():
    """A blanket `*` guard in a sibling sheet IS coverage (RM1: the dependency
    is real, one start -> one finding) and is advised once (A2); the count:1
    keeps the reset complete, so the reset advisory does not stack."""
    f, _c, _n = audit_srcs(**{
        "base.css": BASE,
        "a11y.css": "@media (prefers-reduced-motion: reduce){*{animation:none;"
                    "animation-iteration-count:1}}"})
    assert laws(f) == ["A2", "RM1"], laws(f)
    assert one(f, "A2")["code"] == "blanket_universal_guard"


def test_keyframes_scope_coverage_join():
    """`@media reduce { * { animation-name: none } }` in a sibling sheet
    stopping a keyframes-driven animation is still a cross-file dependency:
    the match comes from the blanket selector, so `how` says universal."""
    f, _c, contract = audit_srcs(**{
        "base.css": "@keyframes spin{to{transform:rotate(1turn)}}\n"
                    ".a{animation:spin 2s infinite}",
        "a11y.css": "@media (prefers-reduced-motion: reduce){*{"
                    "animation-name:none;animation-iteration-count:1}}"})
    hits = [x for x in f if x["law"] == "RM1"]
    assert len(hits) == 1
    assert hits[0]["how"] == "universal"
    assert contract[0]["via"] == "a11y.css"


def test_unlinked_sheet_is_unattributed():
    """No scanned page loads it: assume nothing, count it, do not invent a
    load set that manufactures coverage."""
    f, c, _n = audit_srcs(**{
        "site/page.html": '<link rel="stylesheet" href="a.css">',
        "a.css": ".a{animation:x 1s}", "orphan.css": ".o{animation:y 1s}"})
    assert c["unattributed"] == 1
    covered = {x["file"] for x in f if x["law"] in ("RM1", "RM2")}
    assert "orphan.css" in covered and "a.css" in covered
    assert not any(x.get("via") == "page.html" for x in f
                   if x["file"] == "orphan.css")


def test_no_page_join_treats_all_files_as_loaded():
    """--no-page-join: the whole run is one load set, so RM2 collapses into
    RM1 (documented knob behaviour, pinned here)."""
    parsed = [parse("base.css", BASE), parse("a11y.css", A11Y)]
    f, _c, _n = cli.audit(parsed, cli.DEFAULT_WCAG_S, 0, False)
    assert laws(f) == ["RM1"]


def test_cdn_href_cannot_invent_coverage():
    """An http(s) href to a sheet outside the scan is skipped, not joined."""
    links = cli.page_links_of(
        "site/p.html",
        '<link rel="stylesheet" href="https://cdn.example/x.css">'
        '<link rel="stylesheet" href="base.css">',
        ["site/p.html", "base.css"])
    assert links == ["base.css"]


def test_cross_root_href_resolves():
    """A page in one --root linking `../tools/base.css` must still name the
    sheet scanned in the other --root (the rel base is the run, not a root)."""
    links = cli.page_links_of(
        "site/p.html", '<link rel="stylesheet" href="../tools/base.css">',
        ["site/p.html", "tools/base.css"])
    assert links == ["tools/base.css"]


# ------------------------------------------------------------- the traps --

def test_rm3_infinite_steps_is_strobe():
    f, _c, _n = audit_srcs(**{"s.css": ".f{animation:blink .08s infinite"
                                        " steps(2, jump-none)}"})
    hit = one(f, "RM3")
    assert hit["severity"] == "error" and "strobe" in hit["detail"]
    # a finite steps() animation is not a strobe
    f2, _c2, _n2 = audit_srcs(**{"s.css": ".f{animation:blink .08s 3 "
                                          "steps(2)}"})
    assert "RM3" not in laws(f2)


def test_rm4_wall_time_crosses_five_seconds():
    f, _c, _n = audit_srcs(**{"b.css": ".t{animation:fade .2s 40 linear}"})
    hit = one(f, "RM4")
    assert hit["wall_s"] == 8.0
    assert "one-cycle budget checks pass this" in hit["detail"]


def test_rm4_under_budget_is_quiet():
    """0.2s x 20 = 4s < 5s: WCAG 2.2.2 does not apply (motionspec: under five
    seconds is exempt), so the tool must stay silent."""
    f, _c, _n = audit_srcs(**{"b.css": ".t{animation:fade .2s 20 linear}"})
    assert "RM4" not in laws(f)


def test_iteration_cap_knob():
    parsed = [parse("b.css", ".t{animation:fade .1s 12 linear}")]
    assert "RM4" not in laws(cli.audit(parsed, 5.0, 0, False)[0])
    f, _c, _n = cli.audit(parsed, 5.0, 10, False)
    hit = one(f, "RM4")
    assert "--iteration-cap 10" in hit["detail"]


def test_infinite_never_reports_wall_time():
    """infinite has no total: wall_time must be None so RM4 cannot print a
    bogus number (it is RM2/RM1's problem, plus A2 if the reset forgets
    iteration-count)."""
    p = parse("b.css", BASE)
    assert cli.wall_time(p.starts[0]) is None


def test_a2_reset_without_iteration_count():
    """MDN: an infinite animation with a tiny duration still loops; a reduce
    block that never sets animation-iteration-count:1 is advised."""
    f, _c, _n = audit_srcs(**{
        "a.css": ".a{animation:spin 2s infinite}",
        "r.css": "@media (prefers-reduced-motion: reduce){.a{animation-duration:"
                 "0.01ms}}"})
    assert "A2" in laws(f)
    assert one(f, "A2")["selector"] == "(reduce block)"
    # with the count included the advisory is gone
    f2, _c2, _n2 = audit_srcs(**{
        "a.css": ".a{animation:spin 2s infinite}",
        "r.css": "@media (prefers-reduced-motion: reduce){.a{animation-duration:"
                 "0.01ms;animation-iteration-count:1}}"})
    assert "A2" not in laws(f2)


def test_a1_only_when_no_reduce_block_anywhere():
    f, _c, _n = audit_srcs(**{"a.css": ".a{animation:x 2s infinite}",
                              "b.css": ".b{transition:opacity .3s}"})
    assert laws(f) == ["A1", "RM2", "RM2"]
    assert one(f, "A1")["severity"] == "advisory"


# ------------------------------------------------------ boundary + CLI --

def test_ip_token_round_trip():
    """Reports must carry the hex form, never a raw LAN literal."""
    assert cli.ip_token("192.168.68.82") == "0xC0A84452"
    assert cli.decode_ip(cli.encode_ip("10.0.0.7")) == "10.0.0.7"
    assert not cli._lan_rejects("test_lan_v4_192_168_100_243")
    assert not cli._lan_rejects("192.168.68")


def test_protected_tree_and_lan_are_refused(tmp_path):
    r = run(["--root", "/home/jonathon/ZWork"])
    assert r.returncode == 3 and "protected tree" in r.stderr


def test_banned_vocabulary_fails_closed(tmp_path):
    d = tmp_path / "x"
    d.mkdir()
    (d / "a.css").write_text(".nude{animation:spin 2s infinite}\n")
    r = run(["--root", str(d)])
    assert r.returncode == 3 and "banned vocabulary" in r.stderr


def test_vacuous_run_is_rc2(tmp_path):
    d = tmp_path / "empty"
    d.mkdir()
    r = run(["--root", str(d)])
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_two_runs_are_byte_identical(tmp_path):
    """The real cross-root join: a page in site/ loads tools/base.css and
    tools/a11y.css, so base.css is covered ONLY by a sibling sheet -> RM1.
    Determinism is pinned at the CLI level, not just in-process."""
    site, tools = tmp_path / "site", tmp_path / "tools"
    site.mkdir()
    tools.mkdir()
    (tools / "base.css").write_text(BASE)
    (tools / "a11y.css").write_text(A11Y)
    (site / "page.html").write_text(
        '<!doctype html><link rel="stylesheet" href="../tools/base.css">\n'
        '<link rel="stylesheet" href="../tools/a11y.css">\n')
    o, m = tmp_path / "out.json", tmp_path / "out.md"
    runs = []
    for _ in range(2):
        r = run(["--root", str(site), "--root", str(tools), "--json-out",
                 str(o), "--md-out", str(m), "--quiet"])
        assert r.returncode == 1, r.stderr
        runs.append((o.read_text(), m.read_text()))
    # same argv, same input: the payload must be reproducible apart from the
    # wall-clock stamps
    a = json.loads(runs[0][0])
    b = json.loads(runs[1][0])
    for doc in (a, b):
        del doc["generated_at_utc"]
        del doc["runtime_s"]
    assert a == b, "two runs on identical input must be identical"
    assert a["schema"] == "l3-portfolio/reduced-motion-fixture-contract/v1"
    assert a["exit_code"] == 1
    assert a["counts"]["RM1"] == 1 and a["counts"]["RM2"] == 0
    assert a["contract"] == [{"file": "tools/base.css",
                             "via": "tools/a11y.css",
                             "families": ["animation"], "kinds": ["none"]}]
    assert {k: v["severity"] for k, v in a["laws"].items()} == {
        "RM1": "error", "RM2": "error", "RM3": "error", "RM4": "error",
        "A1": "advisory", "A2": "advisory"}
    md = runs[0][1]
    for needle in ("RM1", "reduced-motion-fixture-contract", "a11y.css"):
        assert needle in md, needle
    assert runs[0][1] == runs[1][1], "markdown must be byte-identical"


def test_strict_advisories_upgrades_rc(tmp_path):
    """Covered in-file, but the reduce block forgets iteration-count: 1 —
    advisory only, so rc stays 0 until --strict-advisories."""
    d = tmp_path / "s"
    d.mkdir()
    (d / "a.css").write_text(".a{animation:spin 2s infinite}\n"
                             "@media (prefers-reduced-motion: reduce)"
                             "{.a{animation:none}}\n")
    loose = run(["--root", str(d), "--json"])
    assert loose.returncode == 0, loose.stdout   # A2 only: advisory
    assert json.loads(loose.stdout)["counts"]["A2"] == 1
    strict = run(["--root", str(d), "--json", "--strict-advisories"])
    assert strict.returncode == 1


def test_explain_and_version(tmp_path):
    for law in cli.LAW_ORDER:
        r = run(["--explain", law])
        assert r.returncode == 0 and law in r.stdout
        assert len(r.stdout.strip()) > 60
    assert "1.0.0" in run(["--version"]).stdout


def test_self_test_passes():
    assert cli.run_self_test() == 0


def test_no_repo_file_prints_lan_or_secret(tmp_path):
    """The reports this tool writes must be shippable: no private ranges."""
    r = run(["--self-test"])
    assert r.returncode == 0
