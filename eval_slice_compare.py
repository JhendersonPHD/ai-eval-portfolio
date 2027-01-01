"""Eval slice comparison helper.

Pure Python, stdlib only. Compares two model runs slice by slice:
pass rates, percentage-point deltas, direction, and sample-count
warnings (small samples, missing slices, mismatched totals). A run is
``{"name": ..., "slices": {slice_id: {"passed": int, "total": int}}}``
or ``{"name": ..., "slices": [{"slice": id, "passed": int, "total": int}]}``.
"""

SCHEMA = "l3-portfolio/eval-slice-compare/v1"


class SliceError(ValueError):
    pass


def _count(value, field, slice_id):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise SliceError(f"slice {slice_id!r}: {field} must be a non-negative int")
    return value


def normalize_run(run):
    """Validate a run and return ``{name, slices: {id: {passed, total, pass_rate}}}``."""
    if not isinstance(run, dict):
        raise SliceError("run must be a dict")
    name = run.get("name")
    if not isinstance(name, str) or not name.strip():
        raise SliceError("run requires a non-empty name")
    raw = run.get("slices")
    if not isinstance(raw, (dict, list)) or not raw:
        raise SliceError(f"run {name!r}: slices must be a non-empty dict or list")
    slices = {}
    entries = (
        [(slice_id, values) for slice_id, values in raw.items()]
        if isinstance(raw, dict)
        else [(entry.get("slice"), entry) for entry in raw]
    )
    for slice_id, entry in entries:
        if not isinstance(slice_id, str) or not slice_id.strip():
            raise SliceError(f"run {name!r}: slice id must be a non-empty string")
        if slice_id in slices:
            raise SliceError(f"run {name!r}: duplicate slice {slice_id!r}")
        if not isinstance(entry, dict) or "passed" not in entry or "total" not in entry:
            raise SliceError(f"slice {slice_id!r}: requires passed and total")
        passed = _count(entry["passed"], "passed", slice_id)
        total = _count(entry["total"], "total", slice_id)
        if total == 0:
            raise SliceError(f"slice {slice_id!r}: total must be > 0")
        if passed > total:
            raise SliceError(f"slice {slice_id!r}: passed ({passed}) exceeds total ({total})")
        slices[slice_id] = {
            "passed": passed,
            "total": total,
            "pass_rate": round(passed / total, 4),
        }
    return {"name": name, "slices": slices}


def compare_slices(baseline, candidate, *, min_samples=30):
    """Per-slice comparison records, sorted by slice id.

    Each record: ``{slice, baseline, candidate, delta_pp, direction,
    warnings}`` where ``delta_pp`` is candidate minus baseline in
    percentage points (``None`` when a side is missing) and direction
    is ``up`` / ``down`` / ``flat`` / ``missing``.
    """
    if not isinstance(min_samples, int) or isinstance(min_samples, bool) or min_samples < 1:
        raise SliceError("min_samples must be a positive int")
    base = normalize_run(baseline)["slices"]
    cand = normalize_run(candidate)["slices"]
    records = []
    for slice_id in sorted(set(base) | set(cand)):
        b, c = base.get(slice_id), cand.get(slice_id)
        warnings = []
        if b is None:
            warnings.append("missing-in-baseline")
        if c is None:
            warnings.append("missing-in-candidate")
        if b is not None and c is not None:
            if b["total"] != c["total"]:
                warnings.append("sample-count-mismatch")
            delta_pp = round((c["pass_rate"] - b["pass_rate"]) * 100.0, 2)
            direction = "up" if delta_pp > 0 else "down" if delta_pp < 0 else "flat"
        else:
            delta_pp, direction = None, "missing"
        for side in (b, c):
            if side is not None and side["total"] < min_samples:
                warnings.append("small-sample")
                break
        records.append(
            {
                "slice": slice_id,
                "baseline": b,
                "candidate": c,
                "delta_pp": delta_pp,
                "direction": direction,
                "warnings": warnings,
            }
        )
    return records


def summarize_comparison(records):
    """Aggregate counts, mean delta, and best/worst slices."""
    if not isinstance(records, (list, tuple)) or not records:
        raise SliceError("records must be a non-empty list")
    deltas = [r["delta_pp"] for r in records if r["delta_pp"] is not None]
    best = worst = None
    if deltas:
        best = max((r for r in records if r["delta_pp"] is not None), key=lambda r: r["delta_pp"])
        worst = min((r for r in records if r["delta_pp"] is not None), key=lambda r: r["delta_pp"])
    return {
        "slices": len(records),
        "improved": sum(1 for r in records if r["direction"] == "up"),
        "regressed": sum(1 for r in records if r["direction"] == "down"),
        "flat": sum(1 for r in records if r["direction"] == "flat"),
        "missing": sum(1 for r in records if r["direction"] == "missing"),
        "mean_delta_pp": round(sum(deltas) / len(deltas), 2) if deltas else None,
        "best_slice": best["slice"] if best else None,
        "worst_slice": worst["slice"] if worst else None,
    }


def _rate_cell(side):
    return "—" if side is None else f"{side['pass_rate'] * 100:.1f}% ({side['passed']}/{side['total']})"


def render_slice_comparison_markdown(records):
    """Render comparison records as a Markdown table."""
    lines = [
        "| Slice | baseline | candidate | delta (pp) | warnings |",
        "|---|---|---|---|---|",
    ]
    for record in records:
        delta = "—" if record["delta_pp"] is None else f"{record['delta_pp']:+.2f}"
        lines.append(
            f"| {record['slice']} | {_rate_cell(record['baseline'])} "
            f"| {_rate_cell(record['candidate'])} | {delta} "
            f"| {', '.join(record['warnings']) or '—'} |"
        )
    return "\n".join(lines)
