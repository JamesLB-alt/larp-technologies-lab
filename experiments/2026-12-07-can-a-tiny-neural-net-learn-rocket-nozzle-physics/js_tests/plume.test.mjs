import { test } from "node:test";
import assert from "node:assert/strict";
import { close } from "./ref.mjs";
import * as P from "../interactive/physics.js";
import * as Pl from "../interactive/plume.js";

const finite = (s) => Object.entries(s).every(([k, v]) => typeof v !== "number" || Number.isFinite(v));

test("Prandtl-Meyer function", () => {
  assert.equal(Pl.prandtlMeyer(1, 1.4), 0);
  assert.ok(close(Pl.prandtlMeyer(2, 1.4), 0.460413, 1e-5));
});

test("ideally expanded jet: Mj equals Me and the plume neither flares nor pinches", () => {
  const Me = P.machFromAreaRatio(16, P.GAMMA);
  const pcOverPe = 1 / P.pressureRatio(Me, P.GAMMA);
  assert.ok(close(Pl.fullyExpandedMach(pcOverPe, P.GAMMA), Me, 1e-9));
});

test("under-expanded flares out, over-expanded pinches in", () => {
  assert.ok(Pl.plumeState(2, 0).angle > 0, "eps 2 at sea level is under-expanded");
  assert.ok(Pl.plumeState(16, 0).angle < 0, "eps 16 at sea level is over-expanded");
});

test("plume stays finite in near-vacuum", () => {
  const s = Pl.plumeState(16, 80000);
  assert.ok(finite(s), JSON.stringify(s));
  assert.ok(s.angle > 0 && s.Rj > s.Rstart);
});

test("separated plume starts inside nozzle", () => {
  const s = Pl.plumeState(200, 0);
  assert.equal(s.separated, true);
  assert.ok(s.startX < 3 && s.startX > 1);
  assert.ok(s.Rstart < Math.sqrt(200));
  const sep = Pl.separationPoint(200, 0);
  assert.ok(close(P.pressureRatio(P.machFromAreaRatio(sep.area, P.GAMMA), P.GAMMA) * P.PC, 0.4 * P.ambientPressure(0), 1e-4));
  assert.equal(Pl.separationPoint(16, 0), null, "eps 16 at sea level stays attached");
  assert.equal(Pl.plumeState(16, 0).startX, 3);
});

test("shock-cell spacing follows the vortex-sheet (Pack) formula", () => {
  const s = Pl.plumeState(2, 0);
  assert.ok(close(s.spacing, (Math.PI / 2.405) * Math.sqrt(s.Mj ** 2 - 1) * 2 * s.Rj, 1e-12));
  assert.ok(close(Math.PI / 2.405, 1.306, 1e-3));
});
