"""The interactive page reads interactive/results.json: it must carry exactly the run's numbers."""
import json
from pathlib import Path

from handshake import SETUPS, pair_cost, setup_cost
from run import KEMS, SIGS, export_for_browser

HERE = Path(__file__).parent
METRICS = json.loads((HERE / "results" / "metrics.json").read_text())

SPEEDS = {"K": {o: {"median_us": 1.0} for o in ("keygen", "encaps", "decaps")},
          "S": {"sign": {"median_us": 10.0}, "verify": {"median_us": 2.0}}}
SIZES = {"K": {"public_key": 100, "ciphertext": 50}, "S": {"public_key": 10, "signature": 20}}


def test_pqc_pair_cost_matches_setup_cost(monkeypatch):
    monkeypatch.setitem(SETUPS, "toy", ("K", "S"))
    assert pair_cost("K", "S", SPEEDS, SIZES) == setup_cost("toy", SPEEDS, SIZES)
    for name in ("classical", "hybrid", "post-quantum"):
        assert pair_cost(*SETUPS[name], METRICS["speeds"], METRICS["sizes"]) == setup_cost(name, METRICS["speeds"], METRICS["sizes"])


def test_pqc_export_matches_metrics(tmp_path):
    data = json.loads(export_for_browser(METRICS, tmp_path).read_text())
    for name, s in METRICS["setups"].items():
        got = data["setups"][name]
        assert (got["bytes"], got["microseconds"], got["extra_round_trips"]) == (s["bytes"], s["microseconds"], s["extra_round_trips"])
        assert (got["kem"], got["sig"]) == SETUPS[name]
    assert data["budget"] == 14600
    assert data["matters"] == {"cpu_limit_us": 1000.0, "bytes_limit": 1000}
    assert data["openssl_version"] == METRICS["openssl_version"]
    assert "run_id" not in json.dumps(data)


def test_pqc_export_has_every_picker_op(tmp_path):
    data = json.loads(export_for_browser(METRICS, tmp_path).read_text())
    assert data["kems"] == KEMS and data["sigs"] == SIGS and "ECDH P-256" not in data["kems"]
    for k in data["kems"]:
        assert {"keygen", "encaps", "decaps"} <= set(data["speeds"][k])
        assert {"public_key", "ciphertext"} <= set(data["sizes"][k])
    for s in data["sigs"]:
        assert {"sign", "verify"} <= set(data["speeds"][s])
        assert {"public_key", "signature"} <= set(data["sizes"][s])
    # hybrid pieces are drawn from its two parts
    for part in ("X25519", "ML-KEM-768"):
        assert part in data["sizes"]


def test_pqc_committed_export_is_current(tmp_path):
    fresh = export_for_browser(METRICS, tmp_path).read_text()
    assert (HERE / "interactive" / "results.json").read_text() == fresh
