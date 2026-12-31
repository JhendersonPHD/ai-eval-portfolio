"""Wave 525 (mm4) — sitemap video-entry legality CLI.

Schema ``l3-portfolio/sitemap-video-entry/v1``. Offline, stdlib, no network,
no clock, no mtime, no RNG: fixtures are written into ``tmp_path`` only.
Laws exercised: V1 required tags (thumbnail_loc/title/description), V2 media
location, V3 duration domain (ISO-8601 and out-of-range rejected), V4
duplicate tag, V5 parent ``<loc>`` collision, V6 description cap, V7 URL
usability, V8 unsupported content format, V9 orphan entry, A1 optional value
domains, A2 thumbnail extension, A3 ``<url>`` without video, A4 namespace
version, V0 malformed XML, fail-closed rc 2, prefix-agnostic discovery,
determinism, and the manifest-free guarantee over the real site sitemap.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "sitemap_video_entry_cli.py"

HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
    '        xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">\n'
)
TAIL = "</urlset>\n"

GOOD_VIDEO = """  <video:video>
    <video:thumbnail_loc>https://x.test/t.jpg</video:thumbnail_loc>
    <video:title>Intro</video:title>
    <video:description>A short intro.</video:description>
    <video:content_loc>https://x.test/v.mp4</video:content_loc>
    <video:duration>30</video:duration>
  </video:video>
"""


def run_cli(argv):
    proc = subprocess.run(
        [sys.executable, str(CLI)] + argv,
        capture_output=True,
        text=True,
        cwd=str(REPO),
    )
    return proc.returncode, proc.stdout, proc.stderr


def write_sitemap(tmp_path, body, name="sitemap.xml", head=HEAD):
    path = tmp_path / name
    path.write_text(head + body + TAIL, encoding="utf-8")
    return path


def url_entry(inner, loc="https://x.test/p"):
    return f"  <url>\n    <loc>{loc}</loc>\n{inner}  </url>\n"


def report_via(tmp_path, path, extra=None, expect=(0, 1)):
    out_json = tmp_path / "report.json"
    argv = ["--sitemap", str(path), "--json-out", str(out_json)] + (extra or [])
    rc, out, err = run_cli(argv)
    assert rc in expect, (rc, out, err)
    return rc, json.loads(out_json.read_text(encoding="utf-8"))


def laws_of(payload, key):
    return sorted({item["law"] for item in payload[key]})


def entry_laws(payload, index=0, key="findings"):
    return sorted({item["law"] for item in payload["entries"][index][key]})


def test_clean_sheet_rc0(tmp_path):
    path = write_sitemap(tmp_path, url_entry(GOOD_VIDEO))
    rc, payload = report_via(tmp_path, path)
    assert rc == 0, payload["summary"]
    assert payload["schema"] == "l3-portfolio/sitemap-video-entry/v1"
    assert payload["census"]["video_entries"] == 1
    assert payload["summary"]["findings_total"] == 0
    assert payload["summary"]["advisories_total"] == 0
    assert payload["entries"][0]["parent_loc"] == "https://x.test/p"


def test_required_tags_missing_and_empty(tmp_path):
    body = url_entry(
        "  <video:video>\n"
        "    <video:title></video:title>\n"
        "    <video:content_loc>https://x.test/v.mp4</video:content_loc>\n"
        "    <video:duration>30</video:duration>\n"
        "  </video:video>\n")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, body))
    assert rc == 1
    assert entry_laws(payload) == ["V1"]
    assert len(payload["entries"][0]["findings"]) == 3
    details = " ".join(f["detail"] for f in payload["entries"][0]["findings"])
    assert "video:thumbnail_loc is absent" in details
    assert "video:title is empty" in details
    assert "video:description is absent" in details


def test_media_location_at_least_one(tmp_path):
    video = GOOD_VIDEO.replace(
        "    <video:content_loc>https://x.test/v.mp4</video:content_loc>\n", "")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 1
    assert entry_laws(payload) == ["V2"]


def test_player_loc_alone_is_accepted(tmp_path):
    video = GOOD_VIDEO.replace(
        "    <video:content_loc>https://x.test/v.mp4</video:content_loc>\n",
        "    <video:player_loc>https://x.test/embed/1</video:player_loc>\n")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 0, payload["summary"]


def test_duration_domain(tmp_path):
    cases = {
        "PT30S": "ISO-8601",
        "0": "outside",
        "28801": "outside",
        "12.5": "not an integer",
        "-5": "not an integer",
    }
    for value, needle in cases.items():
        video = GOOD_VIDEO.replace("<video:duration>30</video:duration>",
                                   f"<video:duration>{value}</video:duration>")
        rc, payload = report_via(tmp_path,
                                 write_sitemap(tmp_path, url_entry(video),
                                               name=f"d{abs(hash(value))}.xml"))
        assert rc == 1, value
        assert entry_laws(payload) == ["V3"], (value, payload["summary"])
        assert needle in payload["entries"][0]["findings"][0]["detail"], value


def test_duration_boundaries_clean(tmp_path):
    for value in ("1", "28800"):
        video = GOOD_VIDEO.replace("<video:duration>30</video:duration>",
                                   f"<video:duration>{value}</video:duration>")
        rc, payload = report_via(tmp_path,
                                 write_sitemap(tmp_path, url_entry(video),
                                               name=f"b{value}.xml"))
        assert rc == 0, (value, payload["summary"])


def test_duplicate_tag_fires_but_tag_is_repeatable(tmp_path):
    video = GOOD_VIDEO.replace(
        "    <video:duration>30</video:duration>\n",
        "    <video:duration>30</video:duration>\n"
        "    <video:duration>31</video:duration>\n"
        "    <video:tag>a</video:tag>\n"
        "    <video:tag>b</video:tag>\n")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 1
    assert entry_laws(payload) == ["V4"]
    details = " ".join(f["detail"] for f in payload["entries"][0]["findings"])
    assert "video:duration appears 2 times" in details
    assert "video:tag" not in details


def test_parent_loc_collision(tmp_path):
    video = GOOD_VIDEO.replace("https://x.test/v.mp4", "https://x.test/p")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 1
    assert entry_laws(payload) == ["V5"]
    assert "equals the parent <loc>" in payload["entries"][0]["findings"][0]["detail"]


def test_description_over_max_and_threshold(tmp_path):
    long_text = "x" * 2049
    video = GOOD_VIDEO.replace("A short intro.", long_text)
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 1
    assert entry_laws(payload) == ["V6"]
    assert "2049 characters" in payload["entries"][0]["findings"][0]["detail"]

    video_ok = GOOD_VIDEO.replace("A short intro.", "x" * 2048)
    rc, payload = report_via(tmp_path,
                             write_sitemap(tmp_path, url_entry(video_ok),
                                           name="ok.xml"))
    assert rc == 0, payload["summary"]

    rc, payload = report_via(tmp_path,
                             write_sitemap(tmp_path, url_entry(video),
                                           name="strict.xml"),
                             extra=["--max-description", "10"])
    assert rc == 1
    assert entry_laws(payload) == ["V6"]


def test_url_unusable(tmp_path):
    video = GOOD_VIDEO.replace("https://x.test/v.mp4", "/relative/v.mp4")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 1
    assert entry_laws(payload) == ["V7"]
    assert "not absolute" in payload["entries"][0]["findings"][0]["detail"]


def test_unsupported_content_format(tmp_path):
    for bad in ("https://x.test/v.html", "https://x.test/v.swf"):
        video = GOOD_VIDEO.replace("https://x.test/v.mp4", bad)
        rc, payload = report_via(tmp_path,
                                 write_sitemap(tmp_path, url_entry(video),
                                               name=bad.rsplit(".", 1)[1] + ".xml"))
        assert rc == 1, bad
        assert entry_laws(payload) == ["V8"], bad


def test_orphan_video_entry(tmp_path):
    body = ("  <url>\n    <loc>https://x.test/p</loc>\n  </url>\n"
            "  <sitemap>\n" + GOOD_VIDEO + "  </sitemap>\n")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, body))
    assert rc == 1
    assert entry_laws(payload) == ["V9"]


def test_optional_value_domains_are_advisory(tmp_path):
    video = GOOD_VIDEO.replace(
        "    <video:duration>30</video:duration>\n",
        "    <video:duration>30</video:duration>\n"
        "    <video:rating>7.5</video:rating>\n"
        "    <video:view_count>many</video:view_count>\n"
        "    <video:publication_date>2026-13-45</video:publication_date>\n"
        "    <video:family_friendly>maybe</video:family_friendly>\n"
        "    <video:restriction>US</video:restriction>\n"
        "    <video:uploader>Jon</video:uploader>\n")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 0, payload["summary"]
    assert entry_laws(payload, key="advisories") == ["A1"]
    assert len(payload["entries"][0]["advisories"]) == 6
    assert payload["summary"]["advisories_by_law"] == {"A1": 6}

    rc, payload = report_via(tmp_path,
                             write_sitemap(tmp_path, url_entry(video),
                                           name="strict.xml"),
                             extra=["--strict-advisories"])
    assert rc == 1
    assert payload["summary"]["advisories_total"] == 0
    assert payload["summary"]["findings_by_law"] == {"A1": 6}


def test_optional_values_in_domain_are_quiet(tmp_path):
    video = GOOD_VIDEO.replace(
        "    <video:duration>30</video:duration>\n",
        "    <video:duration>30</video:duration>\n"
        "    <video:rating>4.5</video:rating>\n"
        "    <video:view_count>0</video:view_count>\n"
        '    <video:publication_date>2026-12-29T08:00:00+00:00'
        "</video:publication_date>\n"
        "    <video:family_friendly>yes</video:family_friendly>\n"
        '    <video:restriction relationship="allow">US</video:restriction>\n'
        '    <video:uploader info="https://x.test/u">Jon</video:uploader>\n')
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 0, payload["summary"]
    assert payload["summary"]["advisories_total"] == 0


def test_thumbnail_extension_advisory(tmp_path):
    video = GOOD_VIDEO.replace("https://x.test/t.jpg", "https://x.test/t.tiff")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, url_entry(video)))
    assert rc == 0, payload["summary"]
    assert entry_laws(payload, key="advisories") == ["A2"]


def test_url_without_video_advisory_only_when_file_has_video(tmp_path):
    body = (url_entry(GOOD_VIDEO)
            + "  <url>\n    <loc>https://x.test/other</loc>\n  </url>\n")
    rc, payload = report_via(tmp_path, write_sitemap(tmp_path, body))
    assert rc == 0, payload["summary"]
    assert laws_of(payload, "file_level_advisories") == ["A3"]

    plain = write_sitemap(
        tmp_path, "  <url>\n    <loc>https://x.test/only</loc>\n  </url>\n",
        name="plain.xml")
    rc, out, err = run_cli(["--sitemap", str(plain)])
    assert rc == 2
    assert "zero video entries" in err


def test_namespace_version_advisory(tmp_path):
    head = HEAD.replace("sitemap-video/1.1", "sitemap-video/1.2")
    path = write_sitemap(tmp_path, url_entry(GOOD_VIDEO), name="v12.xml",
                         head=head)
    rc, payload = report_via(tmp_path, path)
    assert rc == 0, payload["summary"]
    assert laws_of(payload, "file_level_advisories") == ["A4"]


def test_prefix_agnostic_discovery(tmp_path):
    head = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:vid="http://www.google.com/schemas/sitemap-video/1.1">\n'
    )
    body = url_entry(GOOD_VIDEO.replace("video:", "vid:"))
    path = write_sitemap(tmp_path, body, name="prefix.xml", head=head)
    rc, payload = report_via(tmp_path, path)
    assert rc == 0, payload["summary"]
    assert payload["census"]["prefixes"] == ["vid"]
    assert payload["census"]["video_entries"] == 1


def test_default_namespace_video_entries(tmp_path):
    head = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns:sm="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns="http://www.google.com/schemas/sitemap-video/1.1">\n'
    )
    body = ('  <sm:url>\n    <sm:loc>https://x.test/p</sm:loc>\n'
            + GOOD_VIDEO.replace("video:", "") + "  </sm:url>\n")
    path = write_sitemap(tmp_path, body, name="default.xml", head=head)
    rc, payload = report_via(tmp_path, path)
    assert rc == 0, payload["summary"]
    assert payload["census"]["prefixes"] == ["(default namespace)"]
    assert payload["entries"][0]["parent_loc"] == "https://x.test/p"


def test_malformed_xml_is_v0(tmp_path):
    path = tmp_path / "broken.xml"
    path.write_text(HEAD + "  <url><loc>https://x.test/p</url>\n", "utf-8")
    rc, out, err = run_cli(["--sitemap", str(path)])
    assert rc == 2, (rc, out, err)
    assert "zero video entries" in err

    good = write_sitemap(tmp_path, url_entry(GOOD_VIDEO), name="good.xml")
    rc, payload = report_via(tmp_path, good)
    assert rc == 0
    root_rc, out, err = run_cli(["--root", str(tmp_path)])
    assert root_rc == 1, (root_rc, out, err)
    out_json = tmp_path / "root.json"
    rc, out, err = run_cli(["--root", str(tmp_path), "--json-out", str(out_json)])
    assert rc == 1
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert laws_of(payload, "file_level_findings") == ["V0"]
    assert payload["census"]["files_scanned"] == 2


def test_non_sitemap_xml_is_skipped_not_fatal(tmp_path):
    (tmp_path / "feed.xml").write_text(
        '<?xml version="1.0"?>\n<rss version="2.0"><channel/></rss>\n',
        encoding="utf-8")
    write_sitemap(tmp_path, url_entry(GOOD_VIDEO))
    out_json = tmp_path / "report.json"
    rc, out, err = run_cli(["--root", str(tmp_path), "--json-out", str(out_json)])
    assert rc == 0, (rc, out, err)
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["census"]["skipped"] == 1
    assert payload["census"]["sitemaps"] == 1


def test_fail_closed_usage(tmp_path):
    path = write_sitemap(tmp_path, url_entry(GOOD_VIDEO))
    for argv, needle in (
        ([], "no --root and no --sitemap"),
        (["--root", str(tmp_path / "nope")], "no such path"),
        (["--sitemap", str(tmp_path / "nope.xml")], "no such sitemap"),
        (["--sitemap", str(path), "--max-description", "0"], ">= 1"),
        (["--sitemap", str(path), "--min-duration", "10",
          "--max-duration", "5"], "--max-duration < --min-duration"),
        (["--sitemap", str(path), "--md-out", str(path)],
         "is one of the scanned files"),
    ):
        rc, out, err = run_cli(argv)
        assert rc == 2, (argv, rc, out, err)
        assert needle in err, (argv, err)

    empty = tmp_path / "empty"
    empty.mkdir()
    rc, out, err = run_cli(["--root", str(empty)])
    assert rc == 2
    assert "no *.xml found" in err


def test_protected_tree_is_refused(tmp_path):
    fake = tmp_path / "ZWork" / "x"
    fake.mkdir(parents=True)
    rc, out, err = run_cli(["--root", str(fake)])
    assert rc == 2
    assert "protected tree" in err


def test_determinism_and_markdown(tmp_path):
    body = url_entry(GOOD_VIDEO.replace("https://x.test/v.mp4", "/rel.mp4"))
    path = write_sitemap(tmp_path, body)
    outs = []
    for name in ("a", "b"):
        out_json = tmp_path / f"{name}.json"
        out_md = tmp_path / f"{name}.md"
        rc, out, err = run_cli(["--sitemap", str(path), "--json-out",
                                str(out_json), "--md-out", str(out_md)])
        assert rc == 1, (rc, out, err)
        outs.append((out_json.read_bytes(), out_md.read_bytes()))
    assert outs[0] == outs[1]
    md = outs[0][1].decode("utf-8")
    assert "## Totals by law" in md
    assert "| V7 | 1 |" in md


def test_live_site_sitemap_is_manifest_free(tmp_path):
    site = REPO / "site" / "sitemap.xml"
    out_json = tmp_path / "site.json"
    rc, out, err = run_cli(["--sitemap", str(site), "--json-out",
                            str(out_json)])
    assert rc in (0, 1), (rc, out, err)
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["census"]["video_entries"] > 0
    assert payload["inputs"]["sitemaps"] == [site.as_posix()]
    assert payload["census"]["prefixes"] == ["video"]
    for entry in payload["entries"]:
        assert set(entry["tags"]) >= {"thumbnail_loc", "title", "description"}
        assert entry["parent_loc"].startswith("https://")
