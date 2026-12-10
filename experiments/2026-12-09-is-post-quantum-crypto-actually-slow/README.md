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

![Crypto bytes in one handshake, against the first-flight budget](results/handshake.png)

![Microseconds per operation, classical vs post-quantum](results/speed.png)

![Bytes per key, ciphertext and signature](results/sizes.png)

## What surprised me
- **I was wrong twice, for two different reasons.** Key exchange really is fast: ML-KEM even beat
  X25519, just not by 2x. Signatures went the other way: ML-DSA was almost 5x *slower* than ECDSA.
  "Post-quantum" isn't one thing with one speed.
- **Signing is the slow part, not checking.** Verifying an ML-DSA signature is only about 2x slower
  than ECDSA. Signing is about 30x slower (319 µs vs 11 µs).
- **Speed was never the real problem.** Even fully post-quantum, one handshake used about 0.6 ms of
  CPU, under my 1 ms line. Nobody would feel that. What actually costs something is size: the fully
  post-quantum handshake goes over 14,600 bytes, and that means an extra trip across the network,
  which is way slower than any of the maths.
- **What browsers use today is almost free.** The hybrid only adds about 60 µs. The hard part of
  switching isn't the key exchange, it's the certificates: two ML-DSA keys and signatures are where
  most of the 16 KB comes from.
- **My own "matters" line might be too strict.** It flags the hybrid for being 2 KB bigger, even
  though that still fits in one flight with no extra round trip. The round trip is what people feel,
  so 1 KB was probably the wrong line.
- **Old RSA has the fastest check on the whole chart.** RSA verifies in about 8 µs, but making an RSA
  key took about 24 ms, way slower than anything else here.
- **The real handshake is even bigger than my model.** It only counts the crypto bytes, and real
  certificates carry extra fields on top, so the fully post-quantum version would go over the
  budget even sooner.

**Next:** try the smaller ML-DSA-44 in the certificates and see if it fits under the budget. Then
measure a real TLS handshake locally (OpenSSL client and server on this laptop) instead of my model,
and try the same benchmark on a phone, where both CPU and network are slower.
