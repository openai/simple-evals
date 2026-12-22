from .common import aggregate_results, make_report, make_report_from_example_htmls
from .types import EvalResult, SingleEvalResult


def test_report_includes_mean_without_secondary_metrics():
    result = aggregate_results(
        [SingleEvalResult(score=0.5), SingleEvalResult(score=1.0)],
        default_stats=("mean",),
    )
    assert result.metrics == {}
    report = make_report(result)
    assert "<td><b>Score</b></td>" in report
    assert "<td>0.75</td>" in report


def test_report_includes_zero_score_with_no_metrics():
    result = EvalResult(score=0.0, metrics=None, htmls=[], convos=[], metadata=None)
    report = make_report(result)
    assert "<td>0.0</td>" in report


def test_example_only_report_omits_metrics_table():
    report = make_report_from_example_htmls(["<p>example</p>"])
    assert "<h1>Metrics</h1>" not in report
    assert "<p>example</p>" in report


def test_report_preserves_score_rounding_and_secondary_metrics():
    result = EvalResult(score=0.12345, metrics={"count": 4}, htmls=[], convos=[], metadata=None)
    report = make_report(result)
    assert "<td>0.123</td>" in report
    assert "<td>count</td>" in report
    assert "<td>4</td>" in report
