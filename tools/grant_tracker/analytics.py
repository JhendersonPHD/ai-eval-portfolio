"""Analytics engine: eligibility match scoring, deadline urgency, burn rate projections."""

from __future__ import annotations

from datetime import date
from typing import Iterable

from .catalog import DEFAULT_AGENCY_PROFILE, DEFAULT_REFERENCE_DATE
from .models import (
    PIPELINE_STAGES,
    AgencyProfile,
    BurnProjection,
    EligibilityScore,
    GrantRecord,
    UrgencyAssessment,
    parse_iso_date,
)

ELIGIBILITY_WEIGHTS: dict[str, float] = {
    "entity_fit": 0.22,
    "program_alignment": 0.20,
    "match_capacity": 0.16,
    "ai_data_readiness": 0.16,
    "compliance_capacity": 0.16,
    "timeline_feasibility": 0.10,
}

ACTIVE_DRAWDOWN_STAGES = frozenset({"Awarded", "Active Drawdown", "Closeout"})


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def score_eligibility(
    grant: GrantRecord,
    profile: AgencyProfile = DEFAULT_AGENCY_PROFILE,
    reference_date: str | date = DEFAULT_REFERENCE_DATE,
) -> EligibilityScore:
    """Compute a transparent 6-axis eligibility & AI readiness score (0-100)."""
    ref = parse_iso_date(reference_date) or date.fromisoformat(DEFAULT_REFERENCE_DATE)
    deadline = parse_iso_date(grant.deadline_date)
    days_left = (deadline - ref).days if deadline else 90

    # 1. Entity eligibility fit
    entity_eligible = profile.entity_type in grant.eligible_entities
    if entity_eligible:
        entity_fit = 100.0
    elif "Nonprofit" in grant.eligible_entities and profile.entity_type == "PHA":
        # PHAs can frequently co-sponsor via a 501(c)(3) affiliate
        entity_fit = 42.0
    else:
        entity_fit = 10.0

    # 2. Program & AMI alignment
    focus_overlap = len(set(grant.focus_areas) & set(profile.service_focus))
    focus_ratio = focus_overlap / max(1, len(grant.focus_areas))
    ami_match = 1.0 if any(b <= grant.target_ami_max for b in profile.target_ami_bands) else 0.35
    program_alignment = _clamp(round((focus_ratio * 75.0) + (ami_match * 25.0), 1))

    # 3. Match / cost-share capacity
    if grant.match_required_pct <= 0:
        match_capacity = 100.0
    elif profile.available_match_pct >= grant.match_required_pct:
        headroom = min(15.0, profile.available_match_pct - grant.match_required_pct)
        match_capacity = _clamp(round(88.0 + (headroom / 15.0) * 12.0, 1))
    else:
        coverage = profile.available_match_pct / max(1.0, grant.match_required_pct)
        match_capacity = _clamp(round(coverage * 82.0, 1))

    # 4. AI & Data reporting readiness
    data_delta = profile.ai_data_readiness - grant.reporting_complexity
    ai_data_readiness = _clamp(round(78.0 + data_delta * 0.85, 1))

    # 5. Regulatory & compliance capacity
    comp_delta = profile.compliance_capacity - grant.compliance_intensity
    compliance_capacity = _clamp(round(78.0 + comp_delta * 0.85, 1))

    # 6. Timeline feasibility (already awarded/active grants get monitoring credit)
    if grant.stage in ACTIVE_DRAWDOWN_STAGES or grant.stage == "Submitted":
        if days_left < 0:
            timeline_feasibility = 35.0
        elif days_left <= 14:
            timeline_feasibility = 72.0
        else:
            timeline_feasibility = 94.0
    else:
        effective_lead = max(7.0, grant.min_lead_days * (1.25 - 0.5 * (profile.grant_writing_capacity / 100.0)))
        if days_left <= 0:
            timeline_feasibility = 12.0
        else:
            ratio = days_left / effective_lead
            timeline_feasibility = _clamp(round(min(1.0, ratio) * 95.0 + (5.0 if ratio >= 1.25 else 0.0), 1))

    dimensions = {
        "entity_fit": round(entity_fit, 1),
        "program_alignment": round(program_alignment, 1),
        "match_capacity": round(match_capacity, 1),
        "ai_data_readiness": round(ai_data_readiness, 1),
        "compliance_capacity": round(compliance_capacity, 1),
        "timeline_feasibility": round(timeline_feasibility, 1),
    }

    weighted = sum(dimensions[k] * w for k, w in ELIGIBILITY_WEIGHTS.items())
    # Hard eligibility guardrail: non-eligible primary entity caps composite score
    if not entity_eligible:
        weighted = min(weighted, 59.0)
    composite = round(_clamp(weighted), 1)

    if not entity_eligible and entity_fit < 30.0:
        tier = "Ineligible"
    elif not entity_eligible:
        tier = "Partner Required"
    elif composite >= 82.0:
        tier = "High Fit"
    elif composite >= 68.0:
        tier = "Conditional Fit"
    else:
        tier = "Stretch"

    strengths: list[str] = []
    gaps: list[str] = []

    if entity_eligible:
        strengths.append(f"Direct {profile.entity_type} applicant eligibility")
    elif entity_fit >= 40.0:
        gaps.append("Requires 501(c)(3) affiliate or nonprofit co-sponsor")
    else:
        gaps.append(f"Entity type {profile.entity_type} not listed in eligible applicants")

    if program_alignment >= 85.0:
        strengths.append(f"Strong housing typology & <= {grant.target_ami_max}% AMI alignment")
    elif program_alignment < 65.0:
        gaps.append("Partial program focus overlap — verify local housing plan alignment")

    if match_capacity >= 88.0:
        strengths.append(
            "No local cash match required"
            if grant.match_required_pct == 0
            else f"Match reserve ({profile.available_match_pct:.0f}%) covers {grant.match_required_pct:.0f}% requirement"
        )
    elif match_capacity < 75.0:
        gaps.append(
            f"Match shortfall: requires {grant.match_required_pct:.0f}% vs {profile.available_match_pct:.0f}% available"
        )

    if ai_data_readiness >= 82.0:
        strengths.append("HMIS/ERP reporting pipeline ready for automated compliance exports")
    elif ai_data_readiness < 70.0:
        gaps.append("Elevated reporting complexity — pre-stage HMIS/data audit templates")

    if compliance_capacity < 72.0:
        gaps.append("High regulatory load (Davis-Bacon/NEPA/QAP) — assign compliance lead early")

    if timeline_feasibility < 65.0:
        gaps.append(f"Tight lead window ({days_left}d remaining vs {grant.min_lead_days}d typical prep)")

    return EligibilityScore(
        grant_id=grant.grant_id,
        composite_score=composite,
        tier=tier,
        entity_eligible=entity_eligible,
        dimensions=dimensions,
        strengths=tuple(strengths),
        gaps=tuple(gaps),
    )


def classify_urgency(
    grant: GrantRecord,
    reference_date: str | date = DEFAULT_REFERENCE_DATE,
) -> UrgencyAssessment:
    """Place a grant deadline into a deterministic urgency bucket."""
    ref = parse_iso_date(reference_date) or date.fromisoformat(DEFAULT_REFERENCE_DATE)
    due = parse_iso_date(grant.deadline_date)
    if due is None:
        return UrgencyAssessment(
            grant_id=grant.grant_id,
            deadline_date="",
            days_remaining=999,
            bucket="planned_90d_plus",
            label="Unscheduled",
            next_milestone=grant.next_milestone,
        )

    days_remaining = (due - ref).days
    if days_remaining < 0:
        bucket = "overdue"
        label = f"Overdue ({abs(days_remaining)}d)"
    elif days_remaining <= 14:
        bucket = "critical_14d"
        label = f"Critical ({days_remaining}d)"
    elif days_remaining <= 30:
        bucket = "urgent_30d"
        label = f"Urgent ({days_remaining}d)"
    elif days_remaining <= 60:
        bucket = "upcoming_60d"
        label = f"Upcoming ({days_remaining}d)"
    elif grant.stage in ACTIVE_DRAWDOWN_STAGES:
        bucket = "awarded_monitoring"
        label = f"Monitoring ({days_remaining}d)"
    else:
        bucket = "planned_90d_plus"
        label = f"Planned ({days_remaining}d)"

    return UrgencyAssessment(
        grant_id=grant.grant_id,
        deadline_date=due.isoformat(),
        days_remaining=days_remaining,
        bucket=bucket,
        label=label,
        next_milestone=grant.next_milestone,
    )


def project_burn_rate(
    grant: GrantRecord,
    reference_date: str | date = DEFAULT_REFERENCE_DATE,
) -> BurnProjection:
    """Project draw-down burn rate and recapture risk for a grant."""
    ref = parse_iso_date(reference_date) or date.fromisoformat(DEFAULT_REFERENCE_DATE)
    start = parse_iso_date(grant.period_start)
    end = parse_iso_date(grant.period_end)

    funding = max(0.0, float(grant.funding_amount))
    drawn = max(0.0, min(funding, float(grant.drawn_amount)))
    remaining = round(funding - drawn, 2)
    drawn_pct = round((drawn / funding) * 100.0, 1) if funding > 0 else 0.0

    if grant.stage not in ACTIVE_DRAWDOWN_STAGES or start is None or end is None or end <= start:
        return BurnProjection(
            grant_id=grant.grant_id,
            stage=grant.stage,
            funding_amount=funding,
            drawn_amount=drawn,
            remaining_amount=remaining,
            drawn_pct=drawn_pct,
            expected_pace_pct=0.0,
            pace_variance_pct=0.0,
            months_elapsed=0.0,
            months_remaining=0.0,
            current_monthly_burn=0.0,
            required_monthly_burn=0.0,
            projected_unspent_at_end=0.0,
            recapture_risk=False,
            status="not_started",
        )

    total_days = max(1, (end - start).days)
    elapsed_days = max(0, min(total_days, (ref - start).days))
    remaining_days = max(0, (end - ref).days)

    expected_pace_pct = round((elapsed_days / total_days) * 100.0, 1)
    pace_variance_pct = round(drawn_pct - expected_pace_pct, 1)

    months_elapsed = round(elapsed_days / 30.4375, 2)
    months_remaining = round(remaining_days / 30.4375, 2)

    current_monthly_burn = round(drawn / months_elapsed, 2) if months_elapsed > 0 else 0.0
    required_monthly_burn = round(remaining / months_remaining, 2) if months_remaining > 0 else remaining

    if drawn_pct >= 97.5:
        projected_unspent = round(max(0.0, remaining), 2)
        status = "completed"
        recapture_risk = False
    elif elapsed_days == 0:
        projected_unspent = 0.0
        status = "not_started"
        recapture_risk = False
    else:
        projected_additional = current_monthly_burn * months_remaining
        projected_total = min(funding, drawn + projected_additional)
        projected_unspent = round(max(0.0, funding - projected_total), 2)

        if pace_variance_pct <= -15.0 or (projected_unspent > funding * 0.12 and months_elapsed >= 3.0):
            status = "under_burning"
            recapture_risk = projected_unspent > 0
        elif pace_variance_pct >= 18.0:
            status = "over_burning"
            recapture_risk = False
        else:
            status = "on_track"
            recapture_risk = False

    return BurnProjection(
        grant_id=grant.grant_id,
        stage=grant.stage,
        funding_amount=funding,
        drawn_amount=drawn,
        remaining_amount=remaining,
        drawn_pct=drawn_pct,
        expected_pace_pct=expected_pace_pct,
        pace_variance_pct=pace_variance_pct,
        months_elapsed=months_elapsed,
        months_remaining=months_remaining,
        current_monthly_burn=current_monthly_burn,
        required_monthly_burn=required_monthly_burn,
        projected_unspent_at_end=projected_unspent,
        recapture_risk=recapture_risk,
        status=status,
    )


def build_portfolio_summary(
    grants: Iterable[GrantRecord],
    profile: AgencyProfile = DEFAULT_AGENCY_PROFILE,
    reference_date: str | date = DEFAULT_REFERENCE_DATE,
) -> dict[str, object]:
    """Build complete aggregate analytics for the portfolio & dashboard."""
    grant_list = list(grants)
    scores = [score_eligibility(g, profile, reference_date) for g in grant_list]
    urgencies = [classify_urgency(g, reference_date) for g in grant_list]
    burns = [project_burn_rate(g, reference_date) for g in grant_list]

    stage_funnel = []
    for stage in PIPELINE_STAGES:
        in_stage = [g for g in grant_list if g.stage == stage]
        stage_funnel.append(
            {
                "stage": stage,
                "count": len(in_stage),
                "amount": round(sum(g.funding_amount for g in in_stage), 2),
            }
        )

    urgency_counts: dict[str, int] = {}
    for u in urgencies:
        urgency_counts[u.bucket] = urgency_counts.get(u.bucket, 0) + 1

    active_burns = [b for b in burns if b.stage in ACTIVE_DRAWDOWN_STAGES]
    total_pipeline = round(sum(g.funding_amount for g in grant_list), 2)
    active_awarded = round(sum(b.funding_amount for b in active_burns), 2)
    active_drawn = round(sum(b.drawn_amount for b in active_burns), 2)
    recapture_exposure = round(sum(b.projected_unspent_at_end for b in active_burns if b.recapture_risk), 2)

    avg_composite = round(sum(s.composite_score for s in scores) / len(scores), 1) if scores else 0.0
    avg_dimensions = {
        dim: round(sum(s.dimensions[dim] for s in scores) / len(scores), 1) if scores else 0.0
        for dim in ELIGIBILITY_WEIGHTS
    }

    return {
        "reference_date": (
            reference_date.isoformat() if isinstance(reference_date, date) else str(reference_date)
        ),
        "agency_profile": profile.to_dict(),
        "kpis": {
            "total_grants": len(grant_list),
            "total_pipeline_amount": total_pipeline,
            "active_awarded_amount": active_awarded,
            "active_drawn_amount": active_drawn,
            "active_drawn_pct": round((active_drawn / active_awarded) * 100.0, 1) if active_awarded > 0 else 0.0,
            "recapture_risk_amount": recapture_exposure,
            "recapture_risk_count": sum(1 for b in active_burns if b.recapture_risk),
            "urgent_30d_count": sum(
                1 for u in urgencies if u.bucket in {"overdue", "critical_14d", "urgent_30d"}
            ),
            "avg_readiness_score": avg_composite,
        },
        "stage_funnel": stage_funnel,
        "urgency_counts": urgency_counts,
        "avg_radar_dimensions": avg_dimensions,
        "grants": [
            {
                **g.to_dict(),
                "eligibility": s.to_dict(),
                "urgency": u.to_dict(),
                "burn": b.to_dict(),
            }
            for g, s, u, b in zip(grant_list, scores, urgencies, burns)
        ],
    }
