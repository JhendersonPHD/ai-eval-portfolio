#!/usr/bin/env python3
"""W486 offline tests for scripts/css_dangling_class_cli.py (no network)."""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "css_dangling_class_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("cdq_w486", CLI)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cdq_w486"] = mod
    spec.loader.exec_module(mod)
    return mod

def audit(mod, tmp, html, css=True, css_text=".real {}", name="p.html"):
    tmp = Path(tmp)
    (tmp / "site").mkdir(exist_ok=True)
    if css:
        (tmp / "site" / "a.css").write_text(css_text, encoding="utf-8")
    (tmp / "site" / name).write_text(
        f"<!doctype html><html><head><title>t</title></head><body>{html}"
        "</body></html>", encoding="utf-8")
    return mod.audit(["site"], tmp, [])




def laws(rep):
    return sorted(r["law"] for r in rep["findings"])


# ------------------------------------------------------------------ D1

def test_D1_dangling_with_near_miss(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td, '<div class="rifpm-celltd x-real"></div>',
                    css_text=".rifpm-cell {} .x-real {}")
        assert laws(rep) == ["D1"]
        r = rep["findings"][0]
        assert r["class"] == "rifpm-celltd" and r["near_miss"] == "rifpm-cell"
        assert rep["summary"]["fail"] == 1


def test_defined_nowhere_far_from_any_class(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td, '<div class="zzq-unique-token"></div>',
                    css_text=".totally-different {}")
        assert laws(rep) == ["D1"]
        assert rep["findings"][0]["near_miss"] is None


def test_inline_style_own_page_passes(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td,
                    "<style>.local-thing{color:red}</style>"
                    '<div class="local-thing"></div>', css_text="")
        assert not rep["findings"]
        assert rep["summary"]["pass"] == 1


def test_css_comment_not_definition(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td, '<div class="ghosty"></div>',
                    css_text="/* .ghosty was removed */ .other {}")
        assert laws(rep) == ["D1"]          # commented-out defs do not count


def test_script_body_class_not_usage(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td,
                    '<div class="ok"></div><script>var s="<p class='
                    '\'tpl-only\"></p>";</script><style>.ok{}</style>')
        assert not rep["findings"]          # tpl-only is inside <script>


# ------------------------------------------------------------------ D2

def test_D2_js_hook_only(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td,
                    '<div class="toggle-me"></div>'
                    "<script>el.classList.add('toggle-me');</script>",
                    css_text=".other {}")
        assert laws(rep) == ["D2"]
        assert rep["findings"][0]["kind"] == "advisory"
        assert rep["summary"]["fail"] == 0           # advisory never fails


# ------------------------------------------------------------------ D3

def test_D3_cross_page_inline(mod=None):
    mod = mod or load()
    tmp = Path(tempfile.mkdtemp(dir="/home/jonathon/scratch/wave48-tmp"))
    try:
        (tmp / "site").mkdir()
        (tmp / "site" / "a.css").write_text(".base {}", encoding="utf-8")
        (tmp / "site" / "src.html").write_text(
            "<html><body><style>.leaky{color:red}</style>"
            '<i class="leaky"></i></body></html>', encoding="utf-8")
        (tmp / "site" / "other.html").write_text(
            "<html><body><i class=\"leaky\"></i></body></html>",
            encoding="utf-8")
        rep = mod.audit(["site"], tmp, [])
        assert laws(rep) == ["D3"]
        assert rep["findings"][0]["cross_page"] == "site/src.html"
        assert rep["summary"]["fail"] == 0
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ --allow

def test_allow_regex_safelist(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep = audit(mod, td, '<div class="tailwind-ish x-real"></div>',
                    css_text=".x-real {}")
        assert laws(rep) == ["D1"]
        rep2 = mod.audit(["site"], Path(td), [__import__("re").compile(r"^tailwind-")])
        assert not rep2["findings"]


# ---------------------------------------------------------------- lev

def test_lev_and_prefix_tie(mod=None):
    mod = mod or load()
    assert mod.lev("abc", "abc") == 0
    assert mod.lev("celltd", "cell") <= 3
    assert mod.lev("abcdefg", "zz") == 3            # capped: len delta > 2
    assert mod.near_miss("ablk", {"ablka", "zblk"}) == "ablka"  # dist 1 each, prefix wins
    assert mod.near_miss("ablk", {"zblk"}) == "zblk"
    assert mod.near_miss("ablk", {"totally-unrelated"}) is None
    assert mod.near_miss("kvsl-barx", {"kvsl-bar", "zxsl-bar"}) == "kvsl-bar"


def test_determinism_page_order(mod=None):
    mod = mod or load()
    with tempfile.TemporaryDirectory() as td:
        rep1 = audit(mod, td, '<p class="qwerty"></p>')
        rep2 = audit(mod, Path(td), '<p class="qwerty"></p>')  # same dir reuse
        assert json.dumps(rep1, sort_keys=True) == json.dumps(rep2, sort_keys=True)


# ---------------------------------------------------------------- CLI

def run_cli(args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def test_cli_rc_strict_writers_inputlaw(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "a.css").write_text(".def'd{}".replace("'", ""),
                                             encoding="utf-8")
    (tmp_path / "site" / "p.html").write_text(
        "<html><body><i class=\"defd dangler\"></i></body></html>",
        encoding="utf-8")
    (tmp_path / "site" / "a.css").write_text(".defd{}", encoding="utf-8")
    p = run_cli(["--repo", str(tmp_path), "--json"])
    assert p.returncode == 1
    d = json.loads(p.stdout)
    assert d["schema"] == "l3-portfolio/css-dangling-class/v1"
    assert [r["law"] for r in d["findings"]] == ["D1"]
    assert d["findings"][0]["class"] == "dangler"
    # strict flips advisory-only pages to rc1
    (tmp_path / "site" / "p.html").write_text(
        "<html><body><i class=\"defd\"></i><script>x('hooky');"
        "el.classList.add('hooky');</script><i class=\"hooky\"></i>"
        "</body></html>", encoding="utf-8")
    q = run_cli(["--repo", str(tmp_path)])
    assert q.returncode == 0
    r = run_cli(["--repo", str(tmp_path), "--strict-advisories"])
    assert r.returncode == 1
    j, m = tmp_path / "r.json", tmp_path / "r.md"
    run_cli(["--repo", str(tmp_path), "--json-out", str(j), "--md-out", str(m)])
    assert json.loads(j.read_text(encoding="utf-8"))["summary"]["counts"]["D2"] == 1
    assert "# Dangling CSS class audit" in m.read_text(encoding="utf-8")
    # InputLaw paths
    assert run_cli(["--repo", str(tmp_path / "gone")]).returncode == 2
    empty = tmp_path / "e"
    (empty / "site").mkdir(parents=True)
    assert run_cli(["--repo", str(empty)]).returncode == 2
    bad = run_cli(["--repo", str(tmp_path), "--allow", "["])
    assert bad.returncode == 2 and "InputLaw" in bad.stderr


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    import tempfile as _t
    for fn in fns:
        if "tmp_path" in fn.__code__.co_varnames[:fn.__code__.co_argcount]:
            with _t.TemporaryDirectory() as d:
                fn(Path(d))
        else:
            fn()
        print("ok", fn.__name__)
    print("ALL PASS", len(fns))
