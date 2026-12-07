import { test } from "node:test";
import assert from "node:assert/strict";
import { linearScale, logScale, niceTicks, logTicks, nearestIndex } from "../interactive/charts.js";

const near = (a, b) => Math.abs(a - b) < 1e-9;

test("linear scale maps ends and inverts", () => {
  const s = linearScale(0, 80, 40, 600);
  assert.equal(s(0), 40);
  assert.equal(s(80), 600);
  assert.ok(near(s.invert(s(33)), 33));
});

test("log scale puts 20 halfway between 2 and 200", () => {
  const s = logScale(2, 200, 0, 100);
  assert.ok(near(s(20), 50));
  assert.ok(near(s.invert(75), 63.245553203367585));
});

test("nice ticks", () => {
  assert.deepEqual(niceTicks(0, 80), [0, 20, 40, 60, 80]);
  assert.deepEqual(niceTicks(1.4, 2.0, 4), [1.4, 1.6, 1.8, 2]);
  assert.deepEqual(logTicks(2, 200), [2, 5, 10, 20, 50, 100, 200]);
});

test("nearest index for hover", () => {
  assert.equal(nearestIndex([0, 10, 20, 30], 14), 1);
  assert.equal(nearestIndex([0, 10, 20, 30], 16), 2);
  assert.equal(nearestIndex([0, 10, 20, 30], 99), 3);
});

test("log ticks thin out to powers of ten over many decades", () => {
  const t = logTicks(1, 1e7).filter((v, i, a) => a.length < 8 || String(v)[0] === "1");
  assert.deepEqual(t, [1, 10, 100, 1000, 10000, 100000, 1000000, 10000000]);
});

import { lineChart } from "../interactive/charts.js";
import { installFakeDom, FakeEl } from "./fakedom.mjs";

const lineOpts = () => ({
  series: [{ name: "physics", xs: [0, 40, 80], ys: [1.6, 1.8, 1.9] }],
  xLabel: "Altitude (km)", yLabel: "Thrust coeff.", marker: 10,
});

test("updating a line chart many times does not pile up listeners", () => {
  installFakeDom();
  const host = new FakeEl("div");
  const chart = lineChart(host, lineOpts());
  for (let i = 0; i < 50; i++) chart.update({ marker: i });
  const svg = host.children[0];
  assert.ok((svg.listeners.pointerleave ?? []).length <= 1, `pointerleave listeners: ${svg.listeners.pointerleave?.length}`);
});

test("leaving the chart hides the current hover readout after updates", () => {
  installFakeDom();
  const host = new FakeEl("div");
  const chart = lineChart(host, lineOpts());
  chart.update({ marker: 30 });
  const svg = host.children[0];
  const overlay = svg.find((n) => n.tag === "rect" && n.attrs.fill === "transparent");
  overlay.dispatch("pointermove", { clientX: 320, clientY: 100 });
  const hover = svg.find((n) => n.attrs.class === "hover");
  assert.equal(hover.attrs.visibility, "visible");
  svg.dispatch("pointerleave");
  assert.equal(hover.attrs.visibility, "hidden");
});
