from unittest.mock import patch

from . import humaneval_eval


def test_default_uses_all_problems():
    problems = {str(i): {"task_id": str(i)} for i in range(164)}
    with patch.object(humaneval_eval, "read_problems", return_value=problems):
        assert humaneval_eval.HumanEval().examples == list(problems.values())
        subset = humaneval_eval.HumanEval(num_examples=10).examples
        assert len(subset) == 10
        assert subset == humaneval_eval.HumanEval(num_examples=10).examples
