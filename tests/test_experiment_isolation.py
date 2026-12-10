"""Every experiment has its own run.py / judge.py. Each experiment's tests must import its own copy,
whatever order the folders are collected in."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOZZLE = "experiments/2026-12-07-can-a-tiny-neural-net-learn-rocket-nozzle-physics"
PQC = "experiments/2026-12-09-is-post-quantum-crypto-actually-slow"


def _pytest(*paths: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *paths],
                          cwd=ROOT, capture_output=True, text=True, timeout=300)


def test_experiments_pass_in_reverse_order():
    r = _pytest(PQC, NOZZLE)
    assert r.returncode == 0, r.stdout[-2000:]


def test_experiments_pass_in_normal_order():
    r = _pytest(NOZZLE, PQC)
    assert r.returncode == 0, r.stdout[-2000:]
