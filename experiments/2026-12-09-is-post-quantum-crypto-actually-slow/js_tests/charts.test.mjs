import { test } from "node:test";
import assert from "node:assert/strict";
import { FakeEl, installFakeDom } from "./fakedom.mjs";
import { bytesChart, linearScale, logScale, logTicks, niceTicks, speedChart } from "../interactive/charts.js";

installFakeDom();
const all = (n, pred, out = []) => {
  if (pred(n)) out.push(n);
  for (const c of n.children ?? []) all(c, pred, out);
  return out;
};
const hasClass = (n, c) => (n.attrs?.class ?? "").split(" ").includes(c);

const ROWS = [
  { label: "X25519", op: "keygen", median_us: 15, min_us: 14, max_us: 16, pq: false },
  { label: "X25519", op: "decaps", median_us: 19, min_us: 19, max_us: 20, pq: false },
  { label: "ML-KEM-768", op: "keygen", median_us: 23, min_us: 22, max_us: 24, pq: true },
  { label: "ML-DSA-65", op: "sign", median_us: 319, min_us: 315, max_us: 330, pq: true },
];

test("scales and ticks behave", () => {
  assert.equal(linearScale(0, 10, 0, 100)(5), 50);
  assert.ok(Math.abs(logScale(1, 100, 0, 100)(10) - 50) < 1e-9);
  assert.deepEqual(niceTicks(0, 10, 5), [0, 2, 4, 6, 8, 10]);
  assert.deepEqual(logTicks(10, 100), [10, 20, 50, 100]);
});

test("speed chart: one bar and one whisker per row, post-quantum marked", () => {
  const host = new FakeEl("div");
  speedChart(host, { rows: ROWS });
  const bars = all(host, (n) => hasClass(n, "bar"));
  assert.equal(bars.length, 4);
  assert.equal(all(host, (n) => hasClass(n, "whisker")).length, 4);
  assert.equal(bars.filter((b) => hasClass(b, "pq")).length, 2);
  const widths = bars.map((b) => +b.attrs.width);
  assert.ok(widths[3] > widths[2] && widths[2] > widths[0]); // log scale keeps order
});

test("speed chart highlight marks exactly the picked algorithms", () => {
  const host = new FakeEl("div");
  const c = speedChart(host, { rows: ROWS });
  c.highlight(["X25519"]);
  assert.equal(all(host, (n) => hasClass(n, "bar") && hasClass(n, "hot")).length, 2);
  c.highlight(["ML-DSA-65"]);
  const hot = all(host, (n) => hasClass(n, "bar") && hasClass(n, "hot"));
  assert.equal(hot.length, 1);
  assert.equal(hot[0].attrs["data-label"], "ML-DSA-65");
});

test("bytes chart: presets plus your pick, budget line at 14,600", () => {
  const host = new FakeEl("div");
  const rows = [{ name: "classical", bytes: 404 }, { name: "hybrid", bytes: 2676 }, { name: "post-quantum", bytes: 16167 }];
  const c = bytesChart(host, { rows, budget: 14600 });
  c.update({ name: "your pick", bytes: 12000 });
  assert.equal(all(host, (n) => hasClass(n, "bar")).length, 4);
  const line = all(host, (n) => hasClass(n, "budget"))[0];
  assert.equal(+line.attrs.y1, c.y(14600));
  assert.ok(c.y(16167) < c.y(14600) && c.y(14600) < c.y(404)); // taller bars sit higher on screen
});

test("charts don't pile up listeners when updated", () => {
  const host = new FakeEl("div");
  const c = bytesChart(host, { rows: [{ name: "a", bytes: 1 }], budget: 10 });
  for (let i = 0; i < 50; i++) c.update({ name: "your pick", bytes: i });
  const sp = new FakeEl("div");
  const s = speedChart(sp, { rows: ROWS });
  for (let i = 0; i < 50; i++) s.highlight(["X25519"]);
  for (const svg of [host.children[0], sp.children[0]])
    for (const list of Object.values(svg.listeners)) assert.ok(list.length <= 1);
});

test("hovering a bar shows its readout; leaving hides it", () => {
  const host = new FakeEl("div");
  speedChart(host, { rows: ROWS });
  const svg = host.children[0];
  const readout = all(host, (n) => hasClass(n, "readout"))[0];
  const bar = all(host, (n) => hasClass(n, "bar"))[3];
  const yMid = +bar.attrs.y + +bar.attrs.height / 2;
  const vb = svg.attrs.viewBox.split(" ").map(Number);
  svg.getBoundingClientRect = () => ({ left: 0, top: 0, width: vb[2], height: vb[3] });
  svg.dispatch("pointermove", { clientX: 300, clientY: yMid });
  assert.match(readout.textContent, /ML-DSA-65 · sign/);
  svg.dispatch("pointerleave");
  assert.equal(readout.attrs.visibility, "hidden");
});
