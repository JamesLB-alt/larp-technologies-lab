# Is post-quantum crypto actually slow?

_Started 2026-12-09_

## Question
Is post-quantum crypto actually slow?

## Hypothesis
**Yes, faster.** I expect post-quantum crypto to beat the regular stuff on speed, not just be safer
against quantum computers. (Safer is what it's designed for, but this experiment can't measure that,
so it isn't part of the test.)

Fixed before running, measured as median CPU time for one handshake's worth of work:

- **Key exchange:** ML-KEM-768 is at least **2x faster** than X25519 (keygen + encaps + decaps).
- **Signatures:** ML-DSA-65 is at least **2x faster** than ECDSA P-256 (1 sign + 3 verifies, as in one handshake).
- **I'm wrong if** either one is less than 2x faster than the regular version it replaces.

## Setup
- Tools: OpenSSL (Homebrew build, version recorded with every run) on one M4 MacBook. No crypto is
  written here: every key, ciphertext, signature and timing comes from OpenSSL itself.
- Speed: `openssl speed`, single core, 1 second per measurement, repeated 5 times; the median is
  reported (whiskers on the chart show the fastest and slowest of the 5). Takes about 3-4 minutes.
- What is being compared:
  - Key exchange: X25519 and ECDH P-256 (classical) vs ML-KEM-512 / 768 / 1024 (post-quantum) and
    X25519MLKEM768, the hybrid that browsers use today.
  - Signatures: Ed25519, ECDSA P-256 and RSA-2048 (classical) vs ML-DSA-44 / 65 / 87 (post-quantum).
  - Sizes: public keys, ciphertexts and signatures, measured from throwaway keys OpenSSL made (deleted
    straight after). Checked against the published standards (FIPS 203 and 204). The hybrid's size is
    the sum of its two parts.
  - One handshake, three setups: classical (X25519 + ECDSA certificates), hybrid (X25519MLKEM768 +
    ECDSA), fully post-quantum (X25519MLKEM768 + ML-DSA-65). This is a **model**: it counts only the
    crypto bytes (two key shares, two certificates' keys and signatures, one handshake signature).
    Real TLS adds framing and certificate fields on top.
- How it is scored: CPU microseconds per handshake, bytes, and whether the bytes go over the
  14,600-byte first flight a server can send before waiting (over it = one extra network round trip).
  Then my own rule in `judge.py` decides whether each setup's extra cost *matters*.

## Results
One run (`0e2e750c`), OpenSSL 4.1.0, one M4 MacBook, single core, 5 repeats per benchmark
(the slowest repeat was within a few % of the fastest), 197 seconds in total.

**The hypothesis test** (median CPU time for one handshake's worth of work):

| Comparison | Regular | Post-quantum | Post-quantum is | Hypothesis said |
|---|---|---|---|---|
| Key exchange: X25519 vs ML-KEM-768 | 70 µs | 61 µs | **1.15x faster** | at least 2x faster: **wrong** |
| Signatures: ECDSA P-256 vs ML-DSA-65 | 107 µs | 504 µs | **4.7x slower** | at least 2x faster: **wrong** |

**One whole handshake** (model: crypto bytes only; "matters" = over 1 ms or over 1 KB extra, from `judge.py`):

| Setup | Crypto bytes | CPU per handshake | Extra round trips | Matters? |
|---|---|---|---|---|
| Classical (X25519 + ECDSA) | 404 | 178 µs | 0 | - |
| Hybrid (X25519MLKEM768 + ECDSA), what browsers use today | 2,676 | 239 µs | 0 | yes: +2,272 bytes |
| Fully post-quantum (X25519MLKEM768 + ML-DSA-65) | 16,167 | 635 µs | **1** | yes: +15,763 bytes |

- Key exchange: ML-KEM is genuinely fast, a little faster than X25519. The hybrid runs both, so it costs about twice either one alone (132 µs).
- Signatures are where post-quantum is slower: ML-DSA-65 signing takes 319 µs vs 11 µs for ECDSA.
- CPU never crossed the 1 ms line, even fully post-quantum. Bytes did: the fully post-quantum
  handshake goes over the 14,600-byte first flight, which costs an extra network round trip.
- Charts: `results/speed.png`, `results/sizes.png`, `results/handshake.png`.

## What surprised me
TODO(you): The most valuable section. What didn't match the hypothesis? What would you try next?
