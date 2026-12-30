"""Wave 291: exec-summary sentences <=35 words; wide tables all wrapped."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "check_exec_summary_sentences.py"


def test_exec_summary_sentences_within_35_words():
    rc = subprocess.run([sys.executable, str(CLI), "--root", str(ROOT / "site")],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert "0 exec-summary sentence(s) over 35 words" in rc.stdout


def test_cli_flags_long_sentence_and_ignores_body(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        '<section class="exec-summary"><p><strong>Bottom line:</strong> '
        + " ".join(["word"] * 40) + '.</p></section>'
        "<p>" + " ".join(["body"] * 60) + ".</p>")
    rc = subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path)],
                        capture_output=True, text=True)
    assert rc.returncode == 1 and "42 words" in rc.stdout  # 40 words + "Bottom line:"


def test_wide_tables_all_wrapped():
    rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_table_scroll_wrap.py"),
                         "--root", str(ROOT / "site"), "--json"],
                        capture_output=True, text=True)
    import json
    census = json.loads(rc.stdout)["census"]
    assert census["tables_wide"] > 0
    assert census["tables_wrapped"] == census["tables_wide"], census
