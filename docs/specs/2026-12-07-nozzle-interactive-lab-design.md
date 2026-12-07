# Interactive lab page for the nozzle experiment — Design

## Intent
The user wants the nozzle experiment shown as an interactive page: a 3D nozzle you can play with
next to the lab report, with interactive graphs, all matching the LARP Technologies Lab site theme,
then deployed. They asked to also attempt the parts first left out: real 3D shading and realistic
plume physics ("if you can, if not it's all chill").

## Goals
- New page `posts/<slug>/lab.html`, linked from the normal post ("Open the interactive lab →").
  Normal post unchanged otherwise.
- Layout: left, sticky **3D view + controls**; right, scrolling **lab report** (same README content)
  with interactive charts. Phones: 3D on top, report below.
- **3D nozzle:** hand-written renderer on `<canvas>`, a surface of revolution (converging section,
  throat, bell) with flat Lambert shading in greyscale plus a faint white wireframe, painter's-sorted.
  Drag to rotate, slow auto-rotate, respects `prefers-reduced-motion`. **Cutaway** toggle opens the
  near half so the inside flow is visible, shaded by local Mach number.
- **Plume (semi-empirical physics, labelled as such, not CFD):**
  - Fully expanded jet Mach M_j from p_c/p_a; jet diameter D_j from mass flow (isentropic area ratio at M_j).
  - Initial plume edge angle from Prandtl–Meyer: θ = ν(M_j) − ν(M_e) (flares out when under-expanded,
    pinches in when over-expanded).
  - Shock-diamond spacing from the vortex-sheet / Pack result: L = (π / 2.405)·√(M_j² − 1)·D_j ≈ 1.306·β·D_j;
    diamonds fade with distance.
  - Flow separation: the point inside the nozzle where 1D wall pressure falls below 0.4·p_a
    (same Summerfield rule as the experiment). The plume leaves the wall there, narrower than the exit.
  - Drawn as additive grey/white particles moving at a speed scaled to exit velocity, diamonds as bright knots.
- **Controls:** nozzle size (2–200×, log slider), altitude (0–80 km). Readouts: exit Mach, exit vs
  outside pressure, regime, C_F from physics, C_F from the network, difference, "matters?".
- **The trained network runs in the browser:** `run.py` exports weights + normalisation to
  `interactive/surrogate.json`; JS does the forward pass. Must match Python `predict` to 1e-5.
- **Physics in JS** mirrors `nozzle.py`; must match Python to 1e-6 on reference cases exported from Python.
- **Interactive charts** (hand-written SVG/canvas, site theme), all synced to the sliders:
  thrust vs altitude (physics + network, current nozzle, hover readout, altitude marker);
  error heatmap and regime map (hover values, click a cell to jump the 3D view there);
  Mach + pressure along the nozzle (current size, separation point marked); matters-by-regime bars.

## Theme
Site's own `style.css` variables and fonts: black background, `--fg` #f2f2f2, `--muted`, `--line`,
Space Mono for labels/readouts, system sans for prose. Greyscale everywhere; one accent allowed only
where meaning needs it (network vs physics line), chosen from the greys plus a dashed style rather than
colour where possible. Reuses the site header/nav.

## Approaches
- **Hand-written canvas 2D renderer + semi-empirical plume (CHOSEN).** Zero dependencies, CSP stays
  `script-src 'self'`, matches the homepage sphere technique. Flat shading of ~2k quads is fast.
- Raw WebGL with our own shaders: smoother lighting, but much harder to test and debug for little visual
  gain in greyscale. Dropped.
- three.js / a chart library: new third-party code on the site, against the lab's safety rule. Dropped.
- Real plume CFD / method of characteristics with shock fitting: weeks, and still approximate. Dropped;
  the plume says "semi-empirical, not a simulation" on the page.

## Site builder change (general, small)
If an experiment has an `interactive/` folder containing `lab.js`, `lab build` also writes
`posts/<slug>/lab.html` (header + split layout + report HTML) and copies only `.js`, `.json`, `.css`
files from `interactive/` (no symlinks, no subfolders, ≤ 1 MB total), and the post gets the link.
CSP unchanged. ES modules (`<script type="module">`), `fetch` of same-origin JSON only.

## Testing
- JS unit tests with Node's built-in `node --test` (no npm packages), in `js_tests/` (not published):
  physics vs Python reference JSON, network forward pass vs Python predictions, plume formulas
  (spacing, angle sign by regime, separation point), renderer maths (projection, depth sort, normals).
- `uv run pytest` runs the node tests via subprocess (skipped with a message if node is missing),
  plus site-builder tests for the new page, the whitelist and the size cap.
- Browser check of the built page in the local preview (console clean, sliders, clicks, mobile width).

## Non-goals / anti-goals
- No new Python or JS dependencies, no CDN, no analytics, no data sent anywhere.
- No claim of realism beyond what the formulas give; the plume is a picture of the physics, not CFD.
- No changes to the experiment's results or write-up text.

## Deploy
The user asked for it to be deployed once it matches the theme: run `~/ai-lab/deploy.sh` after
the browser check, then verify the live page and its headers.

## Left to the builder
Mesh resolution, particle counts, light direction, exact chart sizes, slider step, colours within the greys.
