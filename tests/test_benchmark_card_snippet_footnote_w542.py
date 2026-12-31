"""W542 — full-file air-gap of the recruiter cards + case-study snippets resolve.

Gap this closes: the incumbent card tests (w1321/w1326/w830/w386) scan only
the audit-90s window, and w1321's air-gap pins ZWork/Probate/IPs only — never
internal hostnames. site/index.html carried 7 hostname hits (line-53 JSON-LD
"(koopa)", the vlab SVG aria-label + three visible <text> toad names) that
nothing guarded; OWASP WSTG info-leakage guidance makes even GPU host names
recon-relevant on a public portfolio. This test imports the auditor's OWN
pattern list from ../build/preflight_publish_audit.py so the card pages can
never drift from the publish gate again.

Also pins: the 6 case-study pages' data-copy-cmd snippets literally run in
the repo (recruiter clicks Copy -> paste -> real output), and the scrubbed
SVG keeps aria-label/visible-text name parity.
"""
import html as htmllib
import importlib.util
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")


def _auditor():
    spec = importlib.util.spec_from_file_location(
        "preflight_publish_audit", ROOT.parent / "build" / "preflight_publish_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _leak_patterns():
    mod = _auditor()
    return list(mod.SECRET_PATTERNS) + [
        ("local_home_path", mod.LOCAL_PATH_PATTERN),
        ("nsfw_term", mod.NSFW_PATTERN),
    ]


def _case_study_pages():
    return sorted((SITE / "case-studies").glob("*.html"))


def test_card_pages_full_file_air_gap():
    pats = _leak_patterns()
    for name in PAGES:
        text = (SITE / name).read_text(encoding="utf-8")
        for label, pat in pats:
            hits = pat.findall(text)
            assert not hits, (name, label, hits[:4])
        assert "ZWork" not in text and "Probate" not in text, name


def test_case_study_pages_full_file_air_gap():
    pats = _leak_patterns()
    pages = _case_study_pages()
    assert len(pages) == 6, pages
    for p in pages:
        text = p.read_text(encoding="utf-8")
        for label, pat in pats:
            hits = pat.findall(text)
            assert not hits, (p.name, label, hits[:4])


def test_vlab_svg_scrubbed_with_name_parity():
    text = (SITE / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<svg class="vlab-fleet-svg"[^>]*aria-label="([^"]+)"', text)
    assert m, "vlab SVG aria-label missing"
    aria = m.group(1)
    for label in ("Node W", "Node F", "Node E"):
        # once in the aria-label, once as the visible <text> node name; the
        # trailing \b keeps "Node Failover" prose out of the count
        assert label in aria, label
        n = len(re.findall(re.escape(label) + r"\b", text))
        assert n == 2, (label, n)


def test_case_study_copy_cmds_actually_run():
    for p in _case_study_pages():
        cmds = re.findall(r'data-copy-cmd="([^"]+)"', p.read_text(encoding="utf-8"))
        assert len(cmds) == 1, (p.name, len(cmds))
        cmd = htmllib.unescape(cmds[0])
        argv = shlex.split(cmd)
        if argv[0] == "python3":
            argv[0] = sys.executable
        r = subprocess.run(argv, capture_output=True, text=True,
                           cwd=ROOT, timeout=60)
        assert r.returncode == 0, (p.name, cmd, r.stderr[-160:])
        assert r.stdout.strip(), (p.name, cmd)
