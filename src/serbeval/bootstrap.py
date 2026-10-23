"""Paired, stratified bootstrap for scores built from means of per-item results.

The official board's score is the mean of five group means, each the mean of its tasks'
accuracies, so the per-task Wilson interval in `serbeval.report` does not carry over to it.
Items are resampled within each stratum (a task, or a subset of passages), so every stratum
keeps its number of clusters, and the SAME draw is applied to every model: a difference
between two models is then paired over identical items, which is what decides whether two
neighbours on the board can be ranked at all.

Items that belong together (the two scripts of one Cyrillic/Latin pair) share a cluster key
and are resampled as one unit. A statistic is a ratio of weighted sums, so plain accuracy
(denominator 1 per item) and pooled recall (fixed sites over required sites per passage) go
through the same code.
"""

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray

Draws = NDArray[np.float64]


def resample_weights(clusters: Sequence[str], n_boot: int, rng: np.random.Generator) -> Draws:
    """(n_boot, n_items) multiplicities of each item in each bootstrap resample."""
    keys = sorted(set(clusters))
    index = np.array([keys.index(c) for c in clusters])
    picks = rng.integers(0, len(keys), size=(n_boot, len(keys)))
    counts = np.zeros((n_boot, len(keys)))
    np.add.at(counts, (np.arange(n_boot)[:, None], picks), 1.0)
    # A cluster of k items drawn c times contributes k items c times each.
    weights: Draws = counts[:, index]
    return weights


def ratio_draws(
    weights: Draws, numerator: Sequence[float], denominator: Sequence[float] | None = None
) -> Draws:
    """Resampled sum(numerator) / sum(denominator); denominator defaults to 1 per item."""
    num = weights @ np.asarray(numerator, dtype=np.float64)
    den = weights @ (np.ones(len(numerator)) if denominator is None
                     else np.asarray(denominator, dtype=np.float64))
    result: Draws = num / den
    return result


def board_score(
    correct: Mapping[str, Mapping[str, float]], groups: Mapping[str, Sequence[str]]
) -> float:
    """Mean of group means of task accuracies — the formula of scripts/leaderboard.py."""
    def accuracy(task: str) -> float:
        return sum(correct[task].values()) / len(correct[task])
    group_means = [sum(accuracy(t) for t in tasks) / len(tasks) for tasks in groups.values()]
    return sum(group_means) / len(groups)


def board_draws(
    correct: Mapping[str, Mapping[str, Mapping[str, float]]],
    groups: Mapping[str, Sequence[str]],
    clusters: Mapping[str, str] | None = None,
    n_boot: int = 10_000,
    seed: int = 0,
) -> dict[str, Draws]:
    """model -> resampled board scores, one shared draw per task for all models.

    `correct[model][task][item_id]` is 1.0 or 0.0. Every model must have answered the same
    items in every task, or the comparison would not be paired. `clusters` maps item ids that
    must move together to a shared key; unlisted items are their own cluster.
    """
    models = sorted(correct)
    rng = np.random.default_rng(seed)
    totals = {m: np.zeros(n_boot) for m in models}
    for tasks in groups.values():
        group = {m: np.zeros(n_boot) for m in models}
        for task in tasks:
            items = sorted(correct[models[0]][task])
            for m in models:
                if sorted(correct[m][task]) != items:
                    raise ValueError(f"{m} answered different {task} items than {models[0]}")
            weights = resample_weights([(clusters or {}).get(i, i) for i in items], n_boot, rng)
            for m in models:
                group[m] += ratio_draws(weights, [correct[m][task][i] for i in items])
        for m in models:
            totals[m] += group[m] / len(tasks)
    return {m: totals[m] / len(groups) for m in models}


def interval(draws: Draws, level: float = 0.95) -> tuple[float, float]:
    """Percentile interval of bootstrap draws."""
    tail = (1 - level) / 2 * 100
    low, high = np.percentile(draws, [tail, 100 - tail])
    return float(low), float(high)
