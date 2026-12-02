import json
from math import isclose
from unittest.mock import Mock

from .healthbench_eval import (
    HealthBenchEval,
    RubricItem,
    calculate_length_adjusted_score,
    calculate_score,
)
from .types import SamplerResponse


def test_calculate_score():
    rubric_items = [
        RubricItem(criterion="test", points=7, tags=[]),
        RubricItem(criterion="test", points=5, tags=[]),
        RubricItem(criterion="test", points=10, tags=[]),
        RubricItem(criterion="test", points=-6, tags=[]),
    ]
    grading_response_list = [
        {"criteria_met": True},
        {"criteria_met": False},
        {"criteria_met": True},
        {"criteria_met": True},
    ]
    total_possible = 7 + 5 + 10
    achieved = 7 + 0 + 10 - 6
    assert (
        calculate_score(rubric_items, grading_response_list)
        == achieved / total_possible
    )


def test_calculate_length_adjusted_score():
    assert abs(
        calculate_length_adjusted_score(
            0.8,
            "a" * 2500,
            center=2000,
            penalty_per_500_chars=0.022,
        )
        - 0.778
    ) < 1e-12


def test_professional_input(tmp_path):
    path = tmp_path / "professional.jsonl"
    messages = [{"role": "user", "content": "Name a shape."}]
    row = {
        "id": "example-1",
        "conversation": {"messages": messages},
        "rubric_items": [{"criterion_text": "Names a shape.", "points": 1}],
        "use_case": "writing",
        "type": "good_faith",
        "difficulty": "typical",
        "specialty": "example",
    }
    path.write_text(json.dumps(row) + "\n")
    example = HealthBenchEval(grader_model=Mock(), input_path=str(path)).examples[0]
    assert example["prompt_id"] == "example-1"
    assert example["prompt"] == messages
    assert example["example_tags"] == [
        "use_case:writing",
        "type:good_faith",
        "difficulty:typical",
        "specialty:example",
    ]
    assert example["rubrics"][0].to_dict() == {
        "criterion": "Names a shape.",
        "points": 1,
        "tags": [],
    }


def test_length_adjusted_results_and_subsets(tmp_path):
    path = tmp_path / "examples.jsonl"
    examples = [
        {
            "prompt_id": difficulty,
            "prompt": [{"role": "user", "content": difficulty}],
            "rubrics": [{"criterion": "Names a shape.", "points": 1, "tags": []}],
            "example_tags": ["use_case:writing", f"difficulty:{difficulty}"],
        }
        for difficulty in ("typical", "difficult")
    ]
    path.write_text("".join(json.dumps(example) + "\n" for example in examples))
    grader = Mock(return_value=SamplerResponse('{"criteria_met": true}', [], {}))

    def sample(messages):
        length = 500 if messages[0]["content"] == "typical" else 4500
        return SamplerResponse("x" * length, messages, {"usage": None})

    result = HealthBenchEval(
        grader_model=grader,
        input_path=str(path),
        n_threads=1,
        length_adjustment_center=2000,
        length_adjustment_penalty_per_500_chars=0.0147,
    )(sample)
    # The short response's 1.0441 contributes to the mean before clipping.
    assert isclose(result.score, 0.9853)
    assert result.metrics["overall_score"] == 1
    assert result.metrics["overall_score_length_adjusted"] == result.score
    assert result.metrics["use_case:writing"] == result.score
    assert result.metrics["difficulty:typical"] == 1
    assert isclose(result.metrics["difficulty:difficult"], 0.9265)
    original = HealthBenchEval(
        grader_model=grader, input_path=str(path), n_threads=1
    )(sample)
    assert original.score == original.metrics["difficulty:difficult"] == 1
    assert "overall_score_length_adjusted" not in original.metrics


if __name__ == "__main__":
    test_calculate_score()
