// Interactive lab for "Can a tiny neural net learn rocket nozzle physics?"
// Everything runs in your browser: the 1D physics, the semi-empirical plume, and the actual trained network.
import { NozzleView } from "./render3d.js";
import * as P from "./physics.js";
import { plumeState } from "./plume.js";
import { makeNetwork } from "./network.js";
import { bars, heatmap, lineChart, logScale } from "./charts.js";

const TOL = 0.02; // judge.py: off by more than this counts as a real miss
const REGIMES = ["under", "ideal", "over", "separated"];
const REGIME_TEXT = { under: "under-expanded", ideal: "ideal", over: "over-expanded", separated: "flow separation likely" };
const REGIME_SHADES = ["#3a3a3a", "#f2f2f2", "#8b8b8b", "#c4c4c4"];
const EPS_MIN = 2, EPS_MAX = 200, SLIDER = 1000;
const epsScale = logScale(EPS_MIN, EPS_MAX, 0, SLIDER);

const controls = document.getElementById("lab-controls");
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

function h(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k === "text" ? (n.textContent = v) : n.setAttribute(k, v);
  n.append(...kids);
  return n;
}

// Swap a static chart image in the write-up for a live chart (the image stays if anything fails).
function replaceImage(file, caption) {
  const img = document.querySelector(`.lab-report img[src$="${file}"]`);
  if (!img) return null;
  const fig = h("figure", { class: "lab-fig" });
  const host = h("div", { class: "lab-chart" });
  fig.append(host, h("figcaption", { text: caption }));
  (img.closest("p") ?? img).replaceWith(fig);
  return { host, fig };
}

async function main() {
  const [surrogate, results] = await Promise.all(
    ["surrogate.json", "results.json"].map((f) => fetch(f).then((r) => (r.ok ? r.json() : Promise.reject(new Error(f))))),
  );
  const net = makeNetwork(surrogate);
  const trainTop = results.config?.train_alt_km?.[1] ?? 40;
  const state = { eps: 16, alt: 0, cutaway: false };

  // ---------- controls ----------
  const epsInput = h("input", { type: "range", min: 0, max: SLIDER, step: 1, value: Math.round(epsScale(state.eps)), "aria-label": "nozzle size" });
  const altInput = h("input", { type: "range", min: 0, max: 80, step: 0.5, value: state.alt, "aria-label": "altitude in km" });
  const epsOut = h("output"), altOut = h("output");
  const cut = h("button", { type: "button", class: "lab-btn", "aria-pressed": "false", text: "Cutaway" });
  const presets = [["Sea-level nozzle", 16], ["Vacuum nozzle", 160]].map(([label, e]) => {
    const b = h("button", { type: "button", class: "lab-btn", text: `${label} ${e}×` });
    b.addEventListener("click", () => set({ eps: e }));
    return b;
  });
  const readout = {};
  const grid = h("dl", { class: "lab-readouts" });
  for (const [key, label] of [
    ["mach", "Exit speed"], ["pe", "Exit pressure"], ["pa", "Outside air"], ["regime", "Exhaust"],
    ["cf", "Thrust coeff. (physics)"], ["nn", "Thrust coeff. (network)"], ["err", "Network error"], ["plume", "Shock diamonds"],
  ]) {
    readout[key] = h("dd");
    grid.append(h("div", {}, h("dt", { text: label }), readout[key]));
  }
  controls.replaceChildren(
    h("div", { class: "lab-sliders" },
      h("label", {}, h("span", { text: "Nozzle size" }), epsInput, epsOut),
      h("label", {}, h("span", { text: "Altitude" }), altInput, altOut)),
    h("div", { class: "lab-buttons" }, ...presets, cut),
    grid,
    h("p", { class: "lab-note", text: "Illustrative engine (γ 1.2, 10 MPa), not a real one. Plume is semi-empirical: Prandtl–Meyer edge angle and Pack's shock-cell spacing, not a fluid simulation. Drag the model to rotate." }),
  );

  const view = new NozzleView(document.getElementById("lab-canvas"), { reducedMotion: reduced });

  // ---------- charts in the write-up ----------
  const altKm = Array.from({ length: 161 }, (_, i) => i / 2);
  const thrust = replaceImage("thrust_vs_altitude.png", "Live: thrust coefficient over the climb for the nozzle on the left. Solid = physics, dashed = the trained network. Shaded = altitudes the network never saw.");
  let thrustChart;
  const thrustSeries = () => [
    { name: "physics", short: "physics", xs: altKm, ys: altKm.map((a) => P.thrustCoefficient(state.eps, a * 1000)) },
    { name: "network", short: "network", xs: altKm, ys: altKm.map((a) => net.predict(Math.log10(state.eps), a)), dashed: true },
  ];
  if (thrust) thrustChart = lineChart(thrust.host, { series: thrustSeries(), xLabel: "altitude (km)", yLabel: "thrust coefficient", band: [trainTop, 80], marker: state.alt });

  const epsGrid = Array.from({ length: 48 }, (_, i) => EPS_MIN * (EPS_MAX / EPS_MIN) ** (i / 47));
  const altGrid = Array.from({ length: 48 }, (_, i) => (80 * i) / 47);
  const truth = altGrid.map((a) => epsGrid.map((e) => P.thrustCoefficient(e, a * 1000)));
  const pick = (e, a) => set({ eps: e, alt: Math.round(a * 2) / 2 });

  const errValues = truth.map((row, r) => row.map((t, k) => Math.abs(net.predict(Math.log10(epsGrid[k]), altGrid[r]) - t)));
  const errMax = Math.max(...errValues.flat());
  const err = replaceImage("error_heatmap.png", `Live: where the network goes wrong, |network − physics|. Black = spot on, white = off by ${errMax.toFixed(2)}. Hover for values, click to load that nozzle and altitude into the model.`);
  const errMap = err && heatmap(err.host, {
    xs: epsGrid, ys: altGrid, box: [0, trainTop],
    values: errValues,
    describe: (e, a, v) => `${e.toFixed(0)}× at ${a.toFixed(0)} km: off by ${v.toFixed(3)}${v > TOL ? " (matters)" : ""}`,
  }, pick);

  const reg = replaceImage("regime_map.png", "Live: how the exhaust meets the outside air. Shock diamonds appear in the under- and over-expanded bands; hatched = the flow likely peels off the wall. Click to load a case.");
  const regMap = reg && heatmap(reg.host, {
    xs: epsGrid, ys: altGrid,
    values: altGrid.map((a) => epsGrid.map((e) => P.regime(e, a * 1000))),
    categorical: { names: REGIMES, shades: REGIME_SHADES, hatch: "separated" },
    describe: (e, a, v) => `${e.toFixed(0)}× at ${a.toFixed(0)} km: ${REGIME_TEXT[v]}`,
  }, pick);
  if (reg) reg.fig.insertBefore(h("div", { class: "lab-legend" }, ...REGIMES.map((r, i) =>
    h("span", {}, h("i", { class: `sw sw${i}` }), REGIME_TEXT[r]))), reg.fig.querySelector("figcaption"));

  const prof = replaceImage("nozzle_profile.png", "Live: inside the nozzle on the left. Top: gas speed (it passes Mach 1 exactly at the throat). Bottom: wall pressure vs the outside air; where it drops below 0.4 × outside, the flow likely separates.");
  let machChart, presChart;
  if (prof) {
    const a = h("div", { class: "lab-chart" }), b = h("div", { class: "lab-chart" });
    prof.host.replaceWith(a, b);
    const np = P.nozzleProfile(state.eps);
    machChart = lineChart(a, { series: [{ name: "Mach", xs: np.x, ys: np.mach }], xLabel: "position (chamber 0, throat 1, exit 3)", yLabel: "Mach", marker: 1 });
    presChart = lineChart(b, { series: [], xLabel: "position (chamber 0, throat 1, exit 3)", yLabel: "pressure", yLog: true,
      yFmt: (v) => (v >= 1e6 ? `${v / 1e6} MPa` : v >= 1e3 ? `${v / 1e3} kPa` : `${v} Pa`) });
  }
  const profileSeries = () => {
    const np = P.nozzleProfile(state.eps);
    const pa = P.ambientPressure(state.alt * 1000);
    return {
      mach: [{ name: "Mach", xs: np.x, ys: np.mach }],
      pres: [
        { name: "wall pressure", short: "wall", xs: np.x, ys: np.p.map((v) => v * P.PC) },
        { name: "outside air", short: "outside", xs: [0, 3], ys: [pa, pa], muted: true },
        { name: "0.4 × outside", short: "0.4×", xs: [0, 3], ys: [0.4 * pa, 0.4 * pa], muted: true, dashed: true },
      ],
    };
  };

  const rb = replaceImage("matters_by_regime.png", "Share of test cases where the network's error matters (> 0.02), by exhaust regime. n/a = no test cases of that kind at those altitudes.");
  if (rb) bars(rb.host, {
    groups: REGIMES.map((r) => REGIME_TEXT[r]),
    series: [
      { name: `0–${trainTop} km (seen)`, values: REGIMES.map((r) => results.matters_by_regime_in?.[r]) },
      { name: `${trainTop}–80 km (never seen)`, values: REGIMES.map((r) => results.matters_by_regime_out?.[r]) },
    ],
    yLabel: "share that matters",
  });

  // ---------- state ----------
  let lastEps = null;
  function set(patch) {
    Object.assign(state, patch);
    state.eps = Math.min(EPS_MAX, Math.max(EPS_MIN, state.eps));
    epsInput.value = Math.round(epsScale(state.eps));
    altInput.value = state.alt;
    epsOut.textContent = `${state.eps.toFixed(state.eps < 10 ? 1 : 0)}×`;
    altOut.textContent = `${state.alt.toFixed(1)} km`;
    view.setState({ eps: state.eps, altitudeM: state.alt * 1000, cutaway: state.cutaway });

    const st = plumeState(state.eps, state.alt * 1000);
    const pe = P.exitPressureRatio(state.eps) * P.PC, pa = P.ambientPressure(state.alt * 1000);
    const cf = P.thrustCoefficient(state.eps, state.alt * 1000);
    const nn = net.predict(Math.log10(state.eps), state.alt);
    const kpa = (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(2)} MPa` : v >= 1000 ? `${(v / 1000).toFixed(1)} kPa` : `${v.toFixed(v < 10 ? 2 : 0)} Pa`);
    readout.mach.textContent = `Mach ${P.machFromAreaRatio(state.eps, P.GAMMA).toFixed(2)}`;
    readout.pe.textContent = kpa(pe);
    readout.pa.textContent = kpa(pa);
    readout.regime.textContent = REGIME_TEXT[st.regime];
    readout.cf.textContent = cf.toFixed(3);
    readout.nn.textContent = nn.toFixed(3);
    readout.err.textContent = `${nn - cf >= 0 ? "+" : "−"}${Math.abs(nn - cf).toFixed(3)} ${Math.abs(nn - cf) > TOL ? "· matters" : "· fine"}`;
    readout.err.className = Math.abs(nn - cf) > TOL ? "bad" : "";
    const apart = st.spacing / Math.sqrt(state.eps);
    readout.plume.textContent = apart > 60 ? "none: air too thin" : `every ${apart.toFixed(1)} exit radii`;
    if (state.alt > trainTop) readout.nn.textContent += " (never trained up here)";

    if (thrustChart) state.eps !== lastEps ? thrustChart.update({ series: thrustSeries(), marker: state.alt }) : thrustChart.update({ marker: state.alt });
    errMap?.setMarker(state.eps, state.alt);
    regMap?.setMarker(state.eps, state.alt);
    if (machChart) {
      const s = profileSeries();
      if (state.eps !== lastEps) machChart.update({ series: s.mach });
      presChart.update({ series: s.pres, marker: st.separated ? st.startX : undefined });
    }
    lastEps = state.eps;
  }

  epsInput.addEventListener("input", () => set({ eps: epsScale.invert(+epsInput.value) }));
  altInput.addEventListener("input", () => set({ alt: +altInput.value }));
  cut.addEventListener("click", () => {
    cut.setAttribute("aria-pressed", String(!state.cutaway));
    set({ cutaway: !state.cutaway });
  });
  set({});
}

main().catch((e) => {
  controls.replaceChildren(h("p", { class: "lab-loading", text: "The interactive model couldn't load here. The write-up and static charts are still below." }));
  console.error(e);
});
