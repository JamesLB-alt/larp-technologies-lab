"""Run `openssl speed` and turn its tables into microseconds per operation.

All the crypto is OpenSSL's. This file only starts the program and reads what it prints.
"""
import re
import statistics
import subprocess
from pathlib import Path
from typing import Callable

Runner = Callable[[list[str]], str]

_TIME = re.compile(r"^\d+(\.\d+)?s$")
_OPS = {"keygens/s": "keygen", "encaps/s": "encaps", "decaps/s": "decaps", "sign/s": "sign",
        "verify/s": "verify", "op/s": "derive", "encr./s": "encrypt", "decr./s": "decrypt"}
# These args select signature benchmarks; everything else in config.yaml is key exchange.
_SIG_ARGS = {"-signature-algorithms", "ed25519", "ecdsap256", "rsa2048"}


def make_runner(openssl: str) -> Runner:
    """A function that runs this exact OpenSSL binary with an argument list and returns its stdout."""
    path = Path(openssl)
    if not path.is_absolute() or not path.is_file():
        raise RuntimeError(f"OpenSSL not found at {openssl!r} (config.yaml needs an absolute path to the binary)")

    def run(args: list[str]) -> str:
        try:
            return subprocess.run([str(path), *args], capture_output=True, text=True, timeout=180, check=True).stdout
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"openssl {' '.join(args)} failed: {(e.stderr or '').strip()}") from None
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"openssl {' '.join(args)} took longer than 180 s") from None

    return run


def openssl_version(runner: Runner) -> str:
    return runner(["version"]).splitlines()[0].strip()


def preflight(specs: list[dict], runner: Runner) -> None:
    """Check, in under a second, that this OpenSSL knows every named KEM / signature algorithm."""
    missing = []
    for flag in ("-kem-algorithms", "-signature-algorithms"):
        wanted = [s for s in specs if flag in s["args"]]
        if not wanted:
            continue
        known = set(re.split(r"[\s,{}]+", runner(["list", flag])))
        missing += [s["label"] for s in wanted if s["args"][s["args"].index(flag) + 1] not in known]
    if missing:
        raise RuntimeError(f"this OpenSSL doesn't support: {', '.join(missing)}")


def parse_speed(text: str) -> list[dict]:
    """Rows of every table `openssl speed` printed: [{"name": ..., "ops": {op: ops_per_second}}]."""
    rows, ops = [], None
    for line in text.splitlines():
        tokens = line.split()
        rate_cols = [t for t in tokens if t.endswith("/s")]
        if rate_cols:
            ops = [_OPS.get(t, t.removesuffix("/s")) for t in rate_cols]
            continue
        first_time = next((i for i, t in enumerate(tokens) if _TIME.match(t)), None)
        if ops is None or first_time is None or len(tokens) < first_time + len(ops):
            continue
        rates = [float(t) for t in tokens[-len(ops):]]
        rows.append({"name": " ".join(tokens[:first_time]), "ops": dict(zip(ops, rates))})
    return rows


def _pick(rows: list[dict], spec: dict) -> dict:
    want = {"sign"} if _SIG_ARGS & set(spec["args"]) else {"encaps", "derive"}
    for row in rows:
        if row["name"] == spec["row"] and want & set(row["ops"]):
            return row["ops"]
    raise RuntimeError(f"openssl speed printed no result for {spec['label']} (row {spec['row']!r}); "
                       "this OpenSSL build may not support it")


def measure_speed(spec: dict, repeats: int, seconds: int, runner: Runner) -> dict[str, dict]:
    """Run one benchmark `repeats` times: {op: {"median_us", "min_us", "max_us"}}."""
    samples: dict[str, list[float]] = {}
    for _ in range(repeats):
        ops = _pick(parse_speed(runner(["speed", "-seconds", str(seconds), *spec["args"]])), spec)
        for op, rate in ops.items():
            samples.setdefault(op, []).append(1e6 / rate)
    return {op: {"median_us": statistics.median(us), "min_us": min(us), "max_us": max(us)}
            for op, us in samples.items()}
