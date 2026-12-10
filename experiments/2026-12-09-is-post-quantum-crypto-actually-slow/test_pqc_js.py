"""Runs the browser code's tests (js_tests/) with Node's built-in runner, against fresh Python reference values."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from handshake import extra_round_trips, handshake_bytes, pair_cost
from judge import matters
from run import KEMS, SIGS

HERE = Path(__file__).parent
METRICS = json.loads((HERE / "results" / "metrics.json").read_text())


def reference() -> dict:
    sp, sz = METRICS["speeds"], METRICS["sizes"]
    pairs = []
    for k in KEMS:
        for s in SIGS:
            c = pair_cost(k, s, sp, sz)
            pairs.append({"kem": k, "sig": s, "bytes": c["bytes"], "microseconds": c["microseconds"],
                          "extra_round_trips": c["extra_round_trips"],
                          "handshake_bytes": handshake_bytes(sz[k]["public_key"], sz[k]["ciphertext"],
                                                             sz[s]["public_key"], sz[s]["signature"])})
    trips = [[b, extra_round_trips(b)] for b in (0, 14600, 14601, 43800, 43801, 102200, 102201)]
    edges = [[us, b, matters(us, b)] for us, b in ((0.0, 0), (1000.0, 0), (1000.1, 0), (0.0, 1000), (0.0, 1001),
                                                   (-500.0, -200), (5000.0, 10))]
    return {"pairs": pairs, "round_trips": trips, "matters": edges}


def test_browser_code(tmp_path):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed: browser code tests not run")
    ref = tmp_path / "reference.json"
    ref.write_text(json.dumps(reference()))
    files = sorted(str(p) for p in (HERE / "js_tests").glob("*.test.mjs"))
    assert files, "no js tests found"
    r = subprocess.run([node, "--test", *files], capture_output=True, text=True, timeout=120,
                       env={**os.environ, "REF_PATH": str(ref)})
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
