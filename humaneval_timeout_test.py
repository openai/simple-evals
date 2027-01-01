from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from . import humaneval_eval


class HumanEvalTimeoutTests(TestCase):
    def check_timeout(self, expected, **kwargs):
        problem = {"prompt": "def f():\n    pass"}
        sampler = Mock(return_value=SimpleNamespace(response_text="def f():\n    pass"))
        sampler._pack_message.side_effect = lambda **message: message
        with patch.object(humaneval_eval, "read_problems", return_value={"f": problem}):
            evaluation = humaneval_eval.HumanEval(
                num_examples=1, num_samples_per_task=2, ks_passes=[], **kwargs
            )
        with patch.object(
            humaneval_eval, "check_correctness", return_value={"passed": True}
        ) as check:
            evaluation(sampler)
        self.assertEqual(check.call_count, 2)
        self.assertEqual([call.args[2] for call in check.call_args_list], [expected] * 2)

    def test_explicit_timeout_reaches_each_check(self):
        self.check_timeout(7, timeout=7)

    def test_default_keeps_three_second_execution_limit(self):
        self.check_timeout(3.0)
