"""W523 mm4 — poster_thumbnail_parity_cli tests (offline, tmp_path only)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "scripts" / "poster_thumbnail_parity_cli.py"

SITE_ORIGIN = "https://jonathonhendersonphd.com"


def png_bytes(w: int, h: int) -> bytes:
    import struct

    ihdr = b"IHDR" + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00"
    import zlib

    crc = struct.pack(">I", zlib.crc32(ihdr) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + ihdr + crc + b""


def vp8l_bytes(w: int, h: int) -> bytes:
    bits = (w - 1) | ((h - 1) << 14)
    body = b"\x21" + bits.to_bytes(4, "little") + b"\x00" * 8
    chunk = b"VP8L" + len(body).to_bytes(4, "little") + body
    return b"RIFF" + (4 + len(chunk)).to_bytes(4, "little") + b"WEBP" + chunk


def make_site(tmp: Path, *, ld: str, videos: str = "", og: str = "") -> Path:
    site = tmp / "site"
    (site / "media" / "videos").mkdir(parents=True)
    (site / "media" / "videos" / "clip-a.webp").write_bytes(vp8l_bytes(1280, 720))
    (site / "media" / "videos" / "clip-a.mp4").write_bytes(b"\x00" * 32)
    page = site / "index.html"
    page.write_text(
        f"<html><head>{ld}{og}</head><body>{videos}</body></html>",
        encoding="utf-8",
    )
    return site


def node_json(thumb: str, video: str, name: str) -> str:
    return (
        '<script type="application/ld+json">'
        + json.dumps(
            {
                "@type": "VideoObject",
                "name": name,
                "thumbnailUrl": thumb,
                "contentUrl": video,
                "uploadDate": "2026-12-01T00:00:00Z",
            }
        )
        + "</script>"
    )


def spec_line(tmp: Path, stem: str, w: int, h: int) -> Path:
    spec = tmp / "posters.jsonl"
    spec.write_text(
        json.dumps(
            {
                "id": stem,
                "file": f"site/media/videos/{stem}.webp",
                "format": "webp",
                "width": w,
                "height": h,
                "bytes": 30000,
                "surfaces": ["video_poster"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return spec


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        check=False,
    )


GOOD_LD = node_json(
    f"{SITE_ORIGIN}/media/videos/clip-a.webp",
    f"{SITE_ORIGIN}/media/videos/clip-a.mp4",
    "Clip A",
)


def test_clean_site_no_findings(tmp_path: Path) -> None:
    site = make_site(tmp_path, ld=GOOD_LD)
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 0, r.stdout
    payload = json.loads(r.stdout)
    assert payload["counts"]["findings"] == 0
    assert payload["stats"]["video_nodes"] == 1


def test_q1_missing_thumbnail_file(tmp_path: Path) -> None:
    site = make_site(
        tmp_path,
        ld=node_json(
            f"{SITE_ORIGIN}/media/videos/ghost.webp",
            f"{SITE_ORIGIN}/media/videos/clip-a.mp4",
            "Ghost",
        ),
    )
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    laws = [f["law"] for f in payload["findings"]]
    assert "Q1 thumbnail_file_missing" in laws


def test_q2_declared_dims_lie(tmp_path: Path) -> None:
    site = make_site(tmp_path, ld=GOOD_LD)
    spec = spec_line(tmp_path, "clip-a", 1280, 704)  # file is really 1280x720
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    q2 = [f for f in payload["findings"] if f["law"].startswith("Q2")]
    assert q2 and "1280x704" in q2[0]["detail"] and "1280x720" in q2[0]["detail"]


def test_q3_unsupported_format(tmp_path: Path) -> None:
    site = make_site(
        tmp_path,
        ld=node_json(
            f"{SITE_ORIGIN}/media/videos/clip-a.tiff",
            f"{SITE_ORIGIN}/media/videos/clip-a.mp4",
            "Tiff clip",
        ),
    )
    (site / "media" / "videos" / "clip-a.tiff").write_bytes(b"II*\x00" + b"\x00" * 32)
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    assert any(
        f["law"].startswith("Q3") for f in payload["findings"]
    ), payload["findings"]


def test_q4_below_minimum_dims(tmp_path: Path) -> None:
    site = make_site(tmp_path, ld=GOOD_LD)
    (site / "media" / "videos" / "clip-a.webp").write_bytes(vp8l_bytes(40, 20))
    spec = spec_line(tmp_path, "clip-a", 40, 20)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    assert any(f["law"].startswith("Q4") for f in payload["findings"])


def test_q5_ld_vs_video_poster_diverge(tmp_path: Path) -> None:
    # same stem, DIFFERENT directory -> different canonical file
    site = make_site(tmp_path, ld=GOOD_LD)
    (site / "media" / "thumbs").mkdir(parents=True)
    (site / "media" / "thumbs" / "clip-a.webp").write_bytes(vp8l_bytes(640, 360))
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    # no poster element yet -> clean
    assert r.returncode == 0
    site2 = make_site(
        tmp_path
        / "two",
        ld=GOOD_LD,
        videos='<video src="media/videos/clip-a.mp4" poster="media/thumbs/clip-a.webp"></video>',
    )
    (site2 / "media" / "videos" / "clip-a.webp").write_bytes(vp8l_bytes(1280, 720))
    (site2 / "media" / "thumbs").mkdir(parents=True, exist_ok=True)
    (site2 / "media" / "thumbs" / "clip-a.webp").write_bytes(vp8l_bytes(640, 360))
    spec2 = spec_line(tmp_path / "two", "clip-a", 1280, 720)
    r2 = run(["--page-root", str(site2), "--poster-spec", str(spec2), "--json"])
    assert r2.returncode == 1
    payload = json.loads(r2.stdout)
    assert any(f["law"].startswith("Q5") for f in payload["findings"]), payload


def test_q5_relative_poster_from_nested_page_is_not_a_mismatch(tmp_path: Path) -> None:
    """A case-study page lives one level down: its poster is written
    ``../media/videos/clip-a.webp`` while JSON-LD writes the absolute site URL.
    Both name ONE file, so Q5 must stay silent. Regression for W531, where the
    un-normalised comparison flagged every such page."""
    site = make_site(tmp_path, ld=GOOD_LD)
    (site / "case-studies").mkdir()
    (site / "case-studies" / "study.html").write_text(
        f"<html><head>{GOOD_LD}</head><body>"
        '<video src="../media/videos/clip-a.mp4"'
        ' poster="../media/videos/clip-a.webp"></video>'
        "</body></html>",
        encoding="utf-8",
    )
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 0, r.stdout
    assert json.loads(r.stdout)["findings"] == []


def test_q5_nested_page_relative_poster_to_another_file_still_fires(
    tmp_path: Path,
) -> None:
    """Normalising ``..`` must not blind Q5: a nested page whose poster
    resolves to a DIFFERENT file of the same stem still fires."""
    site = make_site(tmp_path, ld=GOOD_LD)
    (site / "case-studies").mkdir()
    (site / "case-studies" / "media" / "thumbs").mkdir(parents=True)
    (site / "case-studies" / "media" / "thumbs" / "clip-a.webp").write_bytes(
        vp8l_bytes(640, 360)
    )
    (site / "case-studies" / "study.html").write_text(
        f"<html><head>{GOOD_LD}</head><body>"
        '<video src="../media/videos/clip-a.mp4"'
        ' poster="media/thumbs/clip-a.webp"></video>'
        "</body></html>",
        encoding="utf-8",
    )
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 1, r.stdout
    payload = json.loads(r.stdout)
    assert [f["law"] for f in payload["findings"]] == ["Q5 cross_source_mismatch"]


def test_q5_ld_vs_og_image_diverge(tmp_path: Path) -> None:
    site = make_site(
        tmp_path,
        ld=GOOD_LD,
        og='<meta property="og:image" content="media/thumbs/other-clip-a.webp">',
    )
    (site / "media" / "thumbs").mkdir(parents=True)
    (site / "media" / "thumbs" / "clip-a.webp").write_bytes(vp8l_bytes(1280, 720))
    (site / "media" / "thumbs" / "other-clip-a.webp").write_bytes(
        vp8l_bytes(1280, 720)
    )
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 0  # different stems never join
    (site / "index.html").write_text(
        (site / "index.html")
        .read_text(encoding="utf-8")
        .replace(
            "other-clip-a.webp",
            "clip-a.webp",
        )
        .replace(
            f"{SITE_ORIGIN}/media/videos/clip-a.webp",
            f"{SITE_ORIGIN}/media/videos/clip-a.png",
        ),
        encoding="utf-8",
    )
    (site / "media" / "videos" / "clip-a.png").write_bytes(png_bytes(1280, 720))
    r2 = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r2.returncode == 1
    payload = json.loads(r2.stdout)
    assert any(
        f["law"].startswith("Q5") and "og:image" in f["detail"]
        for f in payload["findings"]
    ), payload["findings"]


def test_q6_one_thumbnail_two_videos(tmp_path: Path) -> None:
    ld = GOOD_LD + node_json(
        f"{SITE_ORIGIN}/media/videos/clip-a.webp",
        f"{SITE_ORIGIN}/media/videos/clip-b.mp4",
        "Clip B",
    )
    site = make_site(tmp_path, ld=ld)
    (site / "media" / "videos" / "clip-b.mp4").write_bytes(b"\x00" * 32)
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 1
    payload = json.loads(r.stdout)
    q6 = [f for f in payload["findings"] if f["law"].startswith("Q6")]
    assert q6 and "clip-a" in q6[0]["detail"] and "clip-b" in q6[0]["detail"]


def test_advisories_a2_a3(tmp_path: Path) -> None:
    # node thumb stem NOT in spec -> A2; spec stem NOT used -> A3
    site = make_site(tmp_path, ld=GOOD_LD)
    spec = spec_line(tmp_path, "unused-poster", 1280, 720)
    (site / "media" / "videos" / "unused-poster.webp").write_bytes(
        vp8l_bytes(1280, 720)
    )
    r = run(["--page-root", str(site), "--poster-spec", str(spec), "--json"])
    assert r.returncode == 0  # advisories never fail
    payload = json.loads(r.stdout)
    laws = [a["law"] for a in payload["advisories"]]
    assert "A2 node_without_spec" in laws and "A3 spec_not_referenced" in laws


def test_exit2_bad_inputs(tmp_path: Path) -> None:
    site = make_site(tmp_path, ld=GOOD_LD)
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    r = run(["--page-root", str(tmp_path / "nope"), "--poster-spec", str(spec)])
    assert r.returncode == 2 and "INPUT ERROR" in r.stderr
    out_in_tree = site / "report.json"
    r2 = run(
        [
            "--page-root",
            str(site),
            "--poster-spec",
            str(spec),
            "--json-out",
            str(out_in_tree),
        ]
    )
    assert r2.returncode == 2
    assert not out_in_tree.exists()
    r3 = run(
        [
            "--page-root",
            "/home/jonathon/ZWork",
            "--poster-spec",
            str(spec),
        ]
    )
    assert r3.returncode == 2 and "protected" in r3.stderr


def test_determinism_and_output_files(tmp_path: Path) -> None:
    site = make_site(tmp_path, ld=GOOD_LD)
    (site / "more.html").write_text(
        f"<html><head>{GOOD_LD}</head></html>", encoding="utf-8"
    )
    spec = spec_line(tmp_path, "clip-a", 1280, 720)
    mj, jj = tmp_path / "out.md", tmp_path / "out.json"
    for _ in range(2):
        r = run(
            [
                "--page-root",
                str(site),
                "--poster-spec",
                str(spec),
                "--quiet",
                "--md-out",
                str(mj),
                "--json-out",
                str(jj),
            ]
        )
        assert r.returncode == 0 and r.stdout == ""
    a = (mj.read_bytes(), jj.read_bytes())
    run(
        [
            "--page-root",
            str(site),
            "--poster-spec",
            str(spec),
            "--quiet",
            "--md-out",
            str(mj),
            "--json-out",
            str(jj),
        ]
    )
    assert (mj.read_bytes(), jj.read_bytes()) == a
    payload = json.loads(jj.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/poster-thumbnail-parity/v1"
    assert "Poster/Thumbnail Parity" in mj.read_text(encoding="utf-8")
