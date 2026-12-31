"""W908: every published benchmark card passes its own checker, not just
regex tuple parity (W412). Runs check_benchmark_card.check_page on the
four audit-90s pages and check_recruiter_benchmark_card.check_page on
the standalone card against the real files on disk.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _issues(out):
    return out[0] if isinstance(out, tuple) else out


def test_all_five_cards_pass_their_checkers():
    main = _load("check_benchmark_card")
    stand = _load("check_recruiter_benchmark_card")
    for page in main.PAGES[:4]:
        assert _issues(main.check_page((ROOT / page).read_text(encoding="utf-8"))) == [], page
    assert stand.check_page(
        (ROOT / stand.PAGE).read_text(encoding="utf-8"),
        (ROOT / stand.REFERENCE).read_text(encoding="utf-8")) == []


def test_checker_flags_pinned_date_mismatch():
    import datetime, re
    main = _load("check_benchmark_card")
    text = (ROOT / "site/index.html").read_text(encoding="utf-8")
    m = re.search(r"verified (\d{4}-\d{2}-\d{2})", text)
    assert m, "no pinned verified date on index.html"
    prev = (datetime.date.fromisoformat(m.group(1)) - datetime.timedelta(days=1)).isoformat()
    mutated = text.replace(f"verified {m.group(1)}", f"verified {prev}", 1)
    assert mutated != text
    assert any("pinned-subset verified date" in i for i in _issues(main.check_page(mutated)))
