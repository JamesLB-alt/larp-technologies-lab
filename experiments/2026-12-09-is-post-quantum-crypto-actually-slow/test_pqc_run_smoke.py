"""End to end with fake timings (instant) and real key sizes. Never runs the real benchmark."""
import json
from pathlib import Path

import pytest

import judge
from bench import make_runner
from run import main

from lab.track import list_runs

OPENSSL = "/opt/homebrew/bin/openssl"
_SIG = {"-signature-algorithms", "ed25519", "ecdsap256", "rsa2048"}


def _fake_runner(config_rows: dict):
    real = make_runner(OPENSSL)

    def run(args):
        if args == ["version"]:
            return "OpenSSL 9.9.9 1 Jan 2030\n"
        if args[0] == "speed":
            spec_args = args[3:]
            row = config_rows[tuple(spec_args)]
            if _SIG & set(spec_args):
                head = "  keygen    signs    verify keygens/s    sign/s  verify/s"
            else:
                head = "  keygen    encaps    decaps keygens/s  encaps/s  decaps/s"
            return f"{head}\n {row} 0.001s 0.001s 0.001s 1000.0 1000.0 1000.0\n"
        return real(args)  # key generation for sizes: real OpenSSL, fast

    return run


@pytest.fixture
def fake_runner():
    if not Path(OPENSSL).exists():
        pytest.skip("needs Homebrew OpenSSL for the key sizes")
    import yaml
    config = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())
    return _fake_runner({tuple(s["args"]): s["row"] for s in config["speed"]})


def test_pqc_run_checks_todo_first(tmp_path):
    try:
        judge.matters(0.0, 0)
    except NotImplementedError:
        pass
    else:
        pytest.skip("judge.matters is written, so the 'not written yet' check no longer applies")
    calls = []
    with pytest.raises(NotImplementedError, match="judge.matters"):
        main(runner=lambda a: calls.append(a) or "", results_dir=tmp_path, db=tmp_path / "r.db")
    assert calls == []  # stopped before touching OpenSSL


def test_pqc_smoke_run(tmp_path, fake_runner):
    db = tmp_path / "r.db"
    m = main(runner=fake_runner, matters_fn=lambda us, b: b > 1000, results_dir=tmp_path, db=db, repeats=1,
             interactive_dir=tmp_path / "i")
    assert json.loads((tmp_path / "i" / "results.json").read_text())["budget"] == 14600
    setups = m["setups"]
    assert set(setups) == {"classical", "hybrid", "post-quantum"}
    assert setups["classical"]["extra_bytes"] == 0 and setups["classical"]["matters"] is False
    assert setups["hybrid"]["extra_bytes"] > 0
    assert m["openssl_version"] == "OpenSSL 9.9.9 1 Jan 2030"
    for name in ("speed", "sizes", "handshake"):
        assert (tmp_path / f"{name}.png").stat().st_size > 0
    saved = json.loads((tmp_path / "metrics.json").read_text())
    assert saved["setups"] == setups and saved["config"]["repeats"] == 1
    assert len(list_runs(db=db)) == 1
    assert not [p for p in tmp_path.rglob("*") if p.suffix in (".pem", ".der", ".bin", ".sig", ".ct", ".ss")]


def test_pqc_size_failure_happens_before_any_benchmark(tmp_path):
    calls = []

    def runner(args):
        calls.append(args[0])
        if args[0] == "list":
            return "  ML-KEM-512 ML-KEM-768 ML-KEM-1024 X25519 X25519MLKEM768 ML-DSA-44 ML-DSA-65 ML-DSA-87\n"
        if args[0] == "version":
            return "OpenSSL 9.9.9\n"
        raise RuntimeError("openssl genpkey failed: boom")

    with pytest.raises(RuntimeError, match="boom"):
        main(runner=runner, matters_fn=lambda us, b: False, results_dir=tmp_path, db=tmp_path / "r.db", repeats=1)
    assert "speed" not in calls  # nothing slow ran before the quick checks
