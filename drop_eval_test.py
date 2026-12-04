import gzip
import io
import json

import pytest

from . import common
from .drop_eval import DropEval
from .types import SamplerBase, SamplerResponse


class FixedSampler(SamplerBase):
    def __init__(self, answer):
        self.answer = answer

    def _pack_message(self, *, content, role):
        return {"content": content, "role": role}

    def __call__(self, message_list):
        return SamplerResponse(f"Answer: {self.answer}", message_list, {})


@pytest.mark.parametrize(
    ("answer", "reference", "expected_score", "expected_f1"),
    [
        ("2", "2000", 0.0, 0.0),
        ("Jay", "Jay Feely", 0.0, 66.67),
        ("Jay Feely or Smith", "Jay Feely", 0.0, 66.67),
        ("2,000", "2000", 1.0, 100.0),
        ("JAY FEELY!", "Feely|Jay Feely", 1.0, 100.0),
    ],
)
def test_drop_score_uses_exact_match(monkeypatch, answer, reference, expected_score, expected_f1):
    sample = {"context": "A fixture passage.", "completion": "", "ref_text": reference}
    archive = gzip.compress((json.dumps(sample) + "\n").encode())
    monkeypatch.setattr(common, "url_to_fileobj", lambda url, binary: io.BytesIO(archive))

    result = DropEval(train_samples_per_prompt=0)(FixedSampler(answer))

    assert result.score == expected_score
    assert result.metrics["em_score"] == expected_score
    assert result.metrics["f1_score"] == expected_f1
