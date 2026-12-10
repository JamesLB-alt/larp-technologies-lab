"""How many bytes each algorithm puts on the wire, measured from keys OpenSSL actually made.

Keys are throwaway: made in a temporary folder that is deleted afterwards, never saved anywhere.
"""
import tempfile
from pathlib import Path

from bench import Runner

MESSAGE = bytes(range(32))  # what gets signed; the content doesn't matter, only the signature's size

# label -> genpkey arguments
_KEMS = {
    "X25519": ["-algorithm", "X25519"],
    "ECDH P-256": ["-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256"],
    "ML-KEM-512": ["-algorithm", "ML-KEM-512"],
    "ML-KEM-768": ["-algorithm", "ML-KEM-768"],
    "ML-KEM-1024": ["-algorithm", "ML-KEM-1024"],
}
_SIGS = {
    "Ed25519": ["-algorithm", "ED25519"],
    "ECDSA P-256": ["-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256"],
    "RSA-2048": ["-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048"],
    "ML-DSA-44": ["-algorithm", "ML-DSA-44"],
    "ML-DSA-65": ["-algorithm", "ML-DSA-65"],
    "ML-DSA-87": ["-algorithm", "ML-DSA-87"],
}
_HASHED = {"ECDSA P-256", "RSA-2048"}  # these sign a SHA-256 digest of the message


def _read(der: bytes, i: int) -> tuple[int, int, int]:
    """(tag, start of contents, end of contents) of the DER element at i."""
    if i + 2 > len(der):
        raise ValueError("truncated DER")
    tag, first = der[i], der[i + 1]
    i += 2
    if first < 0x80:
        length = first
    else:
        n = first & 0x7F
        if n == 0 or n > 4 or i + n > len(der):
            raise ValueError("bad DER length")
        length, i = int.from_bytes(der[i:i + n], "big"), i + n
    if i + length > len(der):
        raise ValueError("truncated DER")
    return tag, i, i + length


def spki_key_bytes(der: bytes) -> int:
    """Size of the raw public key inside a DER SubjectPublicKeyInfo (its BIT STRING, minus the pad byte)."""
    tag, start, end = _read(der, 0)
    if tag != 0x30:
        raise ValueError("not a SEQUENCE")
    tag, _, alg_end = _read(der, start)
    if tag != 0x30:
        raise ValueError("no algorithm identifier")
    tag, key_start, key_end = _read(der, alg_end)
    if tag != 0x03 or key_end != end or key_end - key_start < 1:
        raise ValueError("no public key BIT STRING")
    return key_end - key_start - 1


def hybrid_sizes(x25519: dict, mlkem768: dict) -> dict:
    """X25519MLKEM768 sends both shares side by side. This OpenSSL can't save hybrid keys, so: sum of parts."""
    return {k: x25519[k] + mlkem768[k] for k in ("public_key", "ciphertext")}


def measure_sizes(runner: Runner) -> dict[str, dict]:
    out: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(prefix="pqc-sizes-") as tmp:
        d = Path(tmp)

        def keygen(name: str, genpkey: list[str]) -> tuple[Path, int]:
            key, pub = d / f"{name}.pem", d / f"{name}.pub.der"
            runner(["genpkey", *genpkey, "-out", str(key)])
            runner(["pkey", "-in", str(key), "-pubout", "-outform", "DER", "-out", str(pub)])
            return key, spki_key_bytes(pub.read_bytes())

        for label, genpkey in _KEMS.items():
            name = label.replace(" ", "_")
            key, pk = keygen(name, genpkey)
            if label.startswith("ML-KEM"):
                pub_pem, ct = d / f"{name}.pub.pem", d / f"{name}.ct"
                runner(["pkey", "-in", str(key), "-pubout", "-out", str(pub_pem)])
                runner(["pkeyutl", "-encap", "-inkey", str(pub_pem), "-pubin",
                        "-out", str(ct), "-secret", str(d / f"{name}.ss")])
                out[label] = {"public_key": pk, "ciphertext": ct.stat().st_size}
            else:
                # Diffie-Hellman: the server's reply is just its own public share.
                out[label] = {"public_key": pk, "ciphertext": pk}

        msg = d / "message"
        msg.write_bytes(MESSAGE)
        for label, genpkey in _SIGS.items():
            name = label.replace(" ", "_")
            key, pk = keygen(name, genpkey)
            sig = d / f"{name}.sig"
            digest = ["-digest", "sha256"] if label in _HASHED else []
            runner(["pkeyutl", "-sign", "-rawin", *digest, "-inkey", str(key), "-in", str(msg), "-out", str(sig)])
            out[label] = {"public_key": pk, "signature": sig.stat().st_size}

    out["X25519MLKEM768"] = hybrid_sizes(out["X25519"], out["ML-KEM-768"])
    return out
