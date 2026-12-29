"""Wave 509 — robots_directive_lint_cli.py offline tests.

Every input is a tmp_path fixture (or an already-committed repo fixture); no
network, no clock, no site/ writes. Pins the RFC 9309 group model, the two
ERROR laws (D3 precedence void, D4 non-slash dead pattern), the three
ADVISORY text laws (D1/D2/G1), the 500 KiB ceiling pair (L1/L2), cross-file
drift (C1), the deliberate skip set, the rc matrix, and the live-repo census
plus determinism.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "robots_directive_lint_cli.py"


def run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, cwd=str(cwd))


def doc(runner_out: str) -> dict:
    return json.loads(runner_out)


def write_robot(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


# --------------------------------------------------------------- rc matrix
def test_rc_matrix_protected_before_existence_and_input_laws(tmp_path):
    # rc 3: protected prefix is refused BEFORE any existence check — the
    # nonexistent path must still be a 3, not a 2.
    r = run(["--root", "/home/jonathon/ZWork/definitely-not-here"])
    assert r.returncode == 3, r.stderr
    r = run(["--files", "/home/jonathon/Probate/x/robots.txt"])
    assert r.returncode == 3, r.stderr
    # rc 2: no input, non-dir root, zero files, bad limit, missing file.
    assert run([]).returncode == 2
    assert run(["--root", tmp_path / "nope"]).returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run(["--root", empty]).returncode == 2
    good = write_robot(tmp_path / "r" / "robots.txt",
                       "User-agent: *\nDisallow: /private/\n")
    assert run(["--files", good, "--byte-limit", "0"]).returncode == 2
    assert run(["--files", tmp_path / "ghost-robots.txt"]).returncode == 2
    assert run(["--files", good]).returncode == 0


# ------------------------------------------------------- RFC 9309 grouping
def test_group_model_matches_rfc9309(tmp_path):
    # consecutive User-agent lines accumulate ONE group; a User-agent after
    # rule lines STARTS a new group; comments stripped at line start and
    # after content; directive field case-insensitive; blank lines ignored.
    body = """# leading comment
User-agent: Googlebot
User-agent: Bingbot   # second agent, same group
Disallow: /Private/
Allow: /private/public.js
User-agent: *
   # indented comment only
Disallow: /tmp/
UNKNOWN-DIRECTIVE: whatever
not-a-directive-line
"""
    f = write_robot(tmp_path / "robots.txt", body)
    r = run(["--files", f, "--json-out", tmp_path / "o.json", "--quiet"])
    assert r.returncode == 0, r.stderr
    d = doc((tmp_path / "o.json").read_text())
    # 2 groups (Googlebot+Bingbot merged, then '*'), 3 rules counted
    # (unknown directive ignored, non-'/'-less line skipped), 0 findings:
    # the case-insensitive /Private/ vs /private/public.js pair are NOT
    # prefix-comparable as literals, so D2 must NOT fire.
    assert d["group_count"] == 2, d
    assert d["rule_count"] == 3, d
    assert d["findings"] == [], d["findings"]


# ------------------------------------------------------------------ D4
def test_d4_non_slash_pattern_is_error(tmp_path):
    f = write_robot(tmp_path / "robots.txt",
                    "User-agent: *\nDisallow: secret/docs\nAllow: images/x\n")
    r = run(["--files", f, "--json-out", tmp_path / "o.json", "--quiet"])
    assert r.returncode == 1
    d = doc((tmp_path / "o.json").read_text())
    d4 = [x for x in d["findings"] if x["law"] == "D4"]
    assert len(d4) == 2 and all(x["severity"] == "ERROR" for x in d4)
    assert sorted(x["line"] for x in d4) == [2, 3]


# ------------------------------------------------------------------ D3
def test_d3_conflicting_duplicate_voids_disallow(tmp_path):
    f = write_robot(
        tmp_path / "robots.txt",
        "User-agent: *\nDisallow: /internal/\nAllow: /internal/\n")
    r = run(["--files", f, "--json-out", tmp_path / "o.json", "--quiet"])
    assert r.returncode == 1
    d = doc((tmp_path / "o.json").read_text())
    d3 = [x for x in d["findings"] if x["law"] == "D3"]
    assert len(d3) == 1 and d3[0]["severity"] == "ERROR"
    assert "/internal/" in d3[0]["detail"]
    assert d3[0]["line"] == 2  # first occurrence anchors the finding
    # different groups must NOT collide
    f2 = write_robot(tmp_path / "b/robots.txt",
                     "User-agent: a\nDisallow: /x/\n\nUser-agent: b\n"
                     "Allow: /x/\n")
    r2 = run(["--files", f2, "--json-out", tmp_path / "b.json", "--quiet"])
    assert r2.returncode == 0, r2.stderr


# ------------------------------------------------------------------ D2
def test_d2_subsumption_only_for_literal_patterns(tmp_path):
    dead = write_robot(tmp_path / "a/robots.txt",
                       "User-agent: *\nDisallow: /\nDisallow: /private/\n")
    r = run(["--files", dead, "--json-out", tmp_path / "a.json", "--quiet"])
    assert r.returncode == 0                       # advisory only
    d = doc((tmp_path / "a.json").read_text())
    assert [x["law"] for x in d["findings"]] == ["D2"]
    assert d["findings"][0]["line"] == 3           # the longer rule is dead
    # wildcard / anchored patterns are NEVER judged: RFC 9309 longest-match
    # makes '*.pdf$' vs '/' a genuine override, so flagging it = false pos.
    safe = write_robot(tmp_path / "b/robots.txt",
                       "User-agent: *\nDisallow: /\n"
                       "Allow: /*.pdf$\nDisallow: /a*b\n")
    rb = run(["--files", safe, "--json-out", tmp_path / "b.json", "--quiet"])
    assert rb.returncode == 0, rb.stderr
    db = doc((tmp_path / "b.json").read_text())
    assert [x["law"] for x in db["findings"]] == [], db["findings"]
    # strict flips the D2 file to rc 1; the clean file stays 0
    assert run(["--files", dead, "--strict-advisories", "--quiet"]).returncode == 1
    assert run(["--files", safe, "--strict-advisories", "--quiet"]).returncode == 0


# ------------------------------------------------------------- D1 and G1
def test_d1_duplicate_and_g1_non_printable_are_advisories(tmp_path):
    f = write_robot(tmp_path / "robots.txt",
                    "User-agent: *\nDisallow: /dup/\nDisallow: /dup/\n"
                    "Allow: /ok/\nDisallow: /tabbed/\t\n")
    r = run(["--files", f, "--json-out", tmp_path / "o.json", "--quiet"])
    assert r.returncode == 0
    d = doc((tmp_path / "o.json").read_text())
    laws = [x["law"] for x in d["findings"]]
    assert "D1" in laws and all(x["severity"] == "ADVISORY"
                                for x in d["findings"])
    assert d["law_counts"]["D1"] == 1
    # a tab inside the pattern value trips G1 (the trailing tab is stripped
    # by the RFC whitespace rule, so it must NOT count)
    f2 = write_robot(tmp_path / "g/robots.txt",
                     "User-agent: *\nDisallow: /a b/c\n")
    assert run(["--files", f2, "--json-out", tmp_path / "g.json",
                "--quiet"]).returncode == 0
    d2 = doc((tmp_path / "g.json").read_text())
    assert [x["law"] for x in d2["findings"]] == []  # space is printable
    f3 = write_robot(tmp_path / "h/robots.txt",
                     "User-agent: *\nDisallow: /caf\xe9/\n")
    run(["--files", f3, "--json-out", tmp_path / "h.json", "--quiet"])
    d3 = doc((tmp_path / "h.json").read_text())
    assert [x["law"] for x in d3["findings"]] == ["G1"]


# ------------------------------------------------------------ L1 / L2
def test_l1_ceiling_and_l2_cut_directives(tmp_path):
    body = ("User-agent: *\nDisallow: /keep/\n"
            + "Sitemap: https://e.com/s%d.xml\n" % 1
            + "Disallow: /deep/\n")
    f = write_robot(tmp_path / "robots.txt", body)
    total = len(body.encode())
    r = run(["--files", f, "--byte-limit", "40", "--json-out",
             tmp_path / "o.json", "--quiet"])
    assert r.returncode == 1
    d = doc((tmp_path / "o.json").read_text())
    assert d["error_count"] == 2
    assert [x["law"] for x in d["findings"]] == ["L1", "L2"]
    assert str(total) in d["findings"][0]["detail"]
    # byte-limit above the file size -> both silent
    r2 = run(["--files", f, "--byte-limit", str(total), "--json-out",
              tmp_path / "n.json", "--quiet"])
    assert r2.returncode == 0
    assert doc((tmp_path / "n.json").read_text())["law_counts"]["L1"] == 0


# --------------------------------------------------------------- C1 drift
def test_c1_cross_file_drift_and_identical_clean(tmp_path):
    canon = write_robot(tmp_path / "site/robots.txt",
                        "User-agent: *\nDisallow: /private/\n")
    sib = write_robot(tmp_path / "run/robots.txt",
                      "User-agent: *\nDisallow: /private/\n"
                      "Disallow: /admin\n")
    r = run(["--files", canon, sib, "--json-out", tmp_path / "o.json",
             "--quiet"])
    assert r.returncode == 0
    d = doc((tmp_path / "o.json").read_text())
    assert d["canonical_file"].endswith("site/robots.txt"), d["canonical_file"]
    c1 = [x for x in d["findings"] if x["law"] == "C1"]
    assert len(c1) == 1 and "/admin" in c1[0]["detail"]
    # identical files -> zero C1
    sib2 = write_robot(tmp_path / "run2/robots.txt",
                       "User-agent: *\nDisallow: /private/\n")
    r2 = run(["--files", canon, sib2, "--json-out", tmp_path / "n.json",
              "--quiet"])
    assert r2.returncode == 0
    assert doc((tmp_path / "n.json").read_text())["law_counts"]["C1"] == 0


# --------------------------------------------------------- deliberate skips
def test_design_skips_do_not_produce_findings(tmp_path):
    # orphan rule before first User-agent -> T7 owner (crawl_traps);
    # empty Disallow -> A2 owner; all-allow policy -> legitimate choice.
    orphan = write_robot(tmp_path / "a/robots.txt",
                         "Disallow: /before/\nUser-agent: *\n"
                         "Disallow: /private/\n")
    assert run(["--files", orphan, "--quiet"]).returncode == 0
    empty = write_robot(tmp_path / "b/robots.txt",
                        "User-agent: *\nDisallow: \n")
    assert run(["--files", empty, "--quiet"]).returncode == 0
    allo = write_robot(tmp_path / "c/robots.txt",
                       "User-agent: *\nAllow: /\n")
    assert run(["--files", allo, "--quiet"]).returncode == 0


# ------------------------------------------- committed fixtures + live census
def test_committed_trap_fixture_and_repo_census(tmp_path):
    trap = REPO / "tools" / "robots_crawl_trap_examples" / "trap.txt"
    out = tmp_path / "trap.json"
    r = run(["--files", trap, "--json-out", out, "--quiet"])
    assert r.returncode == 0
    d = doc(out.read_text())
    # the one structural dead rule in the fixture: /private/sitemap.xml
    # under Disallow: / in the same '*' group
    assert [x["law"] for x in d["findings"]] == ["D2"], d["findings"]

    live = tmp_path / "live.json"
    r2 = run(["--root", REPO, "--json-out", live, "--quiet"])
    assert r2.returncode == 0, r2.stderr
    d2 = doc(live.read_text())
    assert d2["group_count"] == 10 and d2["rule_count"] == 11, d2
    assert d2["advisory_count"] == 1 and d2["byte_limit"] == 512000
    assert d2["file_count"] == 2          # site/robots.txt + runs/…/robots.txt
    assert d2["error_count"] == 0         # deployed policy is sound
    assert d2["law_counts"]["C1"] == 1    # /admin only in the run copy
    md = tmp_path / "live.md"
    run(["--root", REPO, "--md-out", md, "--quiet"])
    run(["--root", REPO, "--md-out", tmp_path / "live2.md", "--quiet"])
    a = hashlib.md5(md.read_bytes()).hexdigest()
    b = hashlib.md5((tmp_path / "live2.md").read_bytes()).hexdigest()
    assert a == b and "robots directive lint" in md.read_text()
    j1 = tmp_path / "d1.json"
    j2 = tmp_path / "d2.json"
    run(["--root", REPO, "--json-out", j1, "--quiet"])
    run(["--root", REPO, "--json-out", j2, "--quiet"])
    assert json.dumps(json.loads(j1.read_text()), sort_keys=True) \
        == json.dumps(json.loads(j2.read_text()), sort_keys=True)
