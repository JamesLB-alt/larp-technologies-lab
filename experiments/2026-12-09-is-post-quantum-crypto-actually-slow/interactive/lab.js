// Interactive lab for "Is post-quantum crypto actually slow?"
// Every number comes from results.json, exported from the real run. The maths mirrors handshake.py and judge.py.
import { HandshakeView } from "./render3d.js";
import { cost, handshakeBytes, isPQ, pieces, waitingMs } from "./model.js";
import { stack } from "./layout.js";
import { bytesChart, speedChart } from "./charts.js";

const controls = document.getElementById("lab-controls");
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const NOTE = "Crypto bytes only, as in the write-up's model. Real TLS adds framing and certificate fields; it budgets only the server's reply, which changes none of the three presets' verdicts. The hybrid's size is the sum of its two parts. Drag to rotate; hover or tap a slab.";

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

const B = (v) => `${Math.round(v).toLocaleString("en-US")} B`;
const signedB = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(Math.round(v)).toLocaleString("en-US")} B`;
const US = (v) => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(2)} ms` : `${v.toFixed(0)} µs`);
const signedUS = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${US(Math.abs(v))}`;

async function main() {
  const res = await fetch("results.json");
  if (!res.ok) throw new Error("results.json");
  const data = await res.json();
  // the tallest stack any pick can make: sets the 1x height scale so nothing is cut off
  const maxBytes = Math.max(...data.kems.flatMap((k) => data.sigs.map((s) => handshakeBytes(k, s, data))));
  const state = { preset: "post-quantum", kem: data.setups["post-quantum"].kem, sig: data.setups["post-quantum"].sig, rtt: 50, zoom: 1 };

  // ---------- controls ----------
  const presetButtons = Object.keys(data.setups).map((name) => {
    const b = h("button", { type: "button", class: "lab-btn", "aria-pressed": "false", text: name });
    b.addEventListener("click", () => set({ preset: name, kem: data.setups[name].kem, sig: data.setups[name].sig }));
    return b;
  });
  const select = (options, value, label, key) => {
    const s = h("select", { "aria-label": label }, ...options.map((o) => h("option", { value: o, text: o })));
    s.value = value;
    s.addEventListener("change", () => set({ [key]: s.value, preset: null }));
    return s;
  };
  const kemSel = select(data.kems, state.kem, "key exchange", "kem");
  const sigSel = select(data.sigs, state.sig, "certificate signature", "sig");
  const rttInput = h("input", { type: "range", min: 10, max: 300, step: 5, value: state.rtt, "aria-label": "round-trip time in milliseconds" });
  const rttOut = h("output");
  rttInput.addEventListener("input", () => set({ rtt: +rttInput.value }, false));
  const zoomBtn = h("button", { type: "button", class: "lab-btn", "aria-pressed": "false", text: "Zoom 10×" });
  zoomBtn.addEventListener("click", () => set({ zoom: state.zoom === 1 ? 10 : 1 }, false));
  const replayBtn = h("button", { type: "button", class: "lab-btn", text: "Replay" });
  replayBtn.addEventListener("click", () => view.replay());

  const readout = {};
  const grid = h("dl", { class: "lab-readouts" });
  for (const [key, label] of [
    ["bytes", "Crypto bytes"], ["extraBytes", "Extra bytes"], ["trips", "Extra round trips"], ["cpu", "CPU / handshake"],
    ["extraCpu", "Extra CPU"], ["wait", "Waiting on network"], ["matters", "Matters?"], ["flights", "Flights"],
  ]) {
    readout[key] = h("dd");
    grid.append(h("div", {}, h("dt", { text: label }), readout[key]));
  }
  const pieceList = h("ul", { class: "lab-pieces", "aria-label": "handshake pieces" });

  controls.replaceChildren(
    h("div", { class: "lab-buttons" }, ...presetButtons),
    h("div", { class: "lab-pickers" },
      h("label", {}, h("span", { text: "Key exchange" }), kemSel),
      h("label", {}, h("span", { text: "Certificate signature" }), sigSel)),
    h("div", { class: "lab-sliders" }, h("label", {}, h("span", { text: "Your network" }), rttInput, rttOut)),
    h("div", { class: "lab-buttons" }, replayBtn, zoomBtn),
    grid,
    h("details", { class: "lab-more" }, h("summary", { text: "Every piece and its bytes" }), pieceList),
    h("p", { class: "lab-note", text: `${NOTE} "Matters" is my rule from judge.py: over ${data.matters.cpu_limit_us / 1000} ms of extra CPU or over ${data.matters.bytes_limit.toLocaleString("en-US")} bytes extra. Measured with ${data.openssl_version.split(" (")[0]}, one M4 laptop, single core.` }),
  );

  const view = new HandshakeView(document.getElementById("lab-canvas"), { reducedMotion: reduced });
  view.onHover((seg) => {
    for (const li of pieceList.children) li.classList.toggle("hot", !!seg && li.dataset.id === seg.id);
  });

  // ---------- charts in the write-up ----------
  const ORDER = [...data.kems.map((k) => [k, ["keygen", "encaps", "decaps"]]), ...data.sigs.map((s) => [s, ["sign", "verify"]])];
  const rows = ORDER.flatMap(([label, ops]) => ops.map((op) => ({ label, op, pq: isPQ(label), ...data.speeds[label][op] })));
  const sp = replaceImage("speed.png", "Live: microseconds per operation, median of 5 runs (whiskers = fastest and slowest). Outlined = the algorithms picked on the left.");
  const speed = sp && speedChart(sp.host, { rows });
  const hs = replaceImage("handshake.png", "Live: crypto bytes in one handshake for the three setups and your pick on the left, against the 14,600-byte first flight.");
  const presetRows = Object.entries(data.setups).map(([name, s]) => ({ name, bytes: s.bytes }));
  const bytesC = hs && bytesChart(hs.host, { rows: presetRows, budget: data.budget });

  function set(patch, rebuild = true) {
    Object.assign(state, patch);
    const c = cost(state.kem, state.sig, data);
    const ps = pieces(state.kem, state.sig, data);
    const layout = stack(ps, data.budget);

    presetButtons.forEach((b) => b.setAttribute("aria-pressed", String(b.textContent === state.preset)));
    kemSel.value = state.kem;
    sigSel.value = state.sig;
    zoomBtn.setAttribute("aria-pressed", String(state.zoom === 10));
    rttOut.textContent = `${state.rtt} ms`;

    readout.bytes.textContent = B(c.bytes);
    readout.extraBytes.textContent = signedB(c.extraBytes);
    readout.trips.textContent = String(c.extraRoundTrips);
    readout.cpu.textContent = US(c.microseconds);
    readout.extraCpu.textContent = signedUS(c.extraMicroseconds);
    readout.wait.textContent = `${waitingMs(c.extraRoundTrips, state.rtt)} ms`;
    readout.matters.textContent = c.matters ? "yes" : "no";
    readout.matters.classList.toggle("bad", c.matters);
    readout.flights.textContent = String(layout.flights);

    const overflow = new Set(layout.segments.filter((s) => s.flight > 1).map((s) => s.id));
    pieceList.replaceChildren(...ps.map((p) => {
      const li = h("li", { class: `${p.pq ? "pq" : ""}${overflow.has(p.id) ? " over" : ""}`.trim() },
        h("b", { text: p.name }), h("span", { text: `${B(p.bytes)}${overflow.has(p.id) ? " · 2nd flight" : ""}` }));
      li.dataset.id = p.id;
      return li;
    }));

    speed?.highlight([state.kem, state.sig]);
    bytesC?.update(state.preset ? null : { name: "your pick", bytes: c.bytes });

    view.setScene({ segments: layout.segments, flights: layout.flights, budget: data.budget, zoom: state.zoom, maxBytes }, rebuild);
  }
  set({});
}

main().catch(() => {
  controls.replaceChildren(h("p", { class: "lab-loading", text: "Couldn't load the lab data; the write-up still has every number." }));
});
