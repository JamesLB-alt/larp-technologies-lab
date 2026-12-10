"""openssl speed parsing and timing. Fixtures copy the real output layouts with made-up numbers."""
from pathlib import Path

import pytest

from bench import make_runner, measure_speed, openssl_version, parse_speed, preflight

OPENSSL = "/opt/homebrew/bin/openssl"
needs_openssl = pytest.mark.skipif(not Path(OPENSSL).exists(), reason="needs Homebrew OpenSSL")

KEM = """                               keygen    encaps    decaps keygens/s  encaps/s  decaps/s
                 ML-KEM-768 0.000020s 0.000010s 0.000025s   50000.0  100000.0   40000.0
"""
LEGACY_SIG = """CPUINFO: OPENSSL_armcap=0x987d
                              sign    verify    sign/s verify/s
 256 bits EC (prime256v1)   0.0000s   0.0001s  40000.0  12500.0
"""
ECDH = """                              op      op/s
 256 bits ecdh (prime256v1)   0.0000s  20000.0
"""
RSA = """                   sign    verify    encrypt   decrypt   sign/s verify/s  encr./s  decr./s
rsa  2048 bits 0.0005s 0.0000s 0.0000s 0.0005s   2000.0 50000.0 48000.0   2100.0
                               keygen    encaps    decaps keygens/s  encaps/s  decaps/s
                    rsa2048 0.0500s 0.0000s 0.0005s      20.0  50000.0    2000.0
                               keygen     signs    verify keygens/s    sign/s  verify/s
                    rsa2048 0.0500s 0.0005s 0.0000s      20.0   2000.0  50000.0
"""
MLKEM = {"label": "ML-KEM-768", "args": ["-kem-algorithms", "ML-KEM-768"], "row": "ML-KEM-768"}


def test_pqc_parse_kem_table():
    assert parse_speed(KEM) == [{"name": "ML-KEM-768", "ops": {"keygen": 50000.0, "encaps": 100000.0, "decaps": 40000.0}}]


def test_pqc_parse_legacy_and_ecdh_names():
    assert parse_speed(LEGACY_SIG)[0] == {"name": "256 bits EC (prime256v1)", "ops": {"sign": 40000.0, "verify": 12500.0}}
    assert parse_speed(ECDH)[0]["ops"] == {"derive": 20000.0}


def test_pqc_parse_ignores_noise_lines():
    assert parse_speed("version: 4.1.0\ncompiler: clang -O3\nCPUINFO: x\n") == []


def test_pqc_measure_picks_signature_table_for_rsa():
    r = measure_speed({"label": "RSA-2048", "args": ["rsa2048"], "row": "rsa2048"}, 1, 1, lambda a: RSA)
    assert r["sign"]["median_us"] == 500.0 and r["keygen"]["median_us"] == 50000.0 and "encaps" not in r


def test_pqc_measure_converts_to_microseconds():
    r = measure_speed(MLKEM, 3, 1, lambda a: KEM)
    assert r["keygen"] == {"median_us": 20.0, "min_us": 20.0, "max_us": 20.0}
    assert r["encaps"]["median_us"] == 10.0 and r["decaps"]["median_us"] == 25.0


def test_pqc_runner_args_are_speed_seconds_then_spec():
    seen = []
    measure_speed(MLKEM, 1, 1, lambda a: seen.append(a) or KEM)
    assert seen == [["speed", "-seconds", "1", "-kem-algorithms", "ML-KEM-768"]]


def test_pqc_median_resists_one_outlier():
    outputs = [KEM] * 4 + [KEM.replace("50000.0", "1000.0")]
    r = measure_speed(MLKEM, 5, 1, lambda a: outputs.pop(0))
    assert r["keygen"]["median_us"] == 20.0 and r["keygen"]["max_us"] == 1000.0


def test_pqc_missing_row_names_algorithm():
    with pytest.raises(RuntimeError, match="ML-KEM-768"):
        measure_speed(MLKEM, 1, 1, lambda a: ECDH)


def test_pqc_missing_binary_is_named(tmp_path):
    with pytest.raises(RuntimeError, match="nope"):
        make_runner(str(tmp_path / "nope"))
    with pytest.raises(RuntimeError):
        make_runner("openssl")  # relative path: refused, never looked up on PATH


def test_pqc_version_is_first_line():
    assert openssl_version(lambda a: "OpenSSL 9.9.9 1 Jan 2030\nextra\n") == "OpenSSL 9.9.9 1 Jan 2030"


@needs_openssl
def test_pqc_real_openssl_has_ml_kem():
    # One real 1-second run. Asserts only the shape; never prints the numbers.
    spec = {"label": "ML-KEM-512", "args": ["-kem-algorithms", "ML-KEM-512"], "row": "ML-KEM-512"}
    r = measure_speed(spec, 1, 1, make_runner(OPENSSL))
    assert set(r) == {"keygen", "encaps", "decaps"} and all(v["median_us"] > 0 for v in r.values())


@needs_openssl
def test_pqc_unsupported_algorithm_error_names_it():
    spec = {"label": "NOPE-KEM", "args": ["-kem-algorithms", "NOPE-KEM"], "row": "NOPE-KEM"}
    with pytest.raises(RuntimeError, match=r"NOPE-KEM(.|\n)*Unknown algorithm"):
        measure_speed(spec, 1, 1, make_runner(OPENSSL))


KEM_LIST = "  { 2.16.840.1.101.3.4.4.2, id-alg-ml-kem-768, ML-KEM-768, MLKEM768 } @ default\n  X25519MLKEM768 @ default\n"
SIG_LIST = "  { 2.16.840.1.101.3.4.3.17, id-ml-dsa-44, ML-DSA-44, MLDSA44 } @ default\n"
SPECS = [{"label": "ML-KEM-768", "args": ["-kem-algorithms", "ML-KEM-768"], "row": "ML-KEM-768"},
         {"label": "X25519MLKEM768", "args": ["-kem-algorithms", "X25519MLKEM768"], "row": "X25519MLKEM768"},
         {"label": "ML-DSA-44", "args": ["-signature-algorithms", "ML-DSA-44"], "row": "ML-DSA-44"},
         {"label": "Ed25519", "args": ["ed25519"], "row": "253 bits EC (Ed25519)"}]


def _lists(kem=KEM_LIST, sig=SIG_LIST):
    return lambda a: {"-kem-algorithms": kem, "-signature-algorithms": sig}[a[1]]


def test_pqc_preflight_passes_when_all_listed():
    preflight(SPECS, _lists())


def test_pqc_preflight_names_every_missing_algorithm():
    with pytest.raises(RuntimeError, match="ML-KEM-768.*ML-DSA-44|ML-DSA-44.*ML-KEM-768"):
        preflight(SPECS, _lists(kem="  X25519MLKEM768 @ default\n", sig=""))


@needs_openssl
def test_pqc_real_openssl_supports_the_config():
    import yaml
    config = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())
    preflight(config["speed"], make_runner(OPENSSL))
