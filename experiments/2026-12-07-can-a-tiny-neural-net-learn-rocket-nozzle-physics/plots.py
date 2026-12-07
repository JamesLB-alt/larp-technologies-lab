"""The five charts. Each takes already-computed numbers and writes one PNG."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

REGIMES = ["under", "ideal", "over", "separated"]
REGIME_COLORS = ["#4C72B0", "#55A868", "#DD8452", "#C44E52"]
NOTE = "illustrative engine, not a real one"


def _save(fig, out: Path) -> None:
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _tidy(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)


def nozzle_profile(x: np.ndarray, area: np.ndarray, mach: np.ndarray, p_ratio: np.ndarray, out: Path) -> None:
    """Shape of the nozzle on top; gas speed and pressure along it below."""
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(7, 5.5), sharex=True, height_ratios=[1, 1.3])
    r = np.sqrt(area)
    top.fill_between(x, r, -r, color="#ddd")
    top.plot(x, r, "k", x, -r, "k", lw=1.2)
    top.axvline(1.0, color="gray", ls=":", lw=1)
    top.text(1.0, r.max() * 0.9, " throat", color="gray", va="top")
    top.set_ylabel("nozzle radius\n(throat = 1)")
    top.set_title(f"Inside the nozzle: gas goes supersonic past the throat ({NOTE})", fontsize=10)
    _tidy(top)
    bottom.plot(x, mach, color="#C44E52", lw=2, label="Mach number")
    bottom.axhline(1.0, color="#C44E52", ls=":", lw=1)
    bottom.set_ylabel("Mach", color="#C44E52")
    bottom.set_xlabel("distance along nozzle (chamber → exit)")
    twin = bottom.twinx()
    twin.plot(x, p_ratio, color="#4C72B0", lw=2)
    twin.set_ylabel("pressure / chamber pressure", color="#4C72B0")
    _tidy(bottom)
    _save(fig, out)


def thrust_vs_altitude(alt_km: np.ndarray, curves: dict[str, tuple[np.ndarray, np.ndarray]], out: Path) -> None:
    """curves: label -> (thrust coefficient per altitude, separated? per altitude)."""
    fig, ax = plt.subplots(figsize=(7, 4))
    for (label, (cf, sep)), color in zip(curves.items(), ["#4C72B0", "#DD8452"]):
        ax.plot(alt_km, cf, color=color, lw=2, label=label)
        if sep.any():
            ax.plot(alt_km[sep], cf[sep], color=color, lw=6, alpha=0.25)
    ax.set_xlabel("altitude (km)")
    ax.set_ylabel("thrust coefficient C_F")
    ax.set_title(f"Short vs long nozzle as the rocket climbs ({NOTE})\n"
                 "thick faded line = flow separation likely, model not trustworthy", fontsize=10)
    ax.legend(frameon=False)
    _tidy(ax)
    _save(fig, out)


def regime_map(eps: np.ndarray, alt_km: np.ndarray, regimes: np.ndarray, out: Path) -> None:
    """regimes: 2D array [altitude, eps] of regime names."""
    codes = np.vectorize(REGIMES.index)(regimes)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.pcolormesh(eps, alt_km, codes, cmap=ListedColormap(REGIME_COLORS), vmin=-0.5, vmax=3.5, shading="nearest")
    ax.set_xscale("log")
    ax.set_xlabel("nozzle exit area / throat area (log scale)")
    ax.set_ylabel("altitude (km)")
    ax.set_title(f"How the exhaust meets the air ({NOTE})\n"
                 "shock diamonds show up in the under- and over-expanded bands", fontsize=10)
    ax.legend(handles=[Patch(color=c, label=n) for n, c in zip(REGIMES, REGIME_COLORS)],
              frameon=False, loc="upper left", bbox_to_anchor=(1, 1))
    _save(fig, out)


def error_heatmap(eps: np.ndarray, alt_km: np.ndarray, abs_err: np.ndarray, train_alt_km: tuple[float, float], out: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))
    mesh = ax.pcolormesh(eps, alt_km, abs_err, cmap="magma", shading="nearest")
    fig.colorbar(mesh, ax=ax, label="|network − simulation| (C_F)")
    ax.add_patch(Rectangle((eps.min(), train_alt_km[0]), eps.max() - eps.min(), train_alt_km[1] - train_alt_km[0],
                           fill=False, ec="white", lw=1.5, ls="--"))
    ax.text(eps.min() * 1.1, train_alt_km[1] - 1.5, "trained here", color="white", va="top")
    ax.set_xscale("log")
    ax.set_xlabel("nozzle exit area / throat area (log scale)")
    ax.set_ylabel("altitude (km)")
    ax.set_title("Where the network gets it wrong", fontsize=10)
    _save(fig, out)


def matters_by_regime(rates_in: dict[str, float], rates_out: dict[str, float], out: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(REGIMES))
    for i, (label, rates, color) in enumerate([("0–40 km (seen altitudes)", rates_in, "#4C72B0"),
                                                ("40–80 km (never seen)", rates_out, "#DD8452")]):
        vals = [rates.get(r, np.nan) for r in REGIMES]
        bars = ax.bar(x + (i - 0.5) * 0.38, np.nan_to_num(vals), 0.38, color=color, label=label)
        ax.bar_label(bars, labels=["n/a" if np.isnan(v) else f"{v:.0%}" for v in vals], fontsize=8)
    ax.set_xticks(x, REGIMES)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("share of cases where the error matters")
    ax.set_title("How often the network is wrong enough to matter, by regime", fontsize=10)
    ax.legend(frameon=False)
    _tidy(ax)
    _save(fig, out)
