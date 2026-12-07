"""Runs the browser code's tests (js_tests/) with Node's built-in runner, against fresh Python reference values."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from nozzle import (
    area_ratio,
    mach_from_area_ratio,
    pressure_ratio,
    regime,
    thrust_coefficient,
)

HERE = Path(__file__).parent


def _profile_area(x: float, eps: float) -> float:  # same shape as run._charts
    return 1 + 3 * (1 - x) ** 2 if x <= 1 else 1 + (eps - 1) * ((x - 1) / 2) ** 1.5


def reference() -> dict:
    machs, gammas = [0.2, 0.5, 1.0, 2.0, 3.5], [1.2, 1.4]
    ratios = [1.0, 1.01, 1.6875, 16.0, 200.0]
    eps_list, alts = [2, 5, 16, 50, 160, 200], [0, 5000, 20000, 40000, 80000]
    return {
        "area_ratio": [[m, g, area_ratio(m, g)] for m in machs for g in gammas],
        "pressure_ratio": [[m, g, pressure_ratio(m, g)] for m in machs for g in gammas],
        "mach": [[r, g, sup, mach_from_area_ratio(r, g, sup)] for r in ratios for g in gammas for sup in (True, False)],
        "cf": [[e, h, thrust_coefficient(e, h)] for e in eps_list for h in alts],
        "regime": [[e, h, regime(e, h)] for e in eps_list for h in alts],
        "profile": [[x, 16, _profile_area(x, 16)] for x in (0.0, 0.5, 1.0, 1.5, 3.0)],
    }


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
