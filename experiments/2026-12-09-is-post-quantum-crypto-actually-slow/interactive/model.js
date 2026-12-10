// The handshake model from the write-up (handshake.py + judge.py), for the browser.
// Every number comes from results.json, exported from the real run. Tests check this against Python.

const HYBRID = { "X25519MLKEM768": ["X25519", "ML-KEM-768"] };
export const isPQ = (name) => name.includes("ML-") || name.includes("MLKEM");

// The handshake's pieces in the order they're sent.
export function pieces(kem, sig, data) {
  const out = [];
  const share = (from, field, label) => {
    for (const part of HYBRID[kem] ?? [kem]) {
      const suffix = HYBRID[kem] ? ` (${part} part)` : "";
      out.push({ id: `${from}-share-${part}`, name: `${label}${suffix}`, algo: part,
        bytes: data.sizes[part][field], from, pq: isPQ(part) });
    }
  };
  share("client", "public_key", "Client key share");
  share("server", "ciphertext", "Server key share");
  const s = data.sizes[sig];
  for (const cert of ["Leaf", "Intermediate"]) {
    const c = cert.toLowerCase();
    out.push({ id: `${c}-key`, name: `${cert} certificate: public key`, algo: sig, bytes: s.public_key, from: "server", pq: isPQ(sig) });
    out.push({ id: `${c}-sig`, name: `${cert} certificate: signature`, algo: sig, bytes: s.signature, from: "server", pq: isPQ(sig) });
  }
  out.push({ id: "handshake-sig", name: "Handshake signature", algo: sig, bytes: s.signature, from: "server", pq: isPQ(sig) });
  return out;
}

// Same formula as handshake.handshake_bytes: both shares + 2 certificates (key + signature) + 1 signature.
export function handshakeBytes(kem, sig, data) {
  const k = data.sizes[kem], s = data.sizes[sig];
  return k.public_key + k.ciphertext + 2 * (s.public_key + s.signature) + s.signature;
}

// TCP slow start: each flight can be twice the last (budget, 2x, 4x...). Extra flights = extra waits.
export function extraRoundTrips(total, budget) {
  let flights = 1, sent = budget, windowBytes = budget;
  while (sent < total) {
    windowBytes *= 2;
    sent += windowBytes;
    flights += 1;
  }
  return flights - 1;
}

// One handshake's CPU: a fresh key exchange, one signature, three verifications (summed as in Python).
export function cpuMicros(kem, sig, data) {
  const k = data.speeds[kem], s = data.speeds[sig];
  return k.keygen.median_us + k.encaps.median_us + k.decaps.median_us + s.sign.median_us + 3 * s.verify.median_us;
}

// judge.matters: over 1 ms of extra CPU or over 1 KB of extra bytes.
export const matters = (extraUs, extraBytes, rule) => extraUs > rule.cpu_limit_us || extraBytes > rule.bytes_limit;

export function cost(kem, sig, data) {
  const bytes = handshakeBytes(kem, sig, data), microseconds = cpuMicros(kem, sig, data);
  const base = data.setups.classical;
  const cb = handshakeBytes(base.kem, base.sig, data), cu = cpuMicros(base.kem, base.sig, data);
  const extraBytes = bytes - cb, extraMicroseconds = microseconds - cu;
  return { bytes, microseconds, extraRoundTrips: extraRoundTrips(bytes, data.budget), extraBytes, extraMicroseconds,
    matters: matters(extraMicroseconds, extraBytes, data.matters) };
}

// Time spent waiting on the network: the handshake's own round trip plus any extra ones.
export const waitingMs = (extraTrips, rttMs) => (1 + extraTrips) * rttMs;
