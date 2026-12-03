"""Stage 5: Detect surges. Owner: Guruyugan Karthik. Working default (EWMA + Poisson).

Contract:
    poisson_sf(k, lam) -> P(X >= k | lam)
    ewma(history) -> normal level
    detect(weekly_counts: dict[week_start -> int], current_week) -> dict | None
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from ..config import thresholds


def poisson_sf(k: int, lam: float) -> float:
    """P(X >= k) for X ~ Poisson(lam)."""
    if k <= 0:
        return 1.0
    term, cdf = math.exp(-lam), 0.0
    for i in range(k):
        if i > 0:
            term *= lam / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def ewma(history: list[int], alpha: float | None = None) -> float:
    alpha = alpha if alpha is not None else thresholds()["detection"]["ewma_alpha"]
    if not history:
        return 0.0
    level = float(history[0])
    for x in history[1:]:
        level = alpha * x + (1 - alpha) * level
    return level


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())  # Monday


def detect(weekly: dict[date, int], current: date) -> dict | None:
    """weekly: counts per Monday. Baseline uses the weeks BEFORE current."""
    cfg = thresholds()["detection"]
    hist_weeks = [current - timedelta(weeks=i) for i in range(cfg["baseline_weeks"], 0, -1)]
    history = [weekly.get(w, 0) for w in hist_weeks]
    lam = max(ewma(history), cfg["min_lambda"])
    observed = weekly.get(current, 0)
    p = poisson_sf(observed, lam)
    result = {"week_start": current, "observed": observed, "expected": round(lam, 3), "p_value": p,
              "history": history, "is_candidate": observed >= cfg["min_events"] and p < cfg["p_value_threshold"]}
    return result
