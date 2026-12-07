"""Does chain-of-thought help small models?

Runs every model x prompt-style combination on the same arithmetic problems,
logs each as a run, and saves results/metrics.json + results/accuracy.png.
"""
import gc
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from data import gen_arithmetic  # noqa: E402

from lab.evals import Example, run_eval  # noqa: E402
from lab.models import generate, load  # noqa: E402
from lab.track import DEFAULT_DB, log_run  # noqa: E402

EXPERIMENT = HERE.name


def plot(metrics: list[dict], out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    model_names = list(dict.fromkeys(m["model"] for m in metrics))
    styles = list(dict.fromkeys(m["prompt"] for m in metrics))
    fig, ax = plt.subplots(figsize=(6, 4))
    width = 0.8 / len(styles)
    for i, style in enumerate(styles):
        accs = [next(m["accuracy"] for m in metrics if m["model"] == name and m["prompt"] == style) for name in model_names]
        bars = ax.bar([x + i * width for x in range(len(model_names))], accs, width, label=style)
        ax.bar_label(bars, fmt="{:.0%}")
    ax.set_xticks([x + width * (len(styles) - 1) / 2 for x in range(len(model_names))])
    ax.set_xticklabels([n.split("/")[-1].replace("-Instruct-4bit", "") for n in model_names])
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("accuracy")
    ax.set_title("3-step arithmetic: direct vs chain-of-thought")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out, dpi=150)


def main(n: int | None = None, scorer=None, results_dir: Path = HERE / "results", db: Path = DEFAULT_DB) -> list[dict]:
    config = yaml.safe_load((HERE / "config.yaml").read_text())
    problems = gen_arithmetic(n or config["n"], config["seed"])
    results_dir.mkdir(exist_ok=True)
    metrics = []
    for model_name in config["models"]:
        model, tokenizer = load(model_name)  # offline; `uv run lab models pull <repo>` first
        for style, p in config["prompts"].items():
            examples = [Example(ex.prompt + p["suffix"], ex.answer) for ex in problems]
            result = run_eval(lambda q: generate(model, tokenizer, q, p["max_tokens"]), examples, scorer=scorer)
            run_config = {"model": model_name, "prompt": style, "n": result["n"], "seed": config["seed"]}
            run_id = log_run(EXPERIMENT, run_config, {"accuracy": result["accuracy"], "n_errors": result["n_errors"]}, db=db)
            (results_dir / f"{model_name.split('/')[-1]}-{style}.json").write_text(json.dumps(result["rows"], indent=2))
            metrics.append({**run_config, "accuracy": result["accuracy"], "n_errors": result["n_errors"], "run_id": run_id})
            print(f"{run_id}  {model_name.split('/')[-1]:34s} {style:7s} accuracy={result['accuracy']:.0%}")
        del model, tokenizer
        gc.collect()  # free the first model's memory before loading the next
    (results_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    plot(metrics, results_dir / "accuracy.png")
    return metrics


if __name__ == "__main__":
    main()
