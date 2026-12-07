# Contributing to LARP Technologies Lab

Thanks for taking a look. This is a small personal research lab, and suggestions are welcome:
new experiments, bug fixes, better tests, clearer write-ups, or improvements to the interactive lab.

## How changes get in

1. Fork the repo and make a branch for your change.
2. Make the change and run the tests (below).
3. Open a pull request saying what you changed and why.

Every pull request is read by hand before anything is merged. Merging doesn't publish anything either:
the website is rebuilt and deployed separately, by hand.

## Setting up

You need an Apple Silicon Mac (the lab uses MLX) and [uv](https://docs.astral.sh/uv/).
Node 22 or newer is optional; without it the browser tests for the interactive lab are skipped.

```bash
git clone https://github.com/<you>/larp-technologies-lab.git ai-lab
cd ai-lab
uv sync
uv run pytest
```

## What a good pull request looks like

- **Tests pass.** `uv run pytest` is green. New behaviour comes with a test.
- **Small and focused.** One idea per pull request is much easier to review.
- **New experiments** start from `uv run lab new "your question"`. Write the hypothesis down
  *before* running the experiment, and keep it there even if it turns out wrong. That's the point of the lab.
- **Honest numbers.** Report what the experiment measured, including the parts that didn't work.

## Things that won't be merged

The lab's safety rules are enforced in code (see the README). Pull requests that weaken them will be closed, including ones that:

- download model weights in pickle formats (`.bin`, `.pt`) or run code shipped with a model (`trust_remote_code`, `auto_map`);
- let experiments reach the network, or add telemetry, tracking or accounts;
- add outside scripts, fonts, images or trackers to the website, or loosen its Content-Security-Policy;
- add dependencies without a clear reason. Every new package is one more thing to trust.

## Found a security problem?

Please don't put the details in a public issue. Open an issue that just says you found one,
and we'll work out a private way to share it.

## Be kind

Assume good intent, keep feedback about the work rather than the person, and be patient with reviews.

By contributing, you agree that your contribution is released under the MIT licence in `LICENSE`.
