import re

import pytest

from .common import ANSWER_PATTERN_MULTICHOICE


@pytest.mark.parametrize(
    "response",
    ["Answer: Carbon dioxide", "Answer: ABC", "Answer: B2", "Answer: C.series", "Answer: C-series"],
)
def test_choice_cannot_be_a_word_prefix(response):
    assert re.search(ANSWER_PATTERN_MULTICHOICE, response) is None


@pytest.mark.parametrize("response", ["Answer: C", "Answer: $C$", "Answer: C.", "Answer: C\n"])
def test_standalone_choice(response):
    match = re.search(ANSWER_PATTERN_MULTICHOICE, response)
    assert match and match.group(1) == "C"
