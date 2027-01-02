"""Data models and schema constants for Public Housing & Grant Tracker."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

SCHEMA_VERSION = "grant-tracker/v1"

PIPELINE_STAGES: tuple[str, ...] = (
    "Prospect",
    "Drafting",
    "Submitted",
    "Awarded",
    "Active Drawdown",
    "Closeout",
)

PROGRAM_FAMILIES: tuple[str, ...] = (
    "HUD Federal",
    "WA Commerce",
    "Tax Credit / Bond",
    "Weatherization",
    "Supportive Housing",
    "USDA Rural",
)

URGENCY_BUCKETS: tuple[str, ...] = (
    "overdue",
    "critical_14d",
    "urgent_30d",
    "upcoming_60d",
    "planned_90d_plus",
    "awarded_monitoring",
)

VALID_ENTITY_TYPES: tuple[str, ...] = (
    "PHA",
    "Municipality",
    "County",
    "Nonprofit",
    "Tribal",
    "Community Action Agency",
)

REQUIRED_GRANT_FIELDS: tuple[str, ...] = (
    "grant_id",
    "title",
    "funder",
    "program_family",
    "stage",
    "funding_amount",
    "deadline_date",
)


def parse_iso_date(value: str | date | None) -> date | None:
    """Parse an ISO-8601 YYYY-MM-DD date string or return None."""
    if value is None:
        return None
    if isinstance(value, date):
        return value
    cleaned = str(value).strip()
    if not cleaned:
        return None
    return date.fromisoformat(cleaned)


@dataclass(frozen=True)
class AgencyProfile:
    """Applicant housing authority / local government readiness profile."""

    agency_name: str
    entity_type: str
    jurisdiction: str
    service_focus: tuple[str, ...]
    target_ami_bands: tuple[int, ...]
    available_match_pct: float
    ai_data_readiness: float  # 0-100: HMIS/Yardi automation, audit-ready exports
    compliance_capacity: float  # 0-100: NEPA, Davis-Bacon, Section 3, 2 CFR 200
    grant_writing_capacity: float  # 0-100: staffing bandwidth for lead time
    active_units: int = 0
    is_illustrative: bool = True

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["service_focus"] = list(self.service_focus)
        data["target_ami_bands"] = list(self.target_ami_bands)
        return data


@dataclass(frozen=True)
class GrantRecord:
    """Single housing grant opportunity or active award record."""

    grant_id: str
    title: str
    funder: str
    program_family: str
    aln_code: str  # Assistance Listing Number (CFDA) or State Program ID
    stage: str
    funding_amount: float
    drawn_amount: float
    match_required_pct: float
    deadline_date: str  # Next submission or compliance milestone (YYYY-MM-DD)
    period_start: str  # Performance period start (YYYY-MM-DD) or ""
    period_end: str  # Performance period end (YYYY-MM-DD) or ""
    eligible_entities: tuple[str, ...] = field(default_factory=tuple)
    focus_areas: tuple[str, ...] = field(default_factory=tuple)
    target_ami_max: int = 80
    min_lead_days: int = 30
    reporting_complexity: float = 55.0  # 0-100
    compliance_intensity: float = 60.0  # 0-100
    next_milestone: str = ""
    compliance_tags: tuple[str, ...] = field(default_factory=tuple)
    statutory_note: str = ""
    data_provenance: str = "Illustrative synthetic scenario based on public program metadata"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["eligible_entities"] = list(self.eligible_entities)
        data["focus_areas"] = list(self.focus_areas)
        data["compliance_tags"] = list(self.compliance_tags)
        return data


@dataclass(frozen=True)
class EligibilityScore:
    """Six-axis AI readiness & eligibility match evaluation for a grant."""

    grant_id: str
    composite_score: float
    tier: str
    entity_eligible: bool
    dimensions: dict[str, float]
    strengths: tuple[str, ...]
    gaps: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "composite_score": self.composite_score,
            "tier": self.tier,
            "entity_eligible": self.entity_eligible,
            "dimensions": dict(self.dimensions),
            "strengths": list(self.strengths),
            "gaps": list(self.gaps),
        }


@dataclass(frozen=True)
class UrgencyAssessment:
    """Deadline urgency classification for a grant."""

    grant_id: str
    deadline_date: str
    days_remaining: int
    bucket: str
    label: str
    next_milestone: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BurnProjection:
    """Draw-down burn rate and recapture risk projection for a grant."""

    grant_id: str
    stage: str
    funding_amount: float
    drawn_amount: float
    remaining_amount: float
    drawn_pct: float
    expected_pace_pct: float
    pace_variance_pct: float
    months_elapsed: float
    months_remaining: float
    current_monthly_burn: float
    required_monthly_burn: float
    projected_unspent_at_end: float
    recapture_risk: bool
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationIssue:
    """Single validation finding for imported or catalog grant records."""

    row_index: int
    grant_id: str
    field: str
    severity: str  # "error" or "warning"
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationReport:
    """Structured validation outcome for a batch of grant records."""

    valid: bool
    total_records: int
    valid_records: int
    error_count: int
    warning_count: int
    issues: tuple[ValidationIssue, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "total_records": self.total_records,
            "valid_records": self.valid_records,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "issues": [issue.to_dict() for issue in self.issues],
        }
