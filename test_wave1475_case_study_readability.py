"""Wave 1475: case-study exec-summary sizing + mobile .tw scroll cue."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
CSS = (REPO / "site/style.css").read_text(encoding="utf-8")


def test_exec_summary_paragraphs_sized():
    assert ".exec-summary>p:not(:first-of-type){margin:0 0 8px;font-size:15px;line-height:1.6;color:var(--fg2)}" in CSS
    assert ".exec-summary>p:first-of-type{font-size:16.5px;line-height:1.6" in CSS
    assert ".exec-summary{max-width:68ch}" in CSS


def test_mobile_tw_scroll_cue():
    mobile = CSS.split("@media (max-width:640px){", 1)[1].split("\n}\n", 1)[0]
    assert ".tw{max-width:100%;touch-action:pan-x pan-y;box-shadow:inset -16px 0 16px -16px var(--fg2)}" in mobile
    assert ".tw thead th:first-child{left:0;z-index:3;" in mobile  # corner pin kept


def test_exec_summary_order_on_sample_page():
    html = (REPO / "site/case-studies/qwen4-3toad-mtp-cache-agent914.html").read_text(encoding="utf-8")
    keys = ["Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:"]
    positions = [html.index(f"<strong>{k}</strong>") for k in keys]
    assert positions == sorted(positions)
