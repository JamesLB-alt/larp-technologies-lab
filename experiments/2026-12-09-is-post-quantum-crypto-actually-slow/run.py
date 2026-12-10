# Experiment: Is post-quantum crypto actually slow?
"""Benchmark classical vs post-quantum key exchange and signatures with OpenSSL, measure their sizes,
model one handshake, judge each setup with judge.matters, log the run and draw the charts.

Needs your TODO first: judge.matters. It refuses to start benchmarking until that exists.
"""
import json
import platform
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import plots  # noqa: E402
from bench import make_runner, measure_speed, openssl_version, preflight  # noqa: E402
from handshake import BUDGET, SETUPS, setup_cost  # noqa: E402
from judge import BYTES_LIMIT, CPU_LIMIT_US, matters  # noqa: E402
from sizes import measure_sizes  # noqa: E402

from lab.track import DEFAULT_DB, log_run  # noqa: E402

EXPERIMENT = HERE.name

# What the interactive page lets visitors pick. ECDH P-256 is left out: the run only measured its
# `derive` step, so a whole-handshake CPU figure for it would have to be invented.
KEMS = ["X25519", "ML-KEM-512", "ML-KEM-768", "ML-KEM-1024", "X25519MLKEM768"]
SIGS = ["Ed25519", "ECDSA P-256", "RSA-2048", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]


def export_for_browser(metrics: dict, out_dir: Path) -> Path:
    """The numbers the interactive lab page needs, straight from this run (no run id)."""
    keep = KEMS + SIGS
    data = {
        "speeds": {k: metrics["speeds"][k] for k in keep},
        "sizes": {k: metrics["sizes"][k] for k in keep},
        "setups": {name: {"kem": SETUPS[name][0], "sig": SETUPS[name][1]}
                   | {k: c[k] for k in ("bytes", "microseconds", "extra_round_trips")}
                   for name, c in metrics["setups"].items()},
        "budget": BUDGET,
        "matters": {"cpu_limit_us": CPU_LIMIT_US, "bytes_limit": BYTES_LIMIT},
        "kems": KEMS,
        "sigs": SIGS,
    } | {k: metrics[k] for k in ("openssl_version", "cpu", "macos")}
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "results.json"
    out.write_text(json.dumps(data, indent=2) + "\n")
    return out


def _sig_label(spec: dict) -> bool:
    return bool({"-signature-algorithms", "ed25519", "ecdsap256", "rsa2048"} & set(spec["args"]))


def main(runner=None, matters_fn=None, results_dir: Path = HERE / "results", db: Path = DEFAULT_DB,
         repeats: int | None = None, interactive_dir: Path = HERE / "interactive") -> dict:
    config = yaml.safe_load((HERE / "config.yaml").read_text())
    matters_fn = matters_fn or matters
    try:  # fail in a second, not after minutes of benchmarks
        matters_fn(0.0, 0)
    except NotImplementedError as e:
        raise NotImplementedError(f"write judge.matters first ({e})") from None
    runner = runner or make_runner(config["openssl"])
    repeats = repeats or config["repeats"]
    started = time.monotonic()

    machine = {"openssl_version": openssl_version(runner), "cpu": platform.machine(), "macos": platform.mac_ver()[0]}
    # Quick checks first, so a missing algorithm fails in a second, not after minutes of benchmarks.
    preflight(config["speed"], runner)
    print("measuring sizes...", flush=True)
    sizes = measure_sizes(runner)
    speeds = {}
    for spec in config["speed"]:
        print(f"benchmarking {spec['label']} ({repeats}x)...", flush=True)
        speeds[spec["label"]] = measure_speed(spec, repeats, config["seconds"], runner)

    costs = {name: setup_cost(name, speeds, sizes) for name in SETUPS}
    base = costs["classical"]
    for c in costs.values():
        c["extra_bytes"] = c["bytes"] - base["bytes"]
        c["extra_microseconds"] = c["microseconds"] - base["microseconds"]
        c["matters"] = bool(matters_fn(c["extra_microseconds"], c["extra_bytes"]))

    run_config = {"openssl": config["openssl"], "repeats": repeats, "seconds": config["seconds"],
                  "budget": BUDGET} | machine
    flat = {}
    for name, c in costs.items():
        key = name.replace("-", "_")
        flat |= {f"bytes_{key}": c["bytes"], f"us_{key}": c["microseconds"],
                 f"round_trips_{key}": c["extra_round_trips"], f"matters_{key}": c["matters"]}
    run_id = log_run(EXPERIMENT, run_config, flat, db=db)
    seconds_taken = round(time.monotonic() - started, 1)

    results_dir.mkdir(exist_ok=True)
    metrics = {"run_id": run_id, "seconds_taken": seconds_taken, "setups": costs, "speeds": speeds, "sizes": sizes} | machine
    (results_dir / "metrics.json").write_text(json.dumps({"config": run_config, **metrics}, indent=2))
    export_for_browser(metrics, interactive_dir)

    kems = [s["label"] for s in config["speed"] if not _sig_label(s)]
    sigs = [s["label"] for s in config["speed"] if _sig_label(s)]
    plots.speed_chart(speeds, kems, sigs, results_dir / "speed.png")
    plots.size_chart(sizes, kems, sigs, results_dir / "sizes.png")
    plots.handshake_chart(costs, BUDGET, results_dir / "handshake.png")

    print(f"\n{run_id}  ({seconds_taken}s, {machine['openssl_version']})")
    print(f"{'setup':<14}{'bytes':>8}{'extra':>8}{'CPU µs':>9}{'extra µs':>10}{'round trips':>13}  matters")
    for name, c in costs.items():
        print(f"{name:<14}{c['bytes']:>8,}{c['extra_bytes']:>8,}{c['microseconds']:>9.1f}"
              f"{c['extra_microseconds']:>10.1f}{c['extra_round_trips']:>13}  {c['matters']}")
    return metrics


if __name__ == "__main__":
    main()
