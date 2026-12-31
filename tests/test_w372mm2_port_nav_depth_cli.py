"""W372 mm2 — port_nav_depth_cli.py targeted tests (offline, stdlib, no clock/RNG).

Six tests: full law coverage + ordering, clean pass / advisory-only strict flip /
byte determinism, input-law matrix, boundary rc-3 refusals (name never echoed),
pure-function probes (path identity, edit distance, series exclusion, cycle
suppression), and click-depth knob sensitivity proving DE1 is a flag while DE2 is
the ceiling.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import port_nav_depth_cli as pnd  # noqa: E402

CLI = ROOT / "scripts" / "port_nav_depth_cli.py"
EXAMPLE = ROOT / "scripts" / "port_nav_depth_example.json"

ALL_LAWS = list(pnd.LAW_ORDER)


def manifest(pages, roots=None, inventory=None, nav_root="t"):
    doc = {"schema": pnd.SCHEMA, "nav_root": nav_root,
           "roots": roots if roots is not None else ["index.html"],
           "pages": pages}
    if inventory is not None:
        doc["inventory"] = inventory
    return doc


def pages_of(edges_by_page):
    out = []
    for path, kids in edges_by_page.items():
        out.append({"path": path, "title": path, "children": kids})
    return out


def run(tmp_path, doc, extra=()):
    src = tmp_path / "map.json"
    if isinstance(doc, str):
        src.write_text(doc, encoding="utf-8")
    else:
        src.write_text(json.dumps(doc, indent=1, sort_keys=True), encoding="utf-8")
    out = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--file", str(src), "--json-out", str(out),
         *extra],
        capture_output=True, text=True)
    data = json.loads(out.read_text()) if out.exists() else None
    return proc, data


def test_all_fifteen_laws_fire_on_example(tmp_path):
    out_json = tmp_path / "report.json"
    out_md = tmp_path / "report.md"
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(EXAMPLE),
                           "--json-out", str(out_json), "--md-out", str(out_md)],
                          capture_output=True, text=True)
    assert proc.returncode == 1, proc.stderr
    rep = json.loads(out_json.read_text())
    md = out_md.read_text()

    # every declared law is exercised by the shipped fixture
    assert set(ALL_LAWS) == set(rep["by_law"]), rep["by_law"].keys()
    missing = [law for law in ALL_LAWS if rep["by_law"][law] == 0]
    assert not missing, f"fixture does not exercise {missing}"

    # severity table matches the findings the tool emitted
    for f in rep["findings"]:
        assert f["severity"] == pnd.LAW_SEVERITY[f["law"]], f
    assert rep["counts"]["errors"] == sum(
        n for law, n in rep["by_law"].items()
        if pnd.LAW_SEVERITY[law] == "error")
    assert rep["counts"]["advisories"] == sum(
        n for law, n in rep["by_law"].items()
        if pnd.LAW_SEVERITY[law] == "advisory")

    # findings are sorted law-major by LAW_ORDER, then doc, then message
    rank = [(ALL_LAWS.index(f["law"]), f["doc"], f["message"])
            for f in rep["findings"]]
    assert rank == sorted(rank)

    # the Markdown render lists each firing law and never invents one
    for law in ALL_LAWS:
        if rep["by_law"][law]:
            assert f"## {law} — {pnd.LAW_TEXT[law]}" in md
        assert (f"| {law} {pnd.LAW_TEXT[law]}" in md) == bool(rep["by_law"][law])

    # O1 vs R1 precedence: a page with no parent is an orphan only; a page whose
    # parent is itself unreachable is R1 and never counted as O1
    orphans = {f["doc"] for f in rep["findings"] if f["law"] == "O1"}
    unreach = {f["doc"] for f in rep["findings"] if f["law"] == "R1"}
    assert not (orphans & unreach), (orphans, unreach)
    assert rep["census"]["orphan_pages"] == len(orphans)
    assert rep["census"]["unreachable_pages"] == len(unreach)


def test_clean_pass_advisory_flip_and_determinism(tmp_path):
    clean = manifest(pages_of({
        "index.html": [{"path": "work.html", "label": "Work"},
                       {"path": "lab.html", "label": "Lab"}],
        "work.html": [], "lab.html": []}))
    proc, rep = run(tmp_path, clean)
    assert proc.returncode == 0, proc.stderr
    assert rep["counts"]["errors"] == 0
    assert rep["counts"]["advisories"] == 0
    assert rep["census"]["max_click_depth"] == 1
    assert rep["census"]["labelled_edges"] == rep["counts"]["edges"]

    # advisory-only: one verbose label + a page past three clicks but inside the
    # hard ceiling -> rc 0 normally, rc 1 under --strict-advisories
    chain = {"index.html": [{"path": "a.html", "label": "Alpha"}]}
    chain["a.html"] = [{"path": "b.html", "label": "Beta"}]
    chain["b.html"] = [{"path": "c.html", "label": "Gamma"}]
    chain["c.html"] = [{"path": "d.html", "label": "Delta"}]
    chain["d.html"] = []
    adv = manifest(pages_of(chain))
    proc, rep = run(tmp_path, adv)
    assert proc.returncode == 0, proc.stderr
    assert rep["counts"]["errors"] == 0 and rep["counts"]["advisories"] > 0
    assert rep["by_law"]["DE1"] == 1 and rep["by_law"]["DE2"] == 0
    proc, _ = run(tmp_path, adv, extra=("--strict-advisories",))
    assert proc.returncode == 1, proc.stderr

    # byte determinism over the real fixture, twice
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    for out in (a, b):
        done = subprocess.run([sys.executable, str(CLI), "--file", str(EXAMPLE),
                               "--json-out", str(out)], text=True)
        assert done.returncode == 1, done.stderr
    assert a.read_bytes() == b.read_bytes()


def test_input_laws_reject_bad_manifests(tmp_path):
    bad = [
        ("no pages at all", manifest([])),
        ("pages not a list", json.dumps({"schema": pnd.SCHEMA, "pages": 3})),
        ("root not a string list", manifest(
            pages_of({"index.html": []}), roots=5)),
        ("declared root is not a page", manifest(
            pages_of({"index.html": []}), roots=["missing.html"])),
        ("page without a path", json.dumps(
            manifest([{"title": "x"}], roots=[]))),
        ("duplicate page path", manifest(
            pages_of({"index.html": []}) + [{"path": "index.html"}], roots=[])),
        ("child neither string nor object", manifest(
            pages_of({"index.html": [7]}))),
        ("child with no usable path", manifest(
            pages_of({"index.html": [{"label": "Work"}]}))),
        ("non-string label", manifest(
            pages_of({"index.html": [{"path": "a.html", "label": 3}]}))),
        ("inventory not a list", json.dumps(
            {"schema": pnd.SCHEMA, "roots": ["index.html"], "pages": pages_of(
                {"index.html": []}), "inventory": "a.html"})),
        ("malformed JSON", "{not json"),
    ]
    for why, doc in bad:
        proc, rep = run(tmp_path, doc)
        assert proc.returncode == 2, (why, proc.stderr, rep)
        assert "input:" in proc.stderr, (why, proc.stderr)

    # knob validation
    good = manifest(pages_of({"index.html": [], "a.html": []},
                             ) )
    for args in (("--max-depth", "0"), ("--hard-max-depth", "0"),
                 ("--max-fanout", "0"), ("--chain-min", "0"),
                 ("--max-label-chars", "0"), ("--hard-max-depth", "2")):
        proc, _ = run(tmp_path, good, extra=(args[0], args[1]))
        assert proc.returncode == 2, (args, proc.stderr)
        assert "input:" in proc.stderr, (args, proc.stderr)

    # a missing file is an input refusal, not a crash
    proc = subprocess.run([sys.executable, str(CLI), "--file",
                           str(tmp_path / "nope.json")],
                          capture_output=True, text=True)
    assert proc.returncode == 2 and "input:" in proc.stderr


def test_boundary_refusals(tmp_path):
    # a protected tree in --file: refused, and the name is never echoed
    prot = tmp_path / "ZWork" / "map.json"
    prot.parent.mkdir(parents=True)
    prot.write_text(json.dumps(manifest(pages_of({"index.html": []}))),
                    encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--file", str(prot)],
                          capture_output=True, text=True)
    assert proc.returncode == 3, proc.stderr
    assert "protected" in proc.stderr and "ZWork" not in proc.stderr

    # an RFC1918 quad inside scanned content: refused, quad not echoed
    leak = manifest(pages_of({"index.html": [
        {"path": "a.html", "label": "host 192.168.1.20"}]}), nav_root="x")
    proc, _ = run(tmp_path, leak)
    assert proc.returncode == 3, proc.stderr
    assert "RFC1918" in proc.stderr and "192.168.1.20" not in proc.stderr

    # banned explicit vocabulary: refused, only [redacted] is printed
    proc, _ = run(tmp_path, manifest(pages_of({"index.html": [
        {"path": "a.html", "label": "nsfw"}]})))
    assert proc.returncode == 3, proc.stderr
    assert "[redacted]" in proc.stderr and "nsfw" not in proc.stderr.lower()

    # a longer word sharing the prefix is NOT the banned token
    proc, rep = run(tmp_path, manifest(pages_of({"index.html": [
        {"path": "a.html", "label": "Nsfwguard"}]})))
    assert proc.returncode != 3, proc.stderr
    assert rep is not None

    # LAN guard: full dotted quads only, ranges per RFC 1918 (10/8, 172.16/12,
    # 192.168/16). ISO dates and version pairs must stay clean or every real
    # site map is unscannable.
    hit = pnd.LAN.search
    assert not hit("published on 2022-10-05") and not hit("v3 10.20 release")
    assert not hit("172.32.1.1") and not hit("id 9192.168.1.20x")
    assert hit("host 192.168.1.20 nav") and hit("http://10.0.0.1:8080")
    assert hit("node 172.16.5.7") and hit("172.31.255.1")


def test_pure_function_probes(tmp_path):
    # node identity: case, ./ , duplicate slashes, query + fragment, index fold
    np = pnd.norm_path
    assert np("./A//B.html?case=24#top") == "a/b.html"
    assert np("Index.html") == "/" and np("docs/index.html") == "docs"
    assert np("docs/index") == "docs" and np("a/b/") == "a/b"
    assert np("") == "/" and np(None) is None
    assert np("Playground.html?case=cs24") == "playground.html" == np(
        "playground.html")

    # label identity + bounded edit distance
    assert pnd.norm_label("  OSS-Tools! ") == "oss tools"
    assert pnd.edit_le_two("video", "videos")
    assert not pnd.edit_le_two("work", "lab")
    assert not pnd.edit_le_two("abcdefgh", "ab")

    # a cycle is reported as C1 and never graded on depth: DE1/DE2 need a BFS
    # number that a loop makes meaningless
    loop = manifest(pages_of({
        "index.html": [{"path": "a.html", "label": "Alpha"}],
        "a.html": [{"path": "b.html", "label": "Beta"}],
        "b.html": [{"path": "a.html", "label": "Back"}]}))
    proc, rep = run(tmp_path, loop)
    assert proc.returncode == 1, proc.stderr
    assert rep["by_law"]["C1"] == 2
    assert {f["doc"] for f in rep["findings"] if f["law"] == "C1"} == {"a.html", "b.html"}
    depth_graded = {f["doc"] for f in rep["findings"] if f["law"] in ("DE1", "DE2")}
    assert not (depth_graded & {"a.html", "b.html"})

    # a deliberate numeric series is not label confusability
    series = manifest(pages_of({"index.html": [
        {"path": "e1.html", "label": "Episode 1"},
        {"path": "e2.html", "label": "Episode 2"}],
        "e1.html": [], "e2.html": []}))
    proc, rep = run(tmp_path, series)
    assert rep["by_law"]["D3"] == 0, rep["findings"]

    # ... but a one-word sibling pair is
    twins = manifest(pages_of({"index.html": [
        {"path": "lab.html", "label": "Lab"},
        {"path": "labs.html", "label": "Labs"}],
        "lab.html": [], "labs.html": []}))
    proc, rep = run(tmp_path, twins)
    assert rep["by_law"]["D3"] == 1, rep["findings"]

    # inventory grading only happens when inventory is declared
    proc, rep = run(tmp_path, manifest(pages_of({"index.html": []}),
                                     inventory=["gone.html"]))
    assert rep["by_law"]["P1"] == 1
    proc, rep = run(tmp_path, manifest(pages_of({"index.html": []})))
    assert rep["by_law"]["P1"] == 0 and rep["counts"]["errors"] == 0


def test_depth_knobs_separate_flag_from_ceiling(tmp_path):
    # a 5-deep linear tree: depth 4 and 5 are past the 3-click flag, depth 5 is
    # also past a tightened hard ceiling — same input, different knob, different
    # exit code, which is what proves DE1 is advisory and DE2 is the error.
    tree = {"index.html": [{"path": "p1.html", "label": "One"}]}
    for i in range(1, 6):
        tree[f"p{i}.html"] = ([{"path": f"p{i + 1}.html", "label": f"Level {i + 1}"}]
                              if i < 5 else [])
    doc = manifest(pages_of(tree))

    proc, rep = run(tmp_path, doc)
    assert proc.returncode == 0, proc.stderr          # flags only
    assert rep["by_law"]["DE1"] == 2 and rep["by_law"]["DE2"] == 0
    assert rep["census"]["max_click_depth"] == 5

    proc, rep = run(tmp_path, doc, extra=("--hard-max-depth", "4"))
    assert proc.returncode == 1, proc.stderr          # ceiling crossed
    assert rep["by_law"]["DE2"] == 1 and rep["by_law"]["DE1"] == 1
    deep = [f for f in rep["findings"] if f["law"] == "DE2"]
    assert deep[0]["doc"] == "p5.html" and "5 menu clicks" in deep[0]["message"]

    # fan-out ceiling is a knob too: 3 entries pass by default, convict at 2
    fan = {"index.html": [{"path": f"f{i}.html", "label": f"F{i}"}
                          for i in range(1, 4)]}
    fan.update({f"f{i}.html": [] for i in range(1, 4)})
    proc, rep = run(tmp_path, manifest(pages_of(fan)))
    assert rep["by_law"]["DE3"] == 0
    proc, rep = run(tmp_path, manifest(pages_of(fan)), extra=("--max-fanout", "2"))
    assert rep["by_law"]["DE3"] == 1
    assert "7±2 chunking ceiling" in rep["findings"][0]["message"]

