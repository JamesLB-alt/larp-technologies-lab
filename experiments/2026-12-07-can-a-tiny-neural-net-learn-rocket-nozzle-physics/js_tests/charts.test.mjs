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
