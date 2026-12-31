#!/usr/bin/env python3
"""ft7 Wave 416 — exec-lead sentence cap, pinned on the one drifting page.

check_all_tables_scroll.py (W915) caps the first exec sentence at 30 words
(heading prefix included) and every sentence at 35. Its site-wide run
flagged exactly one page: adversarial-prompt-multimodal-injection-
guardrail-precision-recall.html at 32 words. This checker re-runs the
shared laws on that page only, plus a synthetic 31-word lead that must
trip, so the fix cannot silently regress. Stdlib only.
Exit 0 = aligned, 1 = drift, 2 = usage.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_all_tables_scroll import issues_for  # noqa: E402

PAGE = ("adversarial-prompt-multimodal-injection-guardrail-precision-recall.html")

# 31-word first sentence (heading prefix "Executive Summary" + lead).
LONG_LEAD = (
    '<section class="exec-summary" aria-labelledby="exec">'
    '<h2 id="exec">Executive Summary</h2>'
    "<p><strong>Bottom line:</strong> one two three four five six seven eight "
    "nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty twentyone twentytwo twentythree twentyfour "
    "twentyfive twentysix twentyseven. Short second sentence.</p>"
    "<p><strong>What:</strong> x.</p>"
    "<p><strong>Evidence:</strong> x.</p>"
    "<p><strong>So what:</strong> x.</p></section>"
)


def main(argv=None) -> int:
    root = Path(__file__).resolve().parents[1]
    page = root / "site" / PAGE
    if not page.is_file():
        print(f"missing site/{PAGE}", file=sys.stderr)
        return 2
    issues = issues_for(page.read_text(encoding="utf-8"), PAGE)
    synth = issues_for(LONG_LEAD, "synthetic")
    if not any("first sentence" in s for s in synth):
        issues.append("synthetic 31-word lead did not trip the first-sentence cap")
    print(("OK  " if not issues else "DRIFT ") + f"site/{PAGE} (exec-lead cap)")
    for i in issues:
        print(f"  - {i}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
