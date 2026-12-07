import math

import numpy as np
import pytest

from nozzle import (
    ambient_pressure,
    area_ratio,
    exit_pressure_ratio,
    make_dataset,
    regime,
    thrust_coefficient,
)


def test_area_ratio_known_values():
    assert area_ratio(1.0, 1.4) == pytest.approx(1.0)
    assert area_ratio(2.0, 1.4) == pytest.approx(1.6875)


def test_table_solver_round_trips(table_solver):
    assert table_solver(1.6875, 1.4, True) == pytest.approx(2.0, rel=1e-3)
    assert table_solver(1.6875, 1.4, False) == pytest.approx(0.37224, rel=1e-3)


def test_ambient_pressure():
    assert ambient_pressure(0) == pytest.approx(101325)
    assert ambient_pressure(8500) == pytest.approx(101325 / math.e)


def test_thrust_coefficient_reference_values(table_solver):
    # Reference values computed independently by bisection (gamma=1.2, pc=10 MPa)
    assert thrust_coefficient(16, 0, solver=table_solver) == pytest.approx(1.635, abs=2e-3)
    assert thrust_coefficient(160, 40e3, solver=table_solver) == pytest.approx(1.9667, abs=2e-3)


def test_bigger_nozzle_wins_in_vacuum_loses_at_sea_level(table_solver):
    assert thrust_coefficient(160, 80e3, solver=table_solver) > thrust_coefficient(16, 80e3, solver=table_solver)
    assert thrust_coefficient(160, 0, solver=table_solver) < thrust_coefficient(16, 0, solver=table_solver)


def test_regimes(table_solver):
    assert regime(16, 0, solver=table_solver) == "over"        # pe ~ 67.7 kPa < 101 kPa, > 0.4 pa
    assert regime(2, 0, solver=table_solver) == "under"        # pe ~ 1.2 MPa
    assert regime(160, 0, solver=table_solver) == "separated"  # pe ~ 3.7 kPa
    # the altitude where outside pressure equals exit pressure is "ideal"
    h = -8500 * math.log(exit_pressure_ratio(16, solver=table_solver) * 10e6 / 101325)
    assert regime(16, h, solver=table_solver) == "ideal"


def test_big_nozzle_sea_level_is_finite_and_separated(table_solver):
    cf = thrust_coefficient(200, 0, solver=table_solver)
    assert math.isfinite(cf) and cf < 0.1
    assert regime(200, 0, solver=table_solver) == "separated"


def test_make_dataset_shapes_ranges_determinism(table_solver):
    d = make_dataset(200, (0, 40), seed=0, solver=table_solver)
    assert d["X"].shape == (200, 2) and d["y"].shape == (200,) and len(d["regime"]) == 200
    assert d["X"].dtype == np.float32
    assert (d["X"][:, 0] >= math.log10(2) - 1e-6).all() and (d["X"][:, 0] <= math.log10(200) + 1e-6).all()
    assert (d["X"][:, 1] >= 0).all() and (d["X"][:, 1] <= 40).all()
    assert np.isfinite(d["y"]).all()
    again = make_dataset(200, (0, 40), seed=0, solver=table_solver)
    assert np.array_equal(d["X"], again["X"]) and np.array_equal(d["y"], again["y"])
    assert not np.array_equal(d["X"], make_dataset(200, (0, 40), seed=1, solver=table_solver)["X"])


def test_default_solver_is_the_users_todo(skip_once_solver_written):
    with pytest.raises(NotImplementedError, match="mach_from_area_ratio"):
        thrust_coefficient(16, 0)


def test_make_dataset_uses_given_gamma_and_pressure(table_solver):
    base = make_dataset(50, (0, 40), seed=0, solver=table_solver)
    other_gamma = make_dataset(50, (0, 40), seed=0, solver=table_solver, gamma=1.3)
    other_pc = make_dataset(50, (0, 40), seed=0, solver=table_solver, pc=5e6)
    assert not np.allclose(base["y"], other_gamma["y"])
    assert not np.allclose(base["y"], other_pc["y"])
