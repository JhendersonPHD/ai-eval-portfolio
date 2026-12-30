"""W830: audit-90s <pre> commands and data-copy-cmd buttons stay aligned.

recruiter-pack.html shows 3 <pre> commands but 4 data-copy-cmd buttons:
the first is "Copy All 3 Commands" (the 3 commands joined by newlines),
then one button per <pre>. index/proof-matrix/eval-reproduction-guide
show a single combined <pre> + single button. A naive zip() comparison
looks like drift; this test pins the real invariant.
"""
import html, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGES = ["index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html"]

def _audit_section(text):
    start = text.index('id="audit-90s"')
    nxt = text.find("<section", start + 1)
    return text[start:nxt if nxt != -1 else start + 8000]

def _clean(fragment):
    # Drop comment-only lines and inline " # ..." annotations: display
    # <pre> may annotate (# 14/14 …) while the copy-cmd carries bare
    # commands only.
    lines = []
    for ln in html.unescape(re.sub(r"<[^>]+>", "", fragment)).splitlines():
        ln = re.split(r"\s+#", ln, maxsplit=1)[0].rstrip()
        if ln.strip():
            lines.append(ln)
    return "\n".join(lines).strip()
def test_audit90_pre_and_copy_cmd_parity():
    for page in PAGES:
        text = (SITE / page).read_text(encoding="utf-8", errors="ignore")
        sec = _audit_section(text)
        pres = [_clean(p) for p in re.findall(r"<pre[^>]*>(.*?)</pre>", sec, re.S)]
        cmds = [html.unescape(c).strip()
                for c in re.findall(r'data-copy-cmd="([^"]*)"', sec)]
        assert pres, page
        assert cmds, page
        if len(pres) == 1:
            assert cmds == pres, page
        else:
            # Copy All first (join of all pres), then one per pre.
            assert cmds[0] == "\n".join(pres), page
            assert cmds[1:] == pres, page

def test_audit90_recruiter_copy_all_label_counts_commands():
    text = (SITE / "recruiter-pack.html").read_text(encoding="utf-8", errors="ignore")
    sec = _audit_section(text)
    assert "Copy All 3 Commands" in sec
    assert len(re.findall(r"<pre[^>]*>", sec)) == 3
