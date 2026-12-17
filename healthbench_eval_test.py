from .healthbench_eval import (
    RubricItem,
    calculate_length_adjusted_score,
    calculate_score,
    parse_json_to_dict,
)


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


def test_parse_json_to_dict_fences():
    verdict = '{"explanation": "test", "criteria_met": true}'
    expected = {"explanation": "test", "criteria_met": True}
    assert parse_json_to_dict(verdict) == expected
    assert parse_json_to_dict(f"```json\n{verdict}\n```") == expected
    assert parse_json_to_dict(f"```\n{verdict}\n```") == expected
    assert parse_json_to_dict(f"```JSON\n{verdict}\n```") == expected
    assert parse_json_to_dict("I cannot answer that.") == {}
    assert parse_json_to_dict("```\nnull\n```") == {}
    assert parse_json_to_dict("```JSON\ntrue\n```") == {}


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


if __name__ == "__main__":
    test_parse_json_to_dict_fences()
    test_calculate_score()
