#!/usr/bin/env python3
"""Tests for port_csp_header_directive_cli (W460). Offline, tmp_path only."""
import importlib.util
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
MODULE = HERE / "port_csp_header_directive_cli.py"

spec = importlib.util.spec_from_file_location("pchd", MODULE)
pchd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pchd)

SCHEMA = "l3-portfolio/security-headers-config/v1"


def _config(tmp_path, sites, name="cfg.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"schema": SCHEMA, "sites": sites}, indent=1),
                    encoding="utf-8")
    return path


def _site(name, csp):
    return {"name": name, "url": "https://example.test/%s/" % name,
            "headers": {"Content-Security-Policy": csp} if csp is not None
            else {"X-Content-Type-Options": "nosniff"}}


def _run(config, *extra):
    return subprocess.run(
        [sys.executable, str(MODULE), "--config", str(config), *extra],
        capture_output=True, text=True, check=False)


def test_blind_spots_of_both_incumbents_are_laws(tmp_path):
    """Every policy here is invisible to check_security_headers and
    csp_directive_lint (executed probes, 2026-12-28)."""
    config = _config(tmp_path, [
        _site("obj-self", "default-src 'self'; object-src 'self'; "
                          "frame-ancestors 'none'"),
        _site("obj-none-mixed", "default-src 'self'; "
                                "object-src 'none' https://x.example; "
                                "frame-ancestors 'none'"),
        _site("attr-inline", "default-src 'self'; object-src 'none'; "
                             "script-src-attr 'unsafe-inline'; "
                             "frame-ancestors 'none'"),
        _site("fa-dead", "default-src 'self'; object-src 'none'; "
                         "frame-ancestors 'nonce-abc' 'self'"),
        _site("fa-none-host", "default-src 'self'; object-src 'none'; "
                              "frame-ancestors 'none' https://evil.example"),
    ])
    findings, stats = pchd.audit(config.read_text(encoding="utf-8"))
    laws = sorted({(f["site"], f["law"]) for f in findings})
    assert laws == [
        ("attr-inline", "S1"),
        ("fa-dead", "F1"),
        ("fa-none-host", "F2"),
        ("obj-none-mixed", "O1"),
        ("obj-self", "O1"),
    ], findings
    assert stats["sites"] == 5
    assert stats["csp_headers"] == 5
    assert stats["policies"] == 5
    assert _run(config).returncode == 1


def test_script_attr_neutralisers_follow_the_inline_check(tmp_path):
    """CSP3 §6.7.3.2: a nonce-source, hash-source or 'strict-dynamic' makes
    the browser ignore 'unsafe-inline' for type "script attribute"."""
    allowed = [
        "'unsafe-inline' 'nonce-r4nd0m'",
        "'unsafe-inline' 'sha256-abc123'",
        "'unsafe-inline' 'strict-dynamic' 'nonce-x'",
    ]
    open_ = [
        "'unsafe-inline'",
        "'unsafe-inline' 'unsafe-hashes'",
        "'unsafe-inline' 'sha1-abc'",
        "'unsafe-inline' 'nonce-'",
        "'unsafe-inline' https://cdn.example",
    ]
    sites = [_site("ok%d" % i, "object-src 'none'; frame-ancestors 'none'; "
                                "script-src-attr %s" % s)
             for i, s in enumerate(allowed)]
    sites += [_site("bad%d" % i, "object-src 'none'; frame-ancestors 'none'; "
                                 "script-src-attr %s" % s)
              for i, s in enumerate(open_)]
    config = _config(tmp_path, sites)
    findings, _ = pchd.audit(config.read_text(encoding="utf-8"))
    assert [f["site"] for f in findings] == ["bad%d" % i
                                             for i in range(len(open_))], findings
    assert {f["law"] for f in findings} == {"S1"}
    # script-src-attr is judged on its OWN value: a guarded script-src beside
    # it does not close the attribute sink, and an unguarded script-src beside
    # a guarded script-src-attr is not this CLI's law.
    both = pchd.audit(json.dumps({"sites": [_site(
        "split", "default-src 'self'; object-src 'none'; frame-ancestors 'none';"
                 " script-src 'self' 'unsafe-inline'; "
                 "script-src-attr 'self' 'nonce-x'")]}))[0]
    assert both == [], both


def test_effective_object_src_list_and_empty_equals_none(tmp_path):
    config = _config(tmp_path, [
        _site("empty-object-src", "default-src 'self'; object-src; "
                                  "frame-ancestors 'none'"),
        _site("fallback-closed", "default-src 'none'; frame-ancestors 'none'"),
        _site("fallback-open", "default-src 'self'; frame-ancestors 'none'"),
        _site("no-guard", "script-src 'self'; frame-ancestors 'none'"),
        _site("explicit-none", "default-src 'self'; object-src 'NONE'; "
                               "frame-ancestors 'none'"),
    ])
    findings, _ = pchd.audit(config.read_text(encoding="utf-8"))
    assert [(f["site"], f["law"]) for f in findings] == [
        ("fallback-open", "O1"), ("no-guard", "O1")], findings
    assert "default-src (object-src fallback" in findings[0]["detail"]

    # first occurrence of a directive name wins (CSP3 §2.2.1 step 5)
    dup = pchd.audit(json.dumps({"sites": [_site(
        "dup", "object-src 'none'; object-src 'self'; frame-ancestors 'none'")]}))[0]
    assert dup == [], dup


def test_frame_ancestors_grammar_and_none_semantics(tmp_path):
    valid = ["'self'", "*", "https:", "https://a.example",
             "https://*.a.example:8443/path", "a.example", "*.a.example"]
    invalid = ["'unsafe-inline'", "'nonce-abc'", "'sha256-abc'",
               "'strict-dynamic'", "'unsafe-eval'", "'none' 'self'"]
    for expression in valid:
        assert pchd._is_ancestor_source(expression), expression
    for expression in invalid:
        assert not pchd._is_ancestor_source(expression), expression
    config = _config(tmp_path, [
        _site("ok", "default-src 'self'; object-src 'none'; "
                    "frame-ancestors 'self' https://a.example"),
        _site("bad", "default-src 'self'; object-src 'none'; "
                     "frame-ancestors 'self' 'unsafe-inline' 'nonce-abc'"),
        _site("none-only", "default-src 'self'; object-src 'none'; "
                           "frame-ancestors 'none'"),
    ])
    findings, _ = pchd.audit(config.read_text(encoding="utf-8"))
    assert [(f["site"], f["law"]) for f in findings] == [
        ("bad", "F1"), ("bad", "F1")], findings
    # frame-ancestors does NOT fall back to default-src (CSP3 §6.4.2 note), so
    # a policy with no frame-ancestors at all raises nothing here.
    absent = pchd.audit(json.dumps({"sites": [_site(
        "absent", "default-src 'none'; object-src 'none'")]}))[0]
    assert absent == [], absent


def test_fail_closed_inputs_duplicate_keys_and_json_payload(tmp_path):
    assert _run(tmp_path / "nope.json").returncode == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert [f["law"] for f in pchd.audit(bad.read_text(encoding="utf-8"))[0]] \
        == ["X1"]
    for document in ['[]', '{"sites": {}}', '{"sites": [1]}',
                     '{"sites": [{"name": "x", "headers": []}]}',
                     '{"sites": [{"name": "x", "headers": '
                     '{"Content-Security-Policy": 7}}]}']:
        findings, _ = pchd.audit(document)
        assert [f["law"] for f in findings] == ["X1"], document

    # duplicate header keys: a JSON reader keeps the last one, HTTP sends both
    raw = tmp_path / "dup.json"
    raw.write_text(
        '{"schema": "%s", "sites": [{"name": "dup-keys",'
        ' "url": "https://example.test/g/", "headers": {'
        '"Content-Security-Policy": "default-src \'self\'; object-src \'none\';'
        ' frame-ancestors \'none\'",'
        '"content-security-policy": "default-src \'self\'; object-src \'self\';'
        ' frame-ancestors \'none\'"}}]}' % SCHEMA, encoding="utf-8")
    findings, stats = pchd.audit(raw.read_text(encoding="utf-8"))
    assert [f["law"] for f in findings] == ["M1", "O1"], findings
    assert stats["csp_headers"] == 1

    # a serialized CSP LIST: each policy enforced independently (CSP3 §8.1)
    listed = _config(tmp_path, [_site(
        "list", "default-src 'self'; object-src 'none'; frame-ancestors 'none',"
                " default-src 'self'; object-src 'none'; frame-ancestors 'none';"
                " script-src-attr 'unsafe-inline'")], name="list.json")
    out = tmp_path / "report.json"
    proc = _run(listed, "--json", str(out))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema"] == pchd.SCHEMA
    assert sorted(f["law"] for f in payload["findings"]) == ["A1", "S1"]
    assert payload["advisories"] == 1
    assert payload["errors"] == 1
    assert payload["stats"]["policies"] == 2
    # A1 alone is rc-neutral without --strict
    advisory_only = _config(tmp_path, [_site(
        "adv", "object-src 'none'; frame-ancestors 'none',"
               " object-src 'none'; frame-ancestors 'none'")], name="adv.json")
    assert _run(advisory_only).returncode == 0
    assert _run(advisory_only, "--strict").returncode == 1
    # a report-only policy enforces nothing and is not read here
    ro = _config(tmp_path, [{"name": "ro", "url": "https://example.test/ro/",
                             "headers": {"Content-Security-Policy-Report-Only":
                                         "default-src 'self'; "
                                         "script-src-attr 'unsafe-inline'"}}],
                 name="ro.json")
    findings, stats = pchd.audit(ro.read_text(encoding="utf-8"))
    assert findings == [] and stats["csp_headers"] == 0
