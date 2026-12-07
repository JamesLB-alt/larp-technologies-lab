"""Test helper: a lookup-table Mach solver, so the physics can be tested before you write yours.

It inverts area_ratio() by interpolating a dense table. Cruder than what you'll write in
nozzle.py, but good to ~1e-5, which is plenty for tests.
"""
import numpy as np
import pytest

from nozzle import area_ratio

_SUB = np.linspace(1e-3, 1.0, 20001)
_SUP = np.linspace(1.0, 20.0, 200001)


def _table_solver(ratio: float, gamma: float, supersonic: bool = True) -> float:
    if ratio < 1:
        raise ValueError(f"area ratio {ratio} < 1 is impossible")
    machs = _SUP if supersonic else _SUB
    ratios = area_ratio(machs, gamma)
    if not supersonic:  # np.interp needs increasing x; subsonic area ratio falls as Mach rises
        return float(np.interp(ratio, ratios[::-1], machs[::-1]))
    return float(np.interp(ratio, ratios, machs))


@pytest.fixture
def table_solver():
    return _table_solver


@pytest.fixture
def skip_once_solver_written():
    """For tests that check the 'not written yet' message: they retire themselves once you write it."""
    import nozzle

    try:
        nozzle.mach_from_area_ratio(2.0, 1.2)
    except NotImplementedError:
        return
    pytest.skip("mach_from_area_ratio is written, so the 'not written yet' check no longer applies")
