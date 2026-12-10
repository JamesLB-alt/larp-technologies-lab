import { test } from "node:test";
import assert from "node:assert/strict";
import { box, insidePolygon, project, quadNormal, rotate, sceneQuads, shade } from "../interactive/render3d.js";

const len = (v) => Math.hypot(...v);
const cam = { cx: 200, cy: 150, scale: 50, dist: 30 };

test("rotate keeps lengths; project puts the origin at the centre", () => {
  const v = [1, 2, 3];
  assert.ok(Math.abs(len(rotate(v, 0.7, -0.3)) - len(v)) < 1e-12);
  const [sx, sy] = project([0, 0, 0], cam);
  assert.equal(sx, 200);
  assert.equal(sy, 150);
});

test("shade is two-sided, in [0,1], brightest facing the light", () => {
  const L = [-0.4, 0.6, 0.7], n = L.map((c) => c / len(L));
  assert.ok(Math.abs(shade(n) - 1) < 1e-9);
  assert.equal(shade(n), shade(n.map((c) => -c)));
  assert.ok(shade([1, 0, 0]) >= 0.15 && shade([1, 0, 0]) <= 1);
});

test("a box has 8 corners and 6 faces whose normals point outward", () => {
  const b = box([0, 0, 0], [2, 4, 6]);
  assert.equal(b.vertices.length, 8);
  assert.equal(b.quads.length, 6);
  const centre = [1, 2, 3];
  for (const q of b.quads) {
    const [a, bb, c, d] = q.map((i) => b.vertices[i]);
    const n = quadNormal(a, bb, c, d);
    const mid = [0, 1, 2].map((k) => (a[k] + bb[k] + c[k] + d[k]) / 4 - centre[k]);
    assert.ok(n[0] * mid[0] + n[1] * mid[1] + n[2] * mid[2] > 0);
    assert.ok(Math.abs(len(n) - 1) < 1e-9);
  }
});

test("back faces are culled: a box seen at an angle shows exactly 3 faces", () => {
  const quads = sceneQuads([{ min: [-1, -1, -1], max: [1, 1, 1], ref: "b" }], { yaw: 0.3, pitch: 0.2, cam });
  assert.equal(quads.length, 3);
  assert.ok(quads.every((q) => q.object.ref === "b" && q.pts.length === 4));
});

test("scene quads are sorted far to near", () => {
  const objs = [{ min: [-1, -1, -5], max: [1, 1, -3], ref: "far" }, { min: [-1, -1, 3], max: [1, 1, 5], ref: "near" }];
  const quads = sceneQuads(objs, { yaw: 0.2, pitch: 0.1, cam });
  for (let i = 1; i < quads.length; i++) assert.ok(quads[i - 1].depth >= quads[i].depth);
  assert.equal(quads.at(-1).object.ref, "near");
});

test("point-in-polygon for hover", () => {
  const sq = [[0, 0], [10, 0], [10, 10], [0, 10]];
  assert.equal(insidePolygon([5, 5], sq), true);
  assert.equal(insidePolygon([15, 5], sq), false);
});
