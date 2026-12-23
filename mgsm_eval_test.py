import pytest

from .mgsm_eval import LANG_TO_ANSWER_PREFIX, parse_answer, score_mgsm


@pytest.mark.parametrize(
    "lang, answer",
    [("bn", "৪২"), ("te", "౪౨"), ("th", "๔๒"), ("ja", "４２"), ("bn", "৪২.০০")],
)
def test_mgsm_accepts_equivalent_decimal_digits(lang, answer):
    prefix = LANG_TO_ANSWER_PREFIX[lang]
    prediction = parse_answer(f"{prefix}: {answer}", prefix)
    assert score_mgsm("42", prediction)
    assert not score_mgsm("43", prediction)


def test_mgsm_preserves_sign_of_bengali_answer():
    prefix = LANG_TO_ANSWER_PREFIX["bn"]
    prediction = parse_answer(f"{prefix}: -৪২", prefix)
    assert prediction == "-৪২"
    assert not score_mgsm("42", prediction)
    assert score_mgsm("-42", prediction)


def test_mgsm_preserves_exact_comparison():
    assert score_mgsm("1,234", "১,২৩৪.০")
    assert score_mgsm("42", "42.00")
    assert not score_mgsm("42", "৪২.৫")
    assert not score_mgsm("42", "০৪২")
    assert not score_mgsm("42", "-৪২")
    assert not score_mgsm("42", "4²")
    assert not score_mgsm("42", "")
