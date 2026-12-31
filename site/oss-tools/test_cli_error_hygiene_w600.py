"""W600 zero-leak, crash-safety and output-integrity contract for the two
MIT-licensed CLIs the W597/W598 sweeps left unhardened: rouge_l_gate (the
card-cited scorer, ft7 W426 + et1 W1573) and exec_summary_gate (the
case-study auditor, ft7 W425).

The variant this wave takes is deliberately different from W597/W598. Those
batteries swept argparse knobs and JSON field values across scoring gates.
This one targets the channels those sweeps could not see:

D1 (leak, CWE-209): rouge_l_gate called ``json.loads(Path(...).read_text())``
inline and printed the caught exception, so ``--input /path/that/leaks.json``
answered ``error: [Errno 2] No such file or directory: '<the whole path>'``,
and a non-UTF-8 file answered ``can't decode byte 0xff``. exec_summary_gate
printed the same OSError text for ``--file``/``--dir``. Both now report the
fault class with static text; the argv knobs go through _ArgParser so even
argparse never quotes a token.

D2 (crash): the documented contract is rc 2 on a bad input. A directory
passed to --file, a missing file, or a deeply-nested JSON document must
surface a clean message, never a traceback.

D3 (output forgery, the reason this wave exists): exec_summary_gate printed
the caller-supplied filename verbatim into its verdict stream, so the file
"ok\\nPASS ALL GREEN.html" — a page whose audit result is PASS — emitted an
extra line reading exactly "PASS ALL GREEN.html" for a file that does not
exist (verified live this wave). The gate also printed an 80-char excerpt of
the audited HTML into a detail line, a second injection channel from page
content itself. Names are contractual output (the verdict line identifies the
page audited), so the label is SANITIZED to one printable line, never
suppressed: legitimate names — including non-ASCII — must still render
verbatim, which the paired control tests pin.

Every positive test is paired with a control asserting the gate still works
on valid input, so a hardening change that broke normal operation fails here.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SECRET = "SECRET-LEAK-600"

ROUGE = "rouge_l_gate.py"
EXEC = "exec_summary_gate.py"

# argv knobs each gate type-converts (the channels where argparse quotes).
KNOBS = {ROUGE: ["--min-f1"], EXEC: []}

# Flags each gate takes its input through.
INPUT_FLAG = {ROUGE: "--input", EXEC: "--file"}

GOOD_PAIRS = [{"prediction": "the cat sat on the mat",
               "reference": "the cat sat on the mat"},
              {"prediction": "the cat sat", "reference": "the cat sat on mat"}]

SUMMARY = "CS 99 - Demo: 42.0 tok/s measured on 2 nodes. | https://example.com/x.html"
GOOD_PAGE = (f'<h1>Demo</h1>\n<button data-cite="{SUMMARY}">Copy</button>\n'
             f'<pre class="cite-pre">{SUMMARY}</pre>\n'
             '<div class="tw" tabindex="0" role="region" aria-label="Scrollable '
             'data table"><table><tr><td>1</td></tr></table></div>')
BAD_PAGE = "<h1>Demo</h1><p>no exec summary here 42.0</p>"

# Filenames that must survive UNCHANGED: the verdict line names the page.
SAFE_NAMES = ["demo.html", "a-b_c.d.html", "case study.html",
              "streaming-voice_vision.taint-a11y.html", "x" * 64 + ".html",
              "ünïcödé-PASS.html"]

# Filenames that must never split one verdict line into two (CWE-117).
# NUL is absent on purpose: POSIX forbids it in a pathname, so an
# embedded-NUL argv token never reaches main().
FORGE_NAMES = [
    "ok\nPASS ALL GREEN.html",        # the exact verified forgery
    "ok\rPASS ALL GREEN.html",        # CR: terminal cursor-return forgery
    "ok\x0b\x0cPASS ALL GREEN.html",  # vertical tab / form feed
    "ok\u0085PASS ALL GREEN.html",    # NEL (C1)
    "ok\u2028PASS ALL GREEN.html",    # Unicode LINE SEPARATOR
    "ok\u2029PASS ALL GREEN.html",    # Unicode PARAGRAPH SEPARATOR
    "ok\x01\x02PASS ALL GREEN.html",  # C0 controls
    "ok\t- PASS ALL GREEN.html",      # column injection mimicking a detail
    "  ok-lead.html",                 # leading whitespace shifts the column
    "ok-trail.html ",                 # trailing whitespace
]

# splitlines() sensitive characters; none may survive into the verdict stream.
_LINE_BREAKERS = ("\n", "\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85",
                  "\u2028", "\u2029")


def run(gate: str, argv: list[str], timeout: float = 60.0):
    """Invoke a gate CLI as a subprocess; return (rc, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, str(HERE / gate), *argv],
        capture_output=True, text=True, timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def is_verdict(line: str) -> bool:
    return line.startswith(("PASS ", "FAIL ", "  - "))


# --- D1: paths, tokens and file content must never be echoed ---------------

@pytest.mark.parametrize("gate,kind,expect_rc", [
    (ROUGE, "missing", 2), (ROUGE, "directory", 2),
    (ROUGE, "bad_json", 2), (ROUGE, "binary", 2), (ROUGE, "deep", 2),
    (EXEC, "missing", 2), (EXEC, "directory", 2),
    # exec audits whatever bytes are there: a garbage page FAILS the audit
    # (rc 1) instead of parsing it; either way the fault text is value-free.
    (EXEC, "bad_json", 1), (EXEC, "binary", 1),
])
def test_input_faults_never_echo_the_path_or_content(gate, kind, expect_rc, tmp_path):
    # For exec's rc-1 kinds the gate renders the page name as its verdict
    # label (contractual output, cf. W598 tool names), so the fixture file
    # gets a benign name there; the secret lives in the PATH and the BYTES.
    leaky_name = expect_rc == 2 or gate == ROUGE
    target = tmp_path / (f"{SECRET}.dat" if leaky_name else "fault.dat")
    if kind == "directory":
        target.mkdir()
    elif kind == "bad_json":
        target.write_text('[{"prediction": "' + SECRET + '",}', encoding="utf-8")
    elif kind == "binary":
        target.write_bytes(b"\xff\xfe" + SECRET.encode())
    elif kind == "deep":
        target.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
    rc, out, err = run(gate, [INPUT_FLAG[gate], str(target)])
    assert SECRET not in out and SECRET not in err, (out, err)
    assert str(tmp_path) not in err, err
    assert "0xff" not in err and "0xfe" not in err, err
    assert "RecursionError" not in err, err
    assert "Traceback" not in err, err
    assert rc == expect_rc, (rc, out, err)


@pytest.mark.parametrize("gate", [ROUGE, EXEC])
def test_unknown_flag_never_echoes_the_flag_name(gate):
    argv = ["--demo"] if gate == ROUGE else ["--dir", str(HERE.parent / "case-studies")]
    rc, out, err = run(gate, [*argv, f"--unknown-{SECRET}"])
    assert SECRET not in out and SECRET not in err, (out, err)
    assert "Traceback" not in err, err
    assert rc == 2, (rc, out, err)


@pytest.mark.parametrize("gate,knob", [(g, k) for g, ks in KNOBS.items() for k in ks])
def test_argv_knob_rejects_without_quoting(gate, knob):
    """D1 argv + D2: argparse type conversion must withhold the token."""
    rc, out, err = run(gate, ["--demo", knob, SECRET])
    assert SECRET not in out and SECRET not in err, (out, err)
    assert "Traceback" not in err, err
    assert rc == 2, err


@pytest.mark.parametrize("bad", ["nan", "inf", "-inf", "1e400", "10**400",
                                 "Nan", "iNf", " 1 . 0 "])
def test_rouge_min_f1_never_quotes_an_arbitrary_token(bad):
    """float() accepts exotic spellings; only a canonical float may print."""
    rc, out, err = run(ROUGE, ["--demo", "--min-f1", bad])
    assert "Traceback" not in err and "OverflowError" not in err, err
    if "got " in err:
        tail = err.split("got ")[-1].strip()
        float(tail)  # a canonical number, not the raw argv spelling
        assert tail not in ("Nan", "iNf", " 1 . 0 ", "1e400"), tail
    assert rc == 2, (rc, out, err)


def test_rouge_non_string_pair_fails_by_index_not_by_echo(tmp_path):
    doc = tmp_path / "pairs.json"
    doc.write_text(json.dumps([{"prediction": 911911911911,
                                "reference": SECRET}]), encoding="utf-8")
    rc, out, err = run(ROUGE, ["--input", str(doc)])
    assert SECRET not in out and SECRET not in err, (out, err)
    assert "911911911911" not in err, err
    assert "Traceback" not in err and "TypeError" not in err, err
    assert rc == 2, (rc, out, err)


@pytest.mark.parametrize("body", ["[]", "{}", '{"a": 1}', '"just a string"',
                                  "[1, 2]", "[null]"])
def test_rouge_malformed_documents_are_clean_usage_failures(tmp_path, body):
    doc = tmp_path / "shape.json"
    doc.write_text(body, encoding="utf-8")
    rc, out, err = run(ROUGE, ["--input", str(doc)])
    assert "Traceback" not in err, err
    assert rc == 2, (body, rc, out, err)


# --- D2: usage faults exit 2, no traceback ---------------------------------

def test_rouge_no_argument_is_a_clean_usage_error():
    rc, out, err = run(ROUGE, [])
    assert "Traceback" not in err, err
    assert rc == 2, (rc, out, err)


def test_exec_empty_dir_is_a_clean_usage_error(tmp_path):
    rc, out, err = run(EXEC, ["--dir", str(tmp_path / "nothing")])
    assert "Traceback" not in err, err
    assert "nothing" not in err, err
    assert rc == 2, (rc, out, err)


# --- D3: verdict-stream integrity -------------------------------------------

@pytest.mark.parametrize("name", FORGE_NAMES)
def test_filename_cannot_forge_a_verdict_line(name, tmp_path):
    """One audited file yields exactly one verdict line, however named."""
    target = tmp_path / name
    target.write_text(GOOD_PAGE, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(target)])
    lines = out.splitlines()
    assert rc == 0, (out, err)
    assert len(lines) == 1, out
    assert lines[0].startswith("PASS "), out
    assert not any(ln.startswith("FAIL ") for ln in lines), out
    # the label is one printable line; no splitlines-sensitive char survives
    label = lines[0][len("PASS "):]
    assert not any(ch in label for ch in _LINE_BREAKERS), repr(label)
    assert label.strip() == label, repr(label)


@pytest.mark.parametrize("name", FORGE_NAMES)
def test_forged_names_still_identify_the_page_in_json_mode(name, tmp_path):
    """Sanitizing must not lose the file: --as-json keys must be unique/1:1."""
    target = tmp_path / name
    target.write_text(GOOD_PAGE, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(target), "--as-json"])
    assert rc == 0, (out, err)
    payload = json.loads(out)
    assert payload["passes"] is True, payload
    keys = list(payload["files"])
    assert len(keys) == 1, keys
    assert not any(ch in keys[0] for ch in _LINE_BREAKERS), repr(keys[0])


def test_two_files_cannot_be_smuggled_as_three_verdict_lines(tmp_path):
    a = tmp_path / "ok\nPASS ALL GREEN.html"
    b = tmp_path / "real.html"
    a.write_text(GOOD_PAGE, encoding="utf-8")
    b.write_text(BAD_PAGE, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(a), "--file", str(b)])
    lines = out.splitlines()
    assert rc == 1, (out, err)
    pass_lines = [ln for ln in lines if ln.startswith("PASS ")]
    fail_lines = [ln for ln in lines if ln.startswith("FAIL ")]
    assert len(pass_lines) == 1 and len(fail_lines) == 1, out
    assert all(is_verdict(ln) for ln in lines), out


def test_page_content_cannot_forge_a_verdict_line(tmp_path):
    """The HTML excerpt inside a detail line is the second injection channel."""
    page = (f'<h1>Demo</h1>\n<button data-cite="{SUMMARY}">Copy</button>\n'
            f'<pre class="cite-pre">{SUMMARY}</pre>\n'
            '<div class="tw"\nPASS EVERY PAGE\nrole="region">'
            '<table><tr><td>1</td></tr></table></div>')
    target = tmp_path / "injected.html"
    target.write_text(page, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(target)])
    lines = out.splitlines()
    assert rc == 1, (out, err)
    assert not any(ln.strip() == "PASS EVERY PAGE" for ln in lines), out
    assert not any(ln.startswith("PASS ") for ln in lines), out
    assert all(is_verdict(ln) for ln in lines), out
    assert not any(ch in out for ch in ("\x00", "\u2028", "\u2029")), repr(out)


# --- controls: hardening must not break normal operation --------------------

@pytest.mark.parametrize("name", SAFE_NAMES)
def test_legitimate_filename_still_renders_verbatim(name, tmp_path):
    """A normal page name is contractual output: sanitizing must not eat it."""
    target = tmp_path / name
    target.write_text(GOOD_PAGE, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(target)])
    assert rc == 0, (out, err)
    assert out.splitlines() == [f"PASS {name}"], (repr(out), name)


def test_exec_gate_still_passes_the_real_case_studies():
    rc, out, err = run(EXEC, ["--dir", str(HERE.parent / "case-studies")])
    assert rc == 0, out + err
    assert any(ln.startswith("PASS ") for ln in out.splitlines()), out


def test_exec_gate_still_reports_a_failing_page(tmp_path):
    target = tmp_path / "broken.html"
    target.write_text(BAD_PAGE, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(target)])
    assert rc == 1, (out, err)
    assert out.splitlines() == ["FAIL broken.html",
                                "  - missing data-cite executive summary",
                                "  - missing cite-pre fallback"], out


def test_exec_gate_still_finds_a_real_wrapper_problem(tmp_path):
    """The excerpt diagnostic must survive sanitization, just on one line."""
    page = (f'<h1>Demo</h1>\n<button data-cite="{SUMMARY}">Copy</button>\n'
            f'<pre class="cite-pre">{SUMMARY}</pre>\n'
            '<div class="tw" role="region"><table><tr><td>1</td></tr></table></div>')
    target = tmp_path / "nw.html"
    target.write_text(page, encoding="utf-8")
    rc, out, err = run(EXEC, ["--file", str(target)])
    assert rc == 1, (out, err)
    detail = [ln for ln in out.splitlines() if "tabindex/aria-label" in ln]
    assert len(detail) == 1, out
    assert '<div class="tw" role="region">' in detail[0], detail


@pytest.mark.parametrize("min_f1,expect_rc", [("0.5", 0), ("0.99", 1), ("0", 0)])
def test_rouge_demo_still_scores_and_exits_by_result(min_f1, expect_rc):
    rc, out, err = run(ROUGE, ["--demo", "--min-f1", min_f1])
    assert rc == expect_rc, (out, err)
    assert "mean_f1=0.5833" in out, out


def test_rouge_valid_input_file_still_passes(tmp_path):
    doc = tmp_path / "pairs.json"
    doc.write_text(json.dumps(GOOD_PAIRS), encoding="utf-8")
    rc, out, err = run(ROUGE, ["--input", str(doc), "--min-f1", "0.5"])
    assert rc == 0, (out, err)
    assert out.startswith("PASS"), out


def test_rouge_demo_stdout_is_byte_stable():
    """The card quotes this string; pin it so a fix cannot silently restyle it."""
    rc, out, err = run(ROUGE, ["--demo"])
    assert rc == 0, err
    assert out == "PASS mean_f1=0.5833 min_f1=0.5 n_pairs=3\n", repr(out)


def test_rouge_json_shape_is_unchanged():
    rc, out, err = run(ROUGE, ["--demo", "--json"])
    assert rc == 0, err
    payload = json.loads(out)
    assert sorted(payload) == ["mean_f1", "min_f1", "n_pairs", "pairs", "passes"]
    assert len(payload["pairs"]) == 3


# --- anti-grandfather: the guards must stay wired ---------------------------

def _module(path: str) -> ast.Module:
    return ast.parse((HERE / path).read_text(encoding="utf-8"))


def test_json_emits_are_rfc8259_strict():
    """House law W1562: no bare json.dumps in a shipped CLI (NaN/Infinity
    literals break strict parsers). Both --json surfaces must parse under
    parse_constant=raise. Covers rouge result floats + exec file dicts."""
    rc, out, err = run(ROUGE, ["--demo", "--json"])
    assert rc == 0, err
    json.loads(out, parse_constant=lambda c: (_ for _ in ()).throw(
        ValueError(f"non-strict literal: {c}")))
    target = HERE.parent / "case-studies" / "unified-kv-vulkan-inference-recovery.html"
    rc, out, err = run(EXEC, ["--file", str(target), "--as-json"])
    assert rc == 0, (out, err)
    json.loads(out, parse_constant=lambda c: (_ for _ in ()).throw(
        ValueError(f"non-strict literal: {c}")))


def test_gates_carry_the_zero_leak_guards():
    """Structural pin: main() uses the guarded parser and the safe loaders."""
    for path in (ROUGE, EXEC):
        mod = _module(path)
        assert "_ArgParser" in {n.name for n in ast.walk(mod)
                                if isinstance(n, ast.ClassDef)}, path
        main = next((n for n in ast.walk(mod)
                     if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
        assert main is not None, path
        called = {c.func.id for c in ast.walk(main)
                  if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        assert "_ArgParser" in called, path
        assert "ArgumentParser" not in called, path
        # raw file reads must go through the sanitized helpers, never inline
        attrs = {c.attr for c in ast.walk(main) if isinstance(c, ast.Attribute)}
        assert "read_text" not in attrs, path
        assert "loads" not in attrs, path
    rouge_names = {n.name for n in ast.walk(_module(ROUGE))
                   if isinstance(n, ast.FunctionDef)}
    exec_names = {n.name for n in ast.walk(_module(EXEC))
                  if isinstance(n, ast.FunctionDef)}
    assert "_load_input" in rouge_names, ROUGE
    assert "_read_page" in exec_names and "_safe_label" in exec_names, EXEC


def test_loader_helpers_never_interpolate_the_path():
    """A bare {path}/{e}/{exc} inside an f-string would re-open the leak.

    Attribute reads (exc.lineno) are fine: numbers, not values. OSError and
    the raw text operand may not be bound at all — `raise ... from None`
    keeps the traceback off stderr either way.
    """
    for path, helper in ((ROUGE, "_load_input"), (EXEC, "_read_page")):
        mod = _module(path)
        fn = next(n for n in ast.walk(mod)
                  if isinstance(n, ast.FunctionDef) and n.name == helper)
        for handler in ast.walk(fn):
            if isinstance(handler, ast.ExceptHandler):
                for node in ast.walk(handler):
                    if isinstance(node, ast.FormattedValue) \
                            and isinstance(node.value, ast.Name):
                        assert node.value.id not in ("path", "text"), \
                            f"{path}:{helper} interpolates a raw operand"
                        if handler.name:
                            assert node.value.id != handler.name, \
                                f"{path}:{helper} interpolates the exception"
                        assert not (isinstance(handler.type, ast.Name)
                                   and handler.type.id == "OSError"
                                   and handler.name), \
                            f"{path}:{helper} binds the OSError value"
