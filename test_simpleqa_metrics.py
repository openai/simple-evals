import json
import sys
import unittest
from importlib import import_module
from pathlib import Path
from unittest.mock import Mock, patch

import pandas

checkout = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(checkout.parent), *sys.path]):
    SimpleQAEval = import_module(f"{checkout.name}.simpleqa_eval").SimpleQAEval
    SamplerResponse = import_module(f"{checkout.name}.types").SamplerResponse


class SimpleQAMetricsTest(unittest.TestCase):
    def evaluate(self, grades):
        data = pandas.DataFrame([{"problem": grade, "answer": "target"} for grade in grades])
        with patch.object(pandas, "read_csv", return_value=data):
            evaluation = SimpleQAEval(grader_model=Mock())
        evaluation.grade_sample = lambda question, target, prediction: question
        sampler = Mock(return_value=SamplerResponse("answer", [], {}))
        sampler._pack_message.return_value = {"role": "user", "content": "question"}
        return evaluation(sampler)

    def test_saved_metrics_include_printed_scores(self):
        result = self.evaluate("ABCC")
        metrics = json.loads(json.dumps(result.metrics))
        self.assertEqual(result.score, 0.25)
        self.assertEqual(metrics["is_correct"], 0.25)
        self.assertEqual(metrics["accuracy_given_attempted"], 0.5)
        self.assertAlmostEqual(metrics["f1"], 1 / 3)

    def test_all_abstentions(self):
        result = self.evaluate("CC")
        self.assertEqual(result.metrics["accuracy_given_attempted"], 0)
        self.assertEqual(result.metrics["f1"], 0)
