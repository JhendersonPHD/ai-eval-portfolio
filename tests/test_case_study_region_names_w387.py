"""W387: case-study .tw scroll regions carry UNIQUE descriptive names.

W825 fixed focusability + a shared label; 15 wrappers per tree still said the
identical "Scrollable data table", so a screen-reader region list was 15
indistinguishable entries. Now: "Scrollable data table: <topic>" derived from
each section heading. Pinned here so the site pages cannot drift back.
Refs: MDN ARIA region_role; accessible-data-interfaces keyboard-scrollable
table containers; axe scrollable-region-focusable + region-name quality.
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"
TAG_RE = re.compile(r'<div[^>]*class="[^"]*\btw\b[^"]*"[^>]*>')
LABEL_RE = re.compile(r'aria-label="((?:&amp;|[^"])*)"')

# canonical air-gap scan (w1314 pattern): L2 lane words, RFC1918 quads, hosts
BANNED = re.compile(r"GlassThorn|192\.168\.\d+\.\d+|bowser|mario|luigi|kingboo", re.I)


def _tags(text):
    return TAG_RE.findall(text)


def _pages():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6, [p.name for p in pages]
    return pages


def test_every_case_study_wrapper_has_descriptive_prefixed_label():
    seen = 0
    for p in _pages():
        for tag in _tags(p.read_text(encoding="utf-8", errors="ignore")):
            m = LABEL_RE.search(tag)
            assert m, (p.name, tag[:100])
            label = html.unescape(m.group(1))
            assert label.startswith("Scrollable data table: "), (p.name, label)
            topic = label[len("Scrollable data table: "):].strip()
            assert 8 <= len(topic) <= 64, (p.name, label)
            assert "  " not in topic and not topic.endswith((",", "(", "—", "/")), (p.name, label)
            assert 'tabindex="0"' in tag and 'role="region"' in tag, (p.name, tag[:100])
            seen += 1
    assert seen == 15, seen


def test_labels_unique_per_page_and_topic_tracks_section():
    for p in _pages():
        text = p.read_text(encoding="utf-8", errors="ignore")
        labels, positions = [], []
        for tag in _tags(text):
            m = LABEL_RE.search(tag)
            labels.append(html.unescape(m.group(1)))
            positions.append(text.find(tag))
        assert len(set(labels)) == len(labels), (p.name, labels)
        for label, pos in zip(labels, positions):
            heads = re.findall(r"<h[23][^>]*>(.*?)</h[23]>", text[:pos], re.S)
            assert heads, p.name
            near = html.unescape(re.sub(r"<[^>]+>", "", heads[-1]))
            topic = label[len("Scrollable data table: "):]
            toks = [w for w in re.findall(r"[A-Za-z0-9]{5,}", topic.lower())]
            hit = any(w in near.lower() for w in toks)
            assert hit, (p.name, label, near[:60])


def test_no_bare_generic_label_left_in_case_studies():
    for p in _pages():
        t = p.read_text(encoding="utf-8", errors="ignore")
        assert 'aria-label="Scrollable data table"' not in t, p.name


def test_page_shell_untouched_and_air_gap_clean():
    for p in _pages():
        t = p.read_text(encoding="utf-8", errors="ignore")
        assert not BANNED.search(t), p.name
        assert 'class="exec-summary"' in t and "In 15 seconds" in t, p.name
        assert 'href="../eval-reproduction-guide.html"' in t, p.name
        # exec summary must precede the first .tw wrapper (readability order)
        assert t.find('class="exec-summary"') < t.find('class="tw"'), p.name
