// Where each slab sits and when it moves. Heights are in bytes: the first-flight box is `budget` tall,
// and TCP slow start lets flight k carry budget * 2^(k-1) bytes.

const flightTop = (k, budget) => budget * (2 ** k - 1); // bytes sent by the end of flight k

function flightAt(y, budget) {
  let k = 1;
  while (y >= flightTop(k, budget)) k += 1;
  return k;
}

// Stack pieces bottom-up in send order; a piece crossing a flight boundary is cut into segments.
export function stack(pieces, budget) {
  const segments = [];
  let y = 0;
  for (const p of pieces) {
    let left = p.bytes;
    while (left > 0) {
      const flight = flightAt(y, budget);
      const take = Math.min(left, flightTop(flight, budget) - y);
      segments.push({ id: p.id, name: p.name, algo: p.algo, pq: p.pq, from: p.from, pieceBytes: p.bytes, bytes: take, y0: y, y1: y + take, flight });
      y += take;
      left -= take;
    }
  }
  return { segments, flights: Math.max(1, ...segments.map((s) => s.flight)) };
}

const CLIENT = 1.0, FLIGHT = 1.0, ACK = 0.6; // seconds

// The handshake as a timeline: the client's share, the server's first flight, then ack + flight per extra one.
export function phases(flights) {
  const out = [{ name: "client", start: 0, end: CLIENT }];
  let t = CLIENT;
  for (let k = 1; k <= flights; k++) {
    if (k > 1) {
      out.push({ name: `ack ${k}`, start: t, end: t + ACK });
      t += ACK;
    }
    out.push({ name: `flight ${k}`, start: t, end: t + FLIGHT });
    t += FLIGHT;
  }
  return out;
}

const ease = (x) => x * x * (3 - 2 * x);

// 0 before the segment's phase, eased 0 -> 1 during it, 1 after. Reduced motion: always arrived.
export function progress(segment, t, phaseList, reduced = false) {
  if (reduced) return 1;
  const name = segment.from === "client" ? "client" : `flight ${segment.flight}`;
  const ph = phaseList.find((p) => p.name === name);
  if (!ph || t <= ph.start) return 0;
  if (t >= ph.end) return 1;
  return ease((t - ph.start) / (ph.end - ph.start));
}

// Progress of the acknowledgement that opens flight k (0 when there's none).
export function ackProgress(k, t, phaseList, reduced = false) {
  const ph = phaseList.find((p) => p.name === `ack ${k}`);
  if (!ph || reduced) return 0;
  if (t <= ph.start || t >= ph.end) return 0;
  return (t - ph.start) / (ph.end - ph.start);
}
