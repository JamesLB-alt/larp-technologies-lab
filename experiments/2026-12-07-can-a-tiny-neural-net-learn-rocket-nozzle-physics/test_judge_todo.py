"""What matters() must do: off by more than 0.02 in thrust coefficient counts as a real miss."""
import pytest

from judge import matters



def test_perfect_prediction_does_not_matter():
    assert matters(1.8, 1.8) is False


def test_way_off_matters():
    assert matters(1.8, 0.5) is True


def test_returns_a_real_bool():
    assert isinstance(matters(1.0, 1.01), bool)


def test_threshold_is_absolute_0_02():
    assert matters(1.80, 1.815) is False
    assert matters(1.80, 1.83) is True
    assert matters(0.00, 0.03) is True  # same rule near zero: no blow-up
