"""Wave 232 — every exec-summary section: <=300 words and a Next line."""
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))


class _Exec(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cur = None
        self.sections = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("section", "div") and "exec" in d.get("class", "").lower():
            self.cur = {"class": d["class"], "text": ""}

    def handle_data(self, data):
        if self.cur:
            self.cur["text"] += data + " "

    def handle_endtag(self, tag):
        if self.cur and tag in ("section", "div"):
            self.sections.append(self.cur)
            self.cur = None


def test_all_exec_summaries_have_next_and_budget():
    bad = []
    for p in PAGES:
        parser = _Exec()
        parser.feed(p.read_text(encoding="utf-8", errors="ignore"))
        for s in parser.sections:
            words = len(s["text"].split())
            if words > 300 or "next" not in s["text"].lower():
                bad.append((p.name, s["class"], words,
                            "next" in s["text"].lower()))
    assert not bad, bad


def test_index_exec_summary_next_points_to_audit_panel():
    parser = _Exec()
    parser.feed((ROOT / "site" / "index.html").read_text(encoding="utf-8"))
    assert parser.sections, "no exec-summary on index"
    text = parser.sections[0]["text"]
    assert "next" in text.lower() and "audit" in text.lower()
    assert len(text.split()) <= 300
