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


class NeverValidJSONGrader:
    def __init__(self, max_calls: int):
        self.calls = 0
        self.max_calls = max_calls

    def __call__(self, message_list):
        self.calls += 1
        if self.calls > self.max_calls:
            raise RuntimeError(f"grader called {self.max_calls} times, still retrying")
        return SamplerResponse(
            response_text="I cannot answer that.",
            actual_queried_message_list=message_list,
            response_metadata={},
        )


def test_grade_sample_stops_when_grader_never_returns_json():
    grader = NeverValidJSONGrader(max_calls=100)
    healthbench = HealthBenchEval.__new__(HealthBenchEval)  # skip dataset download
    healthbench.grader_model = grader
    healthbench.length_adjustment_center = None
    healthbench.length_adjustment_penalty_per_500_chars = None

    metrics, _, rubric_items_with_grades = healthbench.grade_sample(
        prompt=[dict(content="test", role="user")],
        response_text="test",
        example_tags=[],
        rubric_items=[RubricItem(criterion="test", points=5, tags=[])],
    )

    assert grader.calls == 3
    assert rubric_items_with_grades[0]["criteria_met"] is False
    assert "no valid criteria_met" in rubric_items_with_grades[0]["explanation"]
    assert metrics["overall_score"] == 0


if __name__ == "__main__":
    test_calculate_score()
    test_grade_sample_stops_when_grader_never_returns_json()
