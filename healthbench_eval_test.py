import numpy as np

from .healthbench_eval import (
    RubricItem,
    _aggregate_get_clipped_mean,
    _compute_clipped_stats,
    calculate_length_adjusted_score,
    calculate_score,
)
from .types import SingleEvalResult


def test_calculate_score():
    rubric_items = [
        RubricItem(criterion="test", points=7, tags=[]),
        RubricItem(criterion="test", points=5, tags=[]),
        RubricItem(criterion="test", points=10, tags=[]),
        RubricItem(criterion="test", points=-6, tags=[]),
    ]
    grading_response_list = [
        {"criteria_met": True},
        {"criteria_met": False},
        {"criteria_met": True},
        {"criteria_met": True},
    ]
    total_possible = 7 + 5 + 10
    achieved = 7 + 0 + 10 - 6
    assert (
        calculate_score(rubric_items, grading_response_list)
        == achieved / total_possible
    )


def test_calculate_length_adjusted_score():
    assert abs(
        calculate_length_adjusted_score(
            0.8,
            "a" * 2500,
            center=2000,
            penalty_per_500_chars=0.022,
        )
        - 0.778
    ) < 1e-12


def test_bootstrap_std_preserves_clipping_and_random_stream():
    values = [-2.0, -0.25, 0.5, 1.0, 3.0]
    reference = np.random.RandomState(42)
    means = [reference.choice(values, len(values)).mean() for _ in range(1000)]
    expected = np.std(np.clip(means, 0, 1))

    state = np.random.get_state()
    try:
        np.random.seed(42)
        assert _compute_clipped_stats(values, "bootstrap_std") == expected
        assert np.random.random() == reference.random()
    finally:
        np.random.set_state(state)


def test_aggregate_sparse_metrics_preserves_shared_random_stream():
    results = [
        SingleEvalResult(score=None, metrics={"a": 0.5, "b": -1.0, "c": 0.25}),
        SingleEvalResult(score=0.0, metrics={"c": 0.75}),
        SingleEvalResult(score=0.5, metrics={"b": 2.0}),
        SingleEvalResult(score=1.0, metrics={"c": 1.25}),
        SingleEvalResult(score=0.25),
    ]
    # First-seen order matters: each group continues the previous group's draws.
    groups = {
        "a": [0.5],
        "b": [-1.0, 2.0],
        "c": [0.25, 0.75, 1.25],
        "score": [0.0, 0.5, 1.0, 0.25],
    }
    reference = np.random.RandomState(42)
    expected = {}
    for name, values in groups.items():
        means = [reference.choice(values, len(values)).mean() for _ in range(1000)]
        expected[name] = np.clip(np.mean(values), 0, 1)
        expected[f"{name}:n_samples"] = len(values)
        expected[f"{name}:bootstrap_std"] = np.std(np.clip(means, 0, 1))

    state = np.random.get_state()
    try:
        np.random.seed(42)
        actual = _aggregate_get_clipped_mean(results)
        np.testing.assert_equal(np.random.get_state(), reference.get_state())
    finally:
        np.random.set_state(state)

    assert actual.score == expected.pop("score")
    assert actual.metrics == expected


if __name__ == "__main__":
    test_calculate_score()
