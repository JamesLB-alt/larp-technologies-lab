# Experiment: Can a tiny neural net learn rocket nozzle physics? — Design (short)

## Intent
The user is curious about rocket propulsion. This experiment explains how a rocket nozzle works
(the bell shape speeds exhaust past the speed of sound) with a physics sim, then asks an AI question:
can a small neural network learn to predict nozzle thrust from examples, and where does it break?
It's posted to the LARP Technologies Lab site once finished. Learning is built in: the user writes the core flow
calculation and decides what counts as "wrong enough to matter".

## Approaches
- **Textbook 1D nozzle model + MLX surrogate network (CHOSEN).** Quasi-1D, frictionless (isentropic)
  flow; numpy + mlx already installed. A small MLP learns thrust coefficient from (area ratio, altitude).
- Real combustion chemistry (Cantera / RocketCEA): dropped, new compiled dependencies the lab doesn't need.
- 2D CFD to simulate shock diamonds: dropped, weeks of work and heavy on the laptop. Diamonds are
  *predicted* instead, from exit pressure vs outside air pressure (over/under-expanded regime map).
- Other AI angles considered: quizzing local LLMs on nozzle questions (possible bonus later), and
  gradient-based nozzle design via MLX autodiff. User picked the surrogate.

## Goals
- `nozzle.py`: isentropic relations for an **illustrative engine** (round numbers, labelled as not
  any real engine): γ = 1.2, chamber pressure 10 MPa. Thrust coefficient C_F as a function of
  area ratio ε and altitude. Simple exponential atmosphere p(h) = 101325·exp(−h / 8500 m).
- Regime labels per (ε, altitude): under-expanded, ideal (within ±10%), over-expanded, and "likely
  flow separation" (rough Summerfield rule: exit pressure < 0.4 × ambient), where the 1D model itself is unreliable.
- Dataset: ε log-uniform in [2, 200], altitude in [0, 80] km. **Train on 0–40 km only**; test on
  held-out 0–40 km points (interpolation) and 40–80 km (extrapolation).
- Surrogate: MLX MLP, 2 inputs → 32 → 32 → 1, fixed seeds, trains in seconds.
- Charts (results/): Mach and pressure along a nozzle; thrust vs altitude for a short "sea-level"
  nozzle vs a long "vacuum" nozzle; regime map (where diamonds / separation appear); surrogate
  error heatmap over (ε, altitude) with the training box drawn; "wrong enough to matter" rate per regime.
- Runs logged with `log_run`; results posted via the normal site flow once the Hypothesis is filled in.

## User writes (TODO(you))
1. `mach_from_area_ratio(area_ratio, gamma, supersonic)` — invert the area–Mach relation
   (the "core flow calculation"). Tests pinned as xfail until written (e.g. γ=1.4, M=2 ↔ A/A* = 1.6875).
2. `matters(pred, true)` — when is the net's error big enough to matter? (absolute vs relative tolerance trade-off.)
3. Hypothesis + Surprises in the experiment README (the post stays a hidden draft until then).

## Non-goals / anti-goals
- No real propellant chemistry, no real engine specs claimed, no hardware, nothing beyond maths on paper.
- No new dependencies, no downloads, no network. Compute stays at seconds-to-a-minute.

## Left to the builder
Folder name (via `lab new`), number of samples, training steps/learning rate, chart styling,
nozzle profile shape for the along-the-nozzle chart, exact test cases beyond those above.
