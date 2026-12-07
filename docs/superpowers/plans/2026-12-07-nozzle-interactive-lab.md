# Interactive Nozzle Lab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A `lab.html` page for the nozzle post: hand-rendered shaded 3D nozzle with a semi-empirical plume, live physics + the real trained network in the browser, interactive charts, the lab report alongside, in the site theme; then deploy.

**Architecture:** Pure ES modules in `EXP/interactive/` (physics, network, mesh/renderer, plume, charts, app). Python exports the trained network and results to JSON there. Node's built-in test runner tests the JS against Python reference values; pytest drives it. The site builder learns one general feature: an experiment with `interactive/lab.js` gets a `lab.html`.

**Tech Stack:** Vanilla JS (ES2022 modules), Canvas 2D, SVG; Node 22 `node --test` (no npm packages); Python 3.12 lab venv, numpy, mlx.

**Spec:** `docs/specs/2026-12-07-nozzle-interactive-lab-design.md`

`EXP` = `experiments/2026-12-07-can-a-tiny-neural-net-learn-rocket-nozzle-physics`

## Global Constraints
- No new dependencies (Python or JS), no CDN, no external requests, no analytics. CSP unchanged: `script-src 'self'`; only same-origin `fetch`.
- Published from `interactive/`: only `.js`, `.json`, `.css`, top-level files only, no symlinks, ≤ 1 MB total. Tests live in `EXP/js_tests/` (never published).
- Theme: site `style.css` variables (`--bg #000`, `--fg #f2f2f2`, `--muted #8b8b8b`, `--line`), Space Mono for labels/readouts, system sans for prose, greyscale; network vs physics distinguished by dashed line, not colour.
- JS physics must match Python `nozzle.py` to 1e-6 relative; JS network to Python `predict` to 1e-5 absolute.
- Plume is labelled on the page "semi-empirical (Prandtl–Meyer angle, Pack shock spacing), not a fluid simulation".
- Experiment results and README text unchanged; re-running `run.py` must reproduce the same metrics.
- Respect `prefers-reduced-motion` (no auto-rotate, no particle motion).

## Review Focus
1. Very low outside pressure (80 km, ~8 Pa): fully expanded Mach and jet diameter get huge; plume maths must stay finite and the drawing clamped. → Task 2 test `plume stays finite in near-vacuum`.
2. Separated case (ε=160–200 at sea level): plume must start at the separation point with a narrower jet, not at the exit. → Task 2 test `separated plume starts inside nozzle`.
3. `surrogate.json` stale vs the model in `run.py` (e.g. config changed but JSON not re-exported). → export happens inside `run.py`; Task 1 test checks export round-trips the exact predictions.
4. A malicious or accidental file in `interactive/` (symlink, `.html`, subfolder, huge file) must not be published. → Task 5 site tests.
5. Narrow phone width: layout stacks and the canvas keeps its aspect; no horizontal scroll. → Task 6 browser check at 375 px.

---

### Task 1: Export network + results for the browser

**Files:** Modify `EXP/surrogate.py`, `EXP/run.py`; Test `EXP/test_surrogate.py`, `EXP/test_run_smoke.py`

**Interfaces — Produces:**
- `Surrogate.to_json(reference_X: np.ndarray) -> dict` with keys `activation` (str), `layers` (list of `{"W": [[...]], "b": [...]}` in forward order, W shaped `[out][in]` as MLX stores it), `x_mean`, `x_std` (lists), `y_mean`, `y_std` (floats), `reference` (`{"X": [[log10eps, alt_km], ...], "pred": [...]}` from `predict(reference_X)`).
- `run.main(..., interactive_dir: Path = HERE / "interactive")` writes `interactive_dir/surrogate.json` (reference_X = 25 fixed points: log10 ε ∈ {log10 2, 1, 1.5, 2, log10 200} × alt ∈ {0, 20, 40, 60, 80}) and `interactive_dir/results.json` (the metrics dict without `run_id`, plus `config`).

- [ ] Step 1: failing tests — `test_to_json_round_trips_predictions`: train toy (steps=50), `d = m.to_json(X)`; recompute forward pass in numpy from `d` (standardise, Linear → act → Linear → act → Linear, unstandardise) and assert `np.allclose(that, m.predict(X), atol=1e-5)` and `np.allclose(d["reference"]["pred"], m.predict(X))`. Smoke test: `main(..., interactive_dir=tmp_path / "i")` → both JSON files exist, `results.json` has `rmse_in`.
- [ ] Step 2: run `uv run pytest EXP -q` → the two new tests fail.
- [ ] Step 3: implement; Step 4: tests pass, full suite green.
- [ ] Step 5: `uv run python EXP/run.py` → same metrics as before (rmse_in 0.0009, rmse_out 0.0297, 38%); commit (`results/`, `interactive/*.json`).

### Task 2: JS physics, plume and network modules

**Files:** Create `EXP/interactive/physics.js`, `EXP/interactive/plume.js`, `EXP/interactive/network.js`, `EXP/js_tests/physics.test.mjs`, `EXP/js_tests/plume.test.mjs`, `EXP/js_tests/network.test.mjs`, `EXP/test_js.py`

**Interfaces — Produces (all named exports):**
- `physics.js`: `GAMMA=1.2, PC=10e6, SEA_LEVEL=101325, SCALE_HEIGHT=8500`; `areaRatio(M,g)`, `pressureRatio(M,g)`, `machFromAreaRatio(ratio,g,supersonic=true)` (bisection, 100 iters, throws RangeError if ratio<1), `ambientPressure(hM)`, `exitPressureRatio(eps,g=GAMMA)`, `thrustCoefficient(eps,hM,g=GAMMA,pc=PC)`, `regime(eps,hM,g=GAMMA,pc=PC)` — same formulas/thresholds as `nozzle.py`; `nozzleProfile(eps, n=120) -> {x:[], area:[], mach:[], p:[]}` using the same profile as `run._charts` (converging `1+3(1-x)^2` on [0,1], diverging `1+(eps-1)((x-1)/2)^1.5` on (1,3]).
- `plume.js`: `prandtlMeyer(M,g)` (rad); `fullyExpandedMach(pcOverPa,g)` = √(2/(g−1)·((pc/pa)^((g−1)/g) − 1)); `separationPoint(eps,hM,g,pc) -> {x, area} | null` — first x in the diverging profile where p(x) < 0.4·pa; `plumeState(eps,hM,g=GAMMA,pc=PC) -> {regime, startX, startArea, Me, Mj, angle, Rstart, Rj, spacing, separated}` where start = separation point if separated else exit (x=3), `angle = ν(Mj) − ν(Me)` (Me at start area), radii in throat radii (`√area`), `Rj = √areaRatio(Mj)`, `spacing = (Math.PI/2.405)·√(Mj²−1)·2·Rj` (in throat radii); pa clamped to ≥ 1 Pa.
- `network.js`: `makeNetwork(json) -> {predict(log10eps, altKm): number}` (tanh/relu from `json.activation`).
- `test_js.py`: writes `tmp/reference.json` from Python (`nozzle` with the real solver: area/pressure ratios, Mach both branches, C_F and regime on a 5×5 ε×altitude grid, `nozzle_profile` mach at 5 x points) and runs `node --test EXP/js_tests` with `REF_PATH` env set; asserts exit code 0 and prints node output on failure. `pytest.skip` if `shutil.which("node")` is None.

- [ ] Step 1: failing tests —
  - physics: every reference value matches to 1e-6 relative (regimes exactly); `machFromAreaRatio(0.5)` throws RangeError.
  - plume: `prandtlMeyer(1)=0`, `prandtlMeyer(2,1.4) ≈ 0.4604` rad (26.38°); `fullyExpandedMach` with pc/pa from pe/pc of ε=16 equals Me(16) (ideal expansion ⇒ Mj = Me, angle ≈ 0); **plume stays finite in near-vacuum**: ε=16, 80 km → all numbers finite, angle > 0, Rj > Rstart; under-expanded angle > 0, over-expanded (ε=16, 0 km) angle < 0; **separated plume starts inside nozzle**: ε=200, 0 km → `separated` true, `startX < 3`, `Rstart < √200`; spacing for ε=2 at 0 km ≈ 1.306·√(Mj²−1)·2·Rj.
  - network: for each `reference.X[i]`, `predict` within 1e-5 of `reference.pred[i]` (reads `EXP/interactive/surrogate.json` directly).
- [ ] Step 2: `uv run pytest EXP/test_js.py -q` → fails (modules missing).
- [ ] Step 3: implement; Step 4: pass; commit.

### Task 3: Mesh + renderer maths and the 3D view

**Files:** Create `EXP/interactive/render3d.js`, `EXP/js_tests/render3d.test.mjs`

**Interfaces — Produces:**
- `revolve(xs, radii, segments=48) -> {vertices: [[x,y,z]], quads: [[i,j,k,l]]}` (axis = x).
- `rotate(v, yaw, pitch) -> [x,y,z]`; `project(v, cam) -> [sx, sy, depth]` (perspective, `cam = {dist, fov, cx, cy, scale}`).
- `quadNormal(a,b,c,d) -> unit [x,y,z]`; `shade(normal, light=[−0.4,0.6,0.7]) -> 0..1` (Lambert + 0.15 ambient, two-sided).
- `buildFrame(mesh, {yaw, pitch, cam, cutaway}) -> [{pts:[[sx,sy]x4], depth, shade, z}]` sorted far→near; `cutaway` drops quads whose centre has rotated-z toward the viewer (near half).
- `class NozzleView` (DOM; not unit-tested): draws shell quads (fill `rgb(v,v,v)` from shade, stroke `rgba(255,255,255,0.12)`), cutaway interior shaded by local Mach, plume particles from `plume.js` state (additive `lighter`, white/grey, speed ∝ Me, diamonds as bright knots at `startX + k·spacing`, amplitude decays `exp(−k/3)`), drag to rotate, slow auto-rotate unless reduced motion, DPR + ResizeObserver like `sphere.js`.
- [ ] Step 1: failing tests: revolve counts (`(n·segments)` verts, `(n−1)·segments` quads); outward normals (normal · radial direction > 0 for a cylinder); `rotate` preserves length; project centre → `(cx,cy)`; `buildFrame` depths non-increasing; cutaway drops ~half the quads and none remaining is on the near side.
- [ ] Step 2: run → fail. Step 3: implement. Step 4: pass. Commit.

### Task 4: Interactive charts

**Files:** Create `EXP/interactive/charts.js`, `EXP/js_tests/charts.test.mjs`

**Interfaces — Produces:**
- `linearScale(d0,d1,r0,r1)`, `logScale(d0,d1,r0,r1)` → functions with `.invert`; `niceTicks(min,max,count≈5)`.
- `lineChart(el, {series:[{name, xs, ys, dashed}], xLabel, yLabel, marker, onHover})` → `{update(opts)}` SVG with hover crosshair + mono readout, vertical marker at current altitude.
- `heatmap(el, {xs (eps, log), ys (alt km), values[row][col], label, box?, categorical?}, onPick)` → `{update, setMarker(eps, alt)}` canvas; hover tooltip; click → `onPick(eps, altKm)`.
- `bars(el, {groups, series})` SVG.
- [ ] Step 1: failing tests: scales map ends and invert; logScale(2,200,0,100)(20)=50; niceTicks(0,80) = [0,20,40,60,80].
- [ ] Step 2–4 as usual. Commit.

### Task 5: Site builder support for lab pages

**Files:** Modify `lab/site.py`, `lab/site_assets/style.css` (lab layout styles); Test `tests/test_site.py`

**Interfaces — Produces:** `Post.interactive: list[Path]` (whitelisted files; empty if no `interactive/lab.js`); `_lab_page(p: Post) -> str` (same header via `_page`, `<main class="lab">` with `<div class="lab-stage">` (canvas, controls, readouts) and `<article class="body lab-report">` report HTML, `<script type="module" src="lab.js">`, `<link rel="stylesheet" href="lab.css">` if present); post page gets `<a class="lab-link" href="lab.html">Open the interactive lab →</a>` when interactive.
- [ ] Step 1: failing tests (tmp experiments): lab.html written + linked when `interactive/lab.js` exists; not when absent; `.html`, `.svg`, subfolder, symlink in `interactive/` not copied; total > 1 MB → builder raises `ValueError`; lab page contains `type="module"` and the CSP meta unchanged.
- [ ] Step 2–4. Commit.

### Task 6: App wiring, theme, browser check

**Files:** Create `EXP/interactive/lab.js`, `EXP/interactive/lab.css`

- `lab.js`: fetch `surrogate.json` + `results.json`; build `NozzleView`, sliders (ε log slider 2–200 default 16; altitude 0–80 default 0), readouts (Me, pe vs pa in kPa, regime, C_F physics, C_F network, diff, "matters?" with the 0.02 rule), cutaway toggle, the five charts (synced to sliders; heatmap/regime clicks set sliders), "semi-empirical" note under the 3D view. Charts are inserted into the report in place of the matching `<img>`s (match by `src` filename), keeping the static image as fallback if JS fails.
- [ ] Step 1: `uv run lab site`; preview `larp-site`; check: console has no errors, CSP violations none, sliders update 3D + readouts + chart markers, heatmap click moves sliders, cutaway works, reduced-motion respected (emulate), 375 px width stacks with no horizontal scroll; screenshots.
- [ ] Step 2: full suite `uv run pytest -q` green; commit.

### Task 7: Review, deploy, verify live
- [ ] Whole-branch review (fresh reviewer), fix Critical/Important with failing tests first.
- [ ] Merge to master (user already approved build + deploy), `~/ai-lab/deploy.sh`, then check live `lab.html`: 200, CSP header present, JSON + JS served, no console errors.
