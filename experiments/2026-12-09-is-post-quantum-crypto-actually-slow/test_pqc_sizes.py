"""Sizes come from real OpenSSL output; the standards (FIPS 203 / 204) are the cross-check."""
import os
from pathlib import Path

import pytest

from bench import make_runner
from sizes import hybrid_sizes, measure_sizes, spki_key_bytes

OPENSSL = "/opt/homebrew/bin/openssl"
needs_openssl = pytest.mark.skipif(not Path(OPENSSL).exists(), reason="needs Homebrew OpenSSL")


def _der(tag: int, body: bytes) -> bytes:
    n = len(body)
    if n < 0x80:
        length = bytes([n])
    else:
        raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
        length = bytes([0x80 | len(raw)]) + raw
    return bytes([tag]) + length + body


def _spki(key: bytes) -> bytes:
    alg = _der(0x30, _der(0x06, bytes([0x2B, 0x65, 0x6E])))  # OID 1.3.101.110 (X25519)
    return _der(0x30, alg + _der(0x03, b"\x00" + key))


def test_pqc_spki_short_and_long_form():
    assert spki_key_bytes(_spki(b"\x01" * 32)) == 32
    assert spki_key_bytes(_spki(b"\x01" * 1184)) == 1184  # long-form lengths


def test_pqc_spki_rejects_garbage():
    for bad in (b"", b"\x30\x05abc", b"\x04\x01\x00", _der(0x30, _der(0x30, b""))):
        with pytest.raises(ValueError):
            spki_key_bytes(bad)


def test_pqc_hybrid_is_sum_of_parts():
    x = {"public_key": 32, "ciphertext": 32}
    k = {"public_key": 1184, "ciphertext": 1088}
    assert hybrid_sizes(x, k) == {"public_key": 1216, "ciphertext": 1120}


@needs_openssl
def test_pqc_real_sizes_match_the_standards():
    s = measure_sizes(make_runner(OPENSSL))
    # FIPS 203 (ML-KEM)
    assert s["ML-KEM-512"] == {"public_key": 800, "ciphertext": 768}
    assert s["ML-KEM-768"] == {"public_key": 1184, "ciphertext": 1088}
    assert s["ML-KEM-1024"] == {"public_key": 1568, "ciphertext": 1568}
    # FIPS 204 (ML-DSA)
    assert s["ML-DSA-44"] == {"public_key": 1312, "signature": 2420}
    assert s["ML-DSA-65"] == {"public_key": 1952, "signature": 3309}
    assert s["ML-DSA-87"] == {"public_key": 2592, "signature": 4627}
    assert s["X25519"] == {"public_key": 32, "ciphertext": 32}
    assert s["X25519MLKEM768"] == {"public_key": 1216, "ciphertext": 1120}
    assert s["ECDH P-256"] == {"public_key": 65, "ciphertext": 65}
    assert s["Ed25519"] == {"public_key": 32, "signature": 64}
    assert s["ECDSA P-256"]["public_key"] == 65 and 68 <= s["ECDSA P-256"]["signature"] <= 72  # DER, varies
    assert s["RSA-2048"]["signature"] == 256


@needs_openssl
def test_pqc_sizes_leave_no_key_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    made = []
    real = make_runner(OPENSSL)

    def spy(args):
        made.extend(a for a in args if a.startswith(os.sep))
        return real(args)

    measure_sizes(spy)
    assert list(tmp_path.iterdir()) == []
    assert made and not any(Path(p).exists() for p in made)  # the temp folder is gone afterwards
