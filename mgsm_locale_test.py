import pytest

from .mgsm_eval import ALL_LANGUAGES, LANG_TO_ANSWER_PREFIX, parse_answer, score_mgsm


@pytest.mark.parametrize(
    "language, answer, extracted, target, correct",
    [
        ("de", "2,5", "2.5", "2.5", True),
        ("de", "2,5", "2.5", "25", False),
        ("de", "1,234", "1.234", "1234", False),
        ("de", "1.234", "1234", "1234", True),
        ("de", "1.23", "", "123", False),
        ("fr", "1 234", "1234", "1234", True),
        ("fr", "1\u00a0234", "1234", "1234", True),
        ("fr", "1\u202f234", "1234", "1234", True),
        ("fr", "1\u202f234,5", "1234.5", "1234.5", True),
        ("fr", "1\u202f234", "1234", "234", False),
        ("fr", "1\u202f23", "", "23", False),
        ("fr", "1\u202f2345", "", "2345", False),
        ("fr", "1.234", "", "234", False),
        ("en", "1,234", "1234", "1234", True),
    ],
)
def test_mgsm_locale_punctuation(language, answer, extracted, target, correct):
    prefix = LANG_TO_ANSWER_PREFIX[language]
    prediction = parse_answer(f"{prefix}: {answer}", prefix, language)
    assert prediction == extracted
    assert score_mgsm(target, prediction) is correct


@pytest.mark.parametrize(
    "language, answer, expected",
    [
        ("de", "2,5 oder 1.234", "1234"),
        ("fr", "2 7", "7"),
        ("en", "2 7", "7"),
    ],
)
def test_mgsm_selects_last_numeric_candidate(language, answer, expected):
    prefix = LANG_TO_ANSWER_PREFIX[language]
    assert parse_answer(f"{prefix}: {answer}", prefix, language) == expected


@pytest.mark.parametrize("language", ["de", "fr"])
def test_mgsm_locale_parser_preserves_base_sign_handling(language):
    prefix = LANG_TO_ANSWER_PREFIX[language]
    answer = f"{prefix}: -42"
    assert parse_answer(answer, prefix, language) == parse_answer(answer, prefix)


@pytest.mark.parametrize("language", [lang for lang in ALL_LANGUAGES if lang not in ("de", "fr")])
def test_mgsm_plain_integer_in_other_languages(language):
    prefix = LANG_TO_ANSWER_PREFIX[language]
    assert parse_answer(f"{prefix}: 42", prefix, language) == "42"
