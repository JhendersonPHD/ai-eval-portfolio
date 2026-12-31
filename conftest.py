"""Root pytest compatibility hooks for headless / standalone CI checkouts.

On Thor (full Work2027/l3-portfolio monorepo with Playwright installed), every
test executes unchanged. On a standalone GitHub Actions ubuntu-latest checkout
(no Playwright browser package and no sibling l3-portfolio/{scripts,oss-tools,
h3-clips} directories), environment-coupled tests are skipped cleanly at
collection time with an explicit reason instead of aborting collection or
failing on missing Playwright or sibling monorepo files.

Set PORTFOLIO_CI_STANDALONE=1 locally to simulate a standalone CI checkout.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
try:
    HAS_PLAYWRIGHT = importlib.util.find_spec("playwright") is not None
except ModuleNotFoundError:
    HAS_PLAYWRIGHT = False
FORCE_STANDALONE = os.environ.get("PORTFOLIO_CI_STANDALONE") == "1"
HAS_OUTER_L3 = (
    (not FORCE_STANDALONE)
    and (REPO.parent / "oss-tools").is_dir()
    and (REPO.parent / "h3-clips").is_dir()
)

_OUTER_REF_RE = re.compile(
    r'(?:REPO|ROOT|HERE)\.parent\s*/\s*["\'](?:scripts|oss-tools|h3-clips)["\']'
    r'|parent\.parent\.parent\s*/\s*["\'](?:scripts|oss-tools|h3-clips)["\']'
    r'|parents\[2\]\s*/\s*["\'](?:scripts|oss-tools|h3-clips)["\']'
    r'|L3_SCRIPTS\s*=|OUTER_SCRIPTS\s*=|H3_CLIPS\s*='
    r'|l3-portfolio/(?:scripts|oss-tools|h3-clips)'
)
_PW_REF_RE = re.compile(r"\b(?:from\s+playwright\b|import\s+playwright\b|sync_playwright|async_playwright)")
_OUTER_CACHE: dict[Path, bool] = {}
_PW_CACHE: dict[Path, bool] = {}


def _read_cached(path: Path, cache: dict[Path, bool], regex: re.Pattern[str]) -> bool:
    cached = cache.get(path)
    if cached is not None:
        return cached
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        cache[path] = False
        return False
    hit = bool(regex.search(src))
    cache[path] = hit
    return hit


def pytest_collection_modifyitems(config, items):
    skip_outer = (
        None
        if HAS_OUTER_L3
        else pytest.mark.skip(
            reason="requires outer Work2027/l3-portfolio monorepo (standalone CI checkout)"
        )
    )
    skip_pw = (
        None
        if HAS_PLAYWRIGHT
        else pytest.mark.skip(reason="playwright not installed in headless CI")
    )
    if skip_outer is None and skip_pw is None:
        return
    for item in items:
        mod_path = Path(str(item.fspath))
        if skip_outer is not None and _read_cached(mod_path, _OUTER_CACHE, _OUTER_REF_RE):
            item.add_marker(skip_outer)
        if skip_pw is not None and _read_cached(mod_path, _PW_CACHE, _PW_REF_RE):
            item.add_marker(skip_pw)
