"""Comprehensive pytest suite for Public Housing & Grant Tracker + AI Readiness toolkit."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.grant_tracker.analytics import (
    ELIGIBILITY_WEIGHTS,
    build_portfolio_summary,
    classify_urgency,
    project_burn_rate,
    score_eligibility,
)
from tools.grant_tracker.catalog import (
    DEFAULT_AGENCY_PROFILE,
    DEFAULT_REFERENCE_DATE,
    get_default_catalog,
)
from tools.grant_tracker.cli import main as cli_main
from tools.grant_tracker.io_validator import (
    export_csv,
    export_csv_text,
    export_json,
    export_json_text,
    import_csv,
    import_csv_text,
    import_json,
    import_json_text,
    validate_records,
)
from tools.grant_tracker.models import (
    PIPELINE_STAGES,
    PROGRAM_FAMILIES,
    AgencyProfile,
    GrantRecord,
)

DASHBOARD_PATH = REPO_ROOT / "site" / "grant-tracker" / "index.html"
LICENSE_PATH = Path(__file__).resolve().parent / "LICENSE"
SAMPLE_JSON_PATH = Path(__file__).resolve().parent / "data" / "sample_catalog.json"
SAMPLE_CSV_PATH = Path(__file__).resolve().parent / "data" / "sample_catalog.csv"


def _make_grant(**overrides) -> GrantRecord:
    base = dict(
        grant_id="TEST-GRANT-01",
        title="Illustrative Affordable Housing Rehabilitation Grant",
        funder="U.S. Department of Housing and Urban Development (HUD)",
        program_family="HUD Federal",
        aln_code="ALN 14.239",
        stage="Active Drawdown",
        funding_amount=1_000_000.0,
        drawn_amount=500_000.0,
        match_required_pct=15.0,
        deadline_date="2027-01-25",
        period_start="2026-01-01",
        period_end="2027-12-31",
        eligible_entities=("PHA", "Municipality", "Nonprofit"),
        focus_areas=("affordable_rental", "rehabilitation"),
        target_ami_max=60,
        min_lead_days=30,
        reporting_complexity=60.0,
        compliance_intensity=65.0,
        next_milestone="Quarterly Draw Reconciliation",
        compliance_tags=("2 CFR 200", "Davis-Bacon"),
        statutory_note="Illustrative unit test grant.",
    )
    base.update(overrides)
    return GrantRecord(**base)


class TestCatalogAndLicense:
    def test_mit_license_present(self):
        text = LICENSE_PATH.read_text(encoding="utf-8")
        assert "MIT License" in text
        assert "Permission is hereby granted, free of charge" in text

    def test_default_catalog_covers_core_housing_programs(self):
        catalog = get_default_catalog()
        assert len(catalog) >= 12
        titles = " ".join(g.title for g in catalog)
        for keyword in ("HOME", "CDBG", "Housing Trust Fund", "LIHTC", "Weatherization", "Supportive Housing"):
            assert keyword in titles

    def test_default_catalog_passes_validation_with_zero_errors(self):
        catalog = get_default_catalog()
        report = validate_records(catalog)
        assert report.valid is True
        assert report.error_count == 0
        assert report.warning_count == 0
        assert report.valid_records == len(catalog)

    def test_default_catalog_explicitly_marked_illustrative(self):
        assert DEFAULT_AGENCY_PROFILE.is_illustrative is True
        for grant in get_default_catalog():
            assert "illustrative" in grant.data_provenance.lower()

    def test_sample_files_match_default_catalog(self):
        json_grants, json_report = import_json(SAMPLE_JSON_PATH)
        csv_grants, csv_report = import_csv(SAMPLE_CSV_PATH)
        assert json_report.valid is True
        assert csv_report.valid is True
        assert [g.grant_id for g in json_grants] == [g.grant_id for g in get_default_catalog()]
        assert [g.grant_id for g in csv_grants] == [g.grant_id for g in get_default_catalog()]


class TestEligibilityScoring:
    def test_weights_sum_to_one(self):
        assert pytest.approx(sum(ELIGIBILITY_WEIGHTS.values()), abs=1e-9) == 1.0

    def test_high_fit_grant_scores_above_threshold(self):
        grant = _make_grant(
            stage="Drafting",
            deadline_date="2027-03-15",
            match_required_pct=10.0,
            reporting_complexity=50.0,
            compliance_intensity=55.0,
        )
        score = score_eligibility(grant, DEFAULT_AGENCY_PROFILE, DEFAULT_REFERENCE_DATE)
        assert score.entity_eligible is True
        assert score.composite_score >= 82.0
        assert score.tier == "High Fit"
        assert set(score.dimensions.keys()) == set(ELIGIBILITY_WEIGHTS.keys())
        assert all(0.0 <= val <= 100.0 for val in score.dimensions.values())

    def test_pha_affiliate_partner_required_cap(self):
        sec202 = _make_grant(eligible_entities=("Nonprofit",))
        score = score_eligibility(sec202, DEFAULT_AGENCY_PROFILE, DEFAULT_REFERENCE_DATE)
        assert score.entity_eligible is False
        assert score.tier == "Partner Required"
        assert score.composite_score <= 59.0
        assert any("501(c)(3)" in gap for gap in score.gaps)

    def test_strictly_ineligible_entity(self):
        tribal_only = _make_grant(eligible_entities=("Tribal",))
        score = score_eligibility(tribal_only, DEFAULT_AGENCY_PROFILE, DEFAULT_REFERENCE_DATE)
        assert score.entity_eligible is False
        assert score.tier == "Ineligible"
        assert score.dimensions["entity_fit"] == 10.0

    def test_match_shortfall_penalizes_match_capacity(self):
        high_match = _make_grant(match_required_pct=50.0)
        low_profile = AgencyProfile(
            agency_name="Small Rural Housing Authority (Illustrative)",
            entity_type="PHA",
            jurisdiction="WA",
            service_focus=("affordable_rental",),
            target_ami_bands=(50,),
            available_match_pct=5.0,
            ai_data_readiness=65.0,
            compliance_capacity=70.0,
            grant_writing_capacity=60.0,
        )
        score = score_eligibility(high_match, low_profile, DEFAULT_REFERENCE_DATE)
        assert score.dimensions["match_capacity"] < 20.0
        assert any("Match shortfall" in gap for gap in score.gaps)


class TestDeadlineUrgency:
    @pytest.mark.parametrize(
        ("deadline", "stage", "expected_bucket"),
        [
            ("2026-12-28", "Active Drawdown", "overdue"),
            ("2027-01-12", "Drafting", "critical_14d"),
            ("2027-01-25", "Drafting", "urgent_30d"),
            ("2027-02-20", "Submitted", "upcoming_60d"),
            ("2027-04-20", "Prospect", "planned_90d_plus"),
            ("2027-04-20", "Active Drawdown", "awarded_monitoring"),
        ],
    )
    def test_urgency_buckets(self, deadline: str, stage: str, expected_bucket: str):
        grant = _make_grant(deadline_date=deadline, stage=stage)
        assessment = classify_urgency(grant, reference_date=DEFAULT_REFERENCE_DATE)
        assert assessment.bucket == expected_bucket
        assert assessment.grant_id == grant.grant_id


class TestBurnRateProjections:
    def test_on_track_active_award(self):
        # 1 year elapsed of 2 years -> ~50% expected; 50% drawn -> on_track
        grant = _make_grant(
            stage="Active Drawdown",
            funding_amount=1_000_000.0,
            drawn_amount=500_000.0,
            period_start="2026-01-02",
            period_end="2028-01-02",
        )
        burn = project_burn_rate(grant, reference_date="2027-01-02")
        assert burn.status == "on_track"
        assert burn.recapture_risk is False
        assert pytest.approx(burn.drawn_pct, abs=0.5) == 50.0
        assert pytest.approx(burn.expected_pace_pct, abs=0.5) == 50.0
        assert burn.remaining_amount == 500_000.0

    def test_under_burning_flags_recapture_risk(self):
        # 75% time elapsed, only 30% drawn -> severe recapture risk
        grant = _make_grant(
            stage="Active Drawdown",
            funding_amount=1_000_000.0,
            drawn_amount=300_000.0,
            period_start="2025-07-01",
            period_end="2027-07-01",
        )
        burn = project_burn_rate(grant, reference_date="2027-01-02")
        assert burn.status == "under_burning"
        assert burn.recapture_risk is True
        assert burn.projected_unspent_at_end > 400_000.0
        assert burn.required_monthly_burn > burn.current_monthly_burn

    def test_over_burning_detected(self):
        grant = _make_grant(
            stage="Active Drawdown",
            funding_amount=1_000_000.0,
            drawn_amount=820_000.0,
            period_start="2026-07-01",
            period_end="2028-06-30",
        )
        burn = project_burn_rate(grant, reference_date="2027-01-02")
        assert burn.status == "over_burning"
        assert burn.recapture_risk is False
        assert burn.pace_variance_pct > 18.0

    def test_completed_closeout_has_no_recapture_risk(self):
        grant = _make_grant(
            stage="Closeout",
            funding_amount=500_000.0,
            drawn_amount=495_000.0,
            period_start="2025-01-15",
            period_end="2027-01-15",
        )
        burn = project_burn_rate(grant, reference_date="2027-01-02")
        assert burn.status == "completed"
        assert burn.recapture_risk is False

    def test_prospect_grant_is_not_started(self):
        grant = _make_grant(stage="Prospect", drawn_amount=0.0)
        burn = project_burn_rate(grant, reference_date="2027-01-02")
        assert burn.status == "not_started"
        assert burn.recapture_risk is False


class TestImportExportValidator:
    def test_json_and_csv_roundtrip(self, tmp_path: Path):
        catalog = get_default_catalog()
        json_file = export_json(catalog, tmp_path / "grants.json")
        csv_file = export_csv(catalog, tmp_path / "grants.csv")

        from_json, r_json = import_json(json_file)
        from_csv, r_csv = import_csv(csv_file)

        assert r_json.valid is True
        assert r_csv.valid is True
        assert len(from_json) == len(catalog)
        assert len(from_csv) == len(catalog)
        assert from_json[0].funding_amount == catalog[0].funding_amount
        assert from_csv[0].eligible_entities == catalog[0].eligible_entities

    def test_validator_rejects_invalid_financials_and_dates(self):
        bad_rows = [
            {
                "grant_id": "BAD-01",
                "title": "Overdrawn Grant",
                "funder": "HUD",
                "program_family": "HUD Federal",
                "stage": "Active Drawdown",
                "funding_amount": 100_000,
                "drawn_amount": 150_000,
                "match_required_pct": 120,
                "deadline_date": "2027-99-99",
                "period_start": "2027-06-01",
                "period_end": "2027-01-01",
            },
            {
                "grant_id": "BAD-01",  # duplicate
                "title": "Invalid Stage Grant",
                "funder": "WA Commerce",
                "program_family": "WA Commerce",
                "stage": "UnknownStage",
                "funding_amount": -500,
                "drawn_amount": -10,
                "match_required_pct": 10,
                "deadline_date": "2027-03-01",
            },
        ]
        report = validate_records(bad_rows)
        assert report.valid is False
        assert report.error_count >= 7
        fields = {issue.field for issue in report.issues if issue.severity == "error"}
        assert {"drawn_amount", "match_required_pct", "deadline_date", "period_end", "grant_id", "stage", "funding_amount"} <= fields

    def test_validator_blocks_accidental_pii(self):
        # Construct test PII strings dynamically to avoid embedding raw patterns in source
        synthetic_email = "applicant" + "@" + "housing-demo.org"
        synthetic_ssn = "-".join(("123", "45", "6789"))
        bad_grant = _make_grant(
            grant_id="PII-01",
            next_milestone=f"Contact {synthetic_email}",
            statutory_note=f"Ref {synthetic_ssn}",
        )
        report = validate_records([bad_grant])
        assert report.valid is False
        pii_errors = [i for i in report.issues if "PII" in i.message]
        assert len(pii_errors) == 2

    def test_csv_text_import_rejects_bad_row(self):
        bad_csv = "grant_id,title,funder,program_family,stage,funding_amount,drawn_amount,deadline_date\nG1,Demo,HUD,HUD Federal,Drafting,-10,0,2027-05-01\n"
        records, report = import_csv_text(bad_csv)
        assert report.valid is False
        assert records == []

    def test_json_text_import_accepts_bare_array(self):
        text = json.dumps([_make_grant().to_dict()])
        records, report = import_json_text(text)
        assert report.valid is True
        assert len(records) == 1
        assert export_json_text(records).startswith("{")
        assert "grant_id,title," in export_csv_text(records)


class TestPortfolioSummaryAndCLI:
    def test_portfolio_summary_totals(self):
        summary = build_portfolio_summary(get_default_catalog(), DEFAULT_AGENCY_PROFILE, DEFAULT_REFERENCE_DATE)
        kpis = summary["kpis"]
        assert kpis["total_grants"] == len(get_default_catalog())
        assert kpis["total_pipeline_amount"] > 25_000_000.0
        assert kpis["recapture_risk_count"] >= 2
        assert kpis["recapture_risk_amount"] > 0.0
        assert len(summary["stage_funnel"]) == len(PIPELINE_STAGES)
        assert sum(item["count"] for item in summary["stage_funnel"]) == kpis["total_grants"]

    def test_cli_subcommands(self, capsys, tmp_path: Path):
        assert cli_main(["summary"]) == 0
        out = json.loads(capsys.readouterr().out)
        assert out["kpis"]["total_grants"] == len(get_default_catalog())

        assert cli_main(["score", "--min-score", "70"]) == 0
        scored = json.loads(capsys.readouterr().out)
        assert all(item["composite_score"] >= 70.0 for item in scored)

        assert cli_main(["deadlines", "--days", "30"]) == 0
        deadlines = json.loads(capsys.readouterr().out)
        assert all(item["days_remaining"] <= 30 for item in deadlines)

        assert cli_main(["burn", "--risk-only"]) == 0
        risks = json.loads(capsys.readouterr().out)
        assert len(risks) >= 2
        assert all(item["recapture_risk"] is True for item in risks)

        out_csv = tmp_path / "out.csv"
        assert cli_main(["export", "--format", "csv", "--out", str(out_csv)]) == 0
        capsys.readouterr()
        assert cli_main(["validate", str(out_csv)]) == 0
        val_out = json.loads(capsys.readouterr().out)
        assert val_out["valid"] is True


class TestDashboardIntegrityAndAirGap:
    def test_dashboard_self_contained_zero_cdn_and_charts(self):
        if not DASHBOARD_PATH.exists():
            pytest.skip("Dashboard index.html not yet generated")
        html = DASHBOARD_PATH.read_text(encoding="utf-8")
        # Zero external CDN stylesheets or scripts
        assert not re.search(r"<script[^>]+src=['\"]https?://", html, re.IGNORECASE)
        assert not re.search(r"<link[^>]+href=['\"]https?://", html, re.IGNORECASE)
        # Core required visual surfaces
        for marker in (
            "id=\"funnel-svg\"",
            "id=\"burn-gauges\"",
            "id=\"gantt-svg\"",
            "id=\"radar-svg\"",
            "@media print",
            "Executive Briefing",
            "HUD-HOME-2027-01",
            "WA-HTF-2027-03",
        ):
            assert marker in html, f"Missing expected dashboard marker: {marker}"

    def test_owned_files_pass_airgap_hygiene(self):
        import airgap_term_filter

        targets = [
            p
            for p in Path(__file__).resolve().parent.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        ]
        if DASHBOARD_PATH.exists():
            targets.append(DASHBOARD_PATH)
        for path in targets:
            report = airgap_term_filter.scan_file(path)
            assert report["ok"] is True, f"Air-gap violation in {path}: {report['hits']}"
            if path.name != Path(__file__).name:
                text = path.read_text(encoding="utf-8").lower()
                for blocked_phrase in ("consulting " + "retainer", "statement " + "of work"):
                    assert blocked_phrase not in text, f"Blocked copy '{blocked_phrase}' found in {path}"
