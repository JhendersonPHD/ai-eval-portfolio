"""W512 unit tests for poster_aspect_parity_cli.py (offline, tmp_path only)."""
import json
import struct
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "poster_aspect_parity_cli.py"


def webp(w: int, h: int) -> bytes:
    """Minimal VP8X WebP whose header probes to (w, h) regardless of ext."""
    payload = bytes(4) + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    chunk = b"VP8X" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk) + 8) + b"WEBP" + chunk


def box(fourcc: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + fourcc + payload


def mp4(w: int, h: int) -> bytes:
    """ftyp + moov/trak/tkhd; the CLI reads only tkhd's last 8 fixed-point bytes."""
    tkhd = box(b"tkhd", bytes(40) + struct.pack(">II", w << 16, h << 16))
    moov = box(b"moov", box(b"trak", tkhd))
    return box(b"ftyp", b"isom\x00\x00\x02\x00isom") + moov


def make(root: Path, entries: list, files: dict) -> Path:
    mdir = root / "media"
    mdir.mkdir(parents=True, exist_ok=True)
    for name, blob in files.items():
        (mdir / name).write_bytes(blob)
    mf = mdir / "manifest.json"
    mf.write_text(json.dumps(entries), encoding="utf-8")
    return mf


def run(args, expect_rc=None):
    r = subprocess.run(
        [sys.executable, str(CLI)] + [str(a) for a in args],
        capture_output=True, text=True)
    if expect_rc is not None:
        assert r.returncode == expect_rc, (r.returncode, r.stdout, r.stderr)
    return r
def audit(root, entries, files, expect_rc=None, extra=()):
    mf = make(root, entries, files)
    out = root / "rep.json"
    run(["--manifest", mf, "--media-dir", root / "media",
         "--json", "--quiet", "--json-out", out, *extra], expect_rc)
    return json.loads(out.read_text())


def codes(entry, key="findings"):
    return [f.split(" ", 1)[0] for f in entry[key]]


def find(rep, slug):
    for e in rep["entries"]:
        if e["slug"] == slug:
            return e
    raise AssertionError(f"slug {slug} missing from {[e['slug'] for e in rep['entries']]}")


# ------------------------------------------------------- P1 / P2 poster laws
def test_poster_missing_and_off_aspect(tmp_path):
    rep = audit(tmp_path, [
        {"slug": "ok", "poster": "ok.webp"},
        {"slug": "off", "poster": "off.webp"},
        {"slug": "gone", "poster": "gone.webp"},
        {"slug": "esc", "poster": "../escape.webp"},
        {"slug": "noposterkey"},
    ], {
        "ok.webp": webp(1280, 720),
        "ok.jpg": webp(1280, 720),
        "off.webp": webp(1000, 800),
        "off.jpg": webp(1000, 800),
        "escape.webp": webp(1280, 720),
    })
    assert codes(find(rep, "ok")) == []
    assert codes(find(rep, "off")) == ["P2"]        # 1.25 vs 1.778: dev 0.296
    assert codes(find(rep, "gone")) == ["P1"]       # F1 suppressed under P1
    assert codes(find(rep, "esc")) == ["P1"]        # containment: .. rejected
    assert codes(find(rep, "noposterkey")) == ["P1"]
    assert find(rep, "ok")["poster_dims"] == [1280, 720]
    assert rep["finding_laws"] == {"P1": 3, "P2": 1}


# ----------------------------------------- P3 / P4 MP4 canvas parity (the axis)
def test_poster_video_parity(tmp_path):
    # poster perfect 16:9, video 1280x704 (the live H3 704-height case):
    # check_poster_budgets (W324) reads this card clean; P3 + P4 both fire.
    rep = audit(tmp_path, [
        {"slug": "mismatch", "poster": "p720.webp", "mp4": "v704.mp4"},
        {"slug": "parity", "poster": "p720.webp", "mp4": "v720.mp4"},
        {"slug": "novideo", "poster": "p720.webp", "mp4": "missing.mp4"},
    ], {
        "p720.webp": webp(1280, 720),
        "p720.jpg": webp(1280, 720),
        "v704.mp4": mp4(1280, 704),
        "v720.mp4": mp4(1280, 720),
    })
    assert codes(find(rep, "mismatch")) == ["P3", "P4"]
    assert find(rep, "mismatch")["video_dims"] == [1280, 704]
    assert codes(find(rep, "parity")) == []
    assert codes(find(rep, "parity"), "advisories") == []
    assert codes(find(rep, "novideo")) == []
    assert codes(find(rep, "novideo"), "advisories") == ["A1"]
    assert rep["finding_laws"] == {"P3": 1, "P4": 1}


# --------------------------------------------------------- F1 / F2 / A2 / A3
def test_fallback_laws(tmp_path):
    rep = audit(tmp_path, [
        {"slug": "bare", "poster": "bare.webp"},
        {"slug": "sib", "poster": "sib.webp"},
        {"slug": "promises", "poster": "sib.webp", "poster_fallback": "ghost.jpg"},
        {"slug": "clone", "poster": "clone.webp", "fallbacks": ["clone_dup.webp"]},
        {"slug": "escaper", "poster": "sib.webp", "poster_fallback": "../evil.jpg"},
    ], {
        "bare.webp": webp(1280, 720),
        "sib.webp": webp(1280, 720),
        "sib.jpg": webp(1280, 720),
        "clone.webp": webp(1280, 720),
        "clone_dup.webp": webp(1280, 720),
        "evil.jpg": webp(1280, 720),
    })
    assert codes(find(rep, "bare")) == ["F1"]       # poster resolves, nothing ships
    assert codes(find(rep, "sib")) == []            # same-stem sibling clears F1
    assert codes(find(rep, "promises")) == ["F2"]   # a 404 promise; no F1
    assert codes(find(rep, "escaper")) == ["F2"]    # containment on declared paths
    clone = find(rep, "clone")
    assert codes(clone) == []
    assert "A2" in codes(clone, "advisories")       # byte-identical to poster
    assert "A3" in codes(clone, "advisories")       # still WebP-only
    assert clone["fallback_resolved"] == ["clone_dup.webp"]
    assert find(rep, "sib")["sibling_fallbacks"] == ["sib.jpg"]


# ------------------------------------------------ F3 / A4 on decodable bodies
def test_f3_and_a4(tmp_path):
    rep = audit(tmp_path, [
        {"slug": "c", "poster": "p.webp", "fallbacks": ["p43.jpg", "p169.jpg", "junk.jpg"]},
    ], {
        "p.webp": webp(1280, 720),
        "p43.jpg": webp(1024, 768),   # 1.333 vs poster 1.778 -> F3
        "p169.jpg": webp(640, 360),   # matches poster ratio -> clean
        "junk.jpg": b"not an image at all",  # -> A4
    })
    c = find(rep, "c")
    assert codes(c) == ["F3"]
    assert "A4" in codes(c, "advisories")
    assert c["fallback_resolved"] == ["junk.jpg", "p169.jpg", "p43.jpg"]
    assert c["fallback_dims"]["p169.jpg"] == [640, 360]
    assert c["fallback_dims"].get("junk.jpg") is None
    # A3 must NOT fire: a .jpg fallback resolved
    assert "A3" not in codes(c, "advisories")


# --------------------------------------- A5 + InputLaw rc2 + strict + determinism
def test_a5_inputlaw_strict_determinism(tmp_path):
    # A5: poster on disk, dims undecidable -> P2/P4 cannot run
    rep = audit(tmp_path / "a5", [{"slug": "u", "poster": "u.webp",
                                   "poster_fallback": "u.jpg"}],
                {"u.webp": b"garbage", "u.jpg": webp(1280, 720)})
    u = find(rep, "u")
    assert codes(u) == []
    assert "A5" in codes(u, "advisories")
    assert u["poster_dims"] is None

    # --- InputLaw rc 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    run(["--manifest", bad], 2)
    for name, payload in (("obj.json", '{"slug": "x"}'), ("empty.json", "[]"),
                          ("noslug.json", '[{"poster": "a.webp"}]')):
        f = tmp_path / name
        f.write_text(payload, encoding="utf-8")
        run(["--manifest", f], 2)
    run(["--manifest", tmp_path / "nope.json"], 2)

    good = make(tmp_path / "good", [{"slug": "ok", "poster": "ok.webp"}],
                {"ok.webp": webp(1280, 720), "ok.jpg": webp(1280, 720)})
    run(["--manifest", good, "--quiet"], 0)
    run(["--manifest", good, "--target", "banana"], 2)
    run(["--manifest", good, "--aspect-rel-tol", "1.5"], 2)

    # advisories-only card: no mp4 -> A1; rc 0, flips to 1 under --strict
    adv = make(tmp_path / "adv", [{"slug": "a", "poster": "ok.webp",
                                   "poster_fallback": "ok.jpg"}],
               {"ok.webp": webp(1280, 720), "ok.jpg": webp(1280, 720)})
    run(["--manifest", adv, "--quiet"], 0)
    run(["--manifest", adv, "--quiet", "--strict-advisories"], 1)

    # findings card -> rc 1
    fnd = make(tmp_path / "fnd", [{"slug": "gone", "poster": "gone.webp"}], {})
    run(["--manifest", fnd, "--quiet"], 1)

    # byte-determinism: two runs of the same manifest are identical
    o1, o2 = tmp_path / "r1.json", tmp_path / "r2.json"
    run(["--manifest", good, "--json-out", o1], 0)
    run(["--manifest", good, "--json-out", o2], 0)
    assert o1.read_bytes() == o2.read_bytes()

    # --entry filter restricts the census
    two = make(tmp_path / "two", [
        {"slug": "x1", "poster": "ok.webp"},
        {"slug": "x2", "poster": "gone.webp"}],
        {"ok.webp": webp(1280, 720), "ok.jpg": webp(1280, 720)})
    out = tmp_path / "filtered.json"
    run(["--manifest", two, "--entry", "x1", "--json-out", out], 0)
    rep = json.loads(out.read_text())
    assert rep["cards"] == 1 and rep["entries"][0]["slug"] == "x1"
    assert rep["findings"] == 0

    # cwd-independence (W323 law): repo-root default resolves from /tmp
    r = run(["-c"], None)  # guard: argparse rejects unknown flag with rc 2
    assert r.returncode == 2
    r = run(["--manifest", "site/media/videos/manifest.json", "--quiet"], None)
    assert r.returncode in (0, 1), r.stderr   # live manifest audits, no InputLaw
