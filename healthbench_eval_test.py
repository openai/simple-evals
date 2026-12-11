import pytest
from openai.types.completion_usage import (
    CompletionTokensDetails,
    CompletionUsage,
    PromptTokensDetails,
)

from .healthbench_eval import (
    RubricItem,
    calculate_length_adjusted_score,
    calculate_score,
    get_usage_dict,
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


@pytest.mark.parametrize(
    ("details", "cached_tokens", "reasoning_tokens"),
    [
        ({}, None, None),
        ({"prompt_tokens_details": PromptTokensDetails(cached_tokens=3)}, 3, None),
        (
            {"completion_tokens_details": CompletionTokensDetails(reasoning_tokens=2)},
            None,
            2,
        ),
    ],
)
def test_get_usage_dict_with_missing_chat_completion_token_details(
    details, cached_tokens, reasoning_tokens
):
    usage = CompletionUsage(
        prompt_tokens=10, completion_tokens=5, total_tokens=15, **details
    )

    assert get_usage_dict(usage) == {
        "input_tokens": 10,
        "input_cached_tokens": cached_tokens,
        "output_tokens": 5,
        "output_reasoning_tokens": reasoning_tokens,
        "total_tokens": 15,
    }


if __name__ == "__main__":
    test_calculate_score()
