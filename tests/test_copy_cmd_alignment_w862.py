"""W862: Copy All commands stay aligned with the visible command blocks.

Every data-copy-cmd button must be backed by the same commands shown on
the page: the multi-command copy-all is the concatenation of the visible
<pre><code> blocks (in page order), and every single-command button
matches one visible block exactly. Catches copy-all drift when a visible
command is edited but the button is not (or vice versa).
"""
import re
import html
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def _visible_blocks(text):
    return [html.unescape(re.sub(r"<[^>]+>", "", b)).strip()
            for b in re.findall(r"<pre[^>]*><code>(.*?)</code></pre>", text, re.S)]


def _copy_cmds(text):
    return [[html.unescape(c) for c in m.split("&#10;")]
            for m in re.findall(r'data-copy-cmd="([^"]+)"', text)]


def test_every_copy_cmd_is_visible():
    pages = sorted(SITE.glob("*.html"))
    assert pages
    checked = 0
    for page in pages:
        text = page.read_text(encoding="utf-8")
        blocks = _visible_blocks(text)
        for cmds in _copy_cmds(text):
            checked += 1
            if len(cmds) == 1:
                assert cmds[0] in blocks, f"{page.name}: single copy-cmd not visible: {cmds[0]}"
            else:
                # Multi-command copy-all = concatenation of consecutive
                # visible blocks, in page order (recruiter-pack splits
                # the 3 commands; the guide joins them in one block).
                assert ("\n".join(cmds) in blocks
                        or any(blocks[i:i + len(cmds)] == cmds
                               for i in range(len(blocks) - len(cmds) + 1))), \
                    f"{page.name}: copy-all not visible:\n{chr(10).join(cmds)}"
    assert checked >= 4, f"only {checked} copy-cmd buttons found — survey may have drifted"


def test_audit90s_copy_all_matches_first_visible_block():
    text = (SITE / "eval-reproduction-guide.html").read_text(encoding="utf-8")
    multi = [c for c in _copy_cmds(text) if len(c) > 1]
    assert multi, "no multi-command copy-all on reproduction guide"
    assert "\n".join(multi[0]) == _visible_blocks(text)[0], \
        "Copy All 3 Commands drifted from the first visible <pre><code> block"
