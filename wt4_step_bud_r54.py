"""Agent step budget eval (pure stdlib).

Score benchmark episodes by success-under-K-steps efficiency curves:
an episode counts at budget ``K`` only when it succeeded within
``K`` steps. Episodes are dicts with ``success`` (bool) and
``steps`` (non-negative int), or ``(success, steps)`` pairs.
``efficiency_curve`` maps each budget to its success rate;
``evaluate_episodes`` adds overall success rate, mean steps among
successes, and the mean of the curve (AUC over the given budgets).
No CLI.

Public API: ``parse_episode``, ``success_under_k``,
``efficiency_curve``, ``evaluate_episodes``.
Report schema ``l3-portfolio/wt4-step-bud-r54/v1``.
"""
SCHEMA = "l3-portfolio/wt4-step-bud-r54/v1"
DEFAULT_BUDGETS = (1, 3, 5, 10, 20, 50)


def parse_episode(episode):
    """Return ``(success, steps)`` for a dict or (success, steps) pair."""
    if isinstance(episode, dict):
        if "success" not in episode or "steps" not in episode:
            raise ValueError(f"episode dict needs success and steps: {episode!r}")
        success, steps = episode["success"], episode["steps"]
    else:
        try:
            success, steps = episode
        except (TypeError, ValueError):
            raise ValueError(f"episode must be dict or (success, steps), got {episode!r}") from None
    if not isinstance(success, bool):
        raise ValueError(f"success must be bool, got {success!r}")
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 0:
        raise ValueError(f"steps must be a non-negative int, got {steps!r}")
    return success, steps


def _check_budgets(budgets):
    checked = []
    for budget in budgets:
        if isinstance(budget, bool) or not isinstance(budget, int) or budget < 0:
            raise ValueError(f"budget must be a non-negative int, got {budget!r}")
        checked.append(budget)
    if not checked:
        raise ValueError("budgets must be non-empty")
    return checked


def success_under_k(episodes, k):
    """Fraction of episodes that succeeded within ``k`` steps (0.0 if none)."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise ValueError(f"k must be a non-negative int, got {k!r}")
    parsed = [parse_episode(e) for e in episodes]
    if not parsed:
        return 0.0
    return sum(1 for success, steps in parsed if success and steps <= k) / len(parsed)


def efficiency_curve(episodes, budgets=DEFAULT_BUDGETS):
    """``{str(budget): success-under-budget rate}`` for each budget."""
    parsed = [parse_episode(e) for e in episodes]
    return {str(k): (sum(1 for s, n in parsed if s and n <= k) / len(parsed)
                     if parsed else 0.0)
            for k in _check_budgets(budgets)}


def evaluate_episodes(episodes, budgets=DEFAULT_BUDGETS):
    """Aggregate report: success rate, mean success steps, curve, AUC."""
    parsed = [parse_episode(e) for e in episodes]
    budgets = _check_budgets(budgets)
    curve = efficiency_curve(parsed, budgets)
    successes = [steps for success, steps in parsed if success]
    return {
        "schema": SCHEMA,
        "checked": len(parsed),
        "success_rate": len(successes) / len(parsed) if parsed else 0.0,
        "mean_success_steps": sum(successes) / len(successes) if successes else 0.0,
        "curve": curve,
        "auc": sum(curve.values()) / len(curve),
    }
