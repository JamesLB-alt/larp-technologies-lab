// Small hand-written interactive charts in the site's theme (greys, mono labels). No libraries.
const SVG = "http://www.w3.org/2000/svg";
const W = 640, H = 300, M = { l: 58, r: 18, t: 18, b: 44 };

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

export function nearestIndex(xs, x) {
  let best = 0;
  for (let i = 1; i < xs.length; i++) if (Math.abs(xs[i] - x) < Math.abs(xs[best] - x)) best = i;
  return best;
}

const el = (name, attrs = {}, parent) => {
  const n = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
};
const fmt = (v, d = 3) => (Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(d));

function axes(svg, x, y, xt, yt, xLabel, yLabel, xFmt = (v) => v, yFmt = (v) => fmt(v, 2)) {
  const g = el("g", { class: "axis" }, svg);
  for (const v of yt) {
    el("line", { x1: M.l, x2: W - M.r, y1: y(v), y2: y(v), class: "grid" }, g);
    el("text", { x: M.l - 8, y: y(v) + 4, "text-anchor": "end" }, g).textContent = yFmt(v);
  }
  for (const v of xt) el("text", { x: x(v), y: H - M.b + 18, "text-anchor": "middle" }, g).textContent = xFmt(v);
  el("text", { x: (M.l + W - M.r) / 2, y: H - 6, "text-anchor": "middle", class: "axis-label" }, g).textContent = xLabel;
  el("text", { x: 14, y: (M.t + H - M.b) / 2, transform: `rotate(-90 14 ${(M.t + H - M.b) / 2})`, "text-anchor": "middle", class: "axis-label" }, g).textContent = yLabel;
}

// Line chart with a hover crosshair and readout, and a vertical marker (e.g. the current altitude).
export function lineChart(host, opts) {
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img" });
  host.replaceChildren(svg);
  let state = opts;
  let hover = null; // the current render's hover group; one leave listener serves every render
  svg.addEventListener("pointerleave", () => hover?.setAttribute("visibility", "hidden"));
  const render = () => {
    svg.replaceChildren();
    const { series, xLabel, yLabel, marker } = state;
    const xsAll = series.flatMap((s) => s.xs), ysAll = series.flatMap((s) => s.ys).filter(Number.isFinite);
    const [x0, x1] = state.xDomain ?? [Math.min(...xsAll), Math.max(...xsAll)];
    const pad = (Math.max(...ysAll) - Math.min(...ysAll)) * 0.08 || 0.1;
    const [y0, y1] = state.yDomain ?? (state.yLog
      ? [Math.min(...ysAll) / 1.6, Math.max(...ysAll) * 1.6]
      : [Math.min(...ysAll) - pad, Math.max(...ysAll) + pad]);
    const x = linearScale(x0, x1, M.l, W - M.r);
    const y = (state.yLog ? logScale : linearScale)(y0, y1, H - M.b, M.t);
    const yt = state.yLog ? logTicks(y0, y1).filter((v, i, a) => a.length < 8 || String(v)[0] === "1") : niceTicks(y0, y1, 4);
    axes(svg, x, y, niceTicks(x0, x1), yt, xLabel, yLabel, undefined, state.yFmt);
    if (state.band) el("rect", { x: x(state.band[0]), width: x(state.band[1]) - x(state.band[0]), y: M.t, height: H - M.b - M.t, class: "band" }, svg);
    series.forEach((s) => {
      const d = s.xs.map((v, i) => `${i ? "L" : "M"}${x(v).toFixed(1)},${y(s.ys[i]).toFixed(1)}`).join("");
      el("path", { d, class: `line${s.dashed ? " dashed" : ""}${s.muted ? " muted" : ""}` }, svg);
    });
    // legend
    series.forEach((s, i) => {
      const lx = W - M.r - 210, ly = M.t + 10 + i * 16;
      el("line", { x1: lx, x2: lx + 22, y1: ly, y2: ly, class: `line${s.dashed ? " dashed" : ""}${s.muted ? " muted" : ""}` }, svg);
      el("text", { x: lx + 28, y: ly + 4, class: "legend" }, svg).textContent = s.name;
    });
    if (marker !== undefined) el("line", { x1: x(marker), x2: x(marker), y1: M.t, y2: H - M.b, class: "marker" }, svg);
    hover = el("g", { class: "hover", visibility: "hidden" }, svg);
    const vline = el("line", { y1: M.t, y2: H - M.b }, hover);
    const dots = series.map(() => el("circle", { r: 3.5 }, hover));
    const box = el("text", { y: M.t + 12, class: "readout" }, hover);
    el("rect", { x: M.l, y: M.t, width: W - M.l - M.r, height: H - M.t - M.b, fill: "transparent" }, svg)
      .addEventListener("pointermove", (e) => {
        const r = svg.getBoundingClientRect();
        const px = ((e.clientX - r.left) / r.width) * W;
        const xv = x.invert(px);
        hover.setAttribute("visibility", "visible");
        vline.setAttribute("x1", px); vline.setAttribute("x2", px);
        const parts = [`${xLabel.split(" (")[0]} ${fmt(xv, 1)}`];
        series.forEach((s, k) => {
          const i = nearestIndex(s.xs, xv);
          dots[k].setAttribute("cx", x(s.xs[i])); dots[k].setAttribute("cy", y(s.ys[i]));
          parts.push(`${s.short ?? s.name} ${fmt(s.ys[i])}`);
        });
        box.textContent = parts.join("  ·  ");
        box.setAttribute("x", px > W / 2 ? px - 8 : px + 8);
        box.setAttribute("text-anchor", px > W / 2 ? "end" : "start");
      });
  };
  render();
  return { update: (o) => { state = { ...state, ...o }; render(); } };
}

// Canvas heatmap over (nozzle size, altitude). Continuous greys, or categories with an optional hatch.
export function heatmap(host, opts, onPick) {
  const wrap = document.createElement("div");
  wrap.className = "heatmap";
  const canvas = document.createElement("canvas");
  const tip = document.createElement("div");
  tip.className = "tip";
  wrap.append(canvas, tip);
  host.replaceChildren(wrap);
  let marker = null;
  const { xs, ys } = opts;
  const x = logScale(xs[0], xs.at(-1), M.l, W - M.r), y = linearScale(ys[0], ys.at(-1), H - M.b, M.t);
  const lo = opts.colorDomain?.[0] ?? Math.min(...opts.values.flat()), hi = opts.colorDomain?.[1] ?? Math.max(...opts.values.flat());

  const colour = (v) => {
    if (opts.categorical) return opts.categorical.shades[opts.categorical.names.indexOf(v)];
    const t = Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1))) ** 0.6;
    const g = Math.round(10 + 235 * t);
    return `rgb(${g},${g},${g})`;
  };

  const draw = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = W * dpr; canvas.height = H * dpr;
    const c = canvas.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    ys.forEach((yv, r) => xs.forEach((xv, k) => {
      const xa = x(xs[Math.max(k - 1, 0)]), xb = x(xs[Math.min(k + 1, xs.length - 1)]);
      const ya = y(ys[Math.max(r - 1, 0)]), yb = y(ys[Math.min(r + 1, ys.length - 1)]);
      const cx0 = (xa + x(xv)) / 2, cx1 = (xb + x(xv)) / 2, cy0 = (yb + y(yv)) / 2, cy1 = (ya + y(yv)) / 2;
      const v = opts.values[r][k];
      c.fillStyle = colour(v);
      c.fillRect(k === 0 ? M.l : cx0, r === ys.length - 1 ? M.t : cy0, (k === xs.length - 1 ? W - M.r : cx1) - (k === 0 ? M.l : cx0) + 0.5, (r === 0 ? H - M.b : cy1) - (r === ys.length - 1 ? M.t : cy0) + 0.5);
      if (opts.categorical?.hatch === v) {
        c.strokeStyle = "rgba(0,0,0,0.55)"; c.lineWidth = 1;
        c.beginPath(); c.moveTo(cx0, cy1); c.lineTo(cx1, cy0); c.stroke();
      }
    }));
    c.font = '11px "Space Mono", ui-monospace, monospace';
    c.fillStyle = "#8b8b8b"; c.textAlign = "center";
    for (const t of logTicks(xs[0], xs.at(-1))) c.fillText(`${t}×`, x(t), H - M.b + 18);
    c.textAlign = "right";
    for (const t of niceTicks(ys[0], ys.at(-1), 4)) c.fillText(t, M.l - 8, y(t) + 4);
    c.textAlign = "center";
    c.fillText("nozzle exit area / throat area", (M.l + W - M.r) / 2, H - 6);
    c.save(); c.translate(14, (M.t + H - M.b) / 2); c.rotate(-Math.PI / 2); c.fillText("altitude (km)", 0, 0); c.restore();
    if (opts.box) {
      c.setLineDash([5, 4]); c.strokeStyle = "rgba(255,255,255,0.9)"; c.lineWidth = 1.2;
      c.strokeRect(M.l + 1, y(opts.box[1]), W - M.r - M.l - 2, y(opts.box[0]) - y(opts.box[1]) - 1);
      c.setLineDash([]); c.textAlign = "left"; c.fillStyle = "#fff";
      c.fillText("trained here", M.l + 8, y(opts.box[1]) + 15);
    }
    if (marker) {
      const [mx, my] = [x(marker[0]), y(marker[1])];
      c.strokeStyle = "#fff"; c.lineWidth = 1.5;
      c.beginPath(); c.arc(mx, my, 7, 0, 2 * Math.PI); c.stroke();
      c.strokeStyle = "#000"; c.lineWidth = 1;
      c.beginPath(); c.arc(mx, my, 8.5, 0, 2 * Math.PI); c.stroke();
    }
  };

  const at = (e) => {
    const r = canvas.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W, py = ((e.clientY - r.top) / r.height) * H;
    if (px < M.l || px > W - M.r || py < M.t || py > H - M.b) return null;
    const xv = x.invert(px), yv = y.invert(py);
    return { xv, yv, k: nearestIndex(xs, xv), r: nearestIndex(ys, yv), cx: e.clientX - r.left, cy: e.clientY - r.top };
  };
  canvas.addEventListener("pointermove", (e) => {
    const p = at(e);
    if (!p) return (tip.hidden = true);
    tip.hidden = false;
    tip.textContent = opts.describe(xs[p.k], ys[p.r], opts.values[p.r][p.k]);
    tip.style.left = `${p.cx}px`; tip.style.top = `${p.cy}px`;
  });
  canvas.addEventListener("pointerleave", () => (tip.hidden = true));
  canvas.addEventListener("click", (e) => { const p = at(e); if (p && onPick) onPick(p.xv, p.yv); });
  tip.hidden = true;
  draw();
  return { setMarker: (eps, alt) => { marker = [eps, alt]; draw(); } };
}

// Grouped bars; missing values show "n/a" instead of a zero-height bar.
export function bars(host, { groups, series, yLabel }) {
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img" });
  host.replaceChildren(svg);
  const y = linearScale(0, 1, H - M.b, M.t);
  axes(svg, (v) => v, y, [], [0, 0.25, 0.5, 0.75, 1], "", yLabel);
  const gw = (W - M.l - M.r) / groups.length, bw = (gw * 0.7) / series.length;
  groups.forEach((gname, gi) => {
    el("text", { x: M.l + gw * (gi + 0.5), y: H - M.b + 18, "text-anchor": "middle", class: "tick" }, svg).textContent = gname;
    series.forEach((s, si) => {
      const v = s.values[gi];
      const bx = M.l + gw * gi + gw * 0.15 + bw * si;
      if (v === undefined || v === null || Number.isNaN(v)) {
        el("text", { x: bx + bw / 2, y: H - M.b - 6, "text-anchor": "middle", class: "na" }, svg).textContent = "n/a";
        return;
      }
      el("rect", { x: bx + 2, width: bw - 4, y: y(v), height: Math.max(H - M.b - y(v), 0.5), class: `bar s${si}` }, svg);
      el("text", { x: bx + bw / 2, y: y(v) - 6, "text-anchor": "middle", class: "val" }, svg).textContent = `${Math.round(v * 100)}%`;
    });
  });
  series.forEach((s, i) => {
    const lx = W - M.r - 220, ly = M.t + 6 + i * 16;
    el("rect", { x: lx, y: ly - 6, width: 12, height: 10, class: `bar s${i}` }, svg);
    el("text", { x: lx + 18, y: ly + 3, class: "legend" }, svg).textContent = s.name;
  });
}
