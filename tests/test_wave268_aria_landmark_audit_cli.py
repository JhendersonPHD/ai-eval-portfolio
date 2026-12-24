"""W268 — tests for scripts/aria_landmark_audit_cli.py (l3-portfolio/aria-landmark-audit/v1).

Five tests, one per behaviour the tool exists to add over the tag-counting
predecessor tools/check_landmark_skip.py (W361):

1. the APG body-context rule (header -> banner) plus a named section -> region
2. label UNIQUENESS across repeated landmarks, and a lone unlabelled nav as
   census-only (the inversion of W361's nav_unlabeled)
3. ARIA role="main" satisfies main (so a role-based page is not called
   main_missing) while a second main and a missing navigation are gate findings
4. aria-label="&nbsp;" / empty aria-label -> L9, because presence != computability
5. the CLI end to end: recursive sweep, rc, Markdown/JSON determinism, and
   --strict-advisories escalating an advisory-only corpus

Pure in-memory strings plus tiny tmp_path fixtures; no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "aria_landmark_audit_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("w268", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


W268 = load()


def rules(findings):
    return [f["rule"] for f in findings]


def adv_rules(advisories):
    return [a["rule"] for a in advisories]


def test_body_context_rule_and_named_section():
    """header inside <article> is generic, not a banner; a named <section> is a
    region. This is the context rule no existing tool implements."""
    html = ("<html><body><article><header>post title</header>"
            "<main>text</main></article>"
            '<section aria-label="Details">more</section>'
            '<nav aria-label="Primary">links</nav>'
            "<footer>contact</footer></body></html>")
    findings, advisories, census = W268.audit_page("blog.html", html)
    # banner really is missing even though a <header> exists on the page
    assert "L3 banner_missing" in rules(findings)
    # ...and the tool explains WHY instead of silently counting a banner
    assert "A1 header_nested_not_banner" in adv_rules(advisories)
    assert census["by_role"].get("region") == 1      # named section -> region
    assert census["by_role"].get("navigation") == 1
    assert census["by_role"].get("contentinfo") == 1  # footer IS in body context
    assert census["nested_header_footer"] == 1
    # the region / nav / contentinfo / main are each single and named or allowed
    assert "L5 navigation_missing" not in rules(findings)


def test_unique_label_law_and_lone_nav_census_only():
    """APG: a repeated landmark needs a UNIQUE label; a single landmark may go
    without one. W361 fails the second case and misses the first."""
    dup = ('<main>x</main><nav aria-label="Site">a</nav>'
           '<nav aria-label="Site">b</nav><header>h</header><footer>f</footer>')
    findings, advisories, _ = W268.audit_page("dup.html", dup)
    assert "L7 landmark_label_duplicate" in rules(findings)
    assert "L6 duplicate_unlabelled" not in rules(findings)

    lone = ('<main>x</main><nav>plain</nav><header>h</header>'
            "<footer>f</footer>")
    findings, advisories, _ = W268.audit_page("lone.html", lone)
    assert findings == []                            # APG-legal page passes
    assert "A6 sole_unlabelled_landmark" in adv_rules(advisories)
    assert "L6 duplicate_unlabelled" not in rules(findings)

    unl = ('<main>x</main><nav>a</nav><nav>b</nav><header>h</header>'
           "<footer>f</footer>")
    findings, _, _ = W268.audit_page("unl.html", unl)
    assert rules(findings).count("L6 duplicate_unlabelled") == 2


def test_explicit_roles_satisfy_landmarks_and_are_counted():
    """role="main" on a <div> satisfies main; a second main and an absent nav are
    gate findings. A tag-counting tool reports the opposite on the first page."""
    good = ('<div role="main" aria-label="Content">x</div>'
            '<div role="navigation">links</div>'
            '<div role="banner">brand</div>'
            '<div role="contentinfo">foot</div>')
    findings, advisories, census = W268.audit_page("roles.html", good)
    assert "L1 main_missing" not in rules(findings)
    assert findings == []
    assert census["by_role"] == {"banner": 1, "contentinfo": 1, "main": 1,
                                 "navigation": 1}
    assert census["explicit_roles"] == 4
    # role + matching implicit tag would be redundant; a bare div is not
    assert "A4 redundant_explicit_role" not in adv_rules(advisories)

    bad = '<div role="main">a</div><div role="main">b</div><header>h</header>'
    findings, _, census = W268.audit_page("bad.html", bad)
    assert "L2 main_multiple" in rules(findings)
    assert "L5 navigation_missing" in rules(findings)
    assert "L4 contentinfo_missing" in rules(findings)
    assert census["by_role"] == {"banner": 1, "main": 2}
    # both mains are unnamed and main repeats -> uniqueness law fires
    assert rules(findings).count("L6 duplicate_unlabelled") == 2

    redundant = ('<nav role="navigation">links</nav><main>x</main>'
                 '<header>h</header><footer>f</footer>'
                 '<article><div role="banner">card head</div></article>')
    _, advisories, _ = W268.audit_page("red.html", redundant)
    assert "A4 redundant_explicit_role" in adv_rules(advisories)
    # APG: banner should be a top-level landmark
    assert "A8 landmark_role_not_top_level" in adv_rules(advisories)


def test_label_must_compute_notmerely_exist():
    """aria-label of only a no-break space, and aria-labelledby pointing at an
    absent id, both announce an unnamed region."""
    nbsp = ('<main>x</main><nav aria-label="&nbsp;">a</nav><nav>b</nav>'
            "<header>h</header><footer>f</footer>")
    findings, _, census = W268.audit_page("nbsp.html", nbsp)
    assert "L9 landmark_name_not_computed" in rules(findings)
    assert census["named"] == 0

    dangling = ('<main>x</main><nav aria-label="Primary">a</nav>'
                '<nav aria-labelledby="ghost">b</nav><header>h</header>'
                "<footer>f</footer>")
    findings, _, _ = W268.audit_page("ghost.html", dangling)
    assert "L8 labelledby_unresolved" in rules(findings)
    assert "L7 landmark_label_duplicate" not in rules(findings)

    hidden = ('<main>x</main><nav aria-hidden="true">gone</nav>'
              "<header>h</header><footer>f</footer>")
    findings, advisories, census = W268.audit_page("hidden.html", hidden)
    assert "L5 navigation_missing" in rules(findings)   # AT never sees the nav
    assert "A7 hidden_landmark" in adv_rules(advisories)
    assert census["hidden_landmarks"] == 1


def test_cli_sweep_rc_and_deterministic_reports(tmp_path, capsys):
    root = tmp_path / "site"
    (root / "sub").mkdir(parents=True)
    ok = ("<header>b</header><nav aria-label=\"Primary\">n</nav>"
          "<main>content</main><footer>f</footer>")
    broken = "<div>nothing here</div>"
    (root / "index.html").write_text(ok, encoding="utf-8")
    (root / "sub" / "bare.html").write_text(broken, encoding="utf-8")
    md = tmp_path / "out.md"
    js = tmp_path / "out.json"

    rc = W268.main(["--root", str(root), "--md-out", str(md),
                    "--json-out", str(js)])
    assert rc == 1                                   # broken page must fail
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/aria-landmark-audit/v1"
    assert payload["census"]["pages"] == 2
    assert payload["census"]["pages_complete"] == 1
    assert payload["census"]["pages_missing_main"] == 1
    assert [p["page"] for p in payload["pages"]] == ["index.html",
                                                     "sub/bare.html"]
    missing = {f["rule"] for f in payload["findings"]
               if f["page"] == "sub/bare.html"}
    assert {"L1 main_missing", "L3 banner_missing", "L4 contentinfo_missing",
            "L5 navigation_missing"} <= missing
    text = md.read_text(encoding="utf-8")
    assert "# ARIA landmark audit" in text
    assert "check_landmark_skip.py" in text          # divergence stated inline

    # byte-deterministic re-run, and identical output via a fresh subprocess
    before = (md.read_bytes(), js.read_bytes())
    W268.main(["--root", str(root), "--md-out", str(md), "--json-out", str(js)])
    assert (md.read_bytes(), js.read_bytes()) == before
    proc = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                           "--md-out", str(tmp_path / "p.md"), "--json"],
                          capture_output=True, text=True)
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["census"]["findings"] == \
        payload["census"]["findings"]

    # clean page alone -> rc 0; advisories escalate only under --strict
    clean_rc = W268.main(["--root", str(root), "--page", "index.html"])
    assert clean_rc == 0
    strict = W268.main(["--root", str(root), "--page", "index.html",
                        "--strict-advisories"])
    assert strict == 1
    assert W268.main(["--root", str(tmp_path / "nope")]) == 2
    assert W268.main(["--root", str(root), "--page", "../../etc/passwd"]) == 2
    capsys.readouterr()
