// A tiny stand-in for the browser DOM: just enough for charts.js to build an SVG in node,
// and to count event listeners (so a leak shows up as a number).
export class FakeEl {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.listeners = {}; this.textContent = ""; this.style = {}; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  appendChild(c) { this.children.push(c); c.parentNode = this; return c; }
  append(...cs) { cs.forEach((c) => this.appendChild(c)); }
  replaceChildren(...cs) { this.children = []; cs.forEach((c) => this.appendChild(c)); }
  addEventListener(t, f) { (this.listeners[t] ??= []).push(f); }
  removeEventListener(t, f) { this.listeners[t] = (this.listeners[t] ?? []).filter((g) => g !== f); }
  dispatch(t, e = {}) { (this.listeners[t] ?? []).forEach((f) => f(e)); }
  getBoundingClientRect() { return { left: 0, top: 0, width: 640, height: 300 }; }
  find(pred) { if (pred(this)) return this; for (const c of this.children) { const r = c.find?.(pred); if (r) return r; } return null; }
}
export function installFakeDom() {
  globalThis.document = { createElementNS: (_ns, t) => new FakeEl(t), createElement: (t) => new FakeEl(t) };
}
