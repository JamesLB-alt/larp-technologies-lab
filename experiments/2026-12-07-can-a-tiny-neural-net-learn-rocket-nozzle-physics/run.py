# Experiment: Can a tiny neural net learn rocket nozzle physics?
"""Simulate the nozzle, train the network on 0-40 km, test it on 0-40 km and 40-80 km,
log the run and draw the charts into results/.

Needs your two TODOs first: nozzle.mach_from_area_ratio and judge.matters.
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import plots  # noqa: E402
from judge import matters  # noqa: E402
from nozzle import (  # noqa: E402
    mach_from_area_ratio,
    make_dataset,
    pressure_ratio,
    regime,
    thrust_coefficient,
)
from surrogate import train  # noqa: E402

from lab.track import DEFAULT_DB, log_run  # noqa: E402

EXPERIMENT = HERE.name
GRID = 60  # points per axis for the map charts


def rates_by_regime(flags: list[bool], regimes: list[str]) -> dict[str, float]:
    """Share of True flags per regime. Regimes with no cases are left out, not reported as 0."""
    out: dict[str, list[bool]] = {}
    for f, r in zip(flags, regimes):
        out.setdefault(r, []).append(bool(f))
    return {r: sum(v) / len(v) for r, v in out.items()}


def _evaluate(model, data: dict, matters_fn) -> dict:
    pred = model.predict(data["X"])
    flags = [matters_fn(float(p), float(t)) for p, t in zip(pred, data["y"])]
    return {
        "rmse": float(np.sqrt(np.mean((pred - data["y"]) ** 2))),
        "matters_rate": float(np.mean(flags)) if flags else float("nan"),
        "by_regime": rates_by_regime(flags, data["regime"]),
    }


def _charts(config: dict, model, solver, results_dir: Path) -> None:
    g, pc = config["gamma"], config["chamber_pressure_pa"]
    lo, hi = config["eps_range"]

    # 1. inside one nozzle: converging section (subsonic) then the bell (supersonic)
    eps = config["sea_level_eps"]
    x_in, x_out = np.linspace(0, 1, 80), np.linspace(1, 3, 160)[1:]
    area = np.concatenate([1 + 3 * (1 - x_in) ** 2, 1 + (eps - 1) * ((x_out - 1) / 2) ** 1.5])
    mach = np.array([solver(a, g, False) for a in area[: len(x_in)]] + [solver(a, g, True) for a in area[len(x_in):]])
    plots.nozzle_profile(np.concatenate([x_in, x_out]), area, mach, pressure_ratio(mach, g), results_dir / "nozzle_profile.png")

    # 2. short vs long nozzle over the climb
    alt = np.linspace(0, config["extrap_alt_km"][1], 200)
    curves = {}
    for label, e in [(f"sea-level nozzle ({config['sea_level_eps']}x)", config["sea_level_eps"]),
                     (f"vacuum nozzle ({config['vacuum_eps']}x)", config["vacuum_eps"])]:
        cf = np.array([thrust_coefficient(e, a * 1000, g, pc, solver=solver) for a in alt])
        sep = np.array([regime(e, a * 1000, g, pc, solver=solver) == "separated" for a in alt])
        curves[label] = (cf, sep)
    plots.thrust_vs_altitude(alt, curves, results_dir / "thrust_vs_altitude.png")

    # 3 + 4. maps over (nozzle size, altitude)
    eps_grid = np.geomspace(lo, hi, GRID)
    alt_grid = np.linspace(0, config["extrap_alt_km"][1], GRID)
    regimes = np.array([[regime(e, a * 1000, g, pc, solver=solver) for e in eps_grid] for a in alt_grid])
    truth = np.array([[thrust_coefficient(e, a * 1000, g, pc, solver=solver) for e in eps_grid] for a in alt_grid])
    ee, aa = np.meshgrid(np.log10(eps_grid), alt_grid)
    pred = model.predict(np.stack([ee.ravel(), aa.ravel()], axis=1).astype(np.float32)).reshape(truth.shape)
    plots.regime_map(eps_grid, alt_grid, regimes, results_dir / "regime_map.png")
    plots.error_heatmap(eps_grid, alt_grid, np.abs(pred - truth), tuple(config["train_alt_km"]), results_dir / "error_heatmap.png")


def _export_for_browser(model, run_config: dict, metrics: dict, out: Path) -> None:
    """The interactive lab page runs this exact network in the browser; reference points let it check itself."""
    out.mkdir(exist_ok=True)
    ref = np.array([[le, a] for le in (np.log10(2), 1.0, 1.5, 2.0, np.log10(200)) for a in (0, 20, 40, 60, 80)],
                   dtype=np.float32)
    (out / "surrogate.json").write_text(json.dumps(model.to_json(ref)))
    public = {k: v for k, v in metrics.items() if k != "run_id"} | {"config": run_config}
    (out / "results.json").write_text(json.dumps(public, indent=2))


def main(n_train: int | None = None, n_test: int | None = None, steps: int | None = None,
         solver=None, matters_fn=None, results_dir: Path = HERE / "results", db: Path = DEFAULT_DB,
         interactive_dir: Path = HERE / "interactive") -> dict:
    config = yaml.safe_load((HERE / "config.yaml").read_text())
    n_train = n_train or config["n_train"]
    n_test = n_test or config["n_test"]
    steps = steps or config["steps"]
    matters_fn = matters_fn or matters
    # Exit Mach depends only on nozzle size, so remember each answer instead of re-solving it.
    solver = lru_cache(maxsize=None)(solver or mach_from_area_ratio)
    seed, eps_range = config["seed"], tuple(config["eps_range"])
    physics = {"gamma": config["gamma"], "pc": config["chamber_pressure_pa"]}

    train_set = make_dataset(n_train, tuple(config["train_alt_km"]), seed, eps_range, solver, **physics)
    test_in = make_dataset(n_test, tuple(config["train_alt_km"]), seed + 1, eps_range, solver, **physics)
    test_out = make_dataset(n_test, tuple(config["extrap_alt_km"]), seed + 2, eps_range, solver, **physics)

    model = train(train_set["X"], train_set["y"], config["hidden"], config["activation"], steps, config["lr"], seed)
    ev_in, ev_out = _evaluate(model, test_in, matters_fn), _evaluate(model, test_out, matters_fn)

    flat = {"rmse_in": ev_in["rmse"], "rmse_out": ev_out["rmse"],
            "matters_rate_in": ev_in["matters_rate"], "matters_rate_out": ev_out["matters_rate"]}
    run_config = {k: config[k] for k in ("gamma", "chamber_pressure_pa", "hidden", "activation", "lr", "seed")} | {
        "n_train": n_train, "n_test": n_test, "steps": steps}
    run_id = log_run(EXPERIMENT, run_config, flat, db=db)
    # The lab page draws its "trained here" band from these.
    browser_config = run_config | {k: list(config[k]) for k in ("train_alt_km", "extrap_alt_km")}

    results_dir.mkdir(exist_ok=True)
    metrics = flat | {"matters_by_regime_in": ev_in["by_regime"], "matters_by_regime_out": ev_out["by_regime"], "run_id": run_id}
    (results_dir / "metrics.json").write_text(json.dumps({"config": run_config, **metrics}, indent=2))
    _charts(config, model, solver, results_dir)
    _export_for_browser(model, browser_config, metrics, interactive_dir)
    plots.matters_by_regime(ev_in["by_regime"], ev_out["by_regime"], results_dir / "matters_by_regime.png")
    print(f"{run_id}  RMSE seen altitudes={flat['rmse_in']:.4f}  never-seen altitudes={flat['rmse_out']:.4f}  "
          f"matters: {flat['matters_rate_in']:.0%} vs {flat['matters_rate_out']:.0%}")
    return metrics


if __name__ == "__main__":
    main()
