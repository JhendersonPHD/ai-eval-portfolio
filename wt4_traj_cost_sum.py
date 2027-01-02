"""Action trajectory efficiency scorer (pure stdlib).

Compares an agent's step count (or weighted action cost) against the
shortest reference path. Efficiency is ``optimal / actual`` capped at
1.0 (an agent cannot beat the reference); excess steps and weighted
costs are reported too. No CLI.

Public API: ``score_trajectory``, ``evaluate_trajectories``.
Report schema ``l3-portfolio/wt4-traj-cost-sum/v1``.
"""
SCHEMA = "l3-portfolio/wt4-traj-cost-sum/v1"


def _steps(value, name):
    """Normalize int or action sequence to (count, action_list)."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an int or action sequence")
    if isinstance(value, int):
        if value < 0:
            raise ValueError(f"{name} must be >= 0")
        return value, None
    if isinstance(value, (list, tuple)):
        return len(value), [str(a) for a in value]
    raise ValueError(f"{name} must be an int or action sequence")


def _weighted_cost(actions, weights, default):
    if actions is None:
        return None
    return sum(weights.get(a, default) for a in actions)


def score_trajectory(actual, optimal, weights=None, default_weight=1.0,
                     success=True):
    """Score one trajectory against its shortest reference path.

    ``actual``/``optimal``: step counts or action-name sequences.
    ``weights`` maps action names to costs (unlisted actions use
    ``default_weight``); weighted costs are only reported when both
    sides are sequences.
    """
    actual_n, actual_actions = _steps(actual, "actual")
    optimal_n, optimal_actions = _steps(optimal, "optimal")
    if actual_n == 0:
        efficiency = 1.0 if optimal_n == 0 else 0.0
    else:
        efficiency = min(1.0, optimal_n / actual_n)
    result = {"schema": SCHEMA, "actual_steps": actual_n,
              "optimal_steps": optimal_n,
              "excess_steps": max(0, actual_n - optimal_n),
              "efficiency": round(efficiency, 4),
              "success": bool(success),
              "effective_efficiency": round(efficiency if success else 0.0, 4)}
    if weights is not None and actual_actions is not None and optimal_actions is not None:
        result["actual_cost"] = round(_weighted_cost(actual_actions, weights, default_weight), 4)
        result["optimal_cost"] = round(_weighted_cost(optimal_actions, weights, default_weight), 4)
        result["cost_efficiency"] = round(
            min(1.0, result["optimal_cost"] / result["actual_cost"])
            if result["actual_cost"] else (1.0 if result["optimal_cost"] == 0 else 0.0), 4)
    return result


def evaluate_trajectories(cases, weights=None, default_weight=1.0):
    """Score ``(actual, optimal)`` pairs or dicts; return (entries, report)."""
    entries = []
    for case in cases:
        if isinstance(case, dict):
            entries.append(score_trajectory(
                case.get("actual", case.get("agent_steps")),
                case.get("optimal", case.get("reference_steps")),
                weights=weights, default_weight=default_weight,
                success=case.get("success", True)))
        else:
            actual, optimal = case
            entries.append(score_trajectory(actual, optimal, weights=weights,
                                            default_weight=default_weight))
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "mean_efficiency": round(sum(e["efficiency"] for e in entries) / n, 4) if n else 0.0,
                     "mean_effective_efficiency": round(sum(e["effective_efficiency"] for e in entries) / n, 4) if n else 0.0,
                     "total_actual_steps": sum(e["actual_steps"] for e in entries),
                     "total_optimal_steps": sum(e["optimal_steps"] for e in entries),
                     "total_excess_steps": sum(e["excess_steps"] for e in entries),
                     "entries": entries}
