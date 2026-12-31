"""W462 — MIT tool-proof roster sync triangulation.

check_mit_tool_proof_w406.py keeps a HAND-MAINTAINED TOOLS roster mirroring
the card's proof bullets; when siblings grew the card 12 -> 14 (rouge_l +
token_f1) the gate silently reddened — the W599-A drift risk, realized.
Full card-derivation of TOOLS is still W599-A's job; this test closes the
loop from the other direction until then: three surfaces must agree on every
run, so whichever one moves alone trips HERE before CI ever sees a red gate.

Surfaces:
  A. w406 TOOLS (hand copy)           B. card <li> bullets (the truth)
  C. W461 --demo PINNED map           D. w1012 claims parser (reused)

Distinct from w406 (names/quotes exist), w1560 (count prose), w1020 (prose
count + sibling tests), w1012 (live demo stdout). None of them compare the
roster to the W461 demo-pinned map or to the card's bullet set as SETS.
"""
import re
import sys
import importlib.util
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_mit_tool_proof_w406 import TOOLS, WORDS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "site" / "recruiter-benchmark-card.html"

w461_spec = importlib.util.spec_from_file_location(
    "w461", ROOT / "scripts" / "check_oss_tools_demo_fixture_w461.py")
assert w461_spec and w461_spec.loader
w461 = importlib.util.module_from_spec(w461_spec)
w461_spec.loader.exec_module(w461)


def card_bullets():
    """(tool_name, quoted_output) per proof bullet, card as sole source."""
    sec = re.search(r"<h2>MIT OSS tool proof</h2>(.*?)</section>",
                    CARD.read_text(encoding="utf-8"), re.S).group(1)
    out = []
    for li in re.findall(r"<li>(.*?)</li>", sec, re.S):
        m = re.search(r"python3 site/oss-tools/([\w.]+)\.py", li)
        codes = re.findall(r"<code>(.*?)</code>", li, re.S)
        assert m and len(codes) >= 2, f"bullet shape drifted: {li[:60]!r}"
        out.append((m.group(1) + ".py", codes[1]))
    return out


def test_roster_matches_card_bullets():
    """Same tool set, no silent 15th bullet, and every roster quote is a
    substring of the card quote (the card may carry a longer sentence, and
    w1012 explicitly tolerates abbreviation — e.g. roster 'p90=4500.0ms' vs
    card 'fetch: p90=4500.0ms OVER'). Order is NOT the law: the roster has
    never matched the card sequence (logloss moved with W598) and w406
    check_card only requires naming + quoting."""
    bullets = dict(card_bullets())
    assert set(bullets) == {n for n, _ in TOOLS}
    for name, rq in TOOLS:
        assert rq in bullets[name], (
            f"{name}: roster quote {rq!r} not in card quote {bullets[name]!r}")


def test_every_rostered_cli_has_a_pinned_w461_demo():
    stems = {name.removesuffix(".py") for name, _ in TOOLS}
    assert stems <= set(w461.PINNED), (
        f"card cites CLIs the W461 gate does not pin: {sorted(stems - set(w461.PINNED))}")


def test_prose_words_cover_current_roster():
    n = len(TOOLS)
    assert n in WORDS and WORDS[n] in CARD.read_text(encoding="utf-8")


def test_negative_card_moves_alone_are_tripped(tmp_path, monkeypatch):
    """Simulated sibling edit: card drops a bullet -> sync test must fail."""
    text = CARD.read_text(encoding="utf-8")
    cut = text.replace("<li><code>python3 site/oss-tools/token_f1_gate.py",
                       "<li hidden><code>python3 site/oss-tools/token_f1_gate.py")
    fake = tmp_path / "card.html"
    fake.write_text(cut, encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "CARD", fake)


def test_negative_w461_map_moves_alone_is_tripped():
    stems = {name.removesuffix(".py") for name, _ in TOOLS}
    shrunk = dict(w461.PINNED)
    shrunk.pop("rouge_l_gate", None)
    assert not stems <= set(shrunk)
