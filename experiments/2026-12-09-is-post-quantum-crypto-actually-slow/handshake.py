"""A simple model of what the crypto adds to one TLS 1.3-style handshake.

Counts crypto bytes only: real TLS adds framing, extensions and certificate fields on top.
"""

# The server's first flight: typically 10 packets of ~1460 bytes before it must wait for a reply.
BUDGET = 14600

# setup -> (key exchange, certificate signatures)
SETUPS = {
    "classical": ("X25519", "ECDSA P-256"),
    "hybrid": ("X25519MLKEM768", "ECDSA P-256"),       # what browsers ship today
    "post-quantum": ("X25519MLKEM768", "ML-DSA-65"),
}


def handshake_bytes(kem_client: int, kem_server: int, sig_pk: int, sig: int) -> int:
    """Both key shares + leaf and intermediate certificate (each a public key and a signature)
    + the server's handshake signature (CertificateVerify)."""
    return kem_client + kem_server + 2 * (sig_pk + sig) + sig


def extra_round_trips(total_bytes: int, budget: int = BUDGET) -> int:
    """Extra waits caused by size. TCP slow start lets each flight be twice the last
    (budget, 2x, 4x...), so count the flights needed beyond the first."""
    flights, sent, window = 1, budget, budget
    while sent < total_bytes:
        window *= 2
        sent += window
        flights += 1
    return flights - 1


def pair_cost(kem: str, sig: str, speeds: dict, sizes: dict) -> dict:
    """Bytes, CPU microseconds and extra round trips for any key exchange + certificate signature pair.

    CPU per connection: a fresh key exchange (keygen + encaps + decaps), one signature from the
    server, and three verifications by the client (two certificates + the handshake signature).
    """
    k, s = speeds[kem], speeds[sig]
    us = sum(k[op]["median_us"] for op in ("keygen", "encaps", "decaps")) + s["sign"]["median_us"] + 3 * s["verify"]["median_us"]
    total = handshake_bytes(sizes[kem]["public_key"], sizes[kem]["ciphertext"],
                            sizes[sig]["public_key"], sizes[sig]["signature"])
    return {"bytes": total, "microseconds": us, "extra_round_trips": extra_round_trips(total)}


def setup_cost(name: str, speeds: dict, sizes: dict) -> dict:
    """pair_cost for one of the three named setups."""
    return pair_cost(*SETUPS[name], speeds, sizes)
