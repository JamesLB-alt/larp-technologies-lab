"""What your mach_from_area_ratio() should do. Expected to fail until you write it.

Once they pass, delete the `pytestmark` line so they guard against regressions.
"""
import pytest

from nozzle import area_ratio, mach_from_area_ratio

pytestmark = pytest.mark.xfail(raises=NotImplementedError, strict=False)


def test_supersonic_branch():
    assert mach_from_area_ratio(1.6875, 1.4, supersonic=True) == pytest.approx(2.0, rel=1e-6)


def test_subsonic_branch():
    assert mach_from_area_ratio(1.6875, 1.4, supersonic=False) == pytest.approx(0.3722444862, rel=1e-6)


def test_throat_is_mach_one_on_both_branches():
    assert mach_from_area_ratio(1.0, 1.2, supersonic=True) == pytest.approx(1.0, abs=1e-6)
    assert mach_from_area_ratio(1.0, 1.2, supersonic=False) == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize("a", [1.01, 2.0, 16.0, 200.0])
def test_round_trip(a):
    assert area_ratio(mach_from_area_ratio(a, 1.2), 1.2) == pytest.approx(a, rel=1e-6)


def test_smaller_than_throat_is_impossible():
    with pytest.raises(ValueError):
        mach_from_area_ratio(0.5, 1.2)
