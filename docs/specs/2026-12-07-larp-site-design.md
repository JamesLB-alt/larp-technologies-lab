# LARP Technologies Lab website — Design (short)

## Intent
A fun, unserious-in-tone but clean-in-craft homepage for LARP Technologies Lab that shows off whatever the
user is researching. Audience: anyone, nobody in particular ("idrc who reads it"). Not formal.

## Look (user's references)
- Bittensor-style hero, inverted: black background, a white generative wireframe network sphere,
  slowly rotating, small logo top-left, thin monospace uppercase nav. **Our own drawing and logo, not
  Bittensor's τ mark or assets.**
- IF Lab-style scroll structure: big title → numbered focus areas (01–04) → research log
  (date · read time · title) → FAQ.
- Original LARP Technologies Lab logo (SVG mark + wordmark). Backronym on the page:
  "Live Action Research Projects" (my proposal, easy to change).

## Behaviour
- `uv run lab site` builds `~/ai-lab/site/` from `experiments/*/README.md`: one log entry + one post
  page per experiment, newest first. Read time from word count.
- **Drafts stay hidden:** an experiment whose Hypothesis still contains `TODO(you)` is not published.
- Charts in an experiment's `results/*.png` are copied next to its post.

## Approach
One sensible way: a small Python generator inside the existing `lab` package, emitting plain static
HTML/CSS with one inline `<canvas>` script for the sphere. Considered and dropped: Astro/Next.js
(hundreds of npm packages, against the lab's safety-first rule, for no gain on a few pages); a single
hand-edited page (doesn't auto-fill).

## Safety
- No new runtime dependencies beyond the `markdown` package (pure Python); HTML in READMEs is escaped.
- No external scripts, fonts or trackers: everything self-contained, works offline.
- `site/` is generated output (gitignored). Publishing it anywhere is a separate, explicit step:
  I can publish it as a **private** Claude artifact when the user asks; sharing it is the user's call.

## Left to the builder
Exact sphere algorithm (points on a sphere + nearest-neighbour edges, rotation, mouse parallax,
respects `prefers-reduced-motion`), typography (system monospace + system sans), copy for focus areas and FAQ.
