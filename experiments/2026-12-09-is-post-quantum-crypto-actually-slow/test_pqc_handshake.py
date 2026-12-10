"""The handshake model is plain arithmetic; tests use toy numbers so they don't pre-answer the hypothesis."""
from pathlib import Path

import yaml

import handshake
from handshake import BUDGET, SETUPS, extra_round_trips, handshake_bytes, setup_cost


def test_pqc_handshake_bytes_formula():
    # client share + server share + 2 certs x (key + signature) + the handshake signature
    assert handshake_bytes(100, 50, 10, 20) == 230


def test_pqc_round_trips_slow_start():
    assert BUDGET == 14600
    assert [extra_round_trips(b) for b in (0, 14600, 14601, 43800, 43801)] == [0, 0, 1, 1, 2]


def test_pqc_round_trips_custom_budget():
    assert extra_round_trips(11, budget=10) == 1


def test_pqc_setup_cost_sums_ops(monkeypatch):
    monkeypatch.setitem(SETUPS, "toy", ("K", "S"))
    speeds = {"K": {o: {"median_us": 1.0} for o in ("keygen", "encaps", "decaps")},
              "S": {"keygen": {"median_us": 99.0}, "sign": {"median_us": 10.0}, "verify": {"median_us": 2.0}}}
    sizes = {"K": {"public_key": 100, "ciphertext": 50}, "S": {"public_key": 10, "signature": 20}}
    # keygen of the signing key is not per connection (certificates are made once), so it isn't counted
    assert setup_cost("toy", speeds, sizes) == {"bytes": 230, "microseconds": 19.0, "extra_round_trips": 0}


def test_pqc_setups_name_known_algorithms():
    config = yaml.safe_load((Path(handshake.__file__).parent / "config.yaml").read_text())
    labels = {s["label"] for s in config["speed"]}
    assert set(SETUPS) == {"classical", "hybrid", "post-quantum"}
    assert {a for pair in SETUPS.values() for a in pair} <= labels
