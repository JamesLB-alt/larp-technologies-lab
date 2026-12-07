import math

import pytest

from lab.track import list_runs
from run import main, rates_by_regime


def test_rates_by_regime_skips_empty():
    r = rates_by_regime([True, False, True], ["over", "over", "under"])
    assert r == {"over": 0.5, "under": 1.0}
    assert rates_by_regime([], []) == {}


def test_smoke_run(tmp_path, table_solver):
    db = tmp_path / "runs.db"
    m = main(n_train=300, n_test=100, steps=50, solver=table_solver,
             matters_fn=lambda p, t: abs(p - t) > 0.05, results_dir=tmp_path, db=db,
             interactive_dir=tmp_path / "interactive")
    import json
    sj = json.loads((tmp_path / "interactive" / "surrogate.json").read_text())
    assert len(sj["reference"]["X"]) == 25 and len(sj["layers"]) == 3
    rj = json.loads((tmp_path / "interactive" / "results.json").read_text())
    assert rj["rmse_in"] == m["rmse_in"] and "run_id" not in rj and "config" in rj
    # the lab page draws its "trained here" band from these, so they must be published
    assert rj["config"]["train_alt_km"] == [0, 40] and rj["config"]["extrap_alt_km"] == [40, 80]
    for k in ("rmse_in", "rmse_out", "matters_rate_in", "matters_rate_out"):
        assert math.isfinite(m[k])
    for name in ("nozzle_profile", "thrust_vs_altitude", "regime_map", "error_heatmap", "matters_by_regime"):
        assert (tmp_path / f"{name}.png").stat().st_size > 0
    assert (tmp_path / "metrics.json").exists()
    runs = list_runs(db=db)
    assert len(runs) == 1
    assert runs[0]["config"]["chamber_pressure_pa"] == 10000000


def test_main_without_solver_names_the_todo(tmp_path, skip_once_solver_written):
    with pytest.raises(NotImplementedError, match="mach_from_area_ratio"):
        main(n_train=10, n_test=10, steps=1, results_dir=tmp_path, db=tmp_path / "r.db")
