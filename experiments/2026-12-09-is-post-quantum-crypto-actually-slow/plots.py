"""The three charts. Each takes already-measured numbers and writes one PNG."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter  # noqa: E402

CLASSICAL, PQ = "#4C72B0", "#DD8452"
NOTE = "one M4 laptop, OpenSSL, single core"


def is_pq(label: str) -> bool:
    return "ML-" in label or "MLKEM" in label


def _save(fig, out: Path) -> None:
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def _tidy(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)


def _legend(ax) -> None:
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=CLASSICAL), plt.Rectangle((0, 0), 1, 1, color=PQ)],
              labels=["classical", "post-quantum"], frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0))


def speed_chart(speeds: dict, kems: list[str], sigs: list[str], out: Path) -> None:
    """Microseconds per operation (log scale), key exchange on top, signatures below. Whiskers = min..max."""
    panels = [("Key exchange", kems, ("keygen", "encaps", "decaps", "derive")), ("Signatures", sigs, ("sign", "verify"))]
    heights = [sum(op in speeds[l] for l in labels for op in ops) for _, labels, ops in panels]
    fig, axes = plt.subplots(2, 1, figsize=(8, 0.28 * sum(heights) + 2), height_ratios=heights)
    for ax, (title, labels, ops) in zip(axes, panels):
        rows = [(f"{l} · {op}", speeds[l][op], is_pq(l)) for l in labels for op in ops if op in speeds[l]]
        y = np.arange(len(rows))[::-1]
        med = np.array([r[1]["median_us"] for r in rows])
        err = np.array([[r[1]["median_us"] - r[1]["min_us"], r[1]["max_us"] - r[1]["median_us"]] for r in rows]).T
        ax.barh(y, med, xerr=err, color=[PQ if r[2] else CLASSICAL for r in rows], ecolor="#333", capsize=2)
        ax.set_yticks(y, [r[0] for r in rows], fontsize=8)
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_title(title, loc="left")
        _tidy(ax)
    axes[0].set_title(f"Key exchange   ({NOTE})", loc="left")
    axes[-1].set_xlabel("microseconds per operation (log scale, lower is faster)")
    _legend(axes[0])
    _save(fig, out)


def size_chart(sizes: dict, kems: list[str], sigs: list[str], out: Path) -> None:
    """Bytes per artifact (log scale): public key and ciphertext / signature."""
    panels = [("Key exchange", kems, ("public_key", "ciphertext")), ("Signatures", sigs, ("public_key", "signature"))]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for ax, (title, labels, parts) in zip(axes, panels):
        x = np.arange(len(labels))
        for i, part in enumerate(parts):
            vals = [sizes[l][part] for l in labels]
            bars = ax.bar(x + (i - 0.5) * 0.4, vals, 0.4, color=[PQ if is_pq(l) else CLASSICAL for l in labels],
                          alpha=1.0 if i == 0 else 0.55, label=part.replace("_", " "))
            ax.bar_label(bars, fontsize=6, rotation=90, padding=2)
        ax.set_xticks(x, labels, rotation=35, ha="right", fontsize=8)
        ax.set_yscale("log")
        ax.set_ylim(top=max(sizes[l][p] for l in labels for p in parts) * 2.5)  # room for the labels
        ax.set_ylabel("bytes (log scale)")
        ax.set_title(f"{title}: solid = public key, faded = {parts[1]}", loc="left", fontsize=9)
        _tidy(ax)
    _save(fig, out)


def handshake_chart(costs: dict, budget: int, out: Path) -> None:
    """Crypto bytes in one handshake per setup, against the first-flight budget."""
    names = list(costs)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    vals = [costs[n]["bytes"] for n in names]
    bars = ax.bar(names, vals, color=[CLASSICAL, "#8C8C8C", PQ][: len(names)])
    ax.bar_label(bars, labels=[f"{v:,} B" for v in vals], padding=3)
    ax.axhline(budget, ls="--", color="#C44E52")
    ax.text(-0.4, budget * 1.02, f"first-flight budget {budget:,} B (over it = an extra round trip)",
            ha="left", va="bottom", fontsize=8, color="#C44E52")
    ax.set_ylabel("bytes")
    ax.set_title("Crypto bytes in one handshake (model: crypto only, no TLS framing)", loc="left", fontsize=10)
    ax.set_ylim(0, max(max(vals), budget) * 1.25)
    _tidy(ax)
    _save(fig, out)
