"""Data model for mcp-firewall-scan findings and reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")

SEVERITY_WEIGHT = {
    "critical": 40,
    "high": 20,
    "medium": 7,
    "low": 2,
    "info": 0,
}

DECISION_PASS = "pass"
DECISION_WARN = "warn"
DECISION_BLOCK = "block"


@dataclass(frozen=True)
class Finding:
    """One scanner observation about one tool (or one drift delta)."""

    rule_id: str
    detector: str
    severity: str
    tool: str
    message: str
    evidence: str = ""
    remediation: str = ""
    field_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "detector": self.detector,
            "severity": self.severity,
            "tool": self.tool,
            "message": self.message,
            "evidence": self.evidence,
            "remediation": self.remediation,
            "field_path": self.field_path,
        }


@dataclass
class ScanReport:
    """Aggregate result of a scan: findings, decision, and trace."""

    source: str
    tool_count: int
    findings: List[Finding] = field(default_factory=list)
    drift: Dict[str, Any] = field(default_factory=dict)
    scanned_at: str = ""
    scanner_version: str = ""

    @property
    def counts(self) -> Dict[str, int]:
        out = {sev: 0 for sev in SEVERITY_ORDER}
        for f in self.findings:
            out[f.severity] += 1
        return out

    @property
    def score(self) -> int:
        return sum(SEVERITY_WEIGHT[f.severity] for f in self.findings)

    @property
    def decision(self) -> str:
        c = self.counts
        if c["critical"] or c["high"]:
            return DECISION_BLOCK
        if c["medium"]:
            return DECISION_WARN
        return DECISION_PASS

    def sorted_findings(self) -> List[Finding]:
        rank = {s: i for i, s in enumerate(SEVERITY_ORDER)}
        return sorted(self.findings, key=lambda f: (rank[f.severity], f.rule_id, f.tool))

    def summary(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "scanned_at": self.scanned_at,
            "scanner_version": self.scanner_version,
            "tool_count": self.tool_count,
            "counts": self.counts,
            "score": self.score,
            "decision": self.decision,
            "drift": self.drift,
            "findings": [f.to_dict() for f in self.sorted_findings()],
        }

    def trace(self) -> List[Dict[str, Any]]:
        """Pass/block trace: one row per tool, in scan order."""
        rows: List[Dict[str, Any]] = []
        by_tool: Dict[str, List[Finding]] = {}
        for f in self.findings:
            by_tool.setdefault(f.tool, []).append(f)
        for tool in self.tool_names:
            hits = by_tool.get(tool, [])
            worst = min((f.severity for f in hits), key=lambda s: SEVERITY_ORDER.index(s), default=None)
            rows.append(
                {
                    "tool": tool,
                    "verdict": DECISION_BLOCK if worst in ("critical", "high") else (DECISION_WARN if worst else DECISION_PASS),
                    "rules": sorted({f.rule_id for f in hits}),
                }
            )
        return rows

    tool_names: List[str] = field(default_factory=list)


def severity_rank(severity: str) -> Optional[int]:
    try:
        return SEVERITY_ORDER.index(severity)
    except ValueError:
        return None
