"""W522 mm4 — tests for scripts/video_chapter_ld_parity_cli.py.

Every fixture is written into ``tmp_path``; the suite copies no repo tree and
touches no network. The CLI is driven as a subprocess so the exit-code
contract (0 clean / 1 findings / 2 bad input) is what is asserted, with the
JSON payload naming the law that fired.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "video_chapter_ld_parity_cli.py"
SITE = REPO / "site"

BASE = "https://jonathonhendersonphd.com"


def ld_script(nodes: List[Dict[str, Any]]) -> str:
    body = json.dumps({"@graph": nodes}, indent=2)
    return ('<!doctype html><html><head><title>v</title>'
            '<script type="application/ld+json">\n%s\n</script>'
            '</head><body>ok</body></html>\n' % body)


def video(name: str, slug: str, duration: str,
          clips: Optional[List[Dict[str, Any]]] = None,
          *, page_url: bool = False) -> Dict[str, Any]:
    url = "%s/%s.html" % (BASE, slug) if page_url else \
        "%s/media/videos/%s.mp4" % (BASE, slug)
    node: Dict[str, Any] = {"@type": "VideoObject", "name": name,
                            "contentUrl": url, "embedUrl": url,
                            "duration": duration,
                            "thumbnailUrl": "%s/media/%s.jpg" % (BASE, slug)}
    if clips is not None:
        node["hasPart"] = clips
    return node


def clip(title: Optional[str], start: Any, end: Any, slug: str = "intro",
         *, typ: str = "Clip", url: Optional[str] = "auto",
         **overrides: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {"@type": typ, "startOffset": start, "endOffset": end}
    if title is not None:
        row["name"] = title
    if url == "auto":
        row["url"] = "%s/%s.html?t=%d" % (BASE, slug, int(start or 0))
    elif url is not None:
        row["url"] = url
    row.update(overrides)
    return {k: v for k, v in row.items() if v is not None}


def chapter(title: str, start: float, end: float) -> Dict[str, Any]:
    return {"title": title, "start_s": start, "end_s": end}


def sheet(chapters: List[Dict[str, Any]], duration: Any = 90.0,
          *, key: str = "clip_duration_s") -> Dict[str, Any]:
    doc: Dict[str, Any] = {}
    if duration is not None:
        doc[key] = duration
    doc["chapters"] = chapters
    return doc


def invoke(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args, "--json"],
                          capture_output=True, text=True, timeout=180)


def result(data: Dict[str, Any]) -> List[str]:
    return sorted(r["law"].split()[0] for r in data["findings"])


def advice(data: Dict[str, Any]) -> List[str]:
    return sorted(r["law"].split()[0] for r in data["advisories"])


def ok(proc: subprocess.CompletedProcess) -> Dict[str, Any]:
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(proc.stdout)


def pair(tmp_path: Path, nodes: List[Dict[str, Any]],
         chapters: List[Dict[str, Any]], *, slug: str = "intro",
         duration: Any = 90.0) -> Tuple[str, str]:
    page = tmp_path / "index.html"
    page.write_text(ld_script(nodes), encoding="utf-8")
    man = tmp_path / ("%s.json" % slug)
    man.write_text(json.dumps(sheet(chapters, duration)), encoding="utf-8")
    return str(page), str(man)


def test_clean_joined_pair_exits_zero(tmp_path: Path) -> None:
    chapters = [chapter("Setup", 0, 30), chapter("Method", 30, 60),
                chapter("Results", 60, 90)]
    clips = [clip("Setup", 0, 30), clip("Method", 30, 60),
             clip("Results", 60, 90)]
    page, man = pair(tmp_path, [video("Intro", "intro", "PT1M30S", clips)],
                     chapters)
    proc = invoke("--page", page, "--manifest", man)
    data = ok(proc)
    assert proc.returncode == 0, data["findings"]
    assert data["schema"] == "l3-portfolio/video-chapter-ld-parity/v1"
    assert data["census"]["joined"] == 1
    assert data["census"]["nodes_with_clips"] == 1
    assert data["census"]["declared_clips"] == 3
    assert data["findings"] == [] and data["advisories"] == []


def test_p1_and_p2_fire_in_both_directions(tmp_path: Path) -> None:
    page = tmp_path / "index.html"
    page.write_text(ld_script([video("Intro", "intro", "PT1M30S")]),
                    encoding="utf-8")
    man = tmp_path / "other.json"
    man.write_text(json.dumps(sheet([chapter("A", 0, 15),
                                     chapter("B", 15, 30)])), encoding="utf-8")
    data = ok(invoke("--page", str(page), "--manifest", str(man)))
    assert result(data) == ["P1", "P2"]
    assert data["census"]["joined"] == 0

    page2 = tmp_path / "clips.html"
    page2.write_text(ld_script([video("Intro", "intro", "PT1M30S",
                                      [clip("A", 0, 30)])]), encoding="utf-8")
    data2 = ok(invoke("--page", str(page2), "--manifest", str(man)))
    assert "P2" in result(data2)
    assert "P1" not in result(data2)


def test_p3_p4_p5_numeric_parity(tmp_path: Path) -> None:
    chapters = [chapter("A", 0, 40), chapter("B", 40, 100)]
    clips = [clip("A", 0, 40)]
    page, man = pair(tmp_path, [video("Intro", "intro", "PT1M30S", clips)],
                     chapters, duration=60.0)
    data = ok(invoke("--page", page, "--manifest", man))
    codes = result(data)
    assert ["P3", "P4", "P5"] == sorted(c for c in codes if c != "P6")
    p3 = next(r for r in data["findings"] if r["law"].startswith("P3"))
    assert p3["manifest_s"] == 60.0 and p3["jsonld_s"] == 90.0
    p4 = next(r for r in data["findings"] if r["law"].startswith("P4"))
    assert p4["tail_s"] == 100.0 and p4["bound_s"] == 90.0
    p5 = next(r for r in data["findings"] if r["law"].startswith("P5"))
    assert p5["n_jsonld"] == 1 and p5["n_manifest"] == 2


def test_clip_shape_laws_p6_p7_p8_and_a2(tmp_path: Path) -> None:
    chapters = [chapter("Method", 30, 60), chapter("Results", 60, 90)]
    clips = [
        clip("Method", 25, 60),                                  # P6 start
        clip("Methodz", 60, 90),                                 # A2 drift
        clip("NoAnchor", 0, 20, url="%s/intro.html" % BASE),      # P7
        clip("WrongAnchor", 40, 60, url="%s/intro.html?t=5" % BASE),  # P7
        clip("NoUrl", 0, 10, url=None),                          # P8 url
        clip(None, 5, None),                                     # P8 name/end
        clip("Reversed", 40, 20),                                # P8 order
        clip("Neg", -5, 20),                                     # P8 sign
    ]
    page, man = pair(tmp_path, [video("Intro", "intro", "PT1M30S", clips)],
                     chapters)
    data = ok(invoke("--page", page, "--manifest", man))
    codes = result(data)
    assert "P6" in codes and "P7" in codes and "P8" in codes
    assert "A2" in advice(data)
    assert sum(1 for r in data["findings"] if r["law"].startswith("P8")) == 4
    p6 = [r for r in data["findings"] if r["law"].startswith("P6")]
    assert any("startOffset" in r["detail"] for r in p6)


def test_advisory_floors_a1_a3_a4_a5_and_strict(tmp_path: Path) -> None:
    page = tmp_path / "index.html"
    page.write_text(ld_script([
        video("Intro", "intro", "PT1M30S"),
        video("Hook", "hook", "PT12S"),
        video("Watch", "watch", "PT1M30S", page_url=True),
    ]), encoding="utf-8")
    man = tmp_path / "intro.json"
    man.write_text(json.dumps({"chapters": [chapter("Only", 0, 90)]}),
                   encoding="utf-8")
    proc = invoke("--page", str(page), "--manifest", str(man))
    data = ok(proc)
    assert proc.returncode == 1
    assert result(data) == ["P1", "P5"]   # watch node unchaptered; intro 0-vs-2
    for code in ("A1", "A3", "A4", "A5"):
        assert code in advice(data), (code, data["advisories"])
    strict = invoke("--page", str(page), "--manifest", str(man),
                    "--strict-advisories")
    assert strict.returncode == 1
    hook_page = tmp_path / "hooks.html"
    hook_page.write_text(ld_script([video("Hook", "hook", "PT12S",
                                         [clip("A", 0, 6, "hook"),
                                          clip("B", 6, 12, "hook")])]),
                         encoding="utf-8")
    hook_man = tmp_path / "hook.json"
    hook_man.write_text(json.dumps(sheet([chapter("A", 0, 6),
                                         chapter("B", 6, 12)], 12.0)),
                        encoding="utf-8")
    clean = invoke("--page", str(hook_page), "--manifest", str(hook_man))
    assert ok(clean)["findings"] == [] and clean.returncode == 0


def test_p9_cross_page_duration_drift(tmp_path: Path) -> None:
    chapters = [chapter("A", 0, 45), chapter("B", 45, 90)]
    clips = [clip("A", 0, 45), clip("B", 45, 90)]
    (tmp_path / "index.html").write_text(
        ld_script([video("Intro", "intro", "PT1M30S", list(clips))]),
        encoding="utf-8")
    (tmp_path / "videos.html").write_text(
        ld_script([video("Intro", "intro", "PT1M36S", list(clips))]),
        encoding="utf-8")
    man = tmp_path / "intro.json"
    man.write_text(json.dumps(sheet(chapters)), encoding="utf-8")
    data = ok(invoke("--page-root", str(tmp_path), "--manifest", str(man),
                     "--tol-s", "0.5"))
    p9 = [r for r in data["findings"] if r["law"].startswith("P9")]
    assert len(p9) == 1
    assert p9[0]["identity"] == "intro" and p9[0]["spread_s"] == 6.0
    assert "index.html" in p9[0]["detail"] and "videos.html" in p9[0]["detail"]
    loose = ok(invoke("--page-root", str(tmp_path), "--manifest", str(man),
                      "--tol-s", "10"))
    assert not [r for r in loose["findings"] if r["law"].startswith("P9")]


def test_fail_closed_inputs(tmp_path: Path) -> None:
    chapters = [chapter("A", 0, 45), chapter("B", 45, 90)]
    clips = [clip("A", 0, 45), clip("B", 45, 90)]
    page, man = pair(tmp_path, [video("Intro", "intro", "PT1M30S", clips)],
                     chapters)

    missing = invoke("--page", str(tmp_path / "nope.html"),
                     "--manifest", man)
    assert missing.returncode == 2
    assert "--page is not a file" in missing.stderr

    broken = tmp_path / "broken.html"
    broken.write_text('<script type="application/ld+json">{oops}</script>',
                      encoding="utf-8")
    bad = invoke("--page", str(broken), "--manifest", man)
    assert bad.returncode == 2
    assert "zero VideoObject nodes" in bad.stderr
    mixed = invoke("--page", str(broken), "--page", page, "--manifest", man)
    mixed_data = ok(mixed)
    assert any("unparsable ld+json block" in n
               for n in mixed_data["census"]["notes"]), mixed_data["census"]

    dups = tmp_path / "dups"
    (dups / "a").mkdir(parents=True)
    (dups / "b").mkdir(parents=True)
    body = json.dumps(sheet(chapters))
    (dups / "a" / "intro.json").write_text(body, encoding="utf-8")
    (dups / "b" / "intro.json").write_text(body, encoding="utf-8")
    dup = invoke("--page", page, "--chapter-root", str(dups))
    assert dup.returncode == 2
    assert "duplicate manifest identity" in dup.stderr

    notjson = tmp_path / "registry.json"
    notjson.write_text(json.dumps([{"slug": "x"}]), encoding="utf-8")
    assert invoke("--page", page, "--manifest", str(notjson)).returncode == 2

    assert invoke("--manifest", man).returncode == 2
    assert invoke("--page", page, "--manifest", man, "--tol-s", "-1"
                  ).returncode == 2


def test_output_determinism_and_files(tmp_path: Path) -> None:
    chapters = [chapter("A", 0, 45), chapter("B", 45, 90)]
    clips = [clip("A", 0, 45), clip("B", 45, 90), clip("Drift", 45, 90,
                                                       typ="Clip")]
    page, man = pair(tmp_path, [video("Intro", "intro", "PT1M30S", clips)],
                     chapters)
    first = invoke("--page", page, "--manifest", man)
    second = invoke("--page", page, "--manifest", man)
    assert first.stdout == second.stdout and first.returncode == 1

    out_md = tmp_path / "report.md"
    out_json = tmp_path / "report.json"
    written = subprocess.run(
        [sys.executable, str(CLI), "--page", page, "--manifest", man,
         "--md-out", str(out_md), "--json-out", str(out_json), "--quiet"],
        capture_output=True, text=True, timeout=120)
    assert written.returncode == 1 and written.stdout == ""
    text = out_md.read_text(encoding="utf-8")
    assert "Video/chapter JSON-LD parity audit" in text
    assert "A2" in text
    assert json.loads(out_json.read_text(encoding="utf-8"))["by_law"] == \
        json.loads(first.stdout)["by_law"]


def test_live_site_census(tmp_path: Path) -> None:
    """The shipped site: zero Clip nodes, real P9 intro drift."""
    if not SITE.is_dir():                                            # pragma: no cover
        pytest.skip("site/ not present")
    proc = invoke("--page-root", str(SITE), "--chapter-root",
                  str(REPO / "fixtures" / "chapter-cue-sheet"))
    data = ok(proc)
    assert data["census"]["nodes"] > 0
    assert data["census"]["declared_clips"] == 0
    assert data["census"]["manifests"] == 2
    assert "P1" in result(data) and "P2" in result(data)
    p9 = [r for r in data["findings"] if r["law"].startswith("P9")]
    assert len(p9) == 1
    assert p9[0]["identity"] == "portfolio-intro-video-2026-12-10"
    assert p9[0]["spread_s"] == pytest.approx(6.71, abs=0.001)
