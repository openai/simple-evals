import random
import re
import unittest
from unittest.mock import Mock, patch

from . import common
from .drop_eval import DropEval
from .types import SamplerResponse


class DropPromptTest(unittest.TestCase):
    def test_examples_follow_input_order_even_if_workers_start_in_reverse(self):
        evaluation = DropEval.__new__(DropEval)
        evaluation.seed = 42
        evaluation._train_samples_per_prompt = 2
        evaluation.train_samples = [
            dict(context=f"demo-{i}", completion="1", ref_text="1") for i in range(10)
        ]
        evaluation.test_samples = [
            dict(context=f"question-{i}", completion="1", ref_text="1") for i in range(3)
        ]
        sampler = Mock()
        sampler._pack_message.side_effect = dict
        sampler.side_effect = lambda messages: SamplerResponse("Answer: 1", messages, {})

        def reverse_start(fn, items):
            return [fn(item) for item in reversed(items)][::-1]

        with patch.object(common, "map_with_progress", reverse_start):
            result = evaluation(sampler)

        self.assertEqual(len(result.convos), len(evaluation.test_samples))
        rng = random.Random(evaluation.seed)
        for question, convo in zip(evaluation.test_samples, result.convos):
            expected = rng.sample(evaluation.train_samples, 2)
            prompt = convo[0]["content"]
            self.assertIn(question["context"], prompt)
            self.assertEqual(re.findall(r"demo-\d+", prompt), [x["context"] for x in expected])
