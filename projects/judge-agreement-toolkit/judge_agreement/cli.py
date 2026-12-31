"""Pipeline + CLI: synthetic eval logs -> statistics -> dark-mode SVG charts."""
from __future__ import annotations

import argparse
import json
import pathlib
from typing import Any, Sequence

from . import __version__, charts, stats, synthetic

__all__ = ["build_parser", "main", "run_pipeline"]

N_RESAMPLES = 1000
CONFIDENCE = 0.95


def run_pipeline(
    out_dir: str | pathlib.Path = "artifacts",
    *,
    units: int = 200,
    judges: int = 3,
    categories: int = 4,
    agreement: float = 0.75,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Generate synthetic logs, compute statistics, write JSON + 3 SVGs.

    Returns ``{"files": [names], "statistics": {...}}``. Deterministic for
    a given seed: no timestamps anywhere in the output.
    """
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    logs = synthetic.make_synthetic_eval_logs(
        n_units=units, n_judges=judges, n_categories=categories,
        agreement=agreement, seed=seed,
    )
    ids = synthetic.judge_ids(logs)
    matrix = synthetic.as_rating_matrix(logs, ids)

    col0 = [row[0] for row in matrix]
    col1 = [row[1] for row in matrix]
    po = stats.observed_agreement(col0, col1)
    pe = stats.expected_agreement(col0, col1)
    kappa_pair = stats.cohen_kappa(col0, col1)
    kappa_mean = stats.mean_pairwise_kappa(matrix)
    alpha = stats.krippendorff_alpha(matrix)

    kappa_point, kappa_lo, kappa_hi = stats.bootstrap_ci(
        matrix,
        lambda rs: stats.cohen_kappa([r[0] for r in rs], [r[1] for r in rs]),
        n_resamples=N_RESAMPLES,
        confidence=CONFIDENCE,
        seed=seed,
    )
    alpha_point, alpha_lo, alpha_hi = stats.bootstrap_ci(
        matrix,
        stats.krippendorff_alpha,
        n_resamples=N_RESAMPLES,
        confidence=CONFIDENCE,
        seed=seed,
    )

    statistics = {
        "observed_agreement_judge0_judge1": po,
        "expected_agreement_judge0_judge1": pe,
        "cohen_kappa_judge0_judge1": kappa_pair,
        "cohen_kappa_mean_pairwise": kappa_mean,
        "kappa_interpretation": stats.interpret_kappa(kappa_mean),
        "krippendorff_alpha": alpha,
        "bootstrap_ci": {
            "method": "percentile, unit resampling",
            "confidence": CONFIDENCE,
            "n_resamples": N_RESAMPLES,
            "kappa_judge0_judge1": [kappa_point, kappa_lo, kappa_hi],
            "krippendorff_alpha": [alpha_point, alpha_lo, alpha_hi],
        },
    }

    doc = {
        "metadata": {
            "tool": "judge-agreement-toolkit",
            "version": __version__,
            "generator": "synthetic.make_synthetic_eval_logs",
            "parameters": {
                "n_units": units,
                "n_judges": judges,
                "n_categories": categories,
                "agreement": agreement,
                "seed": seed,
            },
            "unit_schema": {
                "id": "int",
                "truth": "str",
                "ratings": "{judge_id: label}",
            },
            "notes": (
                "No timestamp on purpose: seed + parameters make re-runs "
                "byte-identical."
            ),
        },
        "statistics": statistics,
        "units": logs,
    }

    files: list[str] = []
    json_name = "synthetic_eval_logs.json"
    (out / json_name).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    files.append(json_name)

    cats = synthetic.category_names(categories)
    summary_svg = charts.reliability_summary_svg(
        [
            ("Observed agreement (po)", po, charts.GREEN),
            ("Expected agreement (pe)", pe, charts.MUTED),
            ("Cohen's kappa (mean pairwise)", kappa_mean, charts.PURPLE),
            ("Krippendorff's alpha", alpha, charts.BLUE),
        ],
        title="Judge agreement metrics",
        subtitle=(
            f"synthetic logs: {units} units x {judges} judges, {categories} "
            f"categories, agreement={agreement}, seed={seed}"
        ),
        footnote=(
            "kappa interpretation (Landis & Koch): "
            f"{statistics['kappa_interpretation']}"
        ),
    )
    (out / "reliability_summary.svg").write_text(summary_svg, encoding="utf-8")
    files.append("reliability_summary.svg")

    counts = stats.confusion_counts([[row[0], row[1]] for row in matrix])
    confusion_svg = charts.confusion_matrix_svg(
        counts,
        cats,
        row_label=f"{ids[0]} (rows)",
        col_label=f"{ids[1]} (cols)",
        title=f"Confusion matrix - {ids[0]} vs {ids[1]}",
    )
    (out / "confusion_matrix.svg").write_text(confusion_svg, encoding="utf-8")
    files.append("confusion_matrix.svg")

    ci_svg = charts.bootstrap_ci_svg(
        [
            (
                f"{ids[0]} vs {ids[1]} kappa",
                kappa_point, kappa_lo, kappa_hi, charts.PURPLE,
            ),
            ("Krippendorff's alpha", alpha_point, alpha_lo, alpha_hi, charts.BLUE),
        ],
        title=f"Bootstrap {CONFIDENCE:.0%} confidence intervals",
        subtitle=(
            f"percentile method, {N_RESAMPLES} unit resamples, seed={seed}"
        ),
    )
    (out / "bootstrap_ci.svg").write_text(ci_svg, encoding="utf-8")
    files.append("bootstrap_ci.svg")

    return {"files": files, "statistics": statistics}


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="judge-agreement-toolkit",
        description=(
            "Synthetic LLM-judge eval logs -> agreement statistics "
            "(Cohen's kappa, Krippendorff's alpha, bootstrap CIs) + "
            "dark-mode SVG reliability charts."
        ),
    )
    ap.add_argument("--units", type=int, default=200, help="synthetic eval units (>= 1)")
    ap.add_argument("--judges", type=int, default=3, help="judges per unit (>= 2)")
    ap.add_argument("--categories", type=int, default=4, help="label categories (>= 1)")
    ap.add_argument(
        "--agreement", type=float, default=0.75,
        help="probability a judge copies the ground-truth label, in [0, 1]",
    )
    ap.add_argument("--seed", type=int, default=42, help="RNG seed (reproducibility)")
    ap.add_argument("--out-dir", default="artifacts", help="output directory")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run_pipeline(
        args.out_dir,
        units=args.units,
        judges=args.judges,
        categories=args.categories,
        agreement=args.agreement,
        seed=args.seed,
    )
    s = result["statistics"]
    ci = s["bootstrap_ci"]
    print(f"wrote {len(result['files'])} files to {args.out_dir}/")
    for name in result["files"]:
        print(f"  - {name}")
    print(
        f"  po(j0,j1)={s['observed_agreement_judge0_judge1']:.3f}  "
        f"pe(j0,j1)={s['expected_agreement_judge0_judge1']:.3f}  "
        f"kappa(j0,j1)={s['cohen_kappa_judge0_judge1']:.3f}  "
        f"kappa(mean)={s['cohen_kappa_mean_pairwise']:.3f}  "
        f"alpha={s['krippendorff_alpha']:.3f}  "
        f"CI{CONFIDENCE:.0%}(alpha)=[{ci['krippendorff_alpha'][1]:.3f}, "
        f"{ci['krippendorff_alpha'][2]:.3f}]"
    )
    return 0
