from unittest.mock import Mock, patch

import pandas
import pytest

from .mmlu_eval import MMLUEval
from .types import SamplerResponse


@pytest.mark.parametrize(
    "response, expected",
    [
        ("Answer: B", 1.0),
        ("Answer: b.", 1.0),
        ("答案：ｂ", 1.0),
        ("答案：Ｂ", 1.0),
        ("答案：B是红色", 1.0),
        ("الإجابة: ب", 1.0),
        ("উত্তর: ব", 1.0),
        ("Answer: c", 0.0),
        ("Answer: blue", 0.0),
        ("Answer: Blue", 0.0),
        ("Answer: bc", 0.0),
        ("Answer: B2", 0.0),
        ("答案：ＢＣ", 0.0),
    ],
)
def test_mmlu_choice_labels(response, expected):
    row = dict(
        Question="Which color is #FF0000?",
        Subject="computer_science",
        A="Blue",
        B="Red",
        C="Green",
        D="Yellow",
        Answer="B",
    )
    with patch.object(pandas, "read_csv", return_value=pandas.DataFrame([row])):
        evaluation = MMLUEval()

    sampler = Mock(return_value=SamplerResponse(response, [], {}))
    sampler._pack_message.side_effect = lambda **message: message
    assert evaluation(sampler).score == expected
