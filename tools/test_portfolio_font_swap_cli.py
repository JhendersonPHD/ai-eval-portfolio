#!/usr/bin/env python3
"""test_portfolio_font_swap_cli.py — W386 targeted tests for
tools/portfolio_font_swap_cli.py (@font-face font-display policy).
tmp_path fixtures only; offline; no clock."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_font_swap_cli as m  # noqa: E402

CLI = Path(__file__).resolve().parent / "portfolio_font_swap_cli.py"
EX = Path(__file__).resolve().parent / "portfolio_font_swap_examples"

# the FIRST-match regex tools/check_webfont_hints.py (W358 W3) actually runs,
# verbatim from that file, to prove the fail-open hole this CLI closes.
W358_RE = re.compile(r"font-display\s*:\s*([A-Za-z-]+)", re.I)


def css(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def audit(path):
    return m.audit_files([Path(path)])


def laws(payload):
    return {f["law"] for f in payload["findings"]}


def run_cli(*argv):
    return subprocess.run([sys.executable, str(CLI), *argv],
                          capture_output=True, text=True)


# ---------- law firing ----------------------------------------------------

def test_d1_invalid_typo(tmp_path):
    p = css(tmp_path, "a.css",
            "@font-face{font-family:X;src:url(x.woff2);font-display:swape}")
    pay = audit(p)
    assert pay["rc"] == 1 and laws(pay) == {"D1"}
    assert "UA drops" in pay["findings"][0]["detail"]
    # face had an all-invalid descriptor -> effective auto (blocking census)
    assert pay["census"]["faces_effective_blocking"] == 1
    assert pay["census"]["descriptors_invalid"] == 1


def test_d1_important_is_invalid_value(tmp_path):
    p = css(tmp_path, "a.css",
            "@font-face{font-family:X;src:url(x.woff2);"
            "font-display:swap !important}")
    pay = audit(p)
    assert laws(pay) == {"D1"}          # not a bare keyword -> dropped


def test_d2_outside_face_misplaced(tmp_path):
    p = css(tmp_path, "a.css",
            ":root{font-display:block}\nbody{color:red}")
    pay = audit(p)
    assert laws(pay) == {"D2"}
    assert pay["census"]["decls_misplaced"] == 1
    assert pay["census"]["faces_total"] == 0
    assert pay["findings"][0]["line"] == 1


def test_d3_shadowed_effective_last_valid(tmp_path):
    p = css(tmp_path, "a.css",
            "@font-face{font-family:X;src:url(x.woff2);"
            "font-display:swap;font-display:block}")
    pay = audit(p)
    assert laws(pay) == {"D3"}          # single face -> no family split
    assert "effective 'block'" in pay["findings"][0]["detail"]
    assert pay["census"]["faces_shadowed"] == 1
    assert pay["census"]["faces_effective_blocking"] == 1


def test_d4_same_family_split(tmp_path):
    p = css(tmp_path, "a.css",
            '@font-face{font-family:"Slate";src:url(a.woff2);'
            'font-display:swap}\n'
            '@font-face{font-family:"Slate";src:url(b.woff2);'
            'font-weight:700}')          # missing -> auto -> split
    pay = audit(p)
    assert laws(pay) == {"D4"}
    assert pay["findings"][0]["key"] == "slate"
    assert pay["census"]["faces_missing_display"] == 1   # counted, not fired


def test_d4_family_normalization_quotes_case_first_token(tmp_path):
    # "Inter" and 'INTER' fold to one family (swap vs optional -> D4 fires);
    # "Inter Fallback" is a DIFFERENT family (first token), so exactly 2
    # families and exactly 1 finding.
    p = css(tmp_path, "a.css",
            '@font-face{font-family:"Inter";src:url(a.woff2);'
            'font-display:swap}\n'
            "@font-face{font-family:'INTER';src:url(b.woff2);"
            "font-display:optional}\n"
            "@font-face{font-family:Inter Fallback, sans-serif;"
            "src:url(c.woff2);font-display:optional}")
    pay = audit(p)
    assert pay["census"]["families_total"] == 2
    assert laws(pay) == {"D4"} and pay["finding_count"] == 1
    assert pay["findings"][0]["key"] == "inter"


def test_d4_identical_policies_no_finding(tmp_path):
    p = css(tmp_path, "a.css",
            "@font-face{font-family:Inter;src:url(a.woff2);"
            "font-display:swap}\n"
            "@font-face{font-family:Inter;src:url(b.woff2);"
            "font-display:SWAP}")
    assert audit(p)["finding_count"] == 0


def test_face_without_family_census_only(tmp_path):
    # D4 needs a family; a face with none is counted, never crashes D4.
    p = css(tmp_path, "a.css", "@font-face{src:url(a.woff2);font-display:X}")
    pay = audit(p)
    assert pay["census"]["faces_no_family"] == 1
    assert laws(pay) == {"D1"} and pay["census"]["families_total"] == 0


# ---------- fail-open proof vs the existing hint tools --------------------

def _w358_would_fire(face_body):
    mm = W358_RE.search(face_body)
    return bool(mm and mm.group(1).lower() in m.BLOCKING)


def test_failopen_shadow_case(tmp_path):
    src = ("@font-face{font-family:X;src:url(x.woff2);"
           "font-display:swap;font-display:block}")
    p = css(tmp_path, "x.css", src)
    assert _w358_would_fire(src) is False          # W358 reports CLEAN
    assert _w358_would_fire("font-display:block")  # regex itself works
    assert "D3" in laws(audit(p))                  # this CLI catches it


def test_failopen_typo_case(tmp_path):
    src = ("@font-face{font-family:X;src:url(x.woff2);"
           "font-display:swape}")
    p = css(tmp_path, "x.css", src)
    assert _w358_would_fire(src) is False          # 'swape' not in {block,
    assert _w358_would_fire("font-display:block")  #  auto} -> W358 passes
    assert "D1" in laws(audit(p))                  # UA -> auto (FOIT)


def test_effective_last_valid_when_tail_invalid(tmp_path):
    # last declaration invalid -> dropped -> last VALID (swap) still rules.
    p = css(tmp_path, "a.css",
            "@font-face{font-family:X;src:url(x.woff2);"
            "font-display:swap;font-display:notakeyword}")
    pay = audit(p)
    assert laws(pay) == {"D1", "D3"}
    assert pay["census"]["faces_effective_fallbackish"] == 1
    assert pay["census"]["faces_effective_blocking"] == 0


# ---------- masking robustness --------------------------------------------

def test_url_braces_semicolons_no_phantom(tmp_path):
    src = ('@font-face{font-family:X;src:url(data:font/woff2;base64,'
           'AA{BB};font-display:block;CC==) format("woff2");'
           'font-display:swap}')
    pay = audit(css(tmp_path, "x.css", src))
    # the base64 payload hides a fake `font-display:block;` and braces; the
    # mask erases it, so exactly ONE real descriptor and ZERO findings.
    assert pay["finding_count"] == 0
    assert pay["census"]["descriptors_total"] == 1
    assert pay["census"]["faces_total"] == 1
    assert pay["census"]["decls_misplaced"] == 0
    assert pay["census"]["faces_effective_fallbackish"] == 1


def test_comment_phantom_ignored(tmp_path):
    src = ("/* font-display: block; and font-display: swape here */\n"
           "@font-face{font-family:X;src:url(a.woff2);font-display:swap}")
    pay = audit(css(tmp_path, "x.css", src))
    assert pay["finding_count"] == 0
    assert pay["census"]["descriptors_total"] == 1


def test_external_src_counted_not_fired(tmp_path):
    p = css(tmp_path, "a.css",
            "@font-face{font-family:X;src:url(https://cdn.ex/a.woff2);"
            "font-display:swap}")
    pay = audit(p)
    assert pay["finding_count"] == 0
    assert pay["census"]["external_src_faces"] == 1   # W203 F1 owns it


# ---------- HTML inline <style> -------------------------------------------

def test_html_inline_style_line_numbers(tmp_path):
    html = ("<html>\n<head>\n<style>\n"
            "@font-face{font-family:X;src:url(a.woff2);font-display:swape}"
            "\n</style>\n</head>\n"
            "<body><p>font-display: block in prose is not CSS</p></body>\n"
            "</html>")
    p = css(tmp_path, "page.html", html)
    pay = audit(p)
    assert laws(pay) == {"D1"}
    assert pay["findings"][0]["line"] == 4
    assert pay["census"]["html_files"] == 1
    assert pay["census"]["decls_misplaced"] == 0     # prose ignored


def test_html_no_style_clean(tmp_path):
    p = css(tmp_path, "p.html",
            "<html><head><title>font-display: block said in prose</title>"
            "</head><body>ok</body></html>")
    pay = audit(p)
    assert pay["finding_count"] == 0
    assert pay["census"]["faces_total"] == 0


def test_mixed_css_and_html_inputs(tmp_path):
    a = css(tmp_path, "a.css", "@font-face{font-family:Q;src:url(a.w);font-display:swap}")
    b = css(tmp_path, "b.html",
            "<html><style>@font-face{font-family:Q;src:url(b.w);"
            "font-display:optional}</style></html>")
    pay = m.audit_files([a, b])
    assert pay["census"]["files_scanned"] == 2
    assert pay["census"]["css_files"] == 1 and pay["census"]["html_files"] == 1
    assert laws(pay) == {"D4"} and pay["findings"][0]["key"] == "q"


# ---------- input law / CLI plumbing --------------------------------------

def test_rc2_no_inputs():
    r = run_cli()
    assert r.returncode == 2 and "no input" in r.stderr


def test_rc2_unsupported_extension(tmp_path):
    p = css(tmp_path, "x.txt", "@font-face{font-display:swape}")
    r = run_cli(str(p))
    assert r.returncode == 2 and "unsupported extension" in r.stderr


def test_rc2_missing_path(tmp_path):
    r = run_cli(str(tmp_path / "nope.css"))
    assert r.returncode == 2 and "unreadable input" in r.stderr


def test_directory_input_rc_and_schema(tmp_path):
    d = tmp_path / "sub"
    d.mkdir()
    css(d, "d.css",
        "@font-face{font-family:X;src:url(a.woff2);font-display:block}")
    r = run_cli(str(d), "--format", "json")
    # `block` is a VALID keyword: W358 W3 / budget F2 own the FOIT-policy
    # axis, so this CLI counts it (census) and fires nothing -> rc 0.
    assert r.returncode == 0, r.stderr
    pay = json.loads(r.stdout)
    assert pay["schema"] == m.SCHEMA
    assert pay["finding_count"] == 0
    assert pay["census"]["faces_effective_blocking"] == 1
    assert pay["census"]["files_scanned"] == 1


def test_json_out_file_and_determinism(tmp_path):
    src = EX / "dirty.css"
    runs = [run_cli(str(src), "--format", "json") for _ in range(3)]
    blobs = [r.stdout for r in runs]
    assert blobs[0] == blobs[1] == blobs[2]
    out = tmp_path / "o.json"
    r = run_cli(str(src), "--format", "json", "--json-out", str(out))
    assert r.returncode == 1
    pay = json.loads(out.read_text(encoding="utf-8"))
    assert pay["finding_count"] == 6 and pay["rc"] == 1


def test_dogfood_corpus(tmp_path):
    clean = audit(EX / "clean.css")
    assert clean["rc"] == 0 and clean["finding_count"] == 0
    assert clean["census"]["faces_total"] == 4
    assert clean["census"]["faces_effective_blocking"] == 1  # auto, counted
    dirty = audit(EX / "dirty.css")
    assert dirty["rc"] == 1
    assert dirty["by_law"] == {"D1": 2, "D2": 1, "D3": 1, "D4": 2}
    # every dirty.css finding anchors a real line: D1/D2 point at the
    # offending font-display declaration, D3 at its @font-face opener.
    lines = (EX / "dirty.css").read_text(encoding="utf-8").splitlines()
    for f in dirty["findings"]:
        if f["law"] in ("D1", "D2"):
            assert "font-display" in lines[f["line"] - 1], (f["law"], f["line"])
        elif f["law"] == "D3":
            assert "@font-face" in lines[f["line"] - 1], (f["law"], f["line"])


def test_sorted_by_law_file_line(tmp_path):
    a = css(tmp_path, "a.css", "@font-face{font-family:Z;src:url(a.w);"
                               "font-display:block}")          # clean
    b = css(tmp_path, "b.css", "@font-face{font-family:Z;src:url(b.w);"
                               "font-display:fine}")          # D1 + split D4
    pay = m.audit_files([a, b])
    keys = [(f["law"], f["key"], f["line"]) for f in pay["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0] <= keys[-1][0]
