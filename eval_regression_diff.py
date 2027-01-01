"""Statistically-significant metric regression diff between model-eval runs.

Pure Python, stdlib only, offline, deterministic. Compares two eval-run
objects (``{"run_name": str, "metrics": {...}}``) and flags which metric
moves are *regressions* against the declared preference direction and
*statistically significant* at a chosen ``alpha`` with Holm-Bonferroni
step-down adjustment across every tested metric.

Metric specs on either side (one of)::

    0.712                                  # bare number, delta only
    {"value": 0.712, "n": 500}             # binomial rate, two-proportion z
    {"items": [1, 0, 1, ...]}              # paired 0/1 per-item outcomes,
                                           # exact McNemar (same length both
                                           # sides; order = same item ids)

Tests used (references: en.wikipedia.org/wiki/Two-proportion_Z-test,
en.wikipedia.org/wiki/McNemar%27s_test,
en.wikipedia.org/wiki/Holm%E2%80%93Bonferroni_method):

* pooled two-proportion z-test with a normal-approximation two-sided
  p-value (``erfc``), rates required in [0, 1] and ``value * n`` integral;
* exact McNemar on discordant pairs (minlike over Bin(b+c, 1/2), computed
  with integer binomial coefficients — same convention as
  ``tools/mcnemar_paired_eval.py``);
* Holm step-down: sorted ascending, ``p_adj(i) = max_{j<=i} (m-j+1) * p(j)``,
  clamped to 1.

Bare-number metrics (latency, cost, continuous scores) get NO invented
significance: they are classified by delta vs ``min_delta`` and marked
``untested_change`` when material. A drop only counts as
``significant_regression`` when the test p-value (adjusted under Holm)
clears ``alpha`` AND the move exceeds ``min_delta``.

Gate discipline (CS25): diff every candidate against the PINNED baseline
run, never against the previous wave — a regression must not be able to
hide behind a bad predecessor.

Strict L3 air-gap: run names, titles and metric names must not mention
L2 / GlassThorn / Probate / explicit content.

This is the metric-level significance complement of
``tools/benchmark_regression_changelog.py`` (display table) and
``tools/prompt_regression_diff.py`` (per-task pass/fail flips).
"""
import html
import math
import re

SCHEMA = "l3-portfolio/eval-regression-diff/v1"
VERDICTS = ("significant_regression", "regression", "improvement",
            "untested_change", "no_change", "new", "dropped")
_DIRECTIONS = ("higher", "lower", "neutral")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate|\bexplicit\b", re.I)
_EPS = 1e-9


class RegressionError(ValueError):
    """Raised for malformed run documents, specs, or gates."""


def _guard_text(text, what):
    if not isinstance(text, str) or not text.strip():
        raise RegressionError(f"{what} must be a non-empty string")
    if _AIRGAP_RE.search(text):
        raise RegressionError(f"{what} {text!r} violates the L3 air-gap")
    return text.strip()


def _clean_number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RegressionError(f"{what} must be a real number, got {value!r}")
    if not math.isfinite(value):
        raise RegressionError(f"{what} must be finite, got {value!r}")
    return float(value)


def _parse_run(run, what):
    if not isinstance(run, dict):
        raise RegressionError(f"{what} must be a JSON object, got "
                              f"{type(run).__name__}")
    name = _guard_text(run.get("run_name", what), f"{what} run_name")
    metrics = run.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise RegressionError(f"{what}.metrics must be a non-empty object")
    specs = {}
    for key in metrics:
        _guard_text(key, f"{what} metric name")
        specs[key] = _parse_spec(metrics[key], f"{what}.metrics[{key!r}]")
    return name, specs


def _parse_spec(raw, what):
    """Normalise one metric spec to {"value", "n"?, "items"?}."""
    if isinstance(raw, dict):
        bad = set(raw) - {"value", "n", "items"}
        if bad:
            raise RegressionError(f"{what}: unknown keys {sorted(bad)}")
        if "items" in raw:
            if "value" in raw or "n" in raw:
                raise RegressionError(
                    f"{what}: 'items' cannot mix with 'value'/'n'")
            items = raw["items"]
            if not isinstance(items, list) or not items:
                raise RegressionError(f"{what}.items must be a non-empty list")
            y = []
            for x in items:
                v = int(x) if isinstance(x, bool) or (
                    isinstance(x, int) and x in (0, 1)) else None
                if v is None:
                    raise RegressionError(
                        f"{what}.items entries must be 0/1, got {x!r}")
                y.append(v)
            return {"value": sum(y) / len(y), "n": len(y), "items": y}
        if "value" not in raw:
            raise RegressionError(f"{what}: dict needs 'value' (or 'items')")
        value = _clean_number(raw["value"], f"{what}.value")
        if "n" not in raw:
            return {"value": value, "n": None, "items": None}
        n = raw["n"]
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise RegressionError(f"{what}.n must be a positive int")
        if not -_EPS <= value <= 1 + _EPS:
            raise RegressionError(
                f"{what}.value must be a rate in [0, 1] when 'n' is given")
        value = min(1.0, max(0.0, value))
        if abs(value * n - round(value * n)) > 1e-6 * max(1.0, value * n):
            raise RegressionError(
                f"{what}: value*n must be integral (successes), got "
                f"{value}*{n}")
        return {"value": value, "n": n, "items": None}
    return {"value": _clean_number(raw, what),
            "n": None, "items": None}


def normal_two_sided_p(z):
    """Two-sided standard-normal p-value for statistic ``z``."""
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def two_proportion_test(x1, n1, x2, n2):
    """Pooled two-proportion z-test. Returns ``(z, p)``.

    ``xi`` successes out of ``ni`` trials; raises on empty groups.
    """
    for x, n, tag in ((x1, n1, "baseline"), (x2, n2, "candidate")):
        if n <= 0 or x < 0 or x > n:
            raise RegressionError(f"{tag}: need 0 <= x <= n, got {x}/{n}")
    p_pool = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2))
    if se == 0.0:                       # both groups all-fail or all-pass
        return 0.0, 1.0
    z = (x1 / n1 - x2 / n2) / se
    return z, normal_two_sided_p(z)


def mcnemar_exact(b, c):
    """Exact two-sided McNemar p-value (minlike) for discordant counts.

    ``b`` = base-pass/cand-fail pairs, ``c`` = the reverse. p is the Bin(b+c,
    1/2) probability of tables at least as extreme as the observed split,
    summed over integer binomial coefficients (no float drift).
    """
    if isinstance(b, bool) or isinstance(c, bool) \
            or not isinstance(b, int) or not isinstance(c, int) \
            or b < 0 or c < 0:
        raise RegressionError(f"McNemar needs ints b,c >= 0, got {b},{c}")
    n = b + c
    if n == 0:
        return 1.0
    limit = math.comb(n, max(b, c))
    hit = sum(math.comb(n, k) for k in range(n + 1)
              if math.comb(n, k) <= limit)
    return hit / float(2 ** n)


def holm_adjust(pvalues):
    """Holm step-down adjusted p-values, input order preserved.

    Sorted ascending; ``p_adj(i) = max_{j<=i} (m-j+1) * p(j)``, clamped to
    1.0 and monotonically non-decreasing in sorted rank.
    """
    m = len(pvalues)
    if m == 0:
        return []
    for p in pvalues:
        if isinstance(p, bool) or not isinstance(p, (int, float)) \
                or not 0.0 <= p <= 1.0:
            raise RegressionError(f"p-values must be in [0, 1], got {p!r}")
    order = sorted(range(m), key=lambda i: (float(pvalues[i]), i))
    adjusted = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * float(pvalues[idx]))
        adjusted[idx] = min(1.0, running)
    return adjusted


def _pair_items(base, cand, name):
    if base["items"] is None or cand["items"] is None:
        raise RegressionError(
            f"metric {name!r}: 'items' must be given on both sides")
    if len(base["items"]) != len(cand["items"]):
        raise RegressionError(
            f"metric {name!r}: {len(base['items'])} baseline items vs "
            f"{len(cand['items'])} candidate items (pairing broken)")
    b = sum(1 for x, y in zip(base["items"], cand["items"]) if x == 1 and y == 0)
    c = sum(1 for x, y in zip(base["items"], cand["items"]) if x == 0 and y == 1)
    return b, c


def _test_pair(name, base, cand):
    """Return (test_name, p_value, detail) for one shared metric."""
    if base["items"] is not None or cand["items"] is not None:
        b, c = _pair_items(base, cand, name)
        return ("mcnemar_exact", mcnemar_exact(b, c), f"b={b}, c={c}")
    if base["n"] is not None and cand["n"] is not None:
        z, p = two_proportion_test(round(base["value"] * base["n"]), base["n"],
                                   round(cand["value"] * cand["n"]), cand["n"])
        return ("two_proportion_z", p, f"z={z:.4f}")
    return ("none", None, None)


def compare_runs(baseline, candidate, *, directions=None, alpha=0.05,
                 min_delta=0.0, holm=True, title=None):
    """Diff two eval-run objects; return the verdict envelope.

    ``directions`` maps metric name to "higher"|"lower"|"neutral"
    ("higher" = bigger-is-better, the default). Only metrics moved in the
    worse direction beyond ``min_delta`` can become regressions; a
    regression is ``significant_regression`` only when its (Holm-adjusted
    under ``holm=True``) p-value < ``alpha``. Bare-number metrics without
    ``n``/``items`` are never tested — material moves are
    ``untested_change`` (as a regression-shaped note), honest over fake.
    """
    if not isinstance(alpha, (int, float)) or isinstance(alpha, bool) \
            or not 0.0 < alpha < 1.0:
        raise RegressionError(f"alpha must be in (0, 1), got {alpha!r}")
    min_delta = _clean_number(min_delta, "min_delta")
    if min_delta < 0:
        raise RegressionError(f"min_delta must be >= 0, got {min_delta!r}")
    if not isinstance(holm, bool):
        raise RegressionError("holm must be a bool")
    if directions is None:
        directions = {}
    if not isinstance(directions, dict):
        raise RegressionError("directions must be an object")
    for key, val in directions.items():
        if val not in _DIRECTIONS:
            raise RegressionError(
                f"direction for {key!r} must be one of {_DIRECTIONS}")
    base_name, base = _parse_run(baseline, "baseline")
    cand_name, cand = _parse_run(candidate, "candidate")
    out_title = _guard_text(title, "title") if title is not None else None

    order = list(base) + [k for k in cand if k not in base]
    rows = []
    for name in order:
        b, c = base.get(name), cand.get(name)
        direction = directions.get(name, "higher")
        if b is None:
            rows.append({"metric": name, "baseline": None, "candidate":
                         cand[name]["value"], "delta": None,
                         "direction": direction,
                         "test": "none", "p_value": None, "p_adjusted": None,
                         "verdict": "new", "note": "candidate-only metric"})
            continue
        if c is None:
            rows.append({"metric": name, "baseline": base[name]["value"],
                         "candidate": None, "delta": None,
                         "direction": direction,
                         "test": "none", "p_value": None, "p_adjusted": None,
                         "verdict": "dropped", "note": "absent from candidate"})
            continue
        delta = c["value"] - b["value"]
        rows.append({"metric": name, "baseline": b["value"],
                     "candidate": c["value"], "delta": delta,
                     "direction": direction, "test": None, "p_value": None,
                     "p_adjusted": None, "verdict": None, "note": None})

    tested = [r for r in rows if r["verdict"] is None
              and r["direction"] != "neutral"]
    raw_p = []
    for r in tested:
        test, p, detail = _test_pair(r["metric"], base[r["metric"]],
                                     cand[r["metric"]])
        r["test"] = test
        r["p_value"] = p
        r["note"] = detail
        if p is not None:
            raw_p.append(p)
    adj = holm_adjust(raw_p) if holm else list(raw_p)
    it = iter(adj)
    for r in tested:
        if r["p_value"] is not None:
            r["p_adjusted"] = next(it)
        else:
            r["test"] = "none"

    for r in rows:
        if r["verdict"] is not None:
            continue
        delta, direction = r["delta"], r["direction"]
        if direction == "neutral":
            r["test"] = "none"
            if abs(delta) > min_delta:
                r["verdict"] = "untested_change"
                r["note"] = "neutral direction; delta reported, not judged"
            else:
                r["verdict"] = "no_change"
            continue
        worse = -delta if direction == "higher" else delta
        better = delta if direction == "higher" else -delta
        p = r["p_adjusted"] if holm else r["p_value"]
        if worse > min_delta:
            if p is None:
                r["verdict"] = "untested_change"
                r["note"] = ("regression-shaped delta; no n/items supplied, "
                             "no significance test possible")
            elif p < alpha:
                r["verdict"] = "significant_regression"
            else:
                r["verdict"] = "regression"
                r["note"] = f"p={p:.4g} >= alpha={alpha:g}; not significant"
        elif better > min_delta:
            r["verdict"] = "improvement"
        else:
            r["verdict"] = "no_change"
            if p is not None and p < alpha and abs(delta) > 0:
                r["note"] = "statistically significant but within min_delta"

    blocking = [r["metric"] for r in rows
                if r["verdict"] == "significant_regression"]
    counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in VERDICTS}
    return {"schema": SCHEMA, "title": out_title,
            "baseline_run": base_name, "candidate_run": cand_name,
            "alpha": alpha, "min_delta": min_delta, "holm": holm,
            "verdicts": rows, "blocking": blocking, "counts": counts}


def diff_from_document(doc, **kwargs):
    """Convenience wrapper for the Archetype-2 regression fixture shape.

    ``{"title": ..., "directions": {...}, "baseline": {...}, "candidate":
    {...}}`` (see docs/FIXTURE-SCHEMA.md). Extra ``kwargs`` go to
    :func:`compare_runs`.
    """
    if not isinstance(doc, dict):
        raise RegressionError("document must be a JSON object")
    directions = doc.get("directions", {})
    if not isinstance(directions, dict):
        raise RegressionError("directions must be an object")
    return compare_runs(doc.get("baseline"), doc.get("candidate"),
                        directions=directions,
                        title=doc.get("title"), **kwargs)


def summarise(diff):
    """Machine rows for dashboards: name, values, delta, p, verdict."""
    return [{"metric": r["metric"], "baseline": r["baseline"],
             "candidate": r["candidate"], "delta": r["delta"],
             "test": r["test"], "p_value": r["p_value"],
             "p_adjusted": r["p_adjusted"], "verdict": r["verdict"]}
            for r in diff["verdicts"]]


def _fmt(value):
    if value is None:
        return "—"
    return f"{value:.6g}"


def render_markdown(diff):
    """Offline Markdown table + callout for the diff envelope."""
    for key in ("verdicts", "baseline_run", "candidate_run"):
        if key not in diff:
            raise RegressionError(f"diff envelope missing {key!r}")
    lines = [f"## Eval regression diff — "
             f"{html.escape(_guard_text(diff['baseline_run'], 'run name'))}"
             f" → {html.escape(_guard_text(diff['candidate_run'], 'run name'))}",
             ""]
    if diff.get("title"):
        lines.insert(0, f"# {html.escape(diff['title'])}")
        lines.insert(1, "")
    lines.append(f"- schema: `{diff.get('schema', SCHEMA)}`")
    lines.append(f"- gates: alpha = {_fmt(diff.get('alpha'))} "
                 f"(Holm: {'on' if diff.get('holm') else 'off'}), "
                 f"min_delta = {_fmt(diff.get('min_delta'))}")
    blocking = diff.get("blocking", [])
    if blocking:
        lines.append("- **BLOCKING regressions:** "
                     + ", ".join(f"`{html.escape(m)}`" for m in blocking))
    else:
        lines.append("- No statistically significant regressions.")
    lines += ["", "| metric | baseline | candidate | Δ | direction | test | "
              "p | p(adj) | verdict |",
              "|---|---:|---:|---:|---|---|---:|---:|---|"]
    for r in diff["verdicts"]:
        lines.append("| {m} | {b} | {c} | {d} | {dir} | {t} | {p} | {pa} "
                     "| **{v}** |".format(
                         m=html.escape(str(r["metric"]).replace("|", "\\|")),
                         b=_fmt(r["baseline"]), c=_fmt(r["candidate"]),
                         d=("—" if r["delta"] is None
                            else f"{r['delta']:+.6g}"),
                         dir=r["direction"], t=r["test"] or "—",
                         p="—" if r["p_value"] is None else f"{r['p_value']:.4g}",
                         pa="—" if r["p_adjusted"] is None
                            else f"{r['p_adjusted']:.4g}",
                         v=r["verdict"]))
    counts = diff.get("counts")
    if counts:
        shown = {k: v for k, v in counts.items() if v}
        lines += ["", "Counts: " + (", ".join(f"{k} × {v}"
                                              for k, v in shown.items())
                                   or "none")]
    return "\n".join(lines) + "\n"
