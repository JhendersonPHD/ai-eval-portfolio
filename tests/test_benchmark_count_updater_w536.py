"""W536: benchmark-card counts are tool-derived, and the reproducible
command snippets stay air-gap safe.

Part 1 pins ops/update_benchmark_counts.py: it is the W534-B cure for the
hand-edit moving target (5,212 -> 5,215 -> 5,218 -> 5,220 in three days of
sibling waves). The updater must be idempotent, must rewrite ONLY the
comma-formatted count (never the `measured <date>` literal the W821
live-count test pins), and --check must exit 1 exactly on drift.

Part 2 is the strict L2/L3 air-gap pin for the focus page content: every
click-to-copy verification command on the four recruiter pages must be a
local, offline, zero-key command whose target actually exists in the repo.
A future wave pasting `curl ... | python3 -` into a card would otherwise
publish a non-reproducible "audit me" claim to recruiters.
"""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]

_spec = importlib.util.spec_from_file_location(
    "w536_updater", ROOT / "ops" / "update_benchmark_counts.py")
updater = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(updater)

FOOT = "5,220 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30"


def _page_with(count_text):
    return (f"<p>pytest -q collects more ({count_text}) "
            f"&mdash; re-run to re-verify.</p>")


def test_sync_replaces_only_the_number():
    text = updater.sync_text(_page_with(FOOT), "5,999")
    assert "5,999 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30" in text
    assert "5,220" not in text
    assert "&mdash; re-run" in text  # surrounding prose untouched


def test_sync_is_idempotent():
    once = updater.sync_text(_page_with(FOOT), "5,223")
    assert updater.sync_text(once, "5,223") == once


def test_check_mode_exits_one_on_drift_zero_on_sync(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT", tmp_path)
    for name in updater.PAGES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(_page_with(FOOT), encoding="utf-8")
    assert updater.main(["--check", "--live", "5,223"]) == 1   # drift
    for name in updater.PAGES:                                  # --check never writes
        assert FOOT in (tmp_path / name).read_text(encoding="utf-8")
    assert updater.main(["--live", "5,223"]) == 0               # sync
    assert updater.main(["--check", "--live", "5,223"]) == 0    # clean after


def test_cli_sync_at_head_is_immediately_stable():
    # end-to-end on the real tree: sync exits 0, an immediate re-check is
    # clean. Card-vs-live equality itself is pinned by W821; not re-pinned
    # here (siblings add tests hourly, so a raw equality assert here would
    # reintroduce the moving target this file exists to kill).
    assert updater.main([]) == 0
    assert updater.main(["--check"]) == 0


NETWORK_TOKENS = re.compile(r"\b(curl|wget|nc|ssh|scp)\b|pip install|npm i\b|https?://",
                            re.I)
ALLOWED = ("python3 ", "pytest ")


def _split_cmds(block):
    cmds = []
    for line in block.replace("&#10;", "\n").replace("&amp;", "&").split("\n"):
        cmds.extend(c.strip() for c in line.split("&&") if c.strip())
    return cmds


def test_copy_command_snippets_are_offline_local():
    seen = 0
    for page in PAGES:
        for block in re.findall(r'data-copy-cmd="([^"]*)"',
                                (ROOT / page).read_text(encoding="utf-8")):
            for cmd in _split_cmds(block):
                seen += 1
                assert not NETWORK_TOKENS.search(cmd), f"{page}: networked cmd {cmd!r}"
                assert cmd.startswith(ALLOWED), f"{page}: disallowed cmd {cmd!r}"
                for tok in cmd.split()[1:]:
                    if tok.endswith(".py") or tok.startswith(("../", "matcher-bench/")):
                        target = (ROOT / tok).resolve()
                        assert target.exists(), f"{page}: snippet target missing {tok}"
    assert seen >= 7  # index 1 + proof-matrix 1 + recruiter-pack 4 + guide 1
