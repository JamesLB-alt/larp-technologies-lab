"""When is the network wrong enough to matter? Your call."""


def matters(pred: float, true: float) -> bool:
    """TODO(you): return True if predicting `pred` when the simulation says `true` is a real miss.

    `pred` and `true` are thrust coefficients (C_F): usually ~1.3 to 2, but near 0 or even
    slightly negative for a huge nozzle at sea level (where the 1D model itself is unreliable).

    The trade-off:
    - Absolute tolerance (e.g. off by more than 0.02): treats every case the same. Simple and
      stable, but 0.02 is a 1% miss on a good nozzle and a 100%+ miss when true C_F is ~0.01.
    - Relative tolerance (e.g. off by more than 1%): matches how engineers talk about thrust,
      but explodes near C_F = 0, where every tiny error becomes "huge" (and divides by ~zero).
    - A mix (e.g. relative, with a floor) is common in practice.

    Whatever you pick changes the story the charts tell, especially for the "separated" regime.
    Tests: test_judge_todo.py (delete its pytestmark line once they pass).
    """
    raise NotImplementedError("TODO(you): write matters in judge.py (see its docstring)")
