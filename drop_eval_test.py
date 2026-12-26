from .drop_eval import get_drop_metrics


def test_exact_match_counts_repeated_spans():
    predicted = ["red", "red", "blue"]
    gold = ["red", "blue", "blue"]
    assert get_drop_metrics(predicted, gold) == (0.0, 66.67)


def test_exact_match_ignores_order_after_normalization():
    predicted = ("Blue", "the red", "RED")
    gold = ["red", "blue", "red"]
    assert get_drop_metrics(predicted, gold) == (1.0, 100.0)
