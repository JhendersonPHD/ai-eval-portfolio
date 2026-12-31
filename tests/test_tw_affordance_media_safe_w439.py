"""Wave 439 — .tw scroll-affordance gate (media-safe, reset-aware).

Every 87 `.tw` page must actually SHOW its horizontal scroll: either the
canonical W404 scrolling-shadows pair (`no-repeat local` covers + `no-repeat
scroll` edge shadows, https://lea.verou.me/blog/2012/04/background-attachment-local/)
or an `inset -14px` scroll shadow — in a TOP-LEVEL rule (an `.tw` cue that
only exists inside `@media print` never shows on a phone), and not later
reset by a bare `background:`/`box-shadow:` on `.tw`. A cue that cannot
render is the bug W439 found in 40 case-study/lab sources.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_tw_affordance_media_safe as gate  # noqa: E402

SITE = ROOT / "site"

PAIR = (".tw{overflow-x:auto;background:"
        "linear-gradient(90deg,#0f1722 45%,transparent) left/24px 100% no-repeat local,"
        "linear-gradient(-90deg,#0f1722 45%,transparent) right/24px 100% no-repeat local,"
        "linear-gradient(90deg,transparent,#223047) left/24px 100% no-repeat scroll,"
        "linear-gradient(-90deg,transparent,#223047) right/24px 100% no-repeat scroll,#0f1722}")
BARE = ".tw{overflow-x:auto;border:1px solid #223047}"
RESET = ".tw{background:#0f1722}"
SHADOW_RESET = ".tw{box-shadow:0 1px 2px #000}"


def page(tmp_path: Path, name: str, css_texts, html=None):
    d = tmp_path / name
    d.mkdir(parents=True, exist_ok=True)
    links = ""
    for i, txt in enumerate(css_texts):
        (d / f"s{i}.css").write_text(txt)
        links += f'<link rel="stylesheet" href="s{i}.css">'
    (d / "p.html").write_text(
        html or f"<html><head>{links}</head><body><div class=\"tw\"><table></table></div></body></html>")
    return d / "p.html"


def state(tmp_path, css_texts):
    p = page(tmp_path, "pkg", css_texts)
    return gate.resolve(gate.css_sources(p))[0]


def test_live_site_green():
    assert gate.main(["--root", str(SITE)]) == 0


def test_bare_tw_rule_never_cues(tmp_path):
    assert state(tmp_path, [BARE]) is None


def test_pair_cue_passes(tmp_path):
    assert state(tmp_path, [PAIR]) is True


def test_cue_only_inside_media_print_never_cues(tmp_path):
    # The media-safe point: a cue that only exists in @media print shows on
    # nobody's phone. split_rules must skip at-rule blocks whole.
    assert state(tmp_path, ["@media print{" + PAIR + "}"]) is None


def test_media_print_reset_after_top_level_cue_still_passes(tmp_path):
    assert state(tmp_path, [PAIR, "@media print{.tw{background:#fff}}"]) is True


def test_later_bare_background_resets_the_cue(tmp_path):
    assert state(tmp_path, [PAIR, RESET]) is False


def test_inset_shadow_counts_and_reset_breaks_it(tmp_path):
    inset = ".tw{overflow-x:auto;box-shadow:inset -14px 0 14px -14px #223047}"
    assert state(tmp_path, [inset]) is True
    assert state(tmp_path, [inset, SHADOW_RESET]) is False


def test_tw_cap_class_is_not_a_tw_page(tmp_path):
    p = page(tmp_path, "cap", [BARE],
             html='<html><body><div class="tw-cap"><table></table></div></body></html>')
    assert not gate.has_tw_class(p.read_text())
    assert gate.main(["--root", str(p.parent)]) == 0  # 0 pages checked


def test_main_cli_flags_bare_cue_page(tmp_path, capsys):
    d = tmp_path / "root"
    d.mkdir()
    (d / "p.html").write_text('<link rel="stylesheet" href="s.css"><div class="tw"></div>')
    (d / "s.css").write_text(BARE)
    assert gate.main(["--root", str(d)]) == 1
    assert "AFFORD p.html" in capsys.readouterr().out


def test_unknown_root_exit_2(capsys):
    assert gate.main(["--root", "/nonexistent-zzz"]) == 2
