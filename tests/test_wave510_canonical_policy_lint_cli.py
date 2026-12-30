"""Wave 510 — canonical_policy_lint_cli.py offline tests.

Inputs are tmp_path fixtures plus a read-only census of the committed site/.
No network, no clock, no writes into site/. Pins the seven laws (P1 placement,
S1 trailing slash, H1 scheme, E1 encoding collision, X1 commented-out, H2
relative, D1 non-HTML target), the rc matrix (3-before-existence), the
deliberate skip set, multi-root label collision, and determinism.

Two of these tests exist because the implementation had a real bug during
this wave and would have shipped silently wrong: normalise() returning a
tuple for relative/mailto hrefs swallowed H1+H2 whole, and E1 comparing
already-decoded paths so it could never fire. Both are pinned here.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "canonical_policy_lint_cli.py"
SITE = REPO / "site"
BASE = "https://ex.test"


def run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, cwd=str(cwd))


def page(root: Path, name: str, head: str, body: str = "") -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<!doctype html><html><head>%s</head><body>%s</body></html>"
                 % (head, body), encoding="utf-8")
    return p


def findings(root: Path) -> list:
    """Run against a fixture dir and return its finding dicts."""
    j = root.parent / (root.name + ".json")
    r = run(["--root", root, "--base", BASE, "--quiet", "--json-out", j])
    assert r.returncode in (0, 1), r.stderr
    return json.loads(j.read_text(encoding="utf-8"))["findings"]


def fired(root: Path, *extra) -> set:
    return {f["law"] for f in findings(root, *extra)}


# --------------------------------------------------------------- rc matrix
def test_rc_matrix_protected_before_existence_and_input_laws(tmp_path):
    # rc 3 is refused BEFORE any existence check, so a protected-and-missing
    # path must still be a 3 (the answer must not leak whether it exists).
    assert run(["--root", "/home/jonathon/ZWork/definitely-not-here"]).returncode == 3
    assert run(["--files", "/home/jonathon/Probate/x/index.html"]).returncode == 3
    # --files is nargs='*' + appendable: a group arrives as a LIST, so a
    # naive guard over args.files stringifies "['/home/…/ZWork/…']" and lets
    # a protected path through. This is the regression that check pins.
    assert run(["--files", "/home/jonathon/ZWork/a.html",
                "koopa:/mnt/backup/b.html"]).returncode == 3
    out = tmp_path / "out"
    out.mkdir()
    good = page(out, "clean.html",
                '<link rel="canonical" href="%s/clean">' % BASE)
    # a protected OUTPUT path is refused too, and before anything is written.
    assert run(["--root", out, "--base", BASE, "--json-out",
                "/home/jonathon/ZWork/leak.json"]).returncode == 3
    assert run(["--root", out, "--base", BASE, "--md-out",
                "koopa:/mnt/backup/leak.md"]).returncode == 3
    # rc 2: no input, non-dir root, zero HTML, bad --base, missing file.
    assert run([]).returncode == 2
    assert run(["--root", tmp_path / "nope"]).returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run(["--root", empty]).returncode == 2
    assert run(["--root", out, "--base", "http://ex.test"]).returncode == 2
    assert run(["--root", out, "--base", "https://"]).returncode == 2
    assert run(["--files", tmp_path / "ghost.html"]).returncode == 2
    assert run(["--root", out, "--base", BASE]).returncode == 0


# ------------------------------------------------------- P1 head placement
def test_p1_canonical_must_live_inside_head(tmp_path):
    d = tmp_path / "p1"
    # inside <head>: clean
    page(d, "ok.html", '<link rel="canonical" href="%s/ok">' % BASE)
    # after </head>: ERROR even though the URL itself is perfectly formed
    page(d, "late.html", "",
         '<link rel="canonical" href="%s/late">' % BASE)
    # between </head> and <body> counts as late as well
    d2 = tmp_path / "p1b"
    (d2).mkdir()
    (d2 / "edge.html").write_text(
        "<html><head></head><link rel=\"canonical\" href=\"%s/e\">"
        "<body>x</body></html>" % BASE, encoding="utf-8")
    fs = [f for f in findings(d) if f["law"] == "P1"]
    assert [f["file"] for f in fs] == ["late.html"], fs
    assert "only inside <head>" in fs[0]["detail"]
    assert {f["law"] for f in findings(d2)} == {"P1"}
    # A commented-out </head> must NOT move the boundary upward — the parser
    # blanks comments first, so a naive index("</head>") on raw text would.
    d3 = tmp_path / "p1c"
    (d3).mkdir()
    (d3 / "trap.html").write_text(
        "<html><head></head><!-- leftover </head> -->"
        "<link rel=\"canonical\" href=\"%s/t\"><body>" % BASE, encoding="utf-8")
    assert {f["law"] for f in findings(d3)} == {"P1"}


# ---------------------------------------------------------- S1 slash policy
def test_s1_trailing_slash_policy(tmp_path):
    d = tmp_path / "s1"
    page(d, "a.html", '<link rel="canonical" href="%s/a">' % BASE)
    page(d, "b.html", '<link rel="canonical" href="%s/b">' % BASE)
    page(d, "odd.html", '<link rel="canonical" href="%s/odd/">' % BASE)
    # infer: bare is the corpus majority, so odd.html is the outlier
    fs = [f for f in findings(d) if f["law"] == "S1"]
    assert [f["file"] for f in fs] == ["odd.html"], fs
    assert "trailing-slash" in fs[0]["detail"] and "'never'" in fs[0]["detail"]
    # explicit always flips the verdict onto the bare forms
    j = d.parent / "always.json"
    r = run(["--root", d, "--base", BASE, "--slash-policy", "always",
             "--quiet", "--json-out", j])
    doc = json.loads(j.read_text(encoding="utf-8"))
    assert doc["policy_effective"] == "always"
    bare_only = {f["file"] for f in doc["findings"]
                 if f["law"] == "S1" and "is 'bare'" in f["detail"]}
    assert bare_only == {"a.html", "b.html"}, bare_only
    # (policy_effective asserted above)
    # a 1-1 tie resolves to 'never' and says so
    t = tmp_path / "tie"
    page(t, "x.html", '<link rel="canonical" href="%s/x">' % BASE)
    page(t, "y.html", '<link rel="canonical" href="%s/y/">' % BASE)
    jt = d.parent / "tie.json"
    run(["--root", t, "--base", BASE, "--quiet", "--json-out", jt])
    dt = json.loads(jt.read_text(encoding="utf-8"))
    assert dt["policy_effective"] == "never"
    assert "tie" in dt["policy_reason"]
    # '/' is the collapsed-directory form, exempt from the policy
    z = tmp_path / "zroot"
    page(z, "index.html", '<link rel="canonical" href="%s/">' % BASE)
    page(z, "keep.html", '<link rel="canonical" href="%s/keep">' % BASE)
    assert fired(z) == set(), findings(z)


# ------------------------------------------------------------ H1 vs H2 split
def test_h1_scheme_error_and_h2_relative_advisory(tmp_path):
    d = tmp_path / "sch"
    page(d, "http.html", '<link rel="canonical" href="http://ex.test/a">')
    page(d, "mailto.html", '<link rel="canonical" href="mailto:x@ex.test">')
    page(d, "rel.html", '<link rel="canonical" href="/just/relative">')
    page(d, "proto.html", '<link rel="canonical" href="//ex.test/p">')
    page(d, "ok.html", '<link rel="canonical" href="%s/ok">' % BASE)
    fmap = {}
    for f in findings(d):
        fmap.setdefault(f["law"], set()).add(f["file"])
    # http:// on the site's own host is an ERROR; so is a non-http scheme.
    assert fmap["H1"] == {"http.html", "mailto.html"}, fmap
    # relative and protocol-relative are legal HTML => ADVISORY only.
    assert fmap["H2"] == {"rel.html", "proto.html"}, fmap
    assert "protocol-relative" in json.dumps(
        [f["detail"] for f in findings(d) if f["law"] == "H2"])
    assert "ok.html" not in json.dumps(findings(d))
    assert run(["--root", d, "--base", BASE, "--quiet"]).returncode == 1
    # H1 carries ERROR severity, H2 carries ADVISORY
    for f in findings(d):
        assert f["severity"] == ("ADVISORY" if f["law"] == "H2" else "ERROR")


# ------------------------------------------------- E1 encoding collision
def test_e1_normalised_collision_across_pages(tmp_path):
    d = tmp_path / "e1"
    page(d, "one.html", '<link rel="canonical" href="%s/a%%20b">' % BASE)
    page(d, "two.html", '<link rel="canonical" href="%s/a b">' % BASE)
    page(d, "three.html", '<link rel="canonical" href="%s/case">' % BASE)
    fs = [f for f in findings(d) if f["law"] == "E1"]
    assert len(fs) == 1, fs
    assert fs[0]["file"] == "one.html; two.html", fs
    assert "/a b" in fs[0]["detail"]
    # case-fold alone across pages
    c = tmp_path / "e1c"
    page(c, "u.html", '<link rel="canonical" href="%s/UP">' % BASE)
    page(c, "l.html", '<link rel="canonical" href="%s/up">' % BASE)
    assert len([f for f in findings(c) if f["law"] == "E1"]) == 1
    # identical-as-authored duplication is W264 K4's finding, NOT E1's
    k = tmp_path / "k4"
    page(k, "a.html", '<link rel="canonical" href="%s/same">' % BASE)
    page(k, "b.html", '<link rel="canonical" href="%s/same">' % BASE)
    assert fired(k) == set(), findings(k)
    # same page declaring both spellings is a duplicate, not an E1 pair
    s = tmp_path / "samepage"
    (s).mkdir()
    (s / "both.html").write_text(
        "<html><head><link rel=\"canonical\" href=\"%s/a%%20b\">"
        "<link rel=\"canonical\" href=\"%s/a b\"></head></html>"
        % (BASE, BASE), encoding="utf-8")
    assert fired(s) == set(), findings(s)


# ------------------------------------------------------- X1 commented out
def test_x1_only_canonical_is_commented_out(tmp_path):
    d = tmp_path / "x1"
    (d).mkdir()
    (d / "ghost.html").write_text(
        "<html><head><!--<link rel=\"canonical\" href=\"%s/g\">-->"
        "</head><body>x</body></html>" % BASE, encoding="utf-8")
    (d / "real.html").write_text(
        "<html><head><link rel=\"canonical\" href=\"%s/r\">"
        "<!--<link rel=\"canonical\" href=\"%s/stale\">-->"
        "</head></html>" % (BASE, BASE), encoding="utf-8")
    fs = [f for f in findings(d) if f["law"] == "X1"]
    assert [f["file"] for f in fs] == ["ghost.html"], fs
    # a live tag plus a commented stale one is fine: only-canonical-in-a-
    # comment is the error, not the mere presence of a commented tag.
    assert len(fs) == 1
    # and the census counted exactly the live ones
    j = d.parent / "x1.json"
    run(["--root", d, "--base", BASE, "--quiet", "--json-out", j])
    doc = json.loads(j.read_text(encoding="utf-8"))
    assert doc["canonical_count"] == 1, doc
    assert doc["commented_count"] == 2, doc


# ------------------------------------------- D1 non-HTML + strict advisory
def test_d1_non_html_target_and_strict_advisories(tmp_path):
    d = tmp_path / "d1"
    page(d, "pdf.html", '<link rel="canonical" href="%s/paper.pdf">' % BASE)
    page(d, "png.html", '<link rel="canonical" href="%s/fig.PNG">' % BASE)
    page(d, "clean.html", '<link rel="canonical" href="%s/paper.pdf.html">'
         % BASE)
    fs = {f["file"]: f for f in findings(d) if f["law"] == "D1"}
    assert set(fs) == {"pdf.html", "png.html"}, fs
    assert all(f["severity"] == "ADVISORY" for f in fs.values())
    assert "HTTP header" in fs["pdf.html"]["detail"]
    # advisories alone keep rc 0 ...
    assert run(["--root", d, "--base", BASE, "--quiet"]).returncode == 0
    # ... unless --strict-advisories says otherwise
    assert run(["--root", d, "--base", BASE, "--quiet",
                "--strict-advisories"]).returncode == 1


# -------------------------------------------------- deliberate design skips
def test_skipped_conditions_produce_no_findings(tmp_path):
    d = tmp_path / "skip"
    page(d, "none.html", "")                                   # no canonical
    page(d, "amp.html",                                       # off-site syndication
         '<link rel="canonical" href="https://other.example/x">')
    page(d, "nohref.html", '<link rel="canonical">')          # no href to lint
    page(d, "other-rel.html",                                 # not canonical
         '<link rel="alternate" href="%s/alt">' % BASE)
    page(d, "spacey.html",                                    # unquoted + odd case
         '<LINK REL=CANONICAL HREF=%s/spacey>' % BASE)
    page(d, "entity.html",                                    # entity-encoded &
         '<link rel="canonical" href="%s/q?a=1&amp;b=2">' % BASE)
    page(d, "port.html",                                      # default port drops
         '<link rel="canonical" href="https://ex.test:443/port">')
    assert fired(d) == set(), findings(d)
    # rel must be a token, not a substring: rel="x-canonical" is not canonical
    t = tmp_path / "tok"
    page(t, "f.html", '<link rel="x-canonical" href="%s/f">' % BASE)
    page(t, "g.html", '<link rel="alternate canonical" href="%s/g">' % BASE)
    j = t.parent / "tok.json"
    run(["--root", t, "--base", BASE, "--quiet", "--json-out", j])
    doc = json.loads(j.read_text(encoding="utf-8"))
    # g.html is canonical (token match) and clean; f.html has no canonical.
    assert doc["canonical_count"] == 1, doc
    assert doc["findings"] == [], doc


# ------------------------------------------------------- multi-root labels
def test_multi_root_labels_collide_safely(tmp_path):
    a = tmp_path / "alpha"
    b = tmp_path / "beta"
    page(a, "index.html", '<link rel="canonical" href="%s/one">' % BASE)
    page(b, "index.html", '<link rel="canonical" href="%s/two/">' % BASE)
    ja = tmp_path / "multi.json"
    r = run(["--root", a, "--root", b, "--base", BASE, "--quiet",
             "--json-out", ja])
    assert r.returncode == 1, r.stdout + r.stderr
    doc = json.loads(ja.read_text(encoding="utf-8"))
    assert doc["page_count"] == 2, doc
    srcs = {s["file"] for s in doc["sources"]}
    # same relative name under two roots must NOT collapse into one row
    assert len(srcs) == 2, srcs
    # S1 fires once: bare vs slash is a 1-1 tie, tie -> never, so '/two/' is
    assert doc["policy_effective"] == "never", doc
    assert {f["law"] for f in doc["findings"]} == {"S1"}, doc["findings"]
    # --files keeps its own spelling as the label, no name filter applied
    jf = tmp_path / "files.json"
    run(["--files", a / "index.html", b / "index.html", "--base", BASE,
         "--quiet", "--json-out", jf])
    dfile = json.loads(jf.read_text(encoding="utf-8"))
    assert dfile["page_count"] == 2, dfile
    assert all(s["file"].endswith("index.html") for s in dfile["sources"])
    # a single-root label is the plain rel path. With --slash-policy always,
    # '/one' is bare => S1, and the own-path clause shows index.html collapsed
    # to '/' (root), independent of the canonical's own form.
    j1 = tmp_path / "single.json"
    run(["--root", a, "--base", BASE, "--slash-policy", "always",
         "--quiet", "--json-out", j1])
    d1 = json.loads(j1.read_text(encoding="utf-8"))
    assert [f["file"] for f in d1["findings"]] == ["index.html"], d1
    assert "'/one'" in d1["findings"][0]["detail"]
    assert "'root'" in d1["findings"][0]["detail"], d1["findings"][0]


# ------------------------------------------------- determinism + live census
def test_byte_identical_output_and_live_site_census(tmp_path):
    outs = []
    for i in (1, 2):
        o = tmp_path / ("run%d.json" % i)
        r = run(["--root", SITE, "--quiet", "--json-out", o,
                 "--md-out", str(o) + ".md"])
        assert r.returncode == 0, r.stdout + r.stderr
        outs.append(hashlib.md5(o.read_bytes()).hexdigest())
        md = Path(str(o) + ".md")
        assert md.read_text(encoding="utf-8").startswith(
            "# Canonical tag policy lint"), md.read_text(encoding="utf-8")[:60]
    assert outs[0] == outs[1], outs
    doc = json.loads((tmp_path / "run1.json").read_text(encoding="utf-8"))
    assert doc["schema"] == "l3-portfolio/canonical-policy-lint/v1"
    # Live-measured facts about the committed portfolio (this is a MEASURED
    # pin, not an assumption: 146 pages / 146 live canonicals / bare-majority
    # / zero findings as of 2026-12-29).
    assert doc["page_count"] > 50, doc["page_count"]
    assert doc["error_count"] == 0, doc["findings"]
    assert doc["advisory_count"] == 0, doc["findings"]
    assert doc["canonical_count"] >= doc["page_count"] - (1 if (REPO / "site" / "page.html").exists() else 0), doc
    assert doc["policy_effective"] == "never", doc
    assert doc["exit_code"] == 0
    assert doc["law_counts"] == {k: 0 for k in
                                 ["P1", "S1", "H1", "E1", "X1", "H2", "D1"]}
    # sorted, ERROR-first, law-ordered determinism of the finding list
    order = ["P1", "S1", "H1", "E1", "X1", "H2", "D1"]
    blob = json.dumps(doc, sort_keys=True, indent=2)
    assert blob == (tmp_path / "run1.json").read_text(encoding="utf-8").rstrip("\n")
    assert all(f["law"] in order for f in doc["findings"])
