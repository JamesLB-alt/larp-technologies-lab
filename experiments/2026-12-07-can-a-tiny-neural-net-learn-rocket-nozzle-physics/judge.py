"""When is the network wrong enough to matter?"""

TOLERANCE = 0.02  # in thrust coefficient: ~1% of a typical nozzle (C_F ~ 1.6 to 2.0)


def matters(pred: float, true: float) -> bool:
    """True if predicting `pred` when the simulation says `true` is a real miss.

    Absolute tolerance, chosen over relative: a percentage rule explodes near C_F = 0 (huge nozzle at
    sea level), where tiny errors would all count as "huge". An absolute rule treats every case the
    same; 0.02 is about 1% of a typical nozzle's thrust.
    """
    return bool(abs(pred - true) > TOLERANCE)
