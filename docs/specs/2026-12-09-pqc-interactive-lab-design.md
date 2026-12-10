# Interactive lab page for the PQC speed experiment — Design

## Intent
The user liked the rocket experiment's interactive 3D lab and wants the same for experiment #2
("Is post-quantum crypto actually slow?"), matching the LARP site theme. They handed the look to the
builder ("whichever looks cooler"). The page should make the experiment's finding *visible*:
post-quantum crypto barely costs CPU; it costs **bytes**, and enough bytes cost an extra network round
trip. Every number on the page comes from the real run (`0e2e750c`), nothing invented.

## Approaches
- **A 3D handshake, pieces as byte-sized blocks (CHOSEN).** A laptop (client) and a server face each
  other; the handshake's pieces fly across as slabs whose height is their real byte count and stack
  inside a see-through "first flight" box exactly 14,600 bytes tall. Post-quantum overflows the box and
  needs a second trip. Animates the actual finding.
- Keys as standalone 3D blocks (volume = bytes): striking but just a 3D size chart. Folded into the
  chosen approach as the slabs.
- A rotating lattice explaining why ML-KEM is quantum-safe: pretty, but about the maths, not what was
  measured. Dropped.
- Renderer: hand-written canvas 2D (reuse the rocket's technique: projection, Lambert flat shading,
  painter's sort, faint wireframe). WebGL / three.js dropped: more code to trust, new third-party code,
  little gain in greyscale.

## Where it lives
`experiments/2026-12-09-is-post-quantum-crypto-actually-slow/interactive/` with `lab.js` (entry),
`lab.css`, `results.json`, and focused modules. The existing site builder already turns that into
`posts/<slug>/lab.html` (3D stage + controls left, full write-up right) and adds the
"Open the interactive lab →" link. No site builder change. CSP unchanged (`script-src 'self'`,
ES modules, same-origin JSON only).

## The 3D scene
- **Objects:** a laptop (client, left) and a server tower (right), simple shaded boxes with faint
  wireframe, greyscale, slow auto-rotate, drag to rotate. Between them, on the server side, the
  see-through **first-flight box**: fixed footprint, height = 14,600 bytes, dashed edges, labelled.
- **Slabs:** every handshake piece is a slab with a fixed footprint and height proportional to its bytes
  (so stacked height = total bytes, and "over the top of the box" = over budget). Pieces:
  client key share; server key share; leaf certificate key + signature; intermediate certificate key +
  signature; handshake signature (CertificateVerify). Classical pieces light grey, post-quantum pieces
  darker grey with a hatch, so the difference reads without colour. Hover/tap a slab: name + bytes.
- **Play a handshake:** the client's key share flies to the server; the server's reply slabs stack into
  the box; whatever doesn't fit waits on top; a small acknowledgement flies back to the server (one round
  trip) and the overflow flies in a second flight. A clock shows network time (round trips × RTT) next to
  CPU time (measured), so 0.6 ms of CPU sits beside e.g. +50 ms of waiting. "Replay" button.
  With `prefers-reduced-motion`: no auto-rotate, the handshake jumps between end states.

## Controls and readouts
- **Presets:** classical, hybrid (today's browsers), post-quantum: the three setups in the write-up.
- **Build your own:** key exchange (X25519, ML-KEM-512/768/1024, X25519MLKEM768; ECDH P-256 is left out because
  the run only measured its `derive` step, so its handshake CPU would have to be invented) and
  certificate signature (Ed25519, ECDSA P-256, RSA-2048, ML-DSA-44/65/87). This lets a visitor try the
  write-up's "Next" question (does ML-DSA-44 fit?) using the run's measured sizes and speeds.
- **Round-trip time** slider, 10–300 ms, default 50 ms, labelled "your network" (not a claim about any
  real network).
- **Readouts:** crypto bytes, extra bytes vs classical, extra round trips, CPU µs per handshake (measured),
  extra CPU vs classical, extra waiting (round trips × RTT), and "matters?" using the user's own rule
  from `judge.py` (over 1 ms extra CPU or over 1 KB extra bytes), with the rule spelled out.
- The model's limits stay on the page: "crypto bytes only; real TLS adds more"; hybrid size is a sum of parts.

## Calls made after the builder check (builder's calls, approved with this doc)
- **Client key share counts toward the box**, exactly as in `handshake.py` and the published write-up
  (so every number matches the post). Its slab lands at the bottom of the stack, and the box's label
  says "crypto bytes in the handshake vs first-flight budget (the write-up's model)". The page notes
  that real TLS budgets only the server's reply; for the three presets this changes no verdict.
- **Tiny slabs:** heights stay strictly proportional to bytes. A **zoom toggle (1× / 10×)** rescales
  bytes-to-height; at 10× the box's top goes off-scale and is drawn broken, with its 14,600 label kept.
  The readout panel also lists every piece with its bytes, so nothing depends on hovering a thin slab.
- **Hybrid key shares** are drawn as two stuck-together slabs: the X25519 part (classical shade) and
  the ML-KEM-768 part (post-quantum shade).
- **The clock** shows total waiting: 1 base round trip + extra round trips, each × RTT.

## Report side: interactive charts (hand-written SVG, site theme)
1. **Speed per operation:** log-scale bars (classical light, post-quantum dark), hover = median, min–max;
   the bars for the currently picked algorithms are highlighted.
2. **Handshake bytes:** one bar per preset plus the current custom pick, budget line at 14,600, hover
   readout; synced to the controls.
The write-up's static PNGs stay in the normal post; the lab page shows the interactive versions.

## Data
`run.py` gains `_export_for_browser` writing `interactive/results.json`: speeds (median/min/max),
sizes, the three setups, budget, matters thresholds, OpenSSL version, CPU/OS, and the reference
setup costs; no run id (like the rocket page). For this run it is generated once from the committed
`results/metrics.json` (no re-run, so the write-up's numbers stay exactly as published).
The JS handshake model mirrors `handshake.py` and `judge.py` and is tested against Python's numbers.

## Testing
- `node --test` unit tests in `js_tests/` (not published), run from pytest via subprocess (skipped with
  a message if node is missing), same pattern as the rocket: handshake bytes / round trips / CPU sums vs
  Python for every preset and a sample of custom pairs; matters rule edges; slab layout (stacked heights
  add up, overflow split at the box top); renderer maths reused from the rocket's tests.
- Python test: exported `results.json` matches `metrics.json`; site build creates `lab.html` and
  publishes only the whitelisted files.
- Browser check in the local preview: console clean, presets, pickers, replay, hover, RTT slider,
  phone width, reduced motion.

## Non-goals / anti-goals
- No new dependencies, no CDN, no analytics, nothing sent anywhere; no change to results or write-up.
- No numbers that aren't from the run or from the user's rule; no claims about real networks or devices.
- Not a TLS simulator: one handshake, crypto bytes only, as in the write-up.

## Deploy
After the browser check: PR, then merge + `deploy.sh` only when the user says so; verify the live page
and headers.

## Left to the builder
Exact object shapes, camera, animation timing, slab footprint and hatch style, chart sizes, which file
holds what (renderer may be copied from the rocket's `render3d.js` and trimmed), slider steps.
