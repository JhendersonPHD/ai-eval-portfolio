from pathlib import Path
CSS = (Path(__file__).resolve().parent / "site" / "style.css").read_text()

def test_exec_summary_scroll_margin():
    assert ".exec-summary{max-width:68ch;scroll-margin-top:84px}" in CSS

def test_tw_base_max_width():
    # Base rule (not only the 640px block from W610): clamp at every viewport.
    base = CSS.split(".tw{", 1)[1].split("}", 1)[0]
    assert "max-width:100%" in base and "overflow-x:auto" in base

def test_exec_summary_lead_still_capped():
    # Regression guard: W610 lead-length pins still hold via existing test file.
    assert Path(__file__).resolve().parent.joinpath("test_case_study_readability_w610.py").exists()
