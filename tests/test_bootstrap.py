import numpy as np
import pytest

from serbeval.bootstrap import board_draws, board_score, interval, ratio_draws, resample_weights

GROUPS = {"A": ["t1", "t2"], "B": ["t3"]}


def model(*rows: list[float]) -> dict[str, dict[str, float]]:
    tasks = ["t1", "t2", "t3"]
    return {t: {f"{t}-{i}": v for i, v in enumerate(row)}
            for t, row in zip(tasks, rows, strict=True)}


def test_resample_weights_keep_size_and_move_clusters_together() -> None:
    clusters = ["p1", "p1", "p2", "p3"]
    weights = resample_weights(clusters, 500, np.random.default_rng(0))
    assert weights.shape == (500, 4)
    assert (weights[:, 0] == weights[:, 1]).all()
    # Three clusters are drawn each time; the pair is one of them.
    assert (weights[:, 0] + weights[:, 2] + weights[:, 3] == 3).all()


def test_ratio_draws_constant_input_gives_constant_draws() -> None:
    weights = resample_weights(["a", "b", "c"], 100, np.random.default_rng(1))
    assert np.allclose(ratio_draws(weights, [1.0, 1.0, 1.0]), 1.0)
    assert np.allclose(ratio_draws(weights, [2.0, 4.0, 6.0], [4.0, 8.0, 12.0]), 0.5)


def test_board_score_is_mean_of_group_means() -> None:
    m = model([1, 0], [1, 1, 1, 1], [0, 0, 1])
    assert board_score(m, GROUPS) == pytest.approx(((0.5 + 1.0) / 2 + 1 / 3) / 2)


def test_board_draws_are_paired_and_cover_the_point_estimate() -> None:
    a = model([1, 0, 1, 1], [1, 1, 0], [0, 1, 1, 1, 0])
    draws = board_draws({"a": a, "a-copy": a, "b": model([0, 0, 1, 1], [1, 0, 0], [0, 0, 1, 0, 0])},
                        GROUPS, n_boot=2000)
    assert (draws["a"] == draws["a-copy"]).all()  # same items, same draw: zero difference
    low, high = interval(draws["a"])
    assert low <= board_score(a, GROUPS) <= high
    assert (draws["a"] - draws["b"] >= 0).all()  # a is right wherever b is


def test_board_draws_refuse_unpaired_items() -> None:
    a = model([1, 0], [1], [1])
    b = {**a, "t1": {"other-0": 1.0, "other-1": 0.0}}
    with pytest.raises(ValueError, match="different t1 items"):
        board_draws({"a": a, "b": b}, GROUPS, n_boot=10)
