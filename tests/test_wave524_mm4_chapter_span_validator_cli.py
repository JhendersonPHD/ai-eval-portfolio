"""Wave 524 (mm4) — chapter span validator CLI.

Schema ``l3-portfolio/chapter-span-validator/v1``. Offline, stdlib, no
network, no clock, no mtime, no RNG: fixtures are written into ``tmp_path``
only. Laws exercised: S1 monotonicity (equal starts included), S2 zero /
negative span, S3 total-duration match (tail gap and past-the-end), S4
first chapter at zero, S5/A5 minimum span, A1/A2/A3/A4 advisories, S0 +
fail-closed rc 2, determinism.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "chapter_span_validator_cli.py"


def run_cli(argv):
    proc = subprocess.run(
        [sys.executable, str(CLI)] + argv,
        capture_output=True,
        text=True,
        cwd=str(REPO),
    )
    return proc.returncode, proc.stdout, proc.stderr


def laws_of(payload, key="findings"):
    out = []
    for entry in payload["manifests"]:
        for item in entry[key]:
            out.append(item["law"])
    return out


def write_manifest(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return path


def report_via(tmp_path, path, extra=None):
    out_json = tmp_path / "report.json"
    argv = ["--manifest", str(path), "--json-out", str(out_json)] + (extra or [])
    rc, out, err = run_cli(argv)
    assert rc in (0, 1), (rc, out, err)
    return json.loads(out_json.read_text(encoding="utf-8"))


def test_clean_sheet_rc0(tmp_path):
    path = write_manifest(
        tmp_path,
        "clean.json",
        {
            "clip_duration_s": 30.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 12.0, "title": "Intro"},
                {"start_s": 12.0, "end_s": 22.0, "title": "Method"},
                {"start_s": 22.0, "end_s": 30.0, "title": "Results"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    assert payload["summary"]["findings_total"] == 0
    assert payload["exit_code"] == 0
    assert payload["schema"] == "l3-portfolio/chapter-span-validator/v1"
    assert payload["census"]["manifests"] == 1
    assert payload["manifests"][0]["stats"]["duration_key"] == "clip_duration_s"


def test_s1_flags_equal_starts(tmp_path):
    path = write_manifest(
        tmp_path,
        "tie.json",
        {
            "clip_duration_s": 60.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 20.0, "title": "A"},
                {"start_s": 20.0, "end_s": 40.0, "title": "B"},
                {"start_s": 40.0, "end_s": 60.0, "title": "C"},
                {"start_s": 40.0, "end_s": 60.0, "title": "D"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    assert "S1" in laws_of(payload)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S1"
    ]
    assert len(hits) == 1 and hits[0]["seconds"] == 0.0
    assert payload["summary"]["findings_by_law"].get("S1") == 1


def test_s1_flags_backwards_start(tmp_path):
    path = write_manifest(
        tmp_path,
        "back.json",
        {
            "clip_duration_s": 40.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 15.0, "title": "A"},
                {"start_s": 25.0, "end_s": 40.0, "title": "B"},
                {"start_s": 9.0, "end_s": 14.0, "title": "C"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S1"
    ]
    assert len(hits) == 1 and hits[0]["seconds"] < 0.0


def test_s2_zero_and_negative_spans(tmp_path):
    path = write_manifest(
        tmp_path,
        "spans.json",
        {
            "clip_duration_s": 45.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 0.0, "title": "zero"},
                {"start_s": 10.0, "end_s": 25.0, "title": "ok"},
                {"start_s": 30.0, "end_s": 28.0, "title": "neg"},
                {"start_s": 32.0, "end_s": 45.0, "title": "tail"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S2"
    ]
    assert len(hits) == 2
    assert sorted(h["seconds"] for h in hits) == [-2.0, 0.0]


def test_s3_tail_gap_and_overrun(tmp_path):
    under = write_manifest(
        tmp_path,
        "under.json",
        {
            "clip_duration_s": 60.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 15.0, "title": "A"},
                {"start_s": 15.0, "end_s": 30.0, "title": "B"},
                {"start_s": 30.0, "end_s": 45.0, "title": "C"},
            ],
        },
    )
    payload = report_via(tmp_path, under)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S3"
    ]
    assert len(hits) == 1 and hits[0]["seconds"] == 15.0
    assert "uncovered" in hits[0]["detail"]

    over = write_manifest(
        tmp_path,
        "over.json",
        {
            "duration_s": 40.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 15.0, "title": "A"},
                {"start_s": 15.0, "end_s": 30.0, "title": "B"},
                {"start_s": 30.0, "end_s": 47.0, "title": "C"},
            ],
        },
    )
    payload = report_via(tmp_path, over)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S3"
    ]
    assert len(hits) == 1 and hits[0]["seconds"] == 7.0
    assert "past declared total" in hits[0]["detail"]


def test_s4_first_chapter_not_at_zero(tmp_path):
    path = write_manifest(
        tmp_path,
        "head.json",
        {
            "clip_duration_s": 45.0,
            "chapters": [
                {"start_s": 5.0, "end_s": 20.0, "title": "A"},
                {"start_s": 20.0, "end_s": 32.0, "title": "B"},
                {"start_s": 32.0, "end_s": 45.0, "title": "C"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S4"
    ]
    assert len(hits) == 1 and hits[0]["seconds"] == 5.0
    assert payload["manifests"][0]["stats"]["coverage_end_s"] == 45.0


def test_a5_min_span_and_strict_promotion(tmp_path):
    doc = {
        "clip_duration_s": 45.0,
        "chapters": [
            {"start_s": 0.0, "end_s": 12.0, "title": "A"},
            {"start_s": 12.0, "end_s": 18.0, "title": "short"},
            {"start_s": 18.0, "end_s": 45.0, "title": "C"},
        ],
    }
    path = write_manifest(tmp_path, "minspan.json", doc)
    payload = report_via(tmp_path, path)
    assert payload["summary"]["findings_total"] == 0
    assert payload["summary"]["advisories_by_law"].get("A5") == 1
    assert "A5" in laws_of(payload, "advisories")

    strict = tmp_path / "report-strict.json"
    rc, out, err = run_cli(
        ["--manifest", str(path), "--json-out", str(strict), "--strict-advisories"]
    )
    assert rc == 1, (rc, out, err)
    payload = json.loads(strict.read_text(encoding="utf-8"))
    assert payload["summary"]["findings_by_law"].get("S5") == 1
    assert "A5" not in payload["summary"]["advisories_by_law"]
    assert payload["manifests"][0]["promoted_a5_to_s5"] == 1


def test_string_timestamps_parse(tmp_path):
    path = write_manifest(
        tmp_path,
        "clock.json",
        {
            "duration_s": "1:00.000",
            "chapters": [
                {"start_s": "0:00", "end_s": "0:25", "title": "A"},
                {"start_s": "0:25", "end_s": "0:50", "title": "B"},
                {"start_s": "0:50", "end_s": "1:00.5", "title": "C"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    # S3 only: the last end runs 0.5s past the declared total
    assert payload["summary"]["findings_by_law"] == {"S3": 1}
    assert payload["manifests"][0]["stats"]["duration_declared"] == 60.0
    assert payload["manifests"][0]["stats"]["coverage_end_s"] == 60.5


def test_s0_malformed_entries_fail_closed_per_index(tmp_path):
    path = write_manifest(
        tmp_path,
        "bad.json",
        {
            "clip_duration_s": 60.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 20.0, "title": "A"},
                {"start_s": "1：05", "end_s": 40.0, "title": "cjk colon"},
                {"start_s": 40.0, "end_s": float("inf"), "title": "inf"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    hits = [
        item
        for entry in payload["manifests"]
        for item in entry["findings"]
        if item["law"] == "S0"
    ]
    assert sorted(h["index"] for h in hits) == [1, 2]
    assert payload["manifests"][0]["stats"]["parsed_count"] == 1

    notalist = write_manifest(
        tmp_path, "notalist.json", {"clip_duration_s": 60.0, "chapters": {"a": 1}}
    )
    payload = report_via(tmp_path, notalist)
    assert payload["summary"]["findings_by_law"] == {"S0": 1}


def test_advisory_shapes_titles_count_duration(tmp_path):
    path = write_manifest(
        tmp_path,
        "advisories.json",
        {
            "chapters": [
                {"start_s": 0.0, "end_s": 12.0, "title": "only-one-ok"},
                {"start_s": 12.0, "end_s": 30.0},
            ]
        },
    )
    payload = report_via(tmp_path, path)
    adv = laws_of(payload, "advisories")
    assert "A1" in adv and "A2" in adv and "A3" in adv
    assert payload["summary"]["findings_total"] == 0
    assert payload["exit_code"] == 0


def test_open_spans_only_degrades_to_advisory(tmp_path):
    path = write_manifest(
        tmp_path,
        "markers.json",
        {
            "clip_duration_s": 90.0,
            "chapters": [
                {"start_s": 0.0, "title": "A"},
                {"start_s": 30.0, "title": "B"},
                {"start_s": 60.0, "title": "C"},
            ],
        },
    )
    payload = report_via(tmp_path, path)
    assert "A4" in laws_of(payload, "advisories")
    # no end keys -> span/total laws undecidable; no tail-gap S3 is invented
    assert "S3" not in payload["summary"]["findings_by_law"]
    assert payload["manifests"][0]["stats"]["open_rows"] == 3
    assert payload["exit_code"] == 0


def test_determinism_double_run(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    write_manifest(
        corpus,
        "m1.json",
        {
            "clip_duration_s": 30.0,
            "chapters": [
                {"start_s": 0.0, "end_s": 12.0, "title": "A"},
                {"start_s": 12.0, "end_s": 12.0, "title": "B"},
                {"start_s": 22.0, "end_s": 30.0, "title": "C"},
            ],
        },
    )
    root = str(corpus)
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    rc1, _, err1 = run_cli(
        ["--root", root, "--json-out", str(first), "--md-out", str(tmp_path / "a.md")]
    )
    rc2, _, err2 = run_cli(
        ["--root", root, "--json-out", str(second), "--md-out", str(tmp_path / "b.md")]
    )
    assert (rc1, rc2) == (1, 1), (err1, err2)
    assert first.read_bytes() == second.read_bytes()
    assert (tmp_path / "a.md").read_bytes() == (tmp_path / "b.md").read_bytes()


def test_fail_closed_rc2_cases(tmp_path):
    # unparseable JSON passed explicitly
    broken = tmp_path / "broken.json"
    broken.write_text('{"chapters": [', encoding="utf-8")
    rc, _, err = run_cli(["--manifest", str(broken)])
    assert rc == 2 and "fail-closed" in err

    # no roots at all
    rc, _, err = run_cli([])
    assert rc == 2 and "at least one" in err

    # root with zero chapter manifests
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "other.json").write_text(json.dumps({"nope": 1}), encoding="utf-8")
    rc, _, err = run_cli(["--root", str(empty)])
    assert rc == 2 and "zero chapter manifests" in err

    # bad flags
    rc, _, err = run_cli(["--root", str(tmp_path), "--min-span-s", "-1"])
    assert rc == 2 and "--min-span-s" in err
    rc, _, err = run_cli(["--root", str(tmp_path), "--min-chapters", "0"])
    assert rc == 2 and "--min-chapters" in err

    # output inside scanned root
    out = tmp_path / "nested.json"
    rc, _, err = run_cli(["--root", str(tmp_path), "--json-out", str(out)])
    assert rc == 2 and "inside scanned root" in err

    # protected trees refused
    rc, _, err = run_cli(["--root", "/home/jonathon/ZWork"])
    assert rc == 2 and "protected tree" in err
    rc, _, err = run_cli(["--manifest", "/home/jonathon/Probate/anything.json"])
    assert rc == 2 and "protected tree" in err


def test_cli_is_offline_stdlib_only(tmp_path):
    src = CLI.read_text(encoding="utf-8")
    for mod in ("import requests", "import urllib", "import socket", "subprocess", "datetime", "time.", "random"):
        assert mod not in src, mod
