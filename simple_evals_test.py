from unittest.mock import Mock, patch

import pytest

from . import simple_evals as cli


@pytest.mark.parametrize(
    ("name", "eval_class"), [("math", cli.MathEval), ("gpqa", cli.GPQAEval)]
)
@pytest.mark.parametrize(
    ("args", "expected_count"),
    [(["--examples", "1"], 1), ([], 20), (["--n-repeats", "3"], 6)],
)
def test_math_gpqa_repeats(monkeypatch, name, eval_class, args, expected_count):
    monkeypatch.setattr("sys.argv", ["simple_evals", "--eval", name, *args])
    rows = cli.pd.DataFrame({"Question": ["first", "second"]})
    monkeypatch.setattr(cli.pd, "read_csv", lambda url: rows)
    # Stop after the real constructor has sampled the rows, before inference.
    with (
        patch.multiple(
            cli,
            ChatCompletionSampler=Mock(),
            OChatCompletionSampler=Mock(),
            ClaudeCompletionSampler=Mock(),
            ResponsesSampler=Mock(),
        ),
        patch.object(
            eval_class, "__call__", autospec=True, side_effect=StopIteration
        ) as run,
        pytest.raises(StopIteration),
    ):
        cli.main()
    evaluation, _ = run.call_args.args
    assert len(evaluation.examples) == expected_count
