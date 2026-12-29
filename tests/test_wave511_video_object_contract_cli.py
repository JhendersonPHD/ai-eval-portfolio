"""W511 unit tests for video_object_contract_cli.py (offline, tmp_path only)."""
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "video_object_contract_cli.py"
sys.path.insert(0, str(CLI.parent))

BASE = {"@type": "VideoObject", "name": "Demo", "description": "d",
        "thumbnailUrl": "https://e.com/a.jpg",
        "uploadDate": "2026-01-02T03:04:05+00:00",
        "duration": "PT30S",
        "contentUrl": "https://e.com/media/v.mp4"}


def page(tmp: Path, node, fname="p.html", extra_top=None):
    doc = {"@context": "https://schema.org", **node}
    if extra_top is not None:
        doc = extra_top
    html = ("<!doctype html><html><head><script type='application/ld+json'>"
            + json.dumps(doc) + "</script></head><body>x</body></html>")
    p = tmp / fname
    p.write_text(html, encoding="utf-8")
    return p


def run(args, expect_rc=None):
    flat = []
    for a in args:
        flat.extend(str(x) for x in a) if isinstance(a, (list, tuple)) \
            else flat.append(str(a))
    r = subprocess.run([sys.executable, str(CLI)] + flat,
                       capture_output=True, text=True)
    if expect_rc is not None:
        assert r.returncode == expect_rc, (r.returncode, r.stderr[:400])
    return r


def findings(rep, law):
    return [f for f in rep["findings"] if f["law"].startswith(law)]


def lint_one(tmp, node, name):
    p = page(tmp, node, name)
    out = tmp / (name + ".json")
    run(["--files", str(p), "--quiet", "--json-out", str(out)])
    return json.loads(out.read_text())


# --------------------------------------------------------------- U1 / U3
def test_u1_contenturl_names_a_page(tmp_path):
    for i, cu in enumerate(("https://e.com/watch.html", "https://e.com/dir/",
                            "https://e.com/a.php", "https://e.com/index.htm")):
        page(tmp_path, {**BASE, "contentUrl": cu}, f"u{i}.html")
    out = tmp_path / "o.json"
    r = run(["--root", str(tmp_path), "--quiet", "--json-out", str(out)], 1)
    rep = json.loads(out.read_text())
    u1 = findings(rep, "U1")
    assert len(u1) == 4
    assert all(f["severity"] == "ERROR" for f in u1)
    # array contentUrl also lands on U1
    rep2 = lint_one(tmp_path, {**BASE, "contentUrl": ["https://e.com/v.mp4"]},
                    "arr.html")
    assert len(findings(rep2, "U1")) == 1
    # unknown container = advisory U3 only, never U1
    rep3 = lint_one(tmp_path, {**BASE, "contentUrl": "https://e.com/v.xyz"},
                    "xyz.html")
    assert not findings(rep3, "U1")
    assert len(findings(rep3, "U3")) == 1
    # known non-mp4 container (mkv) is clean
    rep4 = lint_one(tmp_path, {**BASE, "contentUrl": "https://e.com/v.mkv"},
                    "mkv.html")
    assert not findings(rep4, "U1") and not findings(rep4, "U3")
    assert r.returncode == 1


# --------------------------------------------------------------- U2
def test_u2_embed_page_advisory_player_clean(tmp_path):
    p1 = page(tmp_path, {**BASE, "embedUrl": "https://e.com/page.html#hero"},
              "bad.html")
    p2 = page(tmp_path, {**BASE, "embedUrl": "https://e.com/embed/123"},
              "good.html")
    out = tmp_path / "o.json"
    r = run(["--files", str(tmp_path / "bad.html"), str(tmp_path / "good.html"),
             "--quiet", "--json-out", str(out)])
    rep = json.loads(out.read_text())
    assert r.returncode == 0  # advisory-only
    u2 = findings(rep, "U2")
    assert len(u2) == 1 and u2[0]["file"] == str(p1)
    assert not [f for f in rep["findings"] if f["file"] == str(p2)
                and f["law"].startswith("U")]


# --------------------------------------------------------------- C1 / C2
def test_c1_interaction_statistic_matrix(tmp_path):
    cases = {  # payload fragment -> expected law (pages are .html)
        "c_list_str.html": (["notadict"], "C1"),
        "c_badtype.html": ({"@type": "Counter", "interactionType": "WatchAction",
                            "userInteractionCount": 5}, "C1"),
        "c_badaction.html": ({"@type": "InteractionCounter",
                              "interactionType": {"@type": "EatAction"},
                              "userInteractionCount": 5}, "C1"),
        "c_nocount.html": ({"@type": "InteractionCounter",
                            "interactionType": "WatchAction"}, "C1"),
        "c_bool.html": ({"@type": "InteractionCounter",
                         "interactionType": "WatchAction",
                         "userInteractionCount": True}, "C1"),
        "c_frac.html": ({"@type": "InteractionCounter",
                         "interactionType": "WatchAction",
                         "userInteractionCount": 1.5}, "C1"),
        "c_neg.html": ({"@type": "InteractionCounter",
                        "interactionType": "WatchAction",
                        "userInteractionCount": -3}, "C1"),
        "c_text.html": ({"@type": "InteractionCounter",
                         "interactionType": "WatchAction",
                         "userInteractionCount": "1.2k"}, "C1"),
        "c_str.html": ({"@type": "InteractionCounter",
                        "interactionType": "WatchAction",
                        "userInteractionCount": "5647018"}, "C2"),
        "c_ok.html": ({"@type": "InteractionCounter",
                       "interactionType": {"@type": "WatchAction"},
                       "userInteractionCount": 5647018}, None),
    }
    for name, (stat, _law) in cases.items():
        page(tmp_path, {**BASE, "interactionStatistic": stat}, name)
    out = tmp_path / "o.json"
    run(["--root", str(tmp_path), "--quiet", "--json-out", str(out)], 1)
    rep = json.loads(out.read_text())
    byfile = {}
    for f in rep["findings"]:
        byfile.setdefault(Path(f["file"]).name, []).append(f["law"])
    for name, (_, law) in cases.items():
        hits = [x for x in byfile.get(name, []) if x.startswith(("C1", "C2"))]
        if law is None:
            assert not hits, hits
        elif law == "C2":
            assert hits == ["C2 count_is_a_string"], hits
        else:
            assert any(x.startswith("C1") for x in hits), (name, hits)


# --------------------------------------------------------------- E1 / E2
def test_e1_e2_expiry(tmp_path):
    page(tmp_path, {**BASE, "expiresDate": "2025-12-31T00:00:00+00:00"},
         "e1.html")     # before upload 2026-01-02
    page(tmp_path, {**BASE, "expires": "2026-01-02"}, "e1b.html")  # equal day
    page(tmp_path, {**BASE, "expiresDate": "sometime next year"}, "e2.html")
    page(tmp_path, {**BASE, "expiresDate": "2027-01-02T00:00:00+00:00"},
         "clean.html")
    out = tmp_path / "o.json"
    run(["--files", str(tmp_path / "e1.html"), str(tmp_path / "e1b.html"),
         str(tmp_path / "e2.html"), str(tmp_path / "clean.html"),
         "--quiet", "--json-out", str(out)], 1)
    rep = json.loads(out.read_text())
    assert len(findings(rep, "E1")) == 2
    assert len(findings(rep, "E2")) == 1
    assert not [f for f in rep["findings"] if f["file"].endswith("clean.html")
                and f["law"].startswith("E")]


# --------------------------------------------------------------- F1
def test_f1_encoding_format_contradiction(tmp_path):
    page(tmp_path, {**BASE, "contentUrl": "https://e.com/v.webm",
                    "encodingFormat": "video/mp4"}, "bad.html")
    page(tmp_path, {**BASE, "encodingFormat": "video/mp4"}, "good.html")
    page(tmp_path, {**BASE, "encodingFormat": "mp4"}, "alt.html")
    page(tmp_path, {**BASE, "encodingFormat": "video/mp4",
                    "contentUrl": "https://e.com/playlist/"}, "noext.html")
    out = tmp_path / "o.json"
    r = run(["--files", str(tmp_path / "bad.html"), str(tmp_path / "good.html"),
             str(tmp_path / "alt.html"), str(tmp_path / "noext.html"),
             "--quiet", "--json-out", str(out)], 1)
    rep = json.loads(out.read_text())
    f1 = findings(rep, "F1")
    assert len(f1) == 1 and f1[0]["file"].endswith("bad.html")
    assert not [f for f in rep["findings"] if f["file"].endswith("noext.html")
                and f["law"].startswith("F1")]
    assert r.returncode == 1


# --------------------------------------------------------------- D1
def test_d1_upload_future_only_with_as_of(tmp_path):
    page(tmp_path, {**BASE, "uploadDate": "2031-01-01T00:00:00+00:00"}, "f.html")
    out = tmp_path / "o.json"
    r0 = run(["--files", str(tmp_path / "f.html"), "--quiet",
              "--json-out", str(out)], 0)  # law OFF without --as-of: clock-free
    assert not findings(json.loads(out.read_text()), "D1")
    r1 = run(["--files", str(tmp_path / "f.html"), "--quiet",
              "--as-of", "2026-12-29", "--json-out", str(out)], 1)
    assert len(findings(json.loads(out.read_text()), "D1")) == 1
    # equal date is not future
    page(tmp_path, {**BASE, "uploadDate": "2026-12-29T23:00:00+00:00"}, "eq.html")
    run(["--files", str(tmp_path / "eq.html"), "--quiet",
         "--as-of", "2026-12-29", "--json-out", str(out)], 0)
    assert r0.returncode == 0 and r1.returncode == 1


# --------------------------------------------------------------- T1 / M1
def test_t1_thumbnails_and_m1_markup(tmp_path):
    page(tmp_path, BASE, "single.html")           # str thumb -> T1
    page(tmp_path, {**BASE, "thumbnailUrl": ["https://e.com/1x1.jpg"]},
         "one.html")                               # 1-elem array -> T1
    page(tmp_path, {**BASE, "thumbnailUrl": ["https://e.com/1x1.jpg",
                                             "https://e.com/16x9.jpg"]},
         "multi.html")                             # >=2 -> clean
    page(tmp_path, {**BASE, "description": "see <p>the demo</p> here"},
         "tag.html")                               # M1 tag
    page(tmp_path, {**BASE, "name": "Q&amp;A more"}, "ent.html")  # M1 entity
    out = tmp_path / "o.json"
    run(["--root", str(tmp_path), "--quiet", "--json-out", str(out)], 0)
    rep = json.loads(out.read_text())
    t1 = {Path(f["file"]).name for f in findings(rep, "T1")}
    assert t1 == {"single.html", "one.html", "tag.html", "ent.html"}
    m1 = {Path(f["file"]).name for f in findings(rep, "M1")}
    assert m1 == {"tag.html", "ent.html"}
    assert rep["error_count"] == 0 and rep["exit_code"] == 0


# --------------------------------------------------------------- rc matrix
def test_rc_matrix_and_guards(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    page(tmp_path, BASE, "adv.html")   # T1 only
    assert run(["--root", str(tmp_path / "nope")], 2).returncode == 2
    run(["--root", str(empty)], 2)
    run([], 2)
    run(["--files", str(tmp_path / "x.html"), "--as-of", "nope"], 2)
    # protected prefix BEFORE existence check; nested --files group too
    run(["--root", "/home/jonathon/ZWork/site/ghost.html"], 3)
    run(["--files", "/home/jonathon/ZWork/ghost.html"], 3)
    run(["--root", str(tmp_path), "--files",
         ["/home/jonathon/Probate/ghost.html", str(tmp_path / "adv.html")]], 3)
    run(["--root", str(tmp_path), "--json-out",
         "/home/jonathon/ZWork/out.json"], 3)
    run(["--root", str(tmp_path), "--md-out",
         "koopa:/mnt/backup/out.md"], 3)
    # strict-advisories flips 0 -> 1
    run(["--files", str(tmp_path / "adv.html"), "--quiet"], 0)
    run(["--files", str(tmp_path / "adv.html"), "--quiet",
         "--strict-advisories"], 1)


# --------------------------------------------------------------- determinism
def test_determinism_and_incumbent_skips(tmp_path):
    page(tmp_path, {}, "a.html",
         extra_top=[{"@context": "https://schema.org", **BASE,
                     "embedUrl": "https://e.com/x.html#y"},
                    {"@context": "https://schema.org",
                     "@type": "WebPage", "name": "not a video"}])
    (tmp_path / "broken.html").write_text(
        "<html><head><script type='application/ld+json'>{oops</script>"
        "<script type='application/ld+json'>"
        + json.dumps({"@context": "s", **BASE}) + "</script></head></html>",
        encoding="utf-8")
    o1, o2 = tmp_path / "o1.json", tmp_path / "o2.json"
    run(["--root", str(tmp_path), "--quiet", "--json-out", str(o1)])
    run(["--root", str(tmp_path), "--quiet", "--json-out", str(o2)])
    assert o1.read_bytes() == o2.read_bytes()
    rep = json.loads(o1.read_text())
    assert rep["block_count"] == 3 and rep["unparseable_blocks"] == 1
    assert rep["node_count"] == 2
    assert rep["census"]["embedUrl"] == 1
    # W343-owned skips: relative urls, missing required fields => no findings
    sk = tmp_path / "skips"
    sk.mkdir()
    page(sk, {"@type": "VideoObject", "contentUrl": "/v.mp4",
              "name": "Demo", "description": "d",
              "thumbnailUrl": "a.jpg", "uploadDate": "2026-01-02T03:04:05+00:00",
              "duration": "PT30S"}, "s1.html")
    page(sk, {**BASE, "name": "Demo", "description": "d"}, "s2.html")
    out = sk / "o.json"
    r = run(["--root", str(sk), "--quiet", "--json-out", str(out)], 0)
    rep2 = json.loads(out.read_text())
    assert rep2["error_count"] == 0
    assert not any(f["law"].startswith("V") for f in rep2["findings"])
    assert r.returncode == 0


# --------------------------------------------------------------- graph walk
def test_graph_array_nested_walk(tmp_path):
    doc = {"@context": "https://schema.org", "@graph": [
        {"@type": "ItemPage", "mainEntity": [
            {"@type": ["VideoObject"], **BASE,
             "contentUrl": "https://e.com/deep.html"}]},
        {"@type": "VideoObject", **BASE, "name": "Top"}]}
    (tmp_path / "g.html").write_text(
        "<html><head><script type='application/ld+json'>"
        + json.dumps(doc) + "</script></head></html>", encoding="utf-8")
    out = tmp_path / "o.json"
    run(["--root", str(tmp_path), "--quiet", "--json-out", str(out)], 1)
    rep = json.loads(out.read_text())
    assert rep["node_count"] == 2
    u1 = findings(rep, "U1")
    assert len(u1) == 1 and u1[0]["path"] == "@graph[0].mainEntity[0]"
