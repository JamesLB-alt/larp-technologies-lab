# Nozzle Surrogate Experiment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A new lab experiment that simulates a rocket nozzle (1D isentropic model) and trains a tiny MLX network to predict its thrust coefficient, then measures where the network goes wrong.

**Architecture:** One experiment folder made by `lab new`. `nozzle.py` holds the physics (pure numpy), `surrogate.py` the MLX network, `judge.py` the user's "does this error matter" rule, `plots.py` the charts, `run.py` ties them together and logs with `lab.track.log_run`. Every physics function takes an optional `solver` so tests can run before the user writes `mach_from_area_ratio`.

**Tech Stack:** Python 3.12 (lab .venv via uv), numpy, mlx (`mlx.core`, `mlx.nn`, `mlx.optimizers`), matplotlib (Agg), pyyaml, pytest.

**Spec:** `docs/specs/2026-12-07-nozzle-surrogate-design.md`

## Global Constraints
- No new dependencies, no downloads, no network. Run everything with `uv run` from `~/ai-lab`.
- Illustrative engine only, labelled as such in README and chart titles: γ = 1.2, chamber pressure 10 MPa. No real engine specs claimed.
- Atmosphere: p(h) = 101325 · exp(−h / 8500 m).
- ε log-uniform in [2, 200]; altitude in [0, 80] km. Train on 0–40 km only; test sets: held-out 0–40 km (interpolation) and 40–80 km (extrapolation).
- Regimes: `separated` if pe < 0.4·pa (checked first); `ideal` if |pe/pa − 1| ≤ 0.1; else `under` (pe > pa) or `over`.
- Network: 2 inputs → 32 → 32 → 1, fixed seed, trains in seconds.
- User-owned TODOs stay unwritten: `mach_from_area_ratio`, `matters`, README Hypothesis + Surprises. Their tests are `xfail(raises=NotImplementedError)` like `tests/test_score.py`.
- Experiment folder: `experiments/2026-12-07-can-a-tiny-neural-net-learn-rocket-nozzle-physics/` (output of `lab new`). Test file basenames must be unique across the repo (pytest prepend import mode).

## Review Focus
1. Big-ε nozzle at sea level: C_F is near zero or negative (ε=200, h=0 → ≈ −0.03). Metrics must stay finite (no inf/NaN from relative error inside our code). → Task 1 test `test_big_nozzle_sea_level_is_finite_and_separated`.
2. Area ratio < 1 or exactly 1 in the user's solver: < 1 is impossible (ValueError), = 1 is Mach 1. → Task 1 xfail tests.
3. A regime with no test points (e.g. no `ideal` points at 40–80 km): per-regime rate must be omitted, not crash or divide by zero. → Task 3 test `test_rates_by_regime_skips_empty`.
4. Determinism: same seed → identical dataset and identical predictions. → Task 1 and Task 2 tests.
5. Running `run.py` before the TODOs are written must fail with the message naming the TODO, not a deep traceback. → Task 3 test `test_main_without_solver_names_the_todo`.

---

### Task 1: Scaffold + nozzle physics

**Files:**
- Create (via CLI): `experiments/2026-12-07-can-a-tiny-neural-net-learn-rocket-nozzle-physics/` (call it `EXP/` below)
- Create: `EXP/nozzle.py`, `EXP/conftest.py`, `EXP/test_nozzle.py`, `EXP/test_mach_todo.py`
- Modify: `EXP/config.yaml`, `EXP/README.md` (Setup section only)

**Interfaces — Produces:**
- Constants `GAMMA = 1.2`, `CHAMBER_PRESSURE = 10e6`, `SEA_LEVEL = 101325.0`, `SCALE_HEIGHT = 8500.0`
- `area_ratio(mach, gamma) -> float | ndarray` — A/A* = (1/M)·[(2/(γ+1))(1+(γ−1)/2·M²)]^((γ+1)/(2(γ−1)))
- `pressure_ratio(mach, gamma) -> float | ndarray` — p/pc = (1+(γ−1)/2·M²)^(−γ/(γ−1))
- `mach_from_area_ratio(area_ratio: float, gamma: float, supersonic: bool = True) -> float` — **TODO(you)**: body raises `NotImplementedError("TODO(you): write mach_from_area_ratio in nozzle.py ...")`; docstring explains the two branches, that < 1 is impossible, and hints (bisection works because area_ratio is monotonic on each side of M=1).
- `Solver = Callable[[float, float, bool], float]`
- `ambient_pressure(altitude_m) -> float | ndarray`
- `exit_pressure_ratio(eps, gamma=GAMMA, solver=None) -> float` (pe/pc; `solver or mach_from_area_ratio`)
- `thrust_coefficient(eps, altitude_m, gamma=GAMMA, pc=CHAMBER_PRESSURE, solver=None) -> float` — C_F = sqrt(2γ²/(γ−1)·(2/(γ+1))^((γ+1)/(γ−1))·(1−(pe/pc)^((γ−1)/γ))) + (pe − pa)/pc·ε
- `regime(eps, altitude_m, gamma=GAMMA, pc=CHAMBER_PRESSURE, solver=None) -> str` in `{"under","ideal","over","separated"}`
- `make_dataset(n, alt_km: tuple[float, float], seed, eps_range=(2.0, 200.0), solver=None) -> dict` with `"X"`: float32 (n, 2) columns `[log10(ε), altitude_km]`, `"y"`: float32 (n,) C_F, `"regime"`: list[str]
- `EXP/conftest.py` fixture `table_solver` → a `Solver` that inverts `area_ratio` with `np.interp` over a dense Mach grid (subsonic 1e-3..1, supersonic 1..20). Deliberately a different method from what the user will write.

- [ ] **Step 1: Scaffold** — Run: `cd ~/ai-lab && uv run lab new "Can a tiny neural net learn rocket nozzle physics?"` Expected: prints the `EXP/` path above. Replace the template `run.py` body later (Task 3); write `config.yaml` with: `gamma: 1.2`, `chamber_pressure_pa: 10000000`, `eps_range: [2, 200]`, `train_alt_km: [0, 40]`, `extrap_alt_km: [40, 80]`, `n_train: 4000`, `n_test: 1000`, `hidden: 32`, `activation: tanh`, `steps: 3000`, `lr: 0.01`, `seed: 0`, `sea_level_eps: 16`, `vacuum_eps: 160`.

- [ ] **Step 2: Write failing tests** in `EXP/test_nozzle.py` (all use `table_solver` where a solver is needed):
```python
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
    # Reference values computed independently by bisection (γ=1.2, pc=10 MPa)
    assert thrust_coefficient(16, 0, solver=table_solver) == pytest.approx(1.635, abs=2e-3)
    assert thrust_coefficient(160, 40e3, solver=table_solver) == pytest.approx(1.9667, abs=2e-3)

def test_bigger_nozzle_wins_in_vacuum_loses_at_sea_level(table_solver):
    assert thrust_coefficient(160, 80e3, solver=table_solver) > thrust_coefficient(16, 80e3, solver=table_solver)
    assert thrust_coefficient(160, 0, solver=table_solver) < thrust_coefficient(16, 0, solver=table_solver)

def test_regimes(table_solver):
    assert regime(16, 0, solver=table_solver) == "over"        # pe ≈ 67.7 kPa < 101 kPa, > 0.4·pa
    assert regime(2, 0, solver=table_solver) == "under"        # pe ≈ 1.2 MPa
    assert regime(160, 0, solver=table_solver) == "separated"  # pe ≈ 3.7 kPa
    # find an ideal point: ε=16 at the altitude where pa == pe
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

def test_default_solver_is_the_users_todo():
    with pytest.raises(NotImplementedError, match="mach_from_area_ratio"):
        thrust_coefficient(16, 0)
```
And `EXP/test_mach_todo.py` (module-level `pytestmark = pytest.mark.xfail(raises=NotImplementedError, strict=False)`, docstring saying delete that line once written): supersonic 1.6875@1.4 → 2.0 (rel 1e-6); subsonic → 0.3722444862 (rel 1e-6); area ratio 1.0 → 1.0 on both branches (abs 1e-6); round-trip `area_ratio(mach_from_area_ratio(a, 1.2), 1.2) ≈ a` for a in (1.01, 2, 16, 200); `pytest.raises(ValueError)` for 0.5.

- [ ] **Step 3: Run to see them fail** — Run: `uv run pytest EXP -q` Expected: errors importing `nozzle` (module missing).

- [ ] **Step 4: Implement `nozzle.py`** per the Interfaces block. `make_dataset` uses `np.random.default_rng(seed)`; ε = 10**uniform(log10 lo, log10 hi); altitude uniform in km. Plain Python loop over samples is fine (n ≤ 5000).

- [ ] **Step 5: Run** — `uv run pytest EXP -q` Expected: `test_nozzle.py` all pass, `test_mach_todo.py` 5 xfailed.

- [ ] **Step 6: README Setup** — fill Setup only (Models: "a 2→32→32→1 MLX network, trained from scratch"; Data: the sim, illustrative engine γ=1.2 / 10 MPa, not a real engine; Compared: interpolation 0–40 km vs extrapolation 40–80 km; Scored: by your `matters()`). Add a short "Your TODOs" list under Setup naming `nozzle.py: mach_from_area_ratio` and `judge.py: matters`. Leave Hypothesis and Surprises as `TODO(you)`.

- [ ] **Step 7: Commit** — `git add EXP && git commit -m "feat(nozzle): scaffold experiment and 1D nozzle physics"`

### Task 2: MLX surrogate network + judge stub

**Files:** Create `EXP/surrogate.py`, `EXP/judge.py`, `EXP/test_surrogate.py`, `EXP/test_judge_todo.py`

**Interfaces:**
- Consumes: nothing from Task 1 (works on any `X`, `y` arrays).
- Produces: `train(X: np.ndarray, y: np.ndarray, hidden=32, activation="tanh", steps=3000, lr=1e-2, seed=0) -> Surrogate`; `Surrogate.predict(X: np.ndarray) -> np.ndarray` shape (n,) float. Inputs and target standardised with training mean/std stored on the object. Full-batch Adam, MSE loss, `mx.random.seed(seed)` before init. `activation` in {"tanh","relu"} else ValueError.
- Produces: `judge.matters(pred: float, true: float) -> bool` — **TODO(you)**, raises `NotImplementedError("TODO(you): write matters in judge.py ...")`; docstring lays out the trade-off: absolute tolerance is fair everywhere but ignores that C_F≈0 cases are where small errors flip the sign; relative tolerance explodes near zero (sea-level, big-nozzle, separated cases).

- [ ] **Step 1: Failing tests** `EXP/test_surrogate.py`:
```python
def _toy(n, seed):
    rng = np.random.default_rng(seed)
    X = rng.uniform(-2, 2, (n, 2)).astype(np.float32)
    return X, (np.sin(X[:, 0]) + 0.5 * X[:, 1]).astype(np.float32)

def test_learns_a_smooth_function():
    X, y = _toy(2000, 0); Xt, yt = _toy(500, 1)
    m = train(X, y, steps=1500)
    assert np.sqrt(np.mean((m.predict(Xt) - yt) ** 2)) < 0.05

def test_predict_shape_and_determinism():
    X, y = _toy(300, 0)
    a, b = train(X, y, steps=50, seed=3), train(X, y, steps=50, seed=3)
    assert a.predict(X).shape == (300,)
    assert np.array_equal(a.predict(X), b.predict(X))

def test_rejects_unknown_activation():
    X, y = _toy(10, 0)
    with pytest.raises(ValueError):
        train(X, y, activation="sigmoid", steps=1)
```
`EXP/test_judge_todo.py` (xfail like Task 1): `matters(1.8, 1.8) is False`; `matters(1.8, 0.5) is True`; return type is `bool`.

- [ ] **Step 2: Run** `uv run pytest EXP -q` Expected: import errors for `surrogate` / `judge`.
- [ ] **Step 3: Implement** `surrogate.py` and `judge.py` per Interfaces.
- [ ] **Step 4: Run** `uv run pytest EXP -q` Expected: surrogate tests pass; 8 xfailed total in EXP.
- [ ] **Step 5: Commit** `git commit -m "feat(nozzle): MLX surrogate network and matters() TODO"`

### Task 3: Run script, charts, logging

**Files:** Replace `EXP/run.py`; create `EXP/plots.py`, `EXP/test_run_smoke.py`

**Interfaces:**
- Consumes: Task 1 `make_dataset`, `thrust_coefficient`, `regime`, `area_ratio`, `pressure_ratio`, constants; Task 2 `train`, `Surrogate.predict`, `judge.matters`; `lab.track.log_run`, `lab.track.DEFAULT_DB`.
- Produces: `rates_by_regime(flags: list[bool], regimes: list[str]) -> dict[str, float]` (in run.py; regimes with no points omitted); `main(n_train=None, n_test=None, steps=None, solver=None, matters_fn=None, results_dir=HERE/"results", db=DEFAULT_DB) -> dict` returning metrics `rmse_in`, `rmse_out`, `matters_rate_in`, `matters_rate_out`, `matters_by_regime_in`, `matters_by_regime_out`, `run_id`.
- `plots.py` functions, each `(…, out: Path) -> None`, Agg backend, titles say "illustrative engine": `nozzle_profile` (Mach and p/pc along a converge-then-diverge area profile 4→1→ε=`sea_level_eps`, subsonic branch before throat, supersonic after), `thrust_vs_altitude` (C_F for `sea_level_eps` and `vacuum_eps` over 0–80 km, shaded where each is `separated`), `regime_map` (regime per (ε, altitude) grid, log ε axis, note "shock diamonds: over/under-expanded bands"), `error_heatmap` (|pred − true| over the grid with the 0–40 km training box outlined), `matters_by_regime` (bars, in vs out).
- Files written: `results/metrics.json`, `results/nozzle_profile.png`, `thrust_vs_altitude.png`, `regime_map.png`, `error_heatmap.png`, `matters_by_regime.png`.

- [ ] **Step 1: Failing tests** `EXP/test_run_smoke.py`:
```python
def test_rates_by_regime_skips_empty():
    r = rates_by_regime([True, False, True], ["over", "over", "under"])
    assert r == {"over": 0.5, "under": 1.0}
    assert rates_by_regime([], []) == {}

def test_smoke_run(tmp_path, table_solver):
    db = tmp_path / "runs.db"
    m = main(n_train=300, n_test=100, steps=50, solver=table_solver,
             matters_fn=lambda p, t: abs(p - t) > 0.05, results_dir=tmp_path, db=db)
    for k in ("rmse_in", "rmse_out", "matters_rate_in", "matters_rate_out"):
        assert math.isfinite(m[k])
    for name in ("nozzle_profile", "thrust_vs_altitude", "regime_map", "error_heatmap", "matters_by_regime"):
        assert (tmp_path / f"{name}.png").stat().st_size > 0
    assert (tmp_path / "metrics.json").exists()
    assert len(list_runs(db=db)) == 1

def test_main_without_solver_names_the_todo(tmp_path):
    with pytest.raises(NotImplementedError, match="mach_from_area_ratio"):
        main(n_train=10, n_test=10, steps=1, results_dir=tmp_path, db=tmp_path / "r.db")
```
- [ ] **Step 2: Run** `uv run pytest EXP -q` Expected: failures (template run.py has no `main` with these params / imports lab.models).
- [ ] **Step 3: Implement** `plots.py` and `run.py`. `run.py` puts `HERE` on `sys.path` like the CoT experiment; config from `config.yaml`; seeds: train `seed`, test-in `seed+1`, test-out `seed+2`; logs one run with the config and the flat numeric metrics (per-regime dicts go to metrics.json only).
- [ ] **Step 4: Run** `uv run pytest EXP -q` Expected: all pass except the 8 xfails. Then full suite `uv run pytest -q` Expected: previous 65 passed + new, 6 + 8 xfailed, 0 failed.
- [ ] **Step 5: Draft stays hidden** — Run `uv run lab site` Expected: the nozzle experiment listed as a hidden draft (Hypothesis TODO). Do not deploy.
- [ ] **Step 6: Commit** `git commit -m "feat(nozzle): run script, charts and run logging"`
