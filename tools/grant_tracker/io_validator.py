"""Strict CSV/JSON import, export, and schema + PII validation."""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any, Iterable

from .models import (
    PIPELINE_STAGES,
    PROGRAM_FAMILIES,
    REQUIRED_GRANT_FIELDS,
    SCHEMA_VERSION,
    GrantRecord,
    ValidationIssue,
    ValidationReport,
    parse_iso_date,
)

CSV_COLUMNS: tuple[str, ...] = (
    "grant_id",
    "title",
    "funder",
    "program_family",
    "aln_code",
    "stage",
    "funding_amount",
    "drawn_amount",
    "match_required_pct",
    "deadline_date",
    "period_start",
    "period_end",
    "eligible_entities",
    "focus_areas",
    "target_ami_max",
    "min_lead_days",
    "reporting_complexity",
    "compliance_intensity",
    "next_milestone",
    "compliance_tags",
    "statutory_note",
    "data_provenance",
)

# Guard against accidental personal data pasting into public grant catalogs
PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone", re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
)


def _split_list(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(str(v).strip() for v in value if str(v).strip())
    text = str(value).strip()
    if not text:
        return ()
    sep = ";" if ";" in text else ","
    return tuple(part.strip() for part in text.split(sep) if part.strip())


def _safe_float(value: Any, default: float = 0.0) -> tuple[float, bool]:
    if value is None or str(value).strip() == "":
        return default, True
    try:
        cleaned = str(value).replace("$", "").replace(",", "").strip()
        return float(cleaned), True
    except ValueError:
        return default, False


def _safe_int(value: Any, default: int = 0) -> tuple[int, bool]:
    if value is None or str(value).strip() == "":
        return default, True
    try:
        return int(float(str(value).strip())), True
    except ValueError:
        return default, False


def coerce_grant_record(raw: dict[str, Any]) -> GrantRecord:
    """Convert a raw dict (from JSON or CSV) into a normalized GrantRecord."""
    funding, _ = _safe_float(raw.get("funding_amount"), 0.0)
    drawn, _ = _safe_float(raw.get("drawn_amount"), 0.0)
    match_pct, _ = _safe_float(raw.get("match_required_pct"), 0.0)
    target_ami, _ = _safe_int(raw.get("target_ami_max"), 80)
    min_lead, _ = _safe_int(raw.get("min_lead_days"), 30)
    reporting, _ = _safe_float(raw.get("reporting_complexity"), 55.0)
    compliance, _ = _safe_float(raw.get("compliance_intensity"), 60.0)

    return GrantRecord(
        grant_id=str(raw.get("grant_id", "")).strip(),
        title=str(raw.get("title", "")).strip(),
        funder=str(raw.get("funder", "")).strip(),
        program_family=str(raw.get("program_family", "")).strip(),
        aln_code=str(raw.get("aln_code", "")).strip(),
        stage=str(raw.get("stage", "")).strip(),
        funding_amount=funding,
        drawn_amount=drawn,
        match_required_pct=match_pct,
        deadline_date=str(raw.get("deadline_date", "")).strip(),
        period_start=str(raw.get("period_start", "")).strip(),
        period_end=str(raw.get("period_end", "")).strip(),
        eligible_entities=_split_list(raw.get("eligible_entities")),
        focus_areas=_split_list(raw.get("focus_areas")),
        target_ami_max=target_ami,
        min_lead_days=min_lead,
        reporting_complexity=reporting,
        compliance_intensity=compliance,
        next_milestone=str(raw.get("next_milestone", "")).strip(),
        compliance_tags=_split_list(raw.get("compliance_tags")),
        statutory_note=str(raw.get("statutory_note", "")).strip(),
        data_provenance=str(
            raw.get("data_provenance")
            or "Illustrative synthetic scenario based on public program metadata"
        ).strip(),
    )


def validate_records(raw_records: Iterable[dict[str, Any] | GrantRecord]) -> ValidationReport:
    """Validate grant records for schema integrity, financial bounds, dates, and zero PII."""
    issues: list[ValidationIssue] = []
    seen_ids: set[str] = set()
    total = 0
    valid_count = 0

    for idx, item in enumerate(raw_records):
        total += 1
        row_errors = 0
        raw: dict[str, Any] = item.to_dict() if isinstance(item, GrantRecord) else dict(item)
        gid = str(raw.get("grant_id", "")).strip() or f"ROW-{idx + 1}"

        # Required fields
        for req in REQUIRED_GRANT_FIELDS:
            val = raw.get(req)
            if val is None or str(val).strip() == "":
                issues.append(ValidationIssue(idx, gid, req, "error", f"Missing required field '{req}'"))
                row_errors += 1

        # Duplicate ID check
        clean_id = str(raw.get("grant_id", "")).strip()
        if clean_id:
            if clean_id in seen_ids:
                issues.append(ValidationIssue(idx, gid, "grant_id", "error", f"Duplicate grant_id '{clean_id}'"))
                row_errors += 1
            seen_ids.add(clean_id)

        # Stage and family checks
        stage = str(raw.get("stage", "")).strip()
        if stage and stage not in PIPELINE_STAGES:
            issues.append(
                ValidationIssue(
                    idx, gid, "stage", "error", f"Invalid stage '{stage}'; expected one of {PIPELINE_STAGES}"
                )
            )
            row_errors += 1

        family = str(raw.get("program_family", "")).strip()
        if family and family not in PROGRAM_FAMILIES:
            issues.append(
                ValidationIssue(
                    idx,
                    gid,
                    "program_family",
                    "warning",
                    f"Non-standard program_family '{family}'; expected one of {PROGRAM_FAMILIES}",
                )
            )

        # Financial & numeric bounds
        funding, funding_ok = _safe_float(raw.get("funding_amount"), -1.0)
        if not funding_ok or funding <= 0:
            issues.append(ValidationIssue(idx, gid, "funding_amount", "error", "funding_amount must be > 0"))
            row_errors += 1

        drawn, drawn_ok = _safe_float(raw.get("drawn_amount"), 0.0)
        if not drawn_ok or drawn < 0:
            issues.append(ValidationIssue(idx, gid, "drawn_amount", "error", "drawn_amount must be >= 0"))
            row_errors += 1
        elif funding_ok and funding > 0 and drawn > funding:
            issues.append(
                ValidationIssue(idx, gid, "drawn_amount", "error", "drawn_amount cannot exceed funding_amount")
            )
            row_errors += 1

        match_pct, match_ok = _safe_float(raw.get("match_required_pct"), 0.0)
        if not match_ok or match_pct < 0 or match_pct > 100:
            issues.append(
                ValidationIssue(idx, gid, "match_required_pct", "error", "match_required_pct must be between 0 and 100")
            )
            row_errors += 1

        # Date format checks
        for date_field in ("deadline_date", "period_start", "period_end"):
            raw_date = str(raw.get(date_field, "")).strip()
            if not raw_date:
                continue
            try:
                parse_iso_date(raw_date)
            except ValueError:
                issues.append(
                    ValidationIssue(
                        idx, gid, date_field, "error", f"Invalid ISO date '{raw_date}' (expected YYYY-MM-DD)"
                    )
                )
                row_errors += 1

        start_str = str(raw.get("period_start", "")).strip()
        end_str = str(raw.get("period_end", "")).strip()
        if start_str and end_str:
            try:
                d_start = parse_iso_date(start_str)
                d_end = parse_iso_date(end_str)
                if d_start and d_end and d_end <= d_start:
                    issues.append(
                        ValidationIssue(idx, gid, "period_end", "error", "period_end must be after period_start")
                    )
                    row_errors += 1
            except ValueError:
                pass

        # PII hygiene guard across all text fields
        for field_name, val in raw.items():
            text_val = " ".join(str(v) for v in val) if isinstance(val, (list, tuple)) else str(val or "")
            for pii_label, pattern in PII_PATTERNS:
                if pattern.search(text_val):
                    issues.append(
                        ValidationIssue(
                            idx,
                            gid,
                            field_name,
                            "error",
                            f"Potential PII ({pii_label}) detected — strip personal identifiers before import",
                        )
                    )
                    row_errors += 1

        if row_errors == 0:
            valid_count += 1

    error_count = sum(1 for issue in issues if issue.severity == "error")
    warning_count = sum(1 for issue in issues if issue.severity == "warning")
    return ValidationReport(
        valid=error_count == 0 and total > 0,
        total_records=total,
        valid_records=valid_count,
        error_count=error_count,
        warning_count=warning_count,
        issues=tuple(issues),
    )


def import_json_text(text: str) -> tuple[list[GrantRecord], ValidationReport]:
    """Parse JSON text (either array of grants or {grants: [...]}) and validate."""
    parsed = json.loads(text)
    if isinstance(parsed, dict) and isinstance(parsed.get("grants"), list):
        raw_list = parsed["grants"]
    elif isinstance(parsed, list):
        raw_list = parsed
    else:
        raise ValueError("JSON root must be a list of grant objects or an object containing a 'grants' list")

    report = validate_records(raw_list)
    records = [coerce_grant_record(row) for row in raw_list] if report.valid else []
    return records, report


def import_json(path: str | Path) -> tuple[list[GrantRecord], ValidationReport]:
    """Load and validate grant records from a JSON file."""
    return import_json_text(Path(path).read_text(encoding="utf-8"))


def export_json_text(grants: Iterable[GrantRecord], *, metadata: dict[str, Any] | None = None) -> str:
    """Serialize grant records into canonical JSON string."""
    payload: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "notice": "Illustrative synthetic portfolio paired with public HUD & WA Commerce program metadata. Zero real PII.",
        "grants": [g.to_dict() for g in grants],
    }
    if metadata:
        payload["metadata"] = metadata
    return json.dumps(payload, indent=2) + "\n"


def export_json(grants: Iterable[GrantRecord], path: str | Path, *, metadata: dict[str, Any] | None = None) -> Path:
    """Write canonical JSON export to disk."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(export_json_text(grants, metadata=metadata), encoding="utf-8")
    return out


def import_csv_text(text: str) -> tuple[list[GrantRecord], ValidationReport]:
    """Parse CSV text into GrantRecords with full schema & PII validation."""
    reader = csv.DictReader(io.StringIO(text))
    raw_list = [dict(row) for row in reader]
    report = validate_records(raw_list)
    records = [coerce_grant_record(row) for row in raw_list] if report.valid else []
    return records, report


def import_csv(path: str | Path) -> tuple[list[GrantRecord], ValidationReport]:
    """Load and validate grant records from a CSV file."""
    return import_csv_text(Path(path).read_text(encoding="utf-8"))


def export_csv_text(grants: Iterable[GrantRecord]) -> str:
    """Serialize grant records to RFC-4180 CSV text."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for g in grants:
        row = g.to_dict()
        row["eligible_entities"] = "; ".join(g.eligible_entities)
        row["focus_areas"] = "; ".join(g.focus_areas)
        row["compliance_tags"] = "; ".join(g.compliance_tags)
        writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    return buf.getvalue()


def export_csv(grants: Iterable[GrantRecord], path: str | Path) -> Path:
    """Write grant records CSV export to disk."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(export_csv_text(grants), encoding="utf-8")
    return out
