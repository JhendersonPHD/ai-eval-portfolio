"""Wave 374 — every site table sits in a keyboard-focusable .tw scroll region."""
import importlib.util, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


WRAPPED = ('<div class="tw" tabindex="0" role="region" '
           'aria-label="Table, scroll horizontally on small screens">'
           '<table><tr><td>x</td></tr></table></div>')


def test_wrapped_table_passes():
    assert _load("check_table_scroll_w374").check(WRAPPED) == []


def test_bare_table_flagged():
    assert _load("check_table_scroll_w374").check("<table><tr><td>x</td></tr></table>")


def test_wrap_is_idempotent_and_wraps():
    wrap = _load("wrap_bare_tables_w374")
    once, n1 = wrap.wrap("<table><tr><td>x</td></tr></table>")
    assert n1 == 1 and 'class="tw"' in once and once.rstrip().endswith("</div>")
    twice, n2 = wrap.wrap(once)
    assert n2 == 0 and twice == once


def test_real_site_all_tables_wrapped():
    checker = _load("check_table_scroll_w374")
    for p in sorted((ROOT / "site").glob("*.html")):
        assert checker.check(p.read_text(encoding="utf-8")) == [], p.name
