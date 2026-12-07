"""1D nozzle physics for an illustrative rocket engine (round numbers, not any real engine).

Model: gas flows straight down the nozzle with no friction or heat loss ("isentropic, quasi-1D").
It is the textbook first-pass model. It does NOT know about flow separation: when the exhaust
peels off the wall (big nozzle, thick air), real thrust differs from what this model says.
`regime()` flags those cases so you can treat them with suspicion.
"""
import math
from typing import Callable

import numpy as np

GAMMA = 1.2  # ratio of specific heats of hot exhaust gas
CHAMBER_PRESSURE = 10e6  # Pa (~100 atmospheres)
SEA_LEVEL = 101325.0  # Pa
SCALE_HEIGHT = 8500.0  # m: air pressure falls by a factor e every 8.5 km (simple model)

Solver = Callable[[float, float, bool], float]


def area_ratio(mach, gamma):
    """A/A*: how wide the nozzle must be (relative to the throat) for the gas to reach `mach`."""
    m = np.asarray(mach, dtype=float)
    out = (1 / m) * ((2 / (gamma + 1)) * (1 + (gamma - 1) / 2 * m**2)) ** ((gamma + 1) / (2 * (gamma - 1)))
    return out if out.ndim else float(out)


def pressure_ratio(mach, gamma):
    """p / p_chamber at a point where the gas moves at `mach`. Faster gas = lower pressure."""
    m = np.asarray(mach, dtype=float)
    out = (1 + (gamma - 1) / 2 * m**2) ** (-gamma / (gamma - 1))
    return out if out.ndim else float(out)


def mach_from_area_ratio(ratio: float, gamma: float, supersonic: bool = True) -> float:
    """The core flow calculation: given how wide the nozzle is here, how fast is the gas?

    `area_ratio(mach, gamma)` above goes Mach -> width; this goes width -> Mach.
    Every width > 1 matches TWO speeds: subsonic (M < 1, converging part before the throat) and
    supersonic (M > 1, the bell after it). `supersonic` picks which. Width 1 is the throat: Mach 1.
    Width < 1 is impossible (narrower than the throat).

    Bisection: area_ratio falls from M=0 to M=1 and rises after, so on each side there's exactly
    one answer. Keep a bracket around it and halve it until it's tiny (100 halvings ~ 1e-30 of the
    bracket, far past float precision).
    """
    if ratio < 1:
        raise ValueError(f"area ratio {ratio} < 1 is impossible: the throat is the narrowest point")
    lo, hi = (1.0, 50.0) if supersonic else (1e-9, 1.0)
    for _ in range(100):
        mid = (lo + hi) / 2
        too_wide = area_ratio(mid, gamma) > ratio
        # supersonic side: width grows with Mach, so a too-wide guess means Mach is too high
        # subsonic side: width shrinks as Mach grows, so a too-wide guess means Mach is too low
        if too_wide == supersonic:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def ambient_pressure(altitude_m):
    """Outside air pressure (Pa) at an altitude, simple exponential atmosphere."""
    out = SEA_LEVEL * np.exp(-np.asarray(altitude_m, dtype=float) / SCALE_HEIGHT)
    return out if out.ndim else float(out)


def exit_pressure_ratio(eps: float, gamma: float = GAMMA, solver: Solver | None = None) -> float:
    """p_exit / p_chamber for a nozzle whose exit is `eps` times wider than its throat."""
    mach_exit = (solver or mach_from_area_ratio)(eps, gamma, True)
    return pressure_ratio(mach_exit, gamma)


def thrust_coefficient(eps: float, altitude_m: float, gamma: float = GAMMA,
                       pc: float = CHAMBER_PRESSURE, solver: Solver | None = None) -> float:
    """C_F = thrust / (chamber pressure x throat area). Unitless, ~1.3 to 2 for real nozzles.

    First term: momentum of the exhaust jet. Second: the pressure difference pushing on the exit.
    """
    pe_pc = exit_pressure_ratio(eps, gamma, solver)
    pa_pc = ambient_pressure(altitude_m) / pc
    g = gamma
    momentum = math.sqrt(2 * g * g / (g - 1) * (2 / (g + 1)) ** ((g + 1) / (g - 1)) * (1 - pe_pc ** ((g - 1) / g)))
    return momentum + (pe_pc - pa_pc) * eps


def regime(eps: float, altitude_m: float, gamma: float = GAMMA,
           pc: float = CHAMBER_PRESSURE, solver: Solver | None = None) -> str:
    """How the exhaust meets the outside air.

    under:     exhaust leaves at higher pressure than outside, keeps spreading (shock diamonds)
    ideal:     within 10% of outside pressure
    over:      outside air squeezes the exhaust back in (shock diamonds)
    separated: exit pressure < 0.4 x outside (rough Summerfield rule): flow likely peels off the wall,
               and this 1D model's thrust is not trustworthy
    """
    pe = exit_pressure_ratio(eps, gamma, solver) * pc
    pa = ambient_pressure(altitude_m)
    if pe < 0.4 * pa:
        return "separated"
    if abs(pe / pa - 1) <= 0.1:
        return "ideal"
    return "under" if pe > pa else "over"


def make_dataset(n: int, alt_km: tuple[float, float], seed: int,
                 eps_range: tuple[float, float] = (2.0, 200.0), solver: Solver | None = None,
                 gamma: float = GAMMA, pc: float = CHAMBER_PRESSURE) -> dict:
    """n random (nozzle, altitude) cases with their thrust coefficient and regime.

    X columns: [log10(eps), altitude_km]. log10 because eps spans 2..200 and the
    physics cares about ratios, so spacing samples evenly in log keeps small nozzles represented.
    """
    rng = np.random.default_rng(seed)
    log_eps = rng.uniform(math.log10(eps_range[0]), math.log10(eps_range[1]), n)
    alt = rng.uniform(alt_km[0], alt_km[1], n)
    y, regimes = [], []
    for le, a in zip(log_eps, alt):
        eps, h = 10**le, a * 1000
        y.append(thrust_coefficient(eps, h, gamma, pc, solver=solver))
        regimes.append(regime(eps, h, gamma, pc, solver=solver))
    return {
        "X": np.stack([log_eps, alt], axis=1).astype(np.float32),
        "y": np.asarray(y, dtype=np.float32),
        "regime": regimes,
    }
