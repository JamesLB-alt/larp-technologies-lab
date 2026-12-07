import { test } from "node:test";
import assert from "node:assert/strict";
import { REF, close } from "./ref.mjs";
import * as P from "../interactive/physics.js";

test("reference file present (run through pytest test_js.py)", () => assert.ok(REF));

test("area and pressure ratios match Python", () => {
  for (const [m, g, v] of REF.area_ratio) assert.ok(close(P.areaRatio(m, g), v), `areaRatio(${m},${g})`);
  for (const [m, g, v] of REF.pressure_ratio) assert.ok(close(P.pressureRatio(m, g), v), `pressureRatio(${m},${g})`);
});

test("Mach solver matches Python on both branches", () => {
  for (const [r, g, sup, v] of REF.mach) assert.ok(close(P.machFromAreaRatio(r, g, sup), v), `mach(${r},${g},${sup})`);
});

test("impossible area ratio throws", () => {
  assert.throws(() => P.machFromAreaRatio(0.5, 1.2), RangeError);
  assert.throws(() => P.machFromAreaRatio(0.5, 1.2, false), RangeError);
});

test("thrust coefficient and regime match Python", () => {
  for (const [e, h, v] of REF.cf) assert.ok(close(P.thrustCoefficient(e, h), v, 1e-6, 1e-9), `cf(${e},${h})`);
  for (const [e, h, v] of REF.regime) assert.equal(P.regime(e, h), v, `regime(${e},${h})`);
});

test("nozzle profile shape matches Python", () => {
  for (const [x, eps, v] of REF.profile) assert.ok(close(P.profileArea(x, eps), v), `profileArea(${x})`);
  const prof = P.nozzleProfile(16, 121);
  assert.equal(prof.x.length, 121);
  assert.equal(prof.x[0], 0);
  assert.equal(prof.x.at(-1), 3);
  assert.ok(close(prof.area.at(-1), 16));
  assert.ok(prof.mach.every((m, i) => i === 0 || m >= prof.mach[i - 1] - 1e-12), "gas only speeds up along the nozzle");
});
