import unittest
from unittest.mock import patch

from . import humaneval_eval


class HumanEvalOrderTest(unittest.TestCase):
    def test_out_of_order_checks_keep_input_order(self):
        def check(sample, completion, timeout, completion_id):
            return {"passed": completion == "correct", "completion_id": completion_id}

        # Exercise a deterministic completion order without timing assumptions.
        with patch.object(humaneval_eval, "check_correctness", check), patch.object(
            humaneval_eval, "as_completed", lambda futures: reversed(list(futures))
        ):
            verdicts = humaneval_eval.evaluate_functional_correctness(
                {}, ["correct", "wrong", "wrong"]
            )

        self.assertEqual(verdicts, [1, 0, 0])

    def test_empty_batch(self):
        self.assertEqual(humaneval_eval.evaluate_functional_correctness({}, []), [])
