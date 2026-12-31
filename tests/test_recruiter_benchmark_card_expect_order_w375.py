"""Wave 375 — standalone card Expect segments follow command order."""
import importlib.util, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_real_standalone_card_passes():
    stand = _load("check_recruiter_benchmark_card")
    issues = stand.check_page(
        (ROOT / stand.PAGE).read_text(encoding="utf-8"),
        (ROOT / stand.REFERENCE).read_text(encoding="utf-8"))
    assert issues == []


def test_swapped_expect_pair_flagged():
    stand = _load("check_recruiter_benchmark_card")
    text = (ROOT / stand.PAGE).read_text(encoding="utf-8")
    ref = (ROOT / stand.REFERENCE).read_text(encoding="utf-8")
    # Swap the first two Expect segments: 498 passed before SUMMARY.
    a, b = "SUMMARY: 5 not-reproducible", "498 passed (0 failed, 0 network calls)"
    text = text.replace(a, "\x00").replace(b, a).replace("\x00", b)
    assert any("out of command order" in i for i in stand.check_page(text, ref))
