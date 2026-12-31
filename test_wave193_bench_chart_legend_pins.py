"""Wave 193 pins — benchmark-repro chart legend: units, n, repro commands."""
from pathlib import Path

SITE = Path(__file__).parent / "site"
HTML = (SITE / "benchmark-repro-oss-lab.html").read_text(encoding="utf-8")
CSS = (SITE / "benchmark-repro-oss-lab.css").read_text(encoding="utf-8")
LEGEND = HTML.split('class="bro-chart-legend"', 1)[1].split("</section>", 1)[0]

def test_legend_states_units_and_sample_sizes():
    assert "count of runtime-exempt fields" in LEGEND and "scale 0–3" in LEGEND
    assert "<strong>n = 16</strong>" in LEGEND and "<strong>n = 124</strong>" in LEGEND
    assert "20261219" in LEGEND and "20261218" in LEGEND and "seed <code>42</code>" in LEGEND
    assert "not</strong> percentages" in LEGEND and "not</strong> on a common scale" in LEGEND
    assert "bars scale to 220" in LEGEND and "bars to 10" in LEGEND and "bars to 5" in LEGEND

def test_legend_commands_exist_and_are_verified():
    for cmd in ["scripts/check_benchmark_seed_repro.py", "scripts/check_chart_seed_repro.py",
                "scripts/check_chart_data_consistency.py",
                "scripts/check_notebook_repro.py --synth --synth-mode clean",
                "scripts/check_notebook_repro.py --synth --synth-mode violations"]:
        assert cmd in LEGEND, cmd
        assert (Path(__file__).parent / cmd.split()[0]).exists(), cmd

def test_legend_placed_between_charts_and_table_with_css():
    assert HTML.index('class="bro-chart-legend"') > HTML.index('id="rv-chart-svg"')
    assert HTML.index('class="bro-chart-legend"') < HTML.index('Data Table: Seeded Benchmark')
    assert ".bro-chart-legend" in CSS and ".bro-legend-dl dt" in CSS
