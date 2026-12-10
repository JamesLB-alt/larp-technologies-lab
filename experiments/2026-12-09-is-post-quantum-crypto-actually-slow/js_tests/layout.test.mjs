import { test } from "node:test";
import assert from "node:assert/strict";
import { DATA } from "./ref.mjs";
import { pieces } from "../interactive/model.js";
import { ackProgress, phases, progress, stack } from "../interactive/layout.js";

const toy = (sizes) => sizes.map((bytes, i) => ({ id: `p${i}`, name: `piece ${i}`, bytes, from: i ? "server" : "client", pq: false }));
const sumBy = (segs) => segs.reduce((m, s) => ((m[s.id] = (m[s.id] ?? 0) + s.bytes), m), {});

test("stacked segments touch and add up to the total", () => {
  const ps = pieces("X25519MLKEM768", "ML-DSA-65", DATA);
  const { segments } = stack(ps, DATA.budget);
  const total = ps.reduce((a, p) => a + p.bytes, 0);
  assert.equal(segments[0].y0, 0);
  assert.equal(segments.at(-1).y1, total);
  for (let i = 1; i < segments.length; i++) assert.equal(segments[i].y0, segments[i - 1].y1);
  for (const s of segments) assert.equal(s.y1 - s.y0, s.bytes);
  for (const s of segments) assert.equal(s.pieceBytes, ps.find((p) => p.id === s.id).bytes); // hover shows the whole piece
});

test("split conserves bytes across three flights", () => {
  const { segments, flights } = stack(toy([30, 90, 200]), 100);
  assert.equal(flights, 3);
  assert.deepEqual(segments.map((s) => [s.id, s.y0, s.y1, s.flight]), [
    ["p0", 0, 30, 1], ["p1", 30, 100, 1], ["p1", 100, 120, 2], ["p2", 120, 300, 2], ["p2", 300, 320, 3]]);
  assert.deepEqual(sumBy(segments), { p0: 30, p1: 90, p2: 200 });
});

test("exactly the budget is one flight; one byte more is two", () => {
  assert.equal(stack(toy([14600]), 14600).flights, 1);
  assert.equal(stack(toy([14600, 1]), 14600).flights, 2);
  assert.equal(stack(toy([]), 14600).flights, 1);
});

test("flight count matches the model's extra round trips for the presets", () => {
  for (const s of Object.values(DATA.setups))
    assert.equal(stack(pieces(s.kem, s.sig, DATA), DATA.budget).flights, 1 + s.extra_round_trips);
});

test("phases run back to back: client, flight 1, then ack + flight per extra flight", () => {
  const ph = phases(2);
  assert.deepEqual(ph.map((p) => p.name), ["client", "flight 1", "ack 2", "flight 2"]);
  assert.equal(ph[0].start, 0);
  for (let i = 1; i < ph.length; i++) assert.equal(ph[i].start, ph[i - 1].end);
  assert.deepEqual(phases(1).map((p) => p.name), ["client", "flight 1"]);
});

test("a segment moves only during its own phase", () => {
  const ph = phases(2);
  const client = { from: "client", flight: 1 }, second = { from: "server", flight: 2 };
  assert.equal(progress(client, 0, ph), 0);
  assert.equal(progress(client, 1, ph), 1);
  assert.equal(progress(second, 1.5, ph), 0);
  const f2 = ph.find((p) => p.name === "flight 2");
  const mid = progress(second, (f2.start + f2.end) / 2, ph);
  assert.ok(mid > 0 && mid < 1);
  assert.equal(progress(second, f2.end + 1, ph), 1);
});

test("reduced motion jumps to the end", () => {
  assert.equal(progress({ from: "server", flight: 2 }, 0, phases(2), true), 1);
});

test("the acknowledgement flies only during its own phase", () => {
  const ph = phases(2), ack = ph.find((p) => p.name === "ack 2");
  const mid = ackProgress(2, (ack.start + ack.end) / 2, ph);
  assert.ok(mid > 0 && mid < 1);
  assert.equal(ackProgress(2, ack.start - 0.1, ph), 0);
  assert.equal(ackProgress(2, ack.end + 0.1, ph), 0);
  assert.equal(ackProgress(2, mid, phases(1)), 0);
  assert.equal(ackProgress(2, (ack.start + ack.end) / 2, ph, true), 0);
});
