"""Trajectory token efficiency (pure stdlib).

Computes, per agent config, ``pass_rate / mean_episode_tokens`` — how
much task success each token buys. Episodes are dicts with a success
flag (``success``/``passed``/``pass``) and tokens (``tokens``/
``total_tokens``, or ``prompt_tokens``+``completion_tokens`` with
``input_tokens``/``output_tokens`` aliases), or ``(success, tokens)``
pairs. ``rank_configs`` sorts configs by efficiency (ties: higher
pass rate, then lower mean tokens). No CLI.

Public API: ``episode_tokens``, ``config_efficiency``, ``rank_configs``.
Report schema ``l3-portfolio/wt4-tok-eff-q38/v1``.
"""
SCHEMA = "l3-portfolio/wt4-tok-eff-q38/v1"
_SUCCESS_KEYS = ("success", "passed", "pass", "ok")
_TOTAL_KEYS = ("tokens", "total_tokens")
_PROMPT_KEYS = ("prompt_tokens", "input_tokens")
_COMPLETION_KEYS = ("completion_tokens", "output_tokens")


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"{name} must be a number >= 0, got {value!r}")
    return float(value)


def _first(episode, keys):
    for key in keys:
        if key in episode and episode[key] is not None:
            return episode[key]
    return None


def episode_tokens(episode):
    """Total tokens for one episode dict or ``(success, tokens)`` pair."""
    if isinstance(episode, (list, tuple)):
        if len(episode) != 2:
            raise ValueError("episode pair must be (success, tokens)")
        return _num(episode[1], "tokens")
    if not isinstance(episode, dict):
        raise ValueError("episode must be a dict or (success, tokens) pair")
    total = _first(episode, _TOTAL_KEYS)
    if total is not None:
        return _num(total, "tokens")
    prompt = _first(episode, _PROMPT_KEYS)
    completion = _first(episode, _COMPLETION_KEYS)
    if prompt is not None or completion is not None:
        return _num(prompt or 0, "prompt_tokens") + _num(completion or 0, "completion_tokens")
    raise ValueError("episode needs tokens/total_tokens or prompt+completion tokens")


def _episode_success(episode):
    if isinstance(episode, (list, tuple)):
        return bool(episode[0])
    value = _first(episode, _SUCCESS_KEYS)
    if value is None:
        raise ValueError("episode needs a success/passed flag")
    if isinstance(value, str):
        return value.strip().casefold() in ("true", "yes", "1", "pass", "passed")
    return bool(value)


def config_efficiency(config, episodes):
    """Efficiency for one config: pass_rate / mean episode tokens."""
    if not isinstance(config, str) or not config:
        raise ValueError("config must be a non-empty string")
    parsed = [(_episode_success(e), episode_tokens(e)) for e in episodes]
    n = len(parsed)
    passes = sum(1 for ok, _ in parsed if ok)
    mean_tokens = sum(t for _, t in parsed) / n if n else 0.0
    pass_rate = passes / n if n else 0.0
    efficiency = pass_rate / mean_tokens if mean_tokens else 0.0
    passed_tokens = [t for ok, t in parsed if ok]
    return {"schema": SCHEMA, "config": config, "episodes": n,
            "passes": passes, "pass_rate": round(pass_rate, 4),
            "mean_tokens": round(mean_tokens, 4),
            "mean_tokens_passed": round(sum(passed_tokens) / len(passed_tokens), 4)
            if passed_tokens else 0.0,
            "total_tokens": round(sum(t for _, t in parsed), 4),
            "efficiency": round(efficiency, 8),
            "passes_per_1k_tokens": round(efficiency * 1000, 4)}


def rank_configs(configs, **kwargs):
    """Rank ``{config: episodes}`` or ``(config, episodes)`` pairs by efficiency."""
    if isinstance(configs, dict):
        items = list(configs.items())
    else:
        items = list(configs)
    entries = [config_efficiency(name, episodes) for name, episodes in items]
    entries.sort(key=lambda e: (-e["efficiency"], -e["pass_rate"], e["mean_tokens"]))
    for rank, entry in enumerate(entries, start=1):
        entry["rank"] = rank
    return entries, {"schema": SCHEMA, "configs": len(entries),
                     "best": entries[0]["config"] if entries else None,
                     "entries": entries}
