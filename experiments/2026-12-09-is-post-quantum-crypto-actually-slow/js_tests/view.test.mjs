// HandshakeView needs a canvas; these stubs give it just enough to run in node.
import { test } from "node:test";
import assert from "node:assert/strict";
import { HandshakeView, clippedBytes, heightScale } from "../interactive/render3d.js";

const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {} })), set: (t, k, v) => ((t[k] = v), true) });
function fakeCanvas() {
  const listeners = {};
  return {
    listeners,
    getContext: () => ctx,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 400, height: 300 }),
    addEventListener: (t, f) => (listeners[t] ??= []).push(f),
    setPointerCapture() {},
    fire(t, e) { (listeners[t] ?? []).forEach((f) => f(e)); },
  };
}
globalThis.window = { devicePixelRatio: 1 };
globalThis.ResizeObserver = class { observe() {} };
globalThis.requestAnimationFrame = () => 0;
globalThis.document = { createElement: () => ({ getContext: () => ctx }) };

function viewWithSlab() {
  const canvas = fakeCanvas();
  const view = new HandshakeView(canvas, { reducedMotion: true });
  const seg = { id: "handshake-sig", name: "Handshake signature", pieceBytes: 70, flight: 1 };
  view.draw = () => {}; // keep the hand-placed slab below in lastQuads
  view.lastQuads = [{ pts: [[100, 100], [200, 100], [200, 200], [100, 200]], object: { seg } }];
  return { canvas, view };
}

test("a tap on a slab keeps its info after the finger lifts", () => {
  const { canvas, view } = viewWithSlab();
  const at = { clientX: 150, clientY: 150, pointerId: 1, pointerType: "touch" };
  canvas.fire("pointerdown", at);
  canvas.fire("pointerup", at);
  canvas.fire("pointerleave", { pointerType: "touch" });
  assert.equal(view.hover?.id, "handshake-sig");
});

test("the mouse leaving the canvas clears the hover", () => {
  const { canvas, view } = viewWithSlab();
  canvas.fire("pointermove", { clientX: 150, clientY: 150, pointerType: "mouse" });
  assert.equal(view.hover?.id, "handshake-sig");
  canvas.fire("pointerleave", { pointerType: "mouse" });
  assert.equal(view.hover, null);
});

test("at 1x every picker pair fits under the ceiling, proportionally", () => {
  const upb = heightScale({ budget: 14600, maxBytes: 22201, zoom: 1, boxHeight: 5, ceil: 6.3 });
  assert.ok(22201 * upb <= 6.3 + 1e-9);
  assert.ok(14600 * upb <= 5 + 1e-9);
  const small = heightScale({ budget: 14600, maxBytes: 1000, zoom: 1, boxHeight: 5, ceil: 6.3 });
  assert.equal(small, 5 / 14600); // nothing tall: the box keeps its normal height
  assert.equal(heightScale({ budget: 14600, maxBytes: 1000, zoom: 10, boxHeight: 5, ceil: 6.3 }), (5 / 14600) * 10);
});

test("bytes above the ceiling are counted so the page can say so", () => {
  const segs = [{ y0: 0, y1: 100 }, { y0: 100, y1: 300 }];
  assert.equal(clippedBytes(segs, 0.01, 2), 100); // ceiling at 200 bytes
  assert.equal(clippedBytes(segs, 0.001, 2), 0);
});
