"""What your matters() should do. Expected to fail until you write it.

These only pin the obvious cases; where exactly the line sits is your call.
Once they pass, delete the `pytestmark` line.
"""
import pytest

from judge import matters

pytestmark = pytest.mark.xfail(raises=NotImplementedError, strict=False)


def test_perfect_prediction_does_not_matter():
    assert matters(1.8, 1.8) is False


def test_way_off_matters():
    assert matters(1.8, 0.5) is True


def test_returns_a_real_bool():
    assert isinstance(matters(1.0, 1.01), bool)
