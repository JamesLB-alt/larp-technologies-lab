# Is post-quantum crypto actually slow?

_Started 2026-12-09_

## Question
Is post-quantum crypto actually slow?

## Hypothesis
TODO(you): What do you expect to happen, and why? Write it BEFORE running anything.
A hypothesis you can't be wrong about isn't one.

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
Run `uv run python experiments/2026-12-09-is-post-quantum-crypto-actually-slow/run.py`, then paste the table / link the chart from `results/`.

## What surprised me
TODO(you): The most valuable section. What didn't match the hypothesis? What would you try next?
