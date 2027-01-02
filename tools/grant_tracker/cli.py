"""Command-line interface for Public Housing & Grant Tracker analytics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .analytics import build_portfolio_summary, classify_urgency, project_burn_rate, score_eligibility
from .catalog import DEFAULT_AGENCY_PROFILE, DEFAULT_REFERENCE_DATE, get_default_catalog
from .io_validator import export_csv, export_json, import_csv, import_json
from .models import GrantRecord


def _load_grants(input_path: str | None) -> list[GrantRecord]:
    if not input_path:
        return get_default_catalog()
    path = Path(input_path)
    if path.suffix.lower() == ".csv":
        records, report = import_csv(path)
    else:
        records, report = import_json(path)
    if not report.valid:
        details = "; ".join(f"{i.grant_id}.{i.field}: {i.message}" for i in report.issues if i.severity == "error")
        raise SystemExit(f"Validation failed ({report.error_count} errors): {details}")
    return records


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grant-tracker",
        description="Public Housing & Grant Tracker — HUD / WA Commerce analytics CLI (MIT License).",
    )
    parser.add_argument(
        "--input",
        help="Optional CSV or JSON grant catalog file (defaults to built-in illustrative HUD/WA Commerce catalog).",
    )
    parser.add_argument(
        "--as-of",
        default=DEFAULT_REFERENCE_DATE,
        help=f"Reference ISO date YYYY-MM-DD (default: {DEFAULT_REFERENCE_DATE}).",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("summary", help="Print full portfolio JSON summary with KPIs, funnel, urgency, and burn projections.")

    p_score = sub.add_parser("score", help="Score eligibility and AI readiness across grants.")
    p_score.add_argument("--min-score", type=float, default=0.0, help="Filter grants with composite score >= value.")

    p_dead = sub.add_parser("deadlines", help="List upcoming deadlines grouped by urgency bucket.")
    p_dead.add_argument("--days", type=int, default=365, help="Only show deadlines within N days.")

    p_burn = sub.add_parser("burn", help="Compute draw-down burn rate and recapture risk projections.")
    p_burn.add_argument("--risk-only", action="store_true", help="Only list grants with projected recapture risk.")

    p_val = sub.add_parser("validate", help="Validate a CSV or JSON grant catalog file for schema & PII safety.")
    p_val.add_argument("file", help="Path to CSV or JSON file to validate.")

    p_exp = sub.add_parser("export", help="Export catalog to CSV or JSON.")
    p_exp.add_argument("--format", choices=("json", "csv"), required=True)
    p_exp.add_argument("--out", required=True, help="Output file path.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate":
        path = Path(args.file)
        if path.suffix.lower() == ".csv":
            _, report = import_csv(path)
        else:
            _, report = import_json(path)
        print(json.dumps(report.to_dict(), indent=2))
        return 0 if report.valid else 2

    grants = _load_grants(args.input)

    if args.command == "summary":
        summary = build_portfolio_summary(grants, DEFAULT_AGENCY_PROFILE, args.as_of)
        print(json.dumps(summary, indent=2))
        return 0

    if args.command == "score":
        results = [
            {
                "grant_id": g.grant_id,
                "title": g.title,
                "stage": g.stage,
                **score_eligibility(g, DEFAULT_AGENCY_PROFILE, args.as_of).to_dict(),
            }
            for g in grants
        ]
        filtered = [r for r in results if r["composite_score"] >= args.min_score]
        filtered.sort(key=lambda r: r["composite_score"], reverse=True)
        print(json.dumps(filtered, indent=2))
        return 0

    if args.command == "deadlines":
        results = [
            {
                "title": g.title,
                "funder": g.funder,
                "stage": g.stage,
                **classify_urgency(g, args.as_of).to_dict(),
            }
            for g in grants
        ]
        filtered = [r for r in results if r["days_remaining"] <= args.days]
        filtered.sort(key=lambda r: r["days_remaining"])
        print(json.dumps(filtered, indent=2))
        return 0

    if args.command == "burn":
        projections = [project_burn_rate(g, args.as_of).to_dict() for g in grants]
        if args.risk_only:
            projections = [p for p in projections if p["recapture_risk"]]
        print(json.dumps(projections, indent=2))
        return 0

    if args.command == "export":
        if args.format == "csv":
            export_csv(grants, args.out)
        else:
            export_json(grants, args.out, metadata={"reference_date": args.as_of})
        print(json.dumps({"exported": len(grants), "format": args.format, "path": str(Path(args.out))}))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
