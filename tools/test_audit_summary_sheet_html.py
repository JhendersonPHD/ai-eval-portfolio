"""Targeted tests for tools/audit_summary_sheet_html.py (schema l3-portfolio/audit-summary-sheet/v1).

Law pins (schema/default-title/title-override/verdict/grade-band/stats/
severity-band-order/band-first-appearance/zero-band-omitted/finding-count-cap/
effort/chips-escape/href-evidence/palette/no-CDN/no-JS/print/one-page/
determinism/audit-date-echo/rec-label/payload/CLI rc/--out atomic/
example-render/dogfood-drift) + 17 parametrized fail-closed kinds.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_summary_sheet_html as cli  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CLI_PATH = Path(__file__).resolve().parent / "audit_summary_sheet_html.py"
EXAMPLE = Path(__file__).resolve().parent / "audit_summary_sheet_example.json"
DOGFOOD = REPO / "runs" / "audit-summary-sheet" / "sheet.html"


def finding(area=None, severity="medium", text="Finding text.",
            rec="Recommendation text.", effort=None, href=None, **kw) -> dict:
    f = {"severity": severity, "finding": text, "recommendation": rec}
    if area is not None:
        f["area"] = area
    if effort is not None:
        f["effort"] = effort
    if href is not None:
        f["href"] = href
    f.update(kw)
    return f


def spec(n: int = 3, **kw) -> dict:
    s = {
        "schema": cli.SCHEMA,
        "verdict": {"grade": "B", "headline": "Four fixes unlock the A band."},
        "findings": [finding(severity="critical" if i == 0 else "medium",
                             text="Finding %d." % i,
                             rec="Fix %d." % i) for i in range(n)],
    }
    s.update(kw)
    return s


def html_of(n: int = 3) -> str:
    return cli.render(spec(n))[0]


def _first_field(field, value):
    def f(s):
        s["findings"][0][field] = value
    return f


def _verdict_field(field, value):
    def f(s):
        s["verdict"][field] = value
    return f

# --- law pins -----------------------------------------------------------------

def test_schema_law():
    assert cli.SCHEMA == "l3-portfolio/audit-summary-sheet/v1"
    out, payload = cli.render(spec())
    assert payload["schema"] == cli.SCHEMA


def test_default_title_law():
    s = spec()
    s.pop("title", None)
    out, payload = cli.render(s)
    assert payload["title"] == "Audit summary sheet"
    assert "<h1>Audit summary sheet</h1>" in out
    assert "<title>Audit summary sheet</title>" in out


def test_title_and_override_law():
    s = spec(title="Q3 audit")
    out, _ = cli.render(s)
    assert "<h1>Q3 audit</h1>" in out
    out2, payload2 = cli.render(s, title_override="Override")
    assert "<h1>Override</h1>" in out2
    assert payload2["title"] == "Override"


def test_verdict_law():
    out, payload = cli.render(spec(1, verdict={"grade": "A",
                                               "headline": "Ship it <fast>."}))
    assert '<span class="as-grade as-grade-pass">A</span>' in out
    assert "Ship it &lt;fast&gt;." in out
    assert payload["grade"] == "A"


@pytest.mark.parametrize("grade,band", [
    ("A", "as-grade-pass"), ("B", "as-grade-pass"),
    ("C", "as-grade-amber"), ("D", "as-grade-warn"),
])
def test_grade_band_law(grade, band):
    out, _ = cli.render(spec(1, verdict={"grade": grade, "headline": "H."}))
    assert '<span class="as-grade %s">%s</span>' % (band, grade) in out


def test_stats_law_including_zeros():
    out, payload = cli.render(spec(2, findings=[
        finding(severity="critical"), finding(severity="critical")]))
    assert ("2 findings &middot; 2 critical &middot; 0 high &middot; "
            "0 medium &middot; 0 low") in out
    assert payload["severity_counts"] == {"critical": 2, "high": 0,
                                          "medium": 0, "low": 0}


def test_severity_band_order_law():
    out, _ = cli.render(spec(4, findings=[
        finding(severity="low"), finding(severity="critical"),
        finding(severity="medium"), finding(severity="high")]))
    idx = {s: out.index('id="as-sev-%s"' % s)
           for s in ("critical", "high", "medium", "low")}
    assert idx["critical"] < idx["high"] < idx["medium"] < idx["low"]


def test_band_first_appearance_never_sorted():
    out, _ = cli.render(spec(2, findings=[
        finding(text="Alpha first."), finding(text="Beta second.")]))
    assert out.index("Alpha first.") < out.index("Beta second.")


def test_zero_band_omitted_but_counted():
    out, _ = cli.render(spec(1, findings=[finding(severity="high")]))
    assert 'id="as-sev-low"' not in out
    assert 'id="as-sev-high"' in out
    assert "0 low" in out


def test_finding_count_cap_law():
    assert cli.render(spec(24))[1]["findings"] == 24
    with pytest.raises(cli.Fail) as e:
        cli.render(spec(0))
    assert e.value.kind == "bad-finding-count"
    with pytest.raises(cli.Fail) as e:
        cli.render(spec(25))
    assert e.value.kind == "bad-finding-count"


def test_effort_law():
    out, _ = cli.render(spec(1, findings=[finding(effort="m")]))
    assert '<span class="as-chip as-effort">effort m</span>' in out
    with pytest.raises(cli.Fail) as e:
        cli.render(spec(1, findings=[finding(effort="xl")]))
    assert e.value.kind == "bad-effort"


def test_chips_and_escape_law():
    out, _ = cli.render(spec(1, findings=[
        finding(area="perf & ui", text="LCP < 2.5 s.", rec="Fix & ship.")]))
    assert '<span class="as-chip">perf &amp; ui</span>' in out
    assert "LCP &lt; 2.5 s." in out
    assert "Fix &amp; ship." in out


def test_href_evidence_law():
    out, _ = cli.render(spec(1, findings=[finding(href="runs/x/report.md")]))
    assert ('<a class="as-ev" href="runs/x/report.md">runs/x/report.md</a>'
            in out)
    out2, _ = cli.render(spec(1))
    assert '<a class="as-ev"' not in out2


def test_palette_law():
    for hexc in (cli.C_BG, cli.C_CARD, cli.C_TEXT, cli.C_MUTED, cli.C_DIM,
                 cli.C_OBSIDIAN, cli.C_PASS, cli.C_WARN, cli.C_AMBER):
        assert hexc in cli.STYLE


def test_no_cdn_no_js_law():
    out = html_of()
    assert "<script" not in out
    assert "<link" not in out
    assert "url(" not in cli.STYLE
    assert "@import" not in cli.STYLE


def test_print_law():
    assert "@media print" in cli.STYLE
    assert "print-color-adjust:exact" in cli.STYLE


def test_one_page_law():
    out = html_of()
    assert out.count("<main") == 1
    assert '<main class="as">' in out
    assert out.startswith("<!doctype html>\n")


def test_determinism_law():
    s = spec(5, client="ACME", audit_date="2026-12-22")
    a = cli.render(s)[0]
    b = cli.render(s)[0]
    assert a == b


def test_audit_date_echo_law():
    out, _ = cli.render(spec(1, client="ACME", audit_date="2026-12-22"))
    assert '<p class="as-meta">ACME &middot; 2026-12-22</p>' in out
    out2, _ = cli.render(spec(1))
    assert '<p class="as-meta">' not in out2


def test_rec_label_law():
    out = html_of(2)
    assert out.count("<strong>Next step</strong>") == 2


def test_payload_law():
    out, payload = cli.render(spec(3, client="ACME"))
    assert set(payload) == {"schema", "title", "client", "findings",
                            "severity_counts", "total", "grade", "bytes"}
    assert payload["findings"] == 3 == payload["total"]
    assert payload["client"] == "ACME"
    assert payload["bytes"] == len(out.encode("utf-8"))


def test_cli_rc_law(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(spec(2)), encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI_PATH), str(good)],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("<!doctype html>")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(spec(2, schema="nope")), encoding="utf-8")
    r2 = subprocess.run([sys.executable, str(CLI_PATH), str(bad)],
                        capture_output=True, text=True)
    assert r2.returncode == 2
    assert r2.stderr.strip() == "audit_summary_sheet_html: bad-schema"
    r3 = subprocess.run([sys.executable, str(CLI_PATH)],
                        capture_output=True, text=True)
    assert r3.returncode == 2 and "usage:" in r3.stderr
    missing = tmp_path / "missing.json"
    r4 = subprocess.run([sys.executable, str(CLI_PATH), str(missing)],
                        capture_output=True, text=True)
    assert r4.returncode == 2
    assert r4.stderr.strip() == "audit_summary_sheet_html: bad-spec-json"


def test_out_atomic_law(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(spec(2)), encoding="utf-8")
    out_path = tmp_path / "deep" / "nested" / "sheet.html"
    r = subprocess.run([sys.executable, str(CLI_PATH), str(good),
                        "--out", str(out_path)], capture_output=True, text=True)
    assert r.returncode == 0
    assert out_path.read_text(encoding="utf-8") == r.stdout
    assert not (tmp_path / "deep" / "nested" / "sheet.html.tmp").exists()


def test_json_flag_law(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(spec(1, findings=[
        finding(severity="critical"), ])), encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI_PATH), str(good), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    assert payload["severity_counts"]["critical"] == 1
    assert payload["grade"] == "B"


def test_example_render_law():
    s = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    out, payload = cli.render(s)
    assert payload["findings"] == 6
    assert payload["severity_counts"] == {"critical": 1, "high": 2,
                                          "medium": 2, "low": 1}
    assert payload["grade"] == "B"
    assert '<span class="as-grade as-grade-pass">B</span>' in out
    assert "effort m" in out and "effort l" in out


def test_dogfood_drift_pin():
    s = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    out = cli.render(s)[0]
    assert DOGFOOD.exists(), "dogfood sheet missing — render example"
    assert DOGFOOD.read_text(encoding="utf-8") == out


# --- fail-closed kinds ---------------------------------------------------------

KIND_MUTATORS = {
    "bad-schema": lambda s: s.update(schema="nope"),
    "bad-title": lambda s: s.update(title="   "),
    "bad-client": lambda s: s.update(client=7),
    "bad-audit-date": lambda s: s.update(audit_date=9),
    "verdict-not-object": lambda s: s.update(verdict="B"),
    "bad-grade": _verdict_field("grade", "E"),
    "bad-headline": _verdict_field("headline", ""),
    "findings-not-list": lambda s: s.update(findings={}),
    "bad-finding-count": lambda s: s.update(findings=[]),
    "bad-finding-entry": lambda s: s.update(findings=["x"]),
    "bad-severity": _first_field("severity", "urgent"),
    "bad-finding-text": _first_field("finding", ""),
    "bad-recommendation": _first_field("recommendation", "  "),
    "bad-area": _first_field("area", 5),
    "bad-effort": _first_field("effort", "xl"),
    "bad-href": _first_field("href", 42),
}


@pytest.mark.parametrize("kind", sorted(KIND_MUTATORS))
def test_fail_closed_kinds(kind):
    s = spec(3)
    KIND_MUTATORS[kind](s)
    with pytest.raises(cli.Fail) as e:
        cli.render(s)
    assert e.value.kind == kind


def test_not_object_kind():
    with pytest.raises(cli.Fail) as e:
        cli.render(["not", "a", "dict"])
    assert e.value.kind == "not-object"
