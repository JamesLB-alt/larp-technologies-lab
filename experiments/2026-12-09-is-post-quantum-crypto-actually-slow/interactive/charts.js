// Small hand-written interactive charts in the site's theme (greys, mono labels). No libraries.
// The scales and tick helpers are copied from the rocket experiment's charts.js.
const SVG = "http://www.w3.org/2000/svg";
const W = 640;

export function linearScale(d0, d1, r0, r1) {
  const f = (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);
  f.invert = (p) => d0 + ((p - r0) / (r1 - r0)) * (d1 - d0);
  return f;
}

export function logScale(d0, d1, r0, r1) {
  const l0 = Math.log10(d0), l1 = Math.log10(d1);
  const f = (v) => r0 + ((Math.log10(v) - l0) / (l1 - l0)) * (r1 - r0);
  f.invert = (p) => 10 ** (l0 + ((p - r0) / (r1 - r0)) * (l1 - l0));
  return f;
}

export function niceTicks(min, max, count = 5) {
  const raw = (max - min) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw * 0.999);
  const out = [];
  for (let v = Math.ceil(min / step - 1e-9) * step; v <= max + step * 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

export function logTicks(min, max) {
  const out = [];
  for (let p = Math.floor(Math.log10(min)); p <= Math.ceil(Math.log10(max)); p++)
    for (const m of [1, 2, 5]) {
      const v = m * 10 ** p;
      if (v >= min * 0.999 && v <= max * 1.001) out.push(v);
    }
  return out;
}

const el = (name, attrs = {}, parent) => {
  const n = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
};
const us = (v) => (v >= 100 ? `${v.toFixed(0)} µs` : `${v.toFixed(1)} µs`);
const bytes = (v) => `${Math.round(v).toLocaleString("en-US")} B`;

// Pointer position in the SVG's own coordinates (it scales with the page).
function svgPoint(svg, e, vw, vh) {
  const r = svg.getBoundingClientRect();
  return [((e.clientX - r.left) / r.width) * vw, ((e.clientY - r.top) / r.height) * vh];
}

// Microseconds per operation as horizontal log bars with min-max whiskers. highlight(labels) marks the picked algorithms.
export function speedChart(host, { rows }) {
  const ROW = 15, M = { l: 168, r: 70, t: 12, b: 38 };
  const H = M.t + rows.length * ROW + M.b;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": "Microseconds per operation" });
  host.replaceChildren(svg);
  const lo = Math.min(...rows.map((r) => r.min_us)), hi = Math.max(...rows.map((r) => r.max_us));
  const x = logScale(lo * 0.8, hi * 1.25, M.l, W - M.r);
  for (const v of logTicks(lo * 0.8, hi * 1.25)) {
    el("line", { x1: x(v), x2: x(v), y1: M.t, y2: H - M.b, class: "grid" }, svg);
    el("text", { x: x(v), y: H - M.b + 16, "text-anchor": "middle" }, svg).textContent = String(v);
  }
  el("text", { x: (M.l + W - M.r) / 2, y: H - 6, "text-anchor": "middle", class: "axis-label" }, svg).textContent =
    "microseconds per operation (log scale, lower is faster)";
  const bars = rows.map((r, i) => {
    const y = M.t + i * ROW;
    el("text", { x: M.l - 8, y: y + ROW * 0.72, "text-anchor": "end", class: "tick" }, svg).textContent = `${r.label} · ${r.op}`;
    const bar = el("rect", { x: M.l, y: y + 2, width: Math.max(x(r.median_us) - M.l, 1), height: ROW - 4,
      class: `bar ${r.pq ? "pq" : "classical"}`, "data-label": r.label }, svg);
    el("line", { x1: x(r.min_us), x2: x(r.max_us), y1: y + ROW / 2, y2: y + ROW / 2, class: "whisker" }, svg);
    return bar;
  });
  const readout = el("text", { x: W - M.r + 4, y: M.t + 10, class: "readout", visibility: "hidden" }, svg);
  svg.addEventListener("pointermove", (e) => {
    const [, py] = svgPoint(svg, e, W, H);
    const i = Math.floor((py - M.t) / ROW);
    if (i < 0 || i >= rows.length) return readout.setAttribute("visibility", "hidden");
    const r = rows[i];
    // beside the whisker when there's room, otherwise inside the bar's start
    const room = x(r.max_us) + 6 < W - 200;
    readout.setAttribute("x", room ? x(r.max_us) + 6 : M.l + 4);
    readout.setAttribute("y", M.t + i * ROW + ROW * 0.72);
    readout.textContent = `${r.label} · ${r.op}: ${us(r.median_us)} (${us(r.min_us)}–${us(r.max_us)})`;
    readout.setAttribute("visibility", "visible");
  });
  svg.addEventListener("pointerleave", () => readout.setAttribute("visibility", "hidden"));
  return {
    highlight(labels) {
      const pick = new Set(labels);
      bars.forEach((b, i) => {
        const base = `bar ${rows[i].pq ? "pq" : "classical"}`;
        b.setAttribute("class", pick.has(rows[i].label) ? `${base} hot` : base);
      });
    },
  };
}

// Crypto bytes per handshake: the three presets plus "your pick", against the first-flight budget.
export function bytesChart(host, { rows, budget }) {
  const H = 300, M = { l: 70, r: 18, t: 22, b: 44 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": "Crypto bytes per handshake" });
  host.replaceChildren(svg);
  const g = el("g", {}, svg);
  const readout = el("text", { x: M.l + 8, y: M.t - 6, class: "readout", visibility: "hidden" }, svg);
  let all = rows, y = null, bw = 0;

  function draw() {
    g.replaceChildren();
    const top = Math.max(budget, ...all.map((r) => r.bytes)) * 1.15;
    y = linearScale(0, top, H - M.b, M.t);
    api.y = y;
    for (const v of niceTicks(0, top, 5)) {
      el("line", { x1: M.l, x2: W - M.r, y1: y(v), y2: y(v), class: "grid" }, g);
      el("text", { x: M.l - 8, y: y(v) + 4, "text-anchor": "end" }, g).textContent = v.toLocaleString("en-US");
    }
    const gw = (W - M.l - M.r) / all.length;
    bw = gw * 0.56;
    all.forEach((r, i) => {
      const bx = M.l + gw * i + (gw - bw) / 2;
      el("rect", { x: bx, width: bw, y: y(r.bytes), height: Math.max(y(0) - y(r.bytes), 0.5),
        class: `bar ${r.name === "your pick" ? "pick" : r.name === "classical" ? "classical" : "pq"}` }, g);
      el("text", { x: bx + bw / 2, y: y(r.bytes) - 6, "text-anchor": "middle", class: "val" }, g).textContent = bytes(r.bytes);
      el("text", { x: bx + bw / 2, y: H - M.b + 18, "text-anchor": "middle", class: "tick" }, g).textContent = r.name;
    });
    el("line", { x1: M.l, x2: W - M.r, y1: y(budget), y2: y(budget), class: "budget" }, g);
    el("text", { x: M.l + 8, y: y(budget) - 6, "text-anchor": "start", class: "legend" }, g).textContent =
      `first flight ${bytes(budget)}: over it = an extra round trip`;
    el("text", { x: 14, y: (M.t + H - M.b) / 2, transform: `rotate(-90 14 ${(M.t + H - M.b) / 2})`, "text-anchor": "middle",
      class: "axis-label" }, g).textContent = "crypto bytes (model)";
  }

  svg.addEventListener("pointermove", (e) => {
    const [px] = svgPoint(svg, e, W, H);
    const i = Math.floor((px - M.l) / ((W - M.l - M.r) / all.length));
    if (i < 0 || i >= all.length) return readout.setAttribute("visibility", "hidden");
    const r = all[i];
    readout.textContent = `${r.name}: ${bytes(r.bytes)} · ${r.bytes > budget ? "over" : "under"} the first-flight budget`;
    readout.setAttribute("visibility", "visible");
  });
  svg.addEventListener("pointerleave", () => readout.setAttribute("visibility", "hidden"));

  const api = {
    y: null,
    update(custom) {
      all = custom ? [...rows, custom] : rows;
      draw();
    },
  };
  draw();
  return api;
}
