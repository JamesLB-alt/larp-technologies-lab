import { test } from "node:test";
import assert from "node:assert/strict";
import { SURROGATE } from "./ref.mjs";
import { makeNetwork } from "../interactive/network.js";

test("browser network reproduces the Python predictions", () => {
  const net = makeNetwork(SURROGATE);
  const { X, pred } = SURROGATE.reference;
  assert.equal(X.length, 25);
  X.forEach(([le, a], i) => assert.ok(Math.abs(net.predict(le, a) - pred[i]) < 1e-5, `point ${i}: ${net.predict(le, a)} vs ${pred[i]}`));
});

import { altitudeRanges } from "../interactive/network.js";

test("altitude ranges come from the published config, never from a silent default", () => {
  assert.deepEqual(altitudeRanges({ config: { train_alt_km: [0, 30], extrap_alt_km: [30, 70] } }), { trainTop: 30, top: 70 });
  assert.throws(() => altitudeRanges({ config: {} }), /train_alt_km/);
  assert.throws(() => altitudeRanges({}), /train_alt_km/);
});
