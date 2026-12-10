# Experiment: Is post-quantum crypto actually slow? — Design (short)

## Intent
LARP Technologies Lab experiment #2 (after the rocket nozzle), posted to the site when finished.
"Post-quantum crypto is slow and heavy" is a common belief. This experiment measures it on one
laptop (M4) with vetted implementations, then asks where the cost actually *matters*: in CPU time,
or in bytes on the wire. Useful context for Kyberline, but this is a lab write-up, not marketing.
Learning is built in: the user writes the hypothesis before anything runs and decides what "matters".

## Approaches
- **Homebrew OpenSSL CLI driven from Python (CHOSEN).** OpenSSL 4.1 at /opt/homebrew/bin/openssl
  already ships ML-KEM-512/768/1024, ML-DSA-44/65/87, X25519MLKEM768 and the classical algorithms.
  `openssl speed` gives ops/sec; `openssl genpkey`/`pkeyutl` produce real keys, ciphertexts and
  signatures to measure sizes. Zero new dependencies, no network, a vetted library.
- Python `cryptography` package: dropped. Not installed; adding it means a download and a new dependency.
- liboqs / liboqs-python: dropped. Compiled C dependency, heavier install, not needed.
- Writing our own ML-KEM: never. The lab does not implement crypto primitives.

## Goals
1. **Speed.** Single-core `openssl speed` (no `-multi`), short runs (`-seconds 1`), repeated 5 times,
   median reported as microseconds per operation, plus the spread.
   - Key exchange: X25519, ECDH P-256, ML-KEM-512/768/1024, hybrid X25519MLKEM768 (if `speed` accepts it).
     Ops: keygen, encapsulate/derive, decapsulate.
   - Signatures: Ed25519, ECDSA P-256, RSA-2048 (for perspective), ML-DSA-44/65/87. Ops: keygen, sign, verify.
2. **Size.** Bytes of public key, ciphertext / key share, and signature, measured from artifacts the
   CLI actually produced (throwaway keys in a temp dir, deleted after). Tests cross-check them against
   the published standard sizes (FIPS 203 / FIPS 204, e.g. ML-KEM-768 public key 1184 B, ciphertext
   1088 B; ML-DSA-65 public key 1952 B, signature 3309 B; Ed25519 public key 32 B, signature 64 B).
3. **Handshake model.** Simple arithmetic model of the crypto bytes in a TLS 1.3-style handshake:
   both key shares + certificate chain (leaf + intermediate: each a public key and a signature) +
   the handshake signature. Three setups:
   - classical (X25519 + ECDSA P-256 certs),
   - today's hybrid (X25519MLKEM768 + ECDSA P-256 certs),
   - fully post-quantum (X25519MLKEM768 + ML-DSA-65 certs).
   Compared against 1,500-byte packets and a typical first-flight budget of ~14,600 bytes (10 packets);
   going over that costs an extra network round trip. Clearly labelled as a model: real TLS adds
   framing, extensions and certificate fields not counted here.
4. **Charts** (results/): microseconds per operation (log scale), bytes per artifact, handshake bytes
   per setup with the 14,600-byte line drawn.
5. Logged with `log_run`; OpenSSL version and CPU recorded in the results so numbers are traceable.

## User writes (TODO(you))
1. Hypothesis in the README, before running: e.g. is ML-KEM slower or faster than X25519, by how much,
   and does fully post-quantum TLS go over the round-trip budget? Fixed numbers, and "I'm wrong if…".
2. `matters(extra_microseconds, extra_bytes)` in `judge.py`: when is the post-quantum cost big enough
   to matter to a real user? (CPU time per connection vs extra round trips: which threshold, which wins.)
   Tests pinned as xfail until written.
3. "What surprised me" after the run.

## Safety / non-goals
- No new dependencies, no downloads, no network (all benchmarks are local). Total run under ~3 minutes.
- Subprocess calls use a fixed OpenSSL path and argument lists (no shell). Keys are throwaway, made in a
  temp dir and deleted; never written to results/ or the repo.
- Not a security evaluation of OpenSSL, not a claim about any other machine, no attacks on anything.
- Interactive page: not now. Only if the results earn one, as its own design.

## Left to the builder
Folder name (via `lab new`), exact parsing of `openssl speed` output (with a saved-output test fixture),
chart styling, how the spread is shown, the exact byte counts for the handshake model's fixed overheads
(if any are added, they are listed in the README).
