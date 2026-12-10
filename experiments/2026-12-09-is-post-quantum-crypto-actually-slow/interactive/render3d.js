// Hand-written 3D for the handshake: a laptop, a server, a see-through first-flight box and byte-sized slabs.
// Flat (Lambert) shading in greys, painter's-sorted faces. No libraries.
// rotate / project / quadNormal / shade are copied from the rocket experiment's render3d.js (same behaviour).
import { ackProgress, phases, progress } from "./layout.js";

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const norm = (v) => {
  const l = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / l, v[1] / l, v[2] / l];
};
const LIGHT = norm([-0.4, 0.6, 0.7]);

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

// An axis-aligned box; faces wound so their normals point outward.
export function box(min, max) {
  const [x0, y0, z0] = min, [x1, y1, z1] = max;
  const vertices = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]];
  const quads = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 4, 7, 3], [1, 2, 6, 5], [0, 1, 5, 4], [3, 7, 6, 2]];
  return { vertices, quads };
}

// Every visible face of every box, projected, shaded and sorted far to near.
export function sceneQuads(objects, { yaw, pitch, cam }) {
  const eye = [0, 0, cam.dist];
  const out = [];
  for (const object of objects) {
    const b = box(object.min, object.max);
    const rv = b.vertices.map((v) => rotate(v, yaw, pitch));
    for (const q of b.quads) {
      const r = q.map((i) => rv[i]);
      const n = quadNormal(r[0], r[1], r[2], r[3]);
      const centre = [0, 1, 2].map((k) => (r[0][k] + r[1][k] + r[2][k] + r[3][k]) / 4);
      if (dot(n, sub(eye, centre)) <= 0) continue; // facing away
      const pts = r.map((v) => project(v, cam));
      out.push({ pts, depth: (pts[0][2] + pts[1][2] + pts[2][2] + pts[3][2]) / 4, light: shade(n), object });
    }
  }
  return out.sort((a, b) => b.depth - a.depth);
}

export function insidePolygon([x, y], pts) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

// World units per byte. At 1x the scale shrinks (if needed) so the tallest possible pick still fits
// under the ceiling, keeping every slab strictly proportional; 10x multiplies it for the small ones.
export function heightScale({ budget, maxBytes, zoom, boxHeight, ceil }) {
  return Math.min(boxHeight / budget, maxBytes > 0 ? ceil / maxBytes : Infinity) * zoom;
}

// Bytes that sit above the ceiling at this scale (drawn cut off, so the page says how many).
export function clippedBytes(segments, upb, ceil) {
  const limit = ceil / upb;
  return segments.reduce((a, s) => a + Math.max(0, s.y1 - Math.max(s.y0, limit)), 0);
}

// ---------- the scene ----------
const BOX_X = [2.2, 4.4], BOX_Z = [-1, 1];
const SLAB_X = [2.45, 4.15], SLAB_Z = [-0.75, 0.75];
const BOX_H = 5;   // world units for the 14,600-byte budget at 1x
const CEIL = 6.3;  // nothing is drawn taller than this (10x zoom runs off the top)
const CLIENT_AT = [-6.4, 1.2, 0], SERVER_AT = [6.6, 2.2, 0];
const FIXED = [
  { min: [-8, 0, -1.2], max: [-5, 0.16, 1.2], ref: "laptop", base: 70 },
  { min: [-8, 0.16, -1.15], max: [-7.84, 2.1, 1.15], ref: "laptop", base: 85 },
  { min: [5.6, 0, -1.1], max: [7.6, 4.2, 1.1], ref: "server", base: 60 },
];
const PHASE_TEXT = (name, flights) => ({
  client: "→ the client sends its key share",
  "flight 1": "← the server's first flight (up to 14,600 bytes)",
  done: flights > 1 ? `done · ${flights - 1} extra round trip${flights > 2 ? "s" : ""}` : "done · fits in one flight",
}[name] ?? (name.startsWith("ack") ? "→ the client acknowledges: send more" : `← flight ${name.split(" ")[1]}: the overflow`));

const lerp = (a, b, t) => a + (b - a) * t;

export class HandshakeView {
  constructor(canvas, { reducedMotion = false } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.reduced = reducedMotion;
    this.yaw = -0.32;
    this.pitch = 0.32;
    this.scene = null;
    this.t0 = performance.now();
    this.hover = null;
    this.hoverCb = () => {};
    this.lastQuads = [];
    this.lastInteract = -1e9;
    this._hatch = null;
    this._resize();
    new ResizeObserver(() => this._resize()).observe(canvas);
    this._pointer();
    if (!this.reduced) requestAnimationFrame((t) => this._loop(t));
  }

  // replay = false keeps the animation where it is (e.g. when only the zoom changes).
  setScene(scene, replay = true) {
    this.scene = { ...scene, phaseList: phases(scene.flights) };
    if (replay) this.replay();
    else this.draw();
  }

  replay() {
    this.t0 = performance.now();
    this.draw();
  }

  onHover(cb) {
    this.hoverCb = cb;
  }

  _resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const { width, height } = this.canvas.getBoundingClientRect();
    this.w = Math.max(1, width);
    this.h = Math.max(1, height);
    this.canvas.width = Math.round(this.w * dpr);
    this.canvas.height = Math.round(this.h * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.draw();
  }

  _pointer() {
    const c = this.canvas;
    let drag = null;
    c.addEventListener("pointerdown", (e) => {
      drag = { x: e.clientX, y: e.clientY, yaw: this.yaw, pitch: this.pitch };
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener("pointermove", (e) => {
      if (drag) {
        this.yaw = drag.yaw + (e.clientX - drag.x) * 0.008;
        this.pitch = Math.min(0.95, Math.max(0.02, drag.pitch + (e.clientY - drag.y) * 0.006));
        this.lastInteract = performance.now();
        this.draw();
        return;
      }
      const r = c.getBoundingClientRect();
      this._hoverAt([e.clientX - r.left, e.clientY - r.top]);
    });
    const end = (e) => {
      if (drag && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4) {
        const r = c.getBoundingClientRect();
        this._hoverAt([e.clientX - r.left, e.clientY - r.top]); // a tap picks a slab on touch screens
      }
      drag = null;
    };
    c.addEventListener("pointerup", end);
    c.addEventListener("pointercancel", () => (drag = null));
    // A finger "leaves" right after every tap, so only a mouse leaving clears the pick.
    c.addEventListener("pointerleave", (e) => {
      if (e.pointerType === "mouse") this._setHover(null);
    });
  }

  _hoverAt(p) {
    for (let i = this.lastQuads.length - 1; i >= 0; i--) {
      const q = this.lastQuads[i];
      if (insidePolygon(p, q.pts)) return this._setHover(q.object.seg ?? null);
    }
    this._setHover(null);
  }

  _setHover(seg) {
    const key = seg ? `${seg.id}:${seg.flight}` : null;
    if (key === (this.hover ? `${this.hover.id}:${this.hover.flight}` : null)) return;
    this.hover = seg;
    this.hoverCb(seg);
    this.draw();
  }

  _loop(now) {
    if (now - this.lastInteract > 2500) this.yaw += (-0.32 + 0.3 * Math.sin(now / 6000) - this.yaw) * 0.02;
    this.draw(now);
    requestAnimationFrame((t) => this._loop(t));
  }

  _elapsed(now = performance.now()) {
    return (now - this.t0) / 1000;
  }

  _objects(t) {
    const s = this.scene;
    const objs = FIXED.map((o) => ({ ...o }));
    if (!s) return objs;
    const upb = this._upb();
    for (const seg of s.segments) {
      const p = progress(seg, t, s.phaseList, this.reduced);
      if (p <= 0) continue;
      const y0 = seg.y0 * upb, y1 = Math.min(seg.y1 * upb, CEIL);
      if (y0 >= CEIL) continue;
      const h = y1 - y0;
      const target = [(SLAB_X[0] + SLAB_X[1]) / 2, (y0 + y1) / 2, 0];
      const from = seg.from === "client" ? CLIENT_AT : SERVER_AT;
      const c = [lerp(from[0], target[0], p), lerp(from[1], target[1], p) + Math.sin(Math.PI * p) * 1.6, 0];
      const hw = (SLAB_X[1] - SLAB_X[0]) / 2, hd = (SLAB_Z[1] - SLAB_Z[0]) / 2;
      objs.push({ min: [c[0] - hw, c[1] - h / 2, -hd], max: [c[0] + hw, c[1] + h / 2, hd], seg, base: seg.pq ? 122 : 217 });
    }
    for (let k = 2; k <= s.flights; k++) {
      const a = ackProgress(k, t, s.phaseList, this.reduced);
      if (a <= 0) continue;
      const x = lerp(CLIENT_AT[0], SERVER_AT[0], a), y = 1 + Math.sin(Math.PI * a) * 1.2;
      objs.push({ min: [x - 0.18, y - 0.18, -0.18], max: [x + 0.18, y + 0.18, 0.18], ref: "ack", base: 242 });
    }
    return objs;
  }

  _upb() {
    const s = this.scene;
    return heightScale({ budget: s.budget, maxBytes: s.maxBytes ?? 0, zoom: s.zoom, boxHeight: BOX_H, ceil: CEIL });
  }

  _hatchPattern() {
    if (this._hatch) return this._hatch;
    const c = document.createElement("canvas");
    c.width = c.height = 8;
    const g = c.getContext("2d");
    g.strokeStyle = "rgba(0,0,0,0.35)";
    g.lineWidth = 1.2;
    g.beginPath();
    g.moveTo(0, 8);
    g.lineTo(8, 0);
    g.stroke();
    this._hatch = this.ctx.createPattern(c, "repeat");
    return this._hatch;
  }

  draw(now = performance.now()) {
    const { ctx, w, h } = this;
    if (!ctx) return;
    const cam = { cx: w / 2, cy: h * 0.8, scale: Math.min(w / 15.5, h / 8.6), dist: 40 };
    const view = { yaw: this.yaw, pitch: this.pitch, cam };
    const t = this._elapsed(now);
    ctx.clearRect(0, 0, w, h);
    this._ground(view);

    const quads = sceneQuads(this._objects(t), view);
    for (const q of quads) {
      const g = Math.round(q.object.base * (0.35 + 0.65 * q.light));
      ctx.beginPath();
      q.pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      ctx.fillStyle = `rgb(${g},${g},${g})`;
      ctx.fill();
      if (q.object.seg?.pq) {
        ctx.fillStyle = this._hatchPattern();
        ctx.fill();
      }
      const hot = this.hover && q.object.seg && q.object.seg.id === this.hover.id;
      const overflow = q.object.seg?.flight > 1; // didn't fit in the first flight: outlined bright
      ctx.strokeStyle = hot || overflow ? "#f2f2f2" : q.object.seg ? "rgba(0,0,0,0.75)" : "rgba(255,255,255,0.22)";
      ctx.lineWidth = hot ? 1.8 : overflow ? 1.3 : 0.8;
      ctx.stroke();
    }
    this.lastQuads = quads;
    this._budgetBox(view);
    this._labels(view, t);
  }

  _line(a, b, view) {
    const [x0, y0] = project(rotate(a, view.yaw, view.pitch), view.cam);
    const [x1, y1] = project(rotate(b, view.yaw, view.pitch), view.cam);
    this.ctx.moveTo(x0, y0);
    this.ctx.lineTo(x1, y1);
  }

  _ground(view) {
    const ctx = this.ctx;
    ctx.beginPath();
    for (let x = -9; x <= 9; x += 1) this._line([x, 0, -2.5], [x, 0, 2.5], view);
    for (let z = -2.5; z <= 2.5; z += 1.25) this._line([-9, 0, z], [9, 0, z], view);
    ctx.strokeStyle = "rgba(255,255,255,0.06)";
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  _budgetBox(view) {
    const s = this.scene;
    if (!s) return;
    const ctx = this.ctx;
    const top = s.budget * this._upb(), shown = Math.min(top, CEIL);
    const [x0, x1] = BOX_X, [z0, z1] = BOX_Z;
    ctx.beginPath();
    for (const [x, z] of [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]) this._line([x, 0, z], [x, shown, z], view);
    const ring = (y) => {
      this._line([x0, y, z0], [x1, y, z0], view);
      this._line([x1, y, z0], [x1, y, z1], view);
      this._line([x1, y, z1], [x0, y, z1], view);
      this._line([x0, y, z1], [x0, y, z0], view);
    };
    ring(0);
    if (top <= CEIL) ring(top);
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = "rgba(242,242,242,0.85)";
    ctx.lineWidth = 1.1;
    ctx.stroke();
    ctx.setLineDash([]);
    // label sits to the left of the box, level with its top (or the visible part at 10x)
    const [lx, ly] = project(rotate([x0, shown, z1], view.yaw, view.pitch), view.cam);
    ctx.font = '11px "Space Mono", ui-monospace, monospace';
    ctx.fillStyle = "#f2f2f2";
    ctx.textAlign = "right";
    ctx.fillText("FIRST FLIGHT · 14,600 B", lx - 10, ly + 4);
    if (top > CEIL) ctx.fillText("↑ off scale at 10×", lx - 10, ly + 20);
    const cut = clippedBytes(s.segments, this._upb(), CEIL);
    if (cut > 0) ctx.fillText(`↑ ${Math.round(cut).toLocaleString("en-US")} B more above`, lx - 10, ly + (top > CEIL ? 36 : 20));
  }

  _labels(view, t) {
    const ctx = this.ctx;
    ctx.font = '11px "Space Mono", ui-monospace, monospace';
    ctx.fillStyle = "rgba(242,242,242,0.6)";
    ctx.textAlign = "center";
    for (const [text, p] of [["CLIENT", [-6.5, -0.6, 0]], ["SERVER", [6.6, -0.6, 0]]]) {
      const [x, y] = project(rotate(p, view.yaw, view.pitch), view.cam);
      ctx.fillText(text, x, y);
    }
    const s = this.scene;
    if (!s) return;
    const ph = s.phaseList.find((p) => t >= p.start && t < p.end);
    const name = this.reduced || !ph ? "done" : ph.name;
    ctx.textAlign = "left";
    ctx.fillStyle = "#f2f2f2";
    ctx.fillText(PHASE_TEXT(name, s.flights), 16, 24);
    if (this.hover) {
      const hv = this.hover;
      ctx.fillStyle = "rgba(242,242,242,0.75)";
      ctx.fillText(`${hv.name} · ${hv.pieceBytes.toLocaleString("en-US")} B${hv.flight > 1 ? " · in flight " + hv.flight : ""}`, 16, 44);
    }
  }
}
