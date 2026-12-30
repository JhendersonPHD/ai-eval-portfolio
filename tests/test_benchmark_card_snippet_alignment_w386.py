"""W386 — snippet/label alignment pins for the audit-90s cards.

Regression class: a wave rewrote recruiter-pack step-3 to a different tool
(scripts/check_leak_hygiene.py --json) while its copy button label still said
"preflight dry-run command", breaking the 4-page parity the W802/W805/W809/
W1317/W1321/W1326/W1332 pins hold. These tests are parse-driven: every
card's <code>, its data-copy-cmd, and its Expect line must agree with each
other and with the canonical COMMANDS, on all four pages.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
HTML = {n: (SITE / n).read_text(encoding="utf-8") for n in PAGES}

COMMANDS = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]
# label keyword -> command keyword that must appear in that button's cmd
LABEL_CMD_KEYS = [
    ("benchmark summary", "run_all_benchmarks.py --summary"),
    ("pytest suite", "pytest -q"),
    ("preflight", "preflight_publish_audit.py --dry-run"),
]


def _audit90(html):
    i = html.find('id="audit-90s"')
    assert i > 0
    return html[i:html.find("</section>", i)]


def _dec(s):
    return (s.replace("&#10;", "\n").replace("&amp;", "&")
             .replace("&middot;", "·").replace("&mdash;", "—"))


def test_no_leak_hygiene_snippet_left_in_any_card():
    for name in PAGES:
        assert "check_leak_hygiene" not in _audit90(HTML[name]), name


def test_copy_buttons_labels_match_their_commands():
    # A button labelled "preflight dry-run command" must copy a preflight
    # command; W1343 shipped a preflight label on a leak-hygiene command.
    for name in PAGES:
        pairs = re.findall(
            r'data-copy-cmd="([^"]+)"[^>]*data-copy-label="([^"]+)"',
            _dec(_audit90(HTML[name])))
        assert pairs, name
        for cmd, label in pairs:
            low = label.lower()
            for want_label, want_cmd in LABEL_CMD_KEYS:
                if want_label in low:
                    assert want_cmd in cmd, (name, label, cmd)



def test_combined_copy_cmd_equals_command_list_in_order():
    for name in PAGES:
        m = re.search(r'data-copy-cmd="([^"]+)"', _dec(_audit90(HTML[name])))
        assert m, name
        assert m.group(1).splitlines() == COMMANDS, name


def test_recruiter_step_cards_code_matches_its_copy_cmd():
    seg = _dec(_audit90(HTML["recruiter-pack.html"]))
    cards = seg.split('<div class="audit90-card">')[1:]
    assert len(cards) == 3
    for card, cmd in zip(cards, COMMANDS):
        code = re.search(r"<code>(.*?)</code>", card).group(1)
        btn = re.search(r'data-copy-cmd="([^"]+)"', card).group(1)
        assert code == cmd == btn, cmd
        assert "Expect:" in card


def test_step3_label_agrees_with_preflight_command():
    seg = _dec(_audit90(HTML["recruiter-pack.html"]))
    third = seg.split('<div class="audit90-card">')[3]
    label = re.search(r'data-copy-label="([^"]+)"', third).group(1)
    cmd = re.search(r'data-copy-cmd="([^"]+)"', third).group(1)
    assert "preflight" in label.lower(), label
    assert "preflight_publish_audit.py --dry-run" in cmd, cmd
