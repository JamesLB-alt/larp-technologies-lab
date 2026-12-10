"""Every experiment has its own run.py / judge.py / plots.py. When the whole suite runs, Python keeps
whichever copy it imported first, so another experiment's `judge` could stand in for this one's.
Before this folder's tests import anything, drop foreign copies so the imports below get ours."""
import sys
from pathlib import Path

HERE = Path(__file__).parent.resolve()
for name in ("run", "judge", "plots", "bench", "sizes", "handshake"):
    mod = sys.modules.get(name)
    if mod is not None and Path(getattr(mod, "__file__", "") or "").resolve().parent != HERE:
        del sys.modules[name]
if str(HERE) in sys.path:
    sys.path.remove(str(HERE))
sys.path.insert(0, str(HERE))
