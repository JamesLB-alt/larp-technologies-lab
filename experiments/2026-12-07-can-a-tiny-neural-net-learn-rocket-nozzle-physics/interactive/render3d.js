// Hand-written 3D for the nozzle: a surface of revolution, flat (Lambert) shading in greys,
// painter's-sorted quads, plus the semi-empirical plume as additive particles. No libraries.
import { GAMMA, machFromAreaRatio, profileArea } from "./physics.js";
import { plumeState } from "./plume.js";

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = (v) => {
  const l = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / l, v[1] / l, v[2] / l];
};
const LIGHT = norm([-0.4, 0.6, 0.7]);

// Rings of `segments` points around the x axis; quads join neighbouring rings (wrapping round).
export function revolve(xs, radii, segments = 48) {
  const vertices = [], quads = [];
  xs.forEach((x, i) => {
    for (let j = 0; j < segments; j++) {
      const t = (2 * Math.PI * j) / segments;
      vertices.push([x, radii[i] * Math.cos(t), radii[i] * Math.sin(t)]);
    }
  });
  for (let i = 0; i < xs.length - 1; i++)
    for (let j = 0; j < segments; j++) {
      const k = (j + 1) % segments;
      quads.push([i * segments + j, i * segments + k, (i + 1) * segments + k, (i + 1) * segments + j]);
    }
  return { vertices, quads, segments };
}

// yaw turns about the vertical axis, pitch tips towards the viewer.
export function rotate([x, y, z], yaw, pitch) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
  return [x1, y * cp - z1 * sp, y * sp + z1 * cp];
}

// Viewer sits at z = +dist looking at the origin; `scale` is pixels per unit at z = 0.
export function project([x, y, z], cam) {
  const d = cam.dist - z;
  const f = (cam.scale * cam.dist) / d;
  return [cam.cx + x * f, cam.cy - y * f, d];
}

export const quadNormal = (a, b, _c, d) => norm(cross(sub(b, a), sub(d, a)));

// Two-sided Lambert with a little ambient so nothing goes fully black.
export const shade = (n, light = LIGHT) => 0.15 + 0.85 * Math.abs(n[0] * light[0] + n[1] * light[1] + n[2] * light[2]);

export function buildFrame(mesh, { yaw, pitch, cam, cutaway }) {
  const rv = mesh.vertices.map((v) => rotate(v, yaw, pitch));
  const out = [];
  mesh.quads.forEach((q, qi) => {
    const [a, b, c, d] = q.map((i) => mesh.vertices[i]);
    // which way this panel faces, as seen by the viewer (radial direction, rotated)
    const radial = rotate(norm([0, (a[1] + b[1] + c[1] + d[1]) / 4, (a[2] + b[2] + c[2] + d[2]) / 4]), yaw, pitch);
    if (cutaway && radial[2] > 1e-9) return;
    const r = q.map((i) => rv[i]);
    const pts = r.map((v) => project(v, cam));
    const n = rotate(quadNormal(a, b, c, d), yaw, pitch);
    out.push({
      pts: pts.map(([sx, sy]) => [sx, sy]),
      depth: (pts[0][2] + pts[1][2] + pts[2][2] + pts[3][2]) / 4,
      shade: shade(n),
      z: radial[2],
      ring: Math.floor(q[0] / mesh.segments),
    });
  });
  return out.sort((p, q) => q.depth - p.depth);
}

// Real-looking proportions in throat radii: converging section 3 long, bell ~2.2 exit radii long.
export function nozzleGeometry(eps, n = 80) {
  const bell = 2.2 * Math.sqrt(eps);
  const toWorldX = (x) => (x <= 1 ? 3 * x : 3 + ((x - 1) / 2) * bell);
  const params = Array.from({ length: n }, (_, i) => (3 * i) / (n - 1));
  return {
    params,
    xs: params.map(toWorldX),
    radii: params.map((x) => Math.sqrt(profileArea(x, eps))),
    mach: params.map((x) => machFromAreaRatio(Math.max(profileArea(x, eps), 1), GAMMA, x > 1)),
    toWorldX,
    length: toWorldX(3),
    exitRadius: Math.sqrt(eps),
  };
}

// Plume edge radius at distance s past where the jet leaves the wall (semi-empirical, see plume.js).
export function plumeRadius(st, s) {
  const L = st.spacing;
  let R = st.Rj + (st.Rstart - st.Rj) * Math.cos((Math.PI * s) / L) * Math.exp(-s / (3 * L));
  if (st.angle > 0 && s < L / 2) {
    const cone = st.Rstart + Math.tan(Math.min(st.angle, 1.3)) * s;
    R = Math.max(R, Math.min(cone, 2 * st.Rj - st.Rstart));
  }
  return R + 0.04 * s; // slow mixing with the outside air
}

const PARTICLES = 1600;

export class NozzleView {
  constructor(canvas, { reducedMotion = false } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.reduced = reducedMotion;
    this.yaw = -0.55;
    this.pitch = 0.32;
    this.cutaway = false;
    this.lastInteract = -1e9;
    this.scaleNow = null;
    this.particles = Array.from({ length: PARTICLES }, () => ({
      s: Math.random(), phi: Math.random() * 2 * Math.PI, u: Math.sqrt(Math.random()),
    }));
    this._bindPointer();
    this._resize();
    new ResizeObserver(() => this._resize()).observe(canvas);
    this.visible = true;
    new IntersectionObserver(([e]) => (this.visible = e.isIntersecting)).observe(canvas);
    this.t0 = performance.now();
    requestAnimationFrame((t) => this._loop(t));
  }

  setState({ eps, altitudeM, cutaway }) {
    if (cutaway !== undefined) this.cutaway = cutaway;
    if (eps !== undefined && eps !== this.eps) {
      this.eps = eps;
      this.geo = nozzleGeometry(eps, 70);
      this.mesh = revolve(this.geo.xs, this.geo.radii, 40);
      this.maxMach = Math.max(...this.geo.mach);
    }
    if (altitudeM !== undefined) this.altitudeM = altitudeM;
    this.plume = plumeState(this.eps, this.altitudeM);
    const g = this.geo, st = this.plume;
    this.plumeStartX = g.toWorldX(st.startX);
    // Frame the nozzle plus ~1.6 shock cells; the plume keeps going off the right edge like a real one.
    this.plumeLen = Math.min(Math.max(3.2 * st.spacing, 1.2 * g.length), 6 * g.length);
    this.fitLen = this.plumeStartX + Math.min(Math.max(1.6 * st.spacing, 0.9 * g.length), 3 * g.length);
    this.plumeCap = 2.6 * g.exitRadius;
    if (this.reduced) this.draw();
  }

  _resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const { width, height } = this.canvas.getBoundingClientRect();
    this.w = width; this.h = height;
    this.canvas.width = Math.round(width * dpr);
    this.canvas.height = Math.round(height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (this.geo) this.draw();
  }

  _bindPointer() {
    let last = null;
    const c = this.canvas;
    c.addEventListener("pointerdown", (e) => { last = [e.clientX, e.clientY]; c.setPointerCapture(e.pointerId); });
    c.addEventListener("pointermove", (e) => {
      if (!last) return;
      this.yaw += (e.clientX - last[0]) * 0.008;
      this.pitch = Math.max(-1.2, Math.min(1.2, this.pitch + (e.clientY - last[1]) * 0.008));
      last = [e.clientX, e.clientY];
      this.lastInteract = performance.now();
      if (this.reduced) this.draw();
    });
    const end = () => (last = null);
    c.addEventListener("pointerup", end);
    c.addEventListener("pointercancel", end);
  }

  _loop(t) {
    const dt = Math.min((t - (this.tPrev ?? t)) / 1000, 0.05);
    this.tPrev = t;
    if (!this.reduced && this.visible && this.geo) {
      if (t - this.lastInteract > 2500) this.yaw += dt * 0.12;
      const speed = 0.25 + 0.12 * this.plume.Me; // faster exhaust, faster particles
      for (const p of this.particles) {
        p.s += dt * speed * (0.8 + 0.4 * p.u);
        if (p.s > 1) p.s -= 1;
      }
      this.draw();
    }
    requestAnimationFrame((tt) => this._loop(tt));
  }

  draw() {
    if (!this.geo || !this.w) return;
    const { ctx, w, h, geo, plume: st } = this;
    const total = this.fitLen;
    const centre = total / 2;
    const extentR = Math.max(geo.exitRadius, Math.min(this.plumeCap, st.Rj * 1.4), 2);
    const target = 0.82 * Math.min(w / total, h / (2.3 * extentR));
    this.scaleNow = this.scaleNow ? this.scaleNow + (target - this.scaleNow) * (this.reduced ? 1 : 0.15) : target;
    const cam = { dist: total * 3, cx: w / 2, cy: h / 2, scale: this.scaleNow };
    const mesh = { ...this.mesh, vertices: this.mesh.vertices.map(([x, y, z]) => [x - centre, y, z]) };
    const frame = buildFrame(mesh, { yaw: this.yaw, pitch: this.pitch, cam, cutaway: this.cutaway });

    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, w, h);
    const quad = (q) => {
      let v;
      if (this.cutaway) v = 35 + 200 * (geo.mach[q.ring] / this.maxMach); // inside: brighter = faster gas
      else v = 18 + 150 * q.shade;
      v = Math.round(v);
      ctx.beginPath();
      ctx.moveTo(q.pts[0][0], q.pts[0][1]);
      for (let i = 1; i < 4; i++) ctx.lineTo(q.pts[i][0], q.pts[i][1]);
      ctx.closePath();
      ctx.fillStyle = `rgb(${v},${v},${v})`;
      ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,0.10)";
      ctx.lineWidth = 0.6;
      ctx.stroke();
    };
    const far = frame.filter((q) => q.z <= 0), near = frame.filter((q) => q.z > 0);
    far.forEach(quad);
    this._drawPlume(cam, centre);
    near.forEach(quad);
  }

  _drawPlume(cam, centre) {
    const { ctx, plume: st } = this;
    const L = st.spacing, len = this.plumeLen, x0 = this.plumeStartX - centre;
    const P = (x, y, z) => project(rotate([x, y, z], this.yaw, this.pitch), cam);
    ctx.globalCompositeOperation = "lighter";
    for (const p of this.particles) {
      const s = p.s * len;
      const R = Math.min(this.plumeCap, Math.max(0.15 * st.Rstart, plumeRadius(st, s)));
      const r = p.u * R;
      const [sx, sy] = P(x0 + s, r * Math.cos(p.phi), r * Math.sin(p.phi));
      const k = Math.round(s / L);
      const knot = k >= 1 ? st.mismatch * Math.exp(-(((s - k * L) / (0.12 * L)) ** 2)) * Math.exp(-k / 3) : 0;
      const a = 0.5 * (1 - p.s) ** 1.6 + 0.5 * knot * (1 - p.u);
      if (a < 0.01) continue;
      ctx.fillStyle = `rgba(235,235,235,${a.toFixed(3)})`;
      ctx.fillRect(sx, sy, 1.6, 1.6);
    }
    // shock diamonds: bright knots on the axis, fading downstream
    for (let k = 1; k * L < len; k++) {
      const [sx, sy] = P(x0 + k * L, 0, 0);
      const rad = Math.max(5, 0.45 * Math.min(st.Rj, this.plumeCap) * cam.scale);
      const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, rad);
      const a = knotBrightness(k, st.mismatch);
      if (a < 0.01) continue;
      g.addColorStop(0, `rgba(255,255,255,${a})`);
      g.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = g;
      ctx.fillRect(sx - rad, sy - rad, 2 * rad, 2 * rad);
    }
    ctx.globalCompositeOperation = "source-over";
  }
}

// Brightness of the k-th shock-diamond knot: scales with the pressure mismatch (none for ideal exhaust), fades downstream.
export function knotBrightness(k, mismatch) {
  return 0.9 * mismatch * Math.exp(-(k - 1) / 3);
}
