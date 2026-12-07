# Experiment: Can a tiny neural net learn rocket nozzle physics?
import json
from pathlib import Path

import yaml

from lab.evals import Example, run_eval
from lab.models import generate, load
from lab.track import log_run

HERE = Path(__file__).parent
EXPERIMENT = HERE.name


def build_examples() -> list[Example]:
    # Replace with your dataset.
    return [Example("What is 2 + 2? Answer with only the number.", "4")]


def main() -> None:
    config = yaml.safe_load((HERE / "config.yaml").read_text())
    model, tokenizer = load(config["model"])  # offline: `uv run lab models pull <repo>` first
    result = run_eval(lambda p: generate(model, tokenizer, p, config["max_tokens"]), build_examples())
    metrics = {"accuracy": result["accuracy"], "n": result["n"], "n_errors": result["n_errors"]}
    run_id = log_run(EXPERIMENT, config, metrics)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"{run_id}.json").write_text(json.dumps({"config": config, **result}, indent=2))
    print(run_id, metrics)


if __name__ == "__main__":
    main()
