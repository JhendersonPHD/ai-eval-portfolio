"""Wave 443: dark/light contrast ratio audit for the roofline and
forensics labs. Parses the real CSS custom properties from both
stylesheets and computes WCAG 2.1 relative-luminance ratios:

- text pairs (fg / fg-2 / fg-3 / accents) on bg + panels: >= 4.5 (AA)
- primary button (bg text on em/cy fills): >= 4.5 (AA)
- focus outline (cy on bg) and component borders (line-2 on all
  surfaces): >= 3.0 (non-text)
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LABS = {
    "forensics": (REPO / "site" / "agent-eval-forensics-lab.css", "af"),
    "roofline": (REPO / "site" / "llm-serving-roofline-lab.css", "rf"),
}
SURFACES = ["bg", "panel", "panel-2", "panel-3"]
TEXT_TOKENS = ["fg", "fg-2", "fg-3", "em", "cy", "am", "rd"]


def _vars(path: Path, prefix: str) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    return {
        m.group(1): m.group(2)
        for m in re.finditer(rf"--{prefix}-([a-z0-9-]+):\s*(#[0-9a-fA-F]{{6}})\s*;", text)
    }


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
              for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _ratio(fg: str, bg: str) -> float:
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_text_pairs_meet_aa_on_all_surfaces():
    for name, (path, prefix) in LABS.items():
        vars_ = _vars(path, prefix)
        for token in TEXT_TOKENS:
            for surface in SURFACES:
                ratio = _ratio(vars_[token], vars_[surface])
                assert ratio >= 4.5, f"{name}: --{token} on --{surface} = {ratio:.2f}"


def test_primary_button_and_focus_outline_contrast():
    for name, (path, prefix) in LABS.items():
        vars_ = _vars(path, prefix)
        # .btn--primary: color bg on em fill; hover: color bg on cy fill.
        assert _ratio(vars_["bg"], vars_["em"]) >= 4.5, name
        assert _ratio(vars_["bg"], vars_["cy"]) >= 4.5, name
        # :focus-visible outline: cy on bg.
        assert _ratio(vars_["cy"], vars_["bg"]) >= 3.0, name


def test_component_borders_meet_non_text_aa():
    for name, (path, prefix) in LABS.items():
        vars_ = _vars(path, prefix)
        for surface in SURFACES:
            ratio = _ratio(vars_["line-2"], vars_[surface])
            assert ratio >= 3.0, f"{name}: --line-2 on --{surface} = {ratio:.2f}"


def test_palettes_are_identical_across_labs():
    palettes = {
        name: _vars(path, prefix)
        for name, (path, prefix) in LABS.items()
    }
    assert palettes["forensics"] == palettes["roofline"]
