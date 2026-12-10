import { test } from "node:test";
import assert from "node:assert/strict";
import { DATA, REF, close } from "./ref.mjs";
import { cost, cpuMicros, extraRoundTrips, handshakeBytes, matters, pieces, waitingMs } from "../interactive/model.js";

const needsRef = { skip: REF ? false : "run through pytest (test_pqc_js.py) for Python reference values" };

test("every picker pair matches Python's bytes, CPU and round trips", needsRef, () => {
  assert.equal(REF.pairs.length, DATA.kems.length * DATA.sigs.length);
  for (const p of REF.pairs) {
    assert.equal(handshakeBytes(p.kem, p.sig, DATA), p.bytes, `${p.kem}+${p.sig}`);
    assert.equal(p.bytes, p.handshake_bytes);
    assert.ok(close(cpuMicros(p.kem, p.sig, DATA), p.microseconds), `${p.kem}+${p.sig} cpu`);
    assert.equal(cost(p.kem, p.sig, DATA).extraRoundTrips, p.extra_round_trips);
  }
});

test("round trips match Python at the slow-start edges", needsRef, () => {
  for (const [b, n] of REF.round_trips) assert.equal(extraRoundTrips(b, DATA.budget), n, `${b} bytes`);
});

test("matters matches judge.py at its edges", needsRef, () => {
  for (const [us, b, want] of REF.matters) assert.equal(matters(us, b, DATA.matters), want, `${us} us, ${b} B`);
});

test("presets reproduce the published setups", () => {
  for (const [name, s] of Object.entries(DATA.setups)) {
    const c = cost(s.kem, s.sig, DATA);
    assert.equal(c.bytes, s.bytes, name);
    assert.ok(close(c.microseconds, s.microseconds), name);
    assert.equal(c.extraRoundTrips, s.extra_round_trips, name);
  }
  const classical = cost(DATA.setups.classical.kem, DATA.setups.classical.sig, DATA);
  assert.equal(classical.extraBytes, 0);
  assert.equal(classical.extraMicroseconds, 0);
  assert.equal(classical.matters, false);
});

test("pieces are in send order and add up to the handshake bytes", () => {
  const ps = pieces("ML-KEM-768", "ML-DSA-65", DATA);
  assert.deepEqual(ps.map((p) => p.from), ["client", "server", "server", "server", "server", "server", "server"]);
  assert.equal(ps.reduce((a, p) => a + p.bytes, 0), handshakeBytes("ML-KEM-768", "ML-DSA-65", DATA));
  assert.ok(ps.every((p) => p.pq));
  assert.ok(pieces("X25519", "ECDSA P-256", DATA).every((p) => !p.pq));
  assert.equal(new Set(ps.map((p) => p.id)).size, ps.length);
});

test("hybrid key shares are two stuck-together pieces", () => {
  const ps = pieces("X25519MLKEM768", "ECDSA P-256", DATA);
  const client = ps.filter((p) => p.from === "client");
  assert.deepEqual(client.map((p) => [p.bytes, p.pq]), [
    [DATA.sizes["X25519"].public_key, false], [DATA.sizes["ML-KEM-768"].public_key, true]]);
  const serverShare = ps.slice(2, 4);
  assert.deepEqual(serverShare.map((p) => [p.bytes, p.pq]), [
    [DATA.sizes["X25519"].ciphertext, false], [DATA.sizes["ML-KEM-768"].ciphertext, true]]);
  assert.equal(ps.reduce((a, p) => a + p.bytes, 0), DATA.setups.hybrid.bytes);
});

test("waiting time is the base round trip plus the extra ones", () => {
  assert.equal(waitingMs(0, 50), 50);
  assert.equal(waitingMs(1, 50), 100);
});

test("every picker option has its ops and sizes", () => {
  for (const k of DATA.kems) for (const op of ["keygen", "encaps", "decaps"]) assert.ok(DATA.speeds[k][op], `${k} ${op}`);
  for (const s of DATA.sigs) for (const op of ["sign", "verify"]) assert.ok(DATA.speeds[s][op], `${s} ${op}`);
  for (const k of DATA.kems) for (const s of DATA.sigs) assert.ok(Number.isFinite(cost(k, s, DATA).microseconds), `${k}+${s}`);
});
