# PQC Interactive 3D Lab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An interactive `lab.html` for experiment #2: a 3D handshake in which byte-sized slabs fill (and overflow) a 14,600-byte first-flight box, with presets, a build-your-own picker, an RTT slider, readouts and two live charts, all driven by run `0e2e750c`'s real numbers.

**Architecture:** Everything lives in the experiment's `interactive/` folder, which the existing site builder already publishes as `posts/<slug>/lab.html` (no site change). Pure ES modules: `model.js` (handshake maths mirroring `handshake.py` + `judge.py`), `layout.js` (slab stacking, flight splits, animation phases), `render3d.js` (projection, shading, box geometry, the `HandshakeView` canvas class), `charts.js` (SVG charts), `lab.js` (wiring). Python exports `interactive/results.json`; Node tests check the JS against Python reference numbers.

**Tech Stack:** Vanilla JS ES modules, Canvas 2D, SVG; `node --test` (Node 22, no packages) run from pytest; Python 3.12 via uv.

**Spec:** `docs/specs/2026-12-09-pqc-interactive-lab-design.md`

## Global Constraints
- No new dependencies, no CDN, no analytics, no network calls except same-origin `fetch("results.json")`. CSP stays `script-src 'self'`.
- Every number on the page comes from `results.json` (exported from the committed `results/metrics.json`) or the user's rule (`judge.CPU_LIMIT_US = 1000.0`, `judge.BYTES_LIMIT = 1000`). Don't re-run the benchmark.
- Site theme: reuse the rocket's `lab.css` conventions (Space Mono labels, `--fg/--muted/--line`, greys only, `.lab-btn`, `.lab-sliders`, `.lab-readouts`, `.chart`). Classical = light grey `#d9d9d9`; post-quantum = mid grey `#7a7a7a` with a diagonal hatch; budget box = dashed `--fg` edges.
- Picker options: key exchange `X25519, ML-KEM-512, ML-KEM-768, ML-KEM-1024, X25519MLKEM768`; signatures `Ed25519, ECDSA P-256, RSA-2048, ML-DSA-44, ML-DSA-65, ML-DSA-87`. ECDH P-256 excluded.
- Presets = `handshake.SETUPS` exactly. Budget `14600`. Slow start: flight *k* carries `budget · 2^(k-1)` bytes.
- Box counts both key shares (as the write-up does); page note: "Crypto bytes only, as in the write-up's model. Real TLS adds framing and certificate fields; it budgets only the server's reply, which changes none of the three presets' verdicts."
- `prefers-reduced-motion`: no auto-rotate; handshake shown in its end state with no fly-in.
- JS file names must not collide with what the rocket test helper expects; Python test file is `test_pqc_js.py` (unique basename).
- EXP = `experiments/2026-12-09-is-post-quantum-crypto-actually-slow`.

## Review Focus
1. Custom pair spanning 3+ flights (e.g. a smaller budget): slabs must split at each flight boundary with no bytes lost or doubled. → Task 3 `split conserves bytes across three flights`.
2. A picker option whose ops are missing in `results.json`: must be impossible (export check) rather than a NaN readout. → Task 1 `test_pqc_export_has_every_picker_op`, Task 2 `every picker option has its ops`.
3. `results.json` fails to load: controls show a short error, the write-up and static charts stay. → Task 6 `lab.js` catch + browser check by blocking the file.
4. Reduced motion: end state, no animation frames requested. → Task 3 `reduced motion jumps to the end`, Task 6 browser check.
5. Phone width (375 px): stage on top, controls wrap, no horizontal scroll, tap shows slab info. → Task 6 browser check.

---

### Task 1: Python: per-pair cost + browser export

**Files:** Modify `EXP/handshake.py`, `EXP/run.py`; Create `EXP/interactive/results.json` (generated), `EXP/test_pqc_export.py`.

**Interfaces — Produces:**
- `handshake.pair_cost(kem: str, sig: str, speeds: dict, sizes: dict) -> dict` (same keys as `setup_cost`); `setup_cost` becomes `pair_cost(*SETUPS[name], ...)`.
- `run.export_for_browser(metrics: dict, out_dir: Path) -> Path`: writes `out_dir/results.json` with keys `speeds`, `sizes` (only picker algorithms + presets' algorithms), `setups` (name → `{kem, sig, bytes, microseconds, extra_round_trips}`), `budget`, `matters: {cpu_limit_us, bytes_limit}`, `kems`, `sigs` (picker lists, in the order above), `openssl_version`, `cpu`, `macos`. No `run_id`.
- `main()` calls `export_for_browser` after writing `metrics.json` (into `HERE/"interactive"`, overridable via `interactive_dir` param).

- [ ] **Step 1: Failing tests** in `test_pqc_export.py`:
  - `test_pqc_pair_cost_matches_setup_cost`: for each preset, `pair_cost(*SETUPS[n], speeds, sizes) == setup_cost(n, speeds, sizes)` using the toy speeds/sizes from `test_pqc_handshake.py`.
  - `test_pqc_export_matches_metrics`: export from the committed `results/metrics.json` into `tmp_path`; every preset's `bytes`/`microseconds`/`extra_round_trips` equals `metrics["setups"]`; `budget == 14600`; `matters == {"cpu_limit_us": 1000.0, "bytes_limit": 1000}`; `"run_id" not in` the JSON.
  - `test_pqc_export_has_every_picker_op`: every `kems` entry has `keygen, encaps, decaps` in `speeds` and `public_key, ciphertext` in `sizes`; every `sigs` entry has `sign, verify` / `public_key, signature`; `"ECDH P-256" not in kems`.
  - `test_pqc_committed_export_is_current`: `EXP/interactive/results.json` equals a fresh export of `results/metrics.json` (guards drift).
  - Smoke test addition: `main(..., interactive_dir=tmp_path / "i")` writes `i/results.json`.
- [ ] **Step 2: Run** `uv run pytest -q EXP/test_pqc_export.py`: expect FAIL (import errors).
- [ ] **Step 3: Implement**; generate the committed file once: `uv run python -c "…export_for_browser(json.load(open('EXP/results/metrics.json')), Path('EXP/interactive'))"`.
- [ ] **Step 4: Run** the file + whole suite: expect PASS.
- [ ] **Step 5: Commit** `"PQC lab: per-pair cost + browser export"`.

### Task 2: JS handshake model + Node test harness

**Files:** Create `EXP/package.json` (copy rocket's), `EXP/interactive/model.js`, `EXP/js_tests/ref.mjs`, `EXP/js_tests/model.test.mjs`, `EXP/test_pqc_js.py`.

**Interfaces — Produces (`model.js`):**
- `pieces(kem, sig, data) -> [{id, name, bytes, from: "client"|"server", pq: bool}]` in send order: client key share; server key share; leaf cert key; leaf cert signature; intermediate cert key; intermediate cert signature; handshake signature. For `X25519MLKEM768` each key share is two pieces (X25519 part `pq:false`, ML-KEM-768 part `pq:true`) using the component sizes; `pq` = name contains `ML-`.
- `handshakeBytes(kem, sig, data) -> int` (= sum of `pieces` bytes; equals Python `handshake_bytes`).
- `extraRoundTrips(total, budget) -> int` (mirrors Python).
- `cpuMicros(kem, sig, data) -> number` (keygen+encaps+decaps + sign + 3·verify medians).
- `cost(kem, sig, data) -> {bytes, microseconds, extraRoundTrips, extraBytes, extraMicroseconds, matters}` (extras vs the `classical` preset); `matters(us, b, data.matters)` = `us > cpu_limit_us || b > bytes_limit`.
- `waitingMs(extraRoundTrips, rttMs) -> number` = `(1 + extraRoundTrips) * rttMs`.

`test_pqc_js.py` (pattern: rocket `test_js.py`): builds a reference JSON from Python — for every (kem, sig) in picker × picker: `pair_cost` and `handshake_bytes`; `extra_round_trips` at 0, 14600, 14601, 43800, 43801; `judge.matters` at the four edge cases from `test_pqc_judge_todo.py` — writes it to `tmp_path`, runs `node --test js_tests/*.test.mjs` with `REF_PATH`, asserts exit 0. Skips if node missing. `ref.mjs` loads `REF` and `../interactive/results.json` as `DATA`.

- [ ] **Step 1: Failing tests** (`model.test.mjs`): every picker pair matches Python bytes exactly and CPU within 1e-9 relative; presets' `cost` equals `DATA.setups`; round-trip edges; matters edges; hybrid key shares are two pieces with the right sizes and `pq` flags; `pieces` sums to `handshakeBytes`; `waitingMs(1, 50) === 100`; every picker option has its ops.
- [ ] **Step 2: Run** `uv run pytest -q EXP/test_pqc_js.py`: expect FAIL (module missing).
- [ ] **Step 3: Implement** `model.js`.
- [ ] **Step 4: Run**: expect PASS. **Step 5: Commit** `"PQC lab: JS handshake model checked against Python"`.

### Task 3: Slab layout + animation phases

**Files:** Create `EXP/interactive/layout.js`, `EXP/js_tests/layout.test.mjs`.

**Interfaces — Produces:**
- `stack(pieces, budget) -> {segments: [{id, name, pq, from, bytes, y0, y1, flight}], flights: int}`. Bytes are stacked bottom-up in send order (`y` in bytes). Flight *k* covers `[budget·(2^(k-1)−1), budget·(2^k−1))`; a piece crossing a boundary is split into segments (same `id`, consecutive `flight`). `flights` = highest flight used (≥ 1).
- `phases(flights) -> [{name, start, end}]` in seconds: `client` (0–1), then per flight *k*: if k>1 an `ack k` (0.6 s) then `flight k` (1 s). Server flight 1 starts at 1.0.
- `progress(segment, t, phaseList, reduced) -> 0..1`: 0 before its phase, eased 0→1 during, 1 after; `reduced` → always 1.

- [ ] **Step 1: Failing tests:** stacking heights add up to the total; `y1` of one segment = `y0` of the next; toy budget 100 with pieces 30/90/200 → flights 3, piece 2 split at 100, piece 3 split at 300, segment byte sums equal piece bytes (`split conserves bytes across three flights`); total exactly 14600 → 1 flight, 14601 → 2; `phases(2)` names `["client","flight 1","ack 2","flight 2"]` with contiguous times; `reduced motion jumps to the end` (`progress(..., 0, ..., true) === 1`).
- [ ] **Step 2–4:** run `uv run pytest -q EXP/test_pqc_js.py` → FAIL, implement, → PASS.
- [ ] **Step 5: Commit** `"PQC lab: slab stacking across flights + animation phases"`.

### Task 4: 3D renderer

**Files:** Create `EXP/interactive/render3d.js`, `EXP/js_tests/render3d.test.mjs`.

**Interfaces — Produces:**
- Copied from the rocket (same behaviour, with a header comment saying so): `rotate`, `project`, `quadNormal`, `shade`.
- `box(min: [x,y,z], max: [x,y,z]) -> {vertices (8), quads (6, outward normals)}`.
- `sceneQuads(objects, {yaw, pitch, cam}) -> [{pts, depth, light, object}]` painter's-sorted far→near, back faces culled.
- `class HandshakeView(canvas, {reducedMotion})`: `setScene({segments, flights, budget, zoom, kemName, sigName})`, `replay()`, `onHover(cb)` (cb gets the segment under the pointer or null). Draws: laptop (left), server tower (right), dashed see-through first-flight box beside the server (height = budget × units-per-byte), slabs flying client→server or server-side per `layout.progress`, an ack chip flying back, labels in Space Mono. Zoom 10×: units-per-byte ×10, the box top drawn broken (zig-zag) with "14,600 B" kept. Drag rotates; auto-rotate unless reduced; `ResizeObserver` + `devicePixelRatio`.

- [ ] **Step 1: Failing tests:** `box` has 8 vertices, 6 quads, every normal points away from the centre; `sceneQuads` culls back faces (a unit box at yaw 0.3, pitch 0.2 yields exactly 3 visible faces) and sorts by depth descending; rotate/project match the rocket's test values (copy those assertions).
- [ ] **Step 2–4:** FAIL → implement → PASS. (`HandshakeView` itself is checked in the browser, Task 6.)
- [ ] **Step 5: Commit** `"PQC lab: 3D renderer and handshake view"`.

### Task 5: Live charts

**Files:** Create `EXP/interactive/charts.js`, `EXP/js_tests/fakedom.mjs` (copy rocket's), `EXP/js_tests/charts.test.mjs`.

**Interfaces — Produces:**
- Copied scales: `linearScale`, `logScale`, `niceTicks`, `logTicks`.
- `speedChart(host, {rows: [{label, op, median_us, min_us, max_us, pq}]}) -> {highlight(labels: string[])}`: horizontal log bars, min–max whiskers, hover readout; `highlight` brightens rows of the picked algorithms.
- `bytesChart(host, {rows: [{name, bytes}], budget}) -> {update(customRow)}`: bars for the three presets plus "your pick", dashed budget line, hover readout.
- One `pointerleave` listener per chart for its lifetime (the rocket lesson).

- [ ] **Step 1: Failing tests** with fakedom: speedChart renders one bar per row and whiskers; `highlight` marks exactly the matching rows; bytesChart has 4 bars after `update`, budget line `y` equals the scale of 14600; 50 `update`s keep listeners ≤ 1 per event type.
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** `"PQC lab: live speed and handshake charts"`.

### Task 6: Wire it up, style, build, browser check

**Files:** Create `EXP/interactive/lab.js`, `EXP/interactive/lab.css`; Modify `tests/test_site.py` only if a new assertion is needed (expected: none; existing whitelist tests cover it).

`lab.js`: fetch `results.json` (on failure: replace the loading text with "Couldn't load the lab data; the write-up still has every number." and stop). Controls: preset buttons (`aria-pressed`), two `<select>`s (key exchange, signature) that switch to "custom" when changed, RTT slider 10–300 ms (default 50), zoom toggle 1×/10×, Replay. Readouts (`dl.lab-readouts`): Crypto bytes, Extra bytes, Extra round trips, CPU / handshake, Extra CPU, Waiting (`waitingMs`), Matters? (with the rule text), and a compact piece list (name · bytes). The model note (Global Constraints) under the readouts. Replace `results/speed.png` and `results/handshake.png` in the report with the live charts (rocket's `replaceImage` pattern); `sizes.png` stays.

- [ ] **Step 1:** Implement `lab.js` and `lab.css`.
- [ ] **Step 2: Build** `uv run lab site`; expect `site/posts/<slug>/lab.html` and only whitelisted files copied (`ls`), and the post shows "Open the interactive lab →".
- [ ] **Step 3: Browser check** (preview `larp-site`, port 8795): console clean; each preset gives the readouts in `results.json`'s `setups` (classical 404 B / 0 extra trips; post-quantum 16,167 B / 1); custom `X25519MLKEM768 + ML-DSA-44` shows its own numbers; replay animates and the post-quantum overflow flies after an ack; hover a slab → name + bytes; zoom toggles; RTT slider changes Waiting; charts hover and highlight; reduced-motion emulation → no animation; 375 px width → no horizontal scroll; block `results.json` → the error text shows. Screenshot for the user.
- [ ] **Step 4: Run** `uv run pytest -q`: all pass.
- [ ] **Step 5: Commit** `"PQC lab: interactive page wiring and styles"`.

**Done =** suite green, lab page verified in the browser, branch ready for a PR. Merge and deploy only when the user says so.
