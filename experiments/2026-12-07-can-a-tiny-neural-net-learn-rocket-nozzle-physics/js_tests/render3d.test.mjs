import { test } from "node:test";
import assert from "node:assert/strict";
import { revolve, rotate, project, quadNormal, shade, buildFrame, nozzleGeometry, knotBrightness } from "../interactive/render3d.js";

const len = (v) => Math.hypot(...v);
const cam = { dist: 40, fov: 1.1, cx: 200, cy: 150, scale: 10 };

test("revolve builds a closed surface of rings", () => {
  const m = revolve([0, 1, 2, 3], [1, 1, 2, 2], 16);
  assert.equal(m.vertices.length, 4 * 16);
  assert.equal(m.quads.length, 3 * 16);
  assert.equal(m.quads.at(-1)[1] % 16, 0, "last segment wraps to the first");
  for (const [x, y, z] of m.vertices.slice(0, 16)) assert.ok(Math.abs(Math.hypot(y, z) - 1) < 1e-12 && x === 0);
});

test("quad normals point outward", () => {
  const m = revolve([0, 1], [1, 1], 16);
  for (const q of m.quads) {
    const [a, b, c, d] = q.map((i) => m.vertices[i]);
    const n = quadNormal(a, b, c, d);
    const cy = (a[1] + b[1] + c[1] + d[1]) / 4, cz = (a[2] + b[2] + c[2] + d[2]) / 4;
    assert.ok(n[1] * cy + n[2] * cz > 0);
    assert.ok(Math.abs(len(n) - 1) < 1e-9);
  }
});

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

test("frame is sorted far to near", () => {
  const m = revolve([0, 1, 2], [1, 2, 3], 24);
  const f = buildFrame(m, { yaw: 0.6, pitch: 0.3, cam, cutaway: false });
  assert.equal(f.length, m.quads.length);
  for (let i = 1; i < f.length; i++) assert.ok(f[i].depth <= f[i - 1].depth);
});

test("cutaway removes the near half", () => {
  const m = revolve([0, 1, 2], [1, 2, 3], 32);
  const f = buildFrame(m, { yaw: 0.6, pitch: 0.3, cam, cutaway: true });
  assert.ok(f.length >= m.quads.length * 0.4 && f.length <= m.quads.length * 0.6, String(f.length));
  assert.ok(f.every((q) => q.z <= 1e-9));
});

test("nozzle geometry: real proportions, exit radius = sqrt(eps)", () => {
  const g = nozzleGeometry(16, 60);
  assert.ok(Math.abs(g.radii.at(-1) - 4) < 1e-9);
  assert.ok(Math.abs(g.radii.at(0) - 2) < 1e-9, "chamber end radius 2 (area 4)");
  assert.ok(g.xs.every((x, i) => i === 0 || x > g.xs[i - 1]), "axial positions increase");
  assert.ok(Math.abs(g.toWorldX(3) - g.xs.at(-1)) < 1e-9 && Math.abs(g.toWorldX(1) - 3) < 1e-9);
  assert.ok(nozzleGeometry(200).length > nozzleGeometry(16).length, "bigger bell is longer");
});

test("shock-diamond knots are dark when the exhaust matches the air", () => {
  assert.equal(knotBrightness(1, 0), 0);
  assert.ok(Math.abs(knotBrightness(1, 1) - 0.9) < 1e-12);
  assert.ok(knotBrightness(3, 1) < knotBrightness(1, 1), "fades downstream");
  assert.ok(knotBrightness(1, 0.5) < knotBrightness(1, 1), "weaker mismatch, fainter knot");
});
