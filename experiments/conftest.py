"""Every experiment has its own run.py, judge.py, plots.py... with the same module names.
Python keeps whichever copy it imported first, so another experiment's `judge` could stand in for
this one's. Right before each test file is imported, drop helper modules that belong to a different
experiment folder and put the test file's own folder first on sys.path."""
import sys
from pathlib import Path

import pytest

EXPERIMENTS = Path(__file__).resolve().parent


def _experiment_of(path: Path) -> Path | None:
    try:
        rel = path.resolve().relative_to(EXPERIMENTS)
    except ValueError:
        return None
    return EXPERIMENTS / rel.parts[0] if len(rel.parts) > 1 else None


def pytest_collectstart(collector):
    if not isinstance(collector, pytest.Module):
        return
    own = _experiment_of(Path(collector.path))
    if own is None:
        return
    for name, mod in list(sys.modules.items()):
        if name.startswith("test_") or name == "conftest" or "." in name:
            continue
        where = _experiment_of(Path(getattr(mod, "__file__", None) or "/"))
        if where is not None and where != own:
            del sys.modules[name]
    if str(own) in sys.path:
        sys.path.remove(str(own))
    sys.path.insert(0, str(own))
