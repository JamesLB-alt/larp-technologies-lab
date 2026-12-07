"""What your score() should do. These are expected to fail until you write it.

Once they pass, delete the `pytestmark` line so they guard against regressions.
"""
import pytest

from lab.evals import score

pytestmark = pytest.mark.xfail(raises=NotImplementedError, strict=False)


def test_finds_answer_inside_a_sentence():
    assert score("The answer is 42.", "42") is True


def test_wrong_number():
    assert score("42", "41") is False


def test_does_not_match_inside_a_bigger_number():
    assert score("4200", "42") is False


def test_empty_output():
    assert score("", "42") is False


def test_negative_numbers():
    assert score("Answer: -7", "-7") is True
    assert score("Answer: 7", "-7") is False


def test_uses_final_answer_not_intermediate_steps():
    assert score("17 + 26 = 43, then 43 * 3 = 129. Answer: 129", "129") is True
    assert score("17 + 26 = 43, then 43 * 3 = 129. Answer: 120", "43") is False
