"""`lab` command: new | ls | show | models."""
import argparse
import re
import unicodedata
from datetime import date
from pathlib import Path

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from lab import LAB_ROOT, models, track

EXPERIMENTS = LAB_ROOT / "experiments"
console = Console()


def slugify(question: str, max_len: int = 50) -> str:
    text = unicodedata.normalize("NFKD", question).encode("ascii", "ignore").decode().lower()
    words = re.findall(r"[a-z0-9]+", text)
    slug = ""
    for w in words:
        candidate = f"{slug}-{w}" if slug else w
        if len(candidate) > max_len:
            break
        slug = candidate
    return slug or (words[0][:max_len] if words else "experiment")


def new_experiment(question: str, root: Path = EXPERIMENTS, today: date | None = None) -> Path:
    today = today or date.today()
    base = f"{today.isoformat()}-{slugify(question)}"
    name, n = base, 1
    while (root / name).exists():
        n += 1
        name = f"{base}-{n}"
    dest = root / name
    (dest / "results").mkdir(parents=True)
    fill = {"{{QUESTION}}": question, "{{DATE}}": today.isoformat(), "{{RELPATH}}": f"experiments/{name}"}
    for src in sorted((EXPERIMENTS / "_template").iterdir()):
        if not src.is_file() or src.suffix not in (".md", ".yaml", ".py"):
            continue
        text = src.read_text()
        for key, value in fill.items():
            # In run.py the question lands in a one-line comment: collapse newlines so it stays one.
            text = text.replace(key, " ".join(value.split()) if src.suffix == ".py" else value)
        (dest / src.name).write_text(text)
    return dest


def _runs_table(runs: list[dict]) -> Table:
    t = Table()
    for col in ("run", "experiment", "when (UTC)", "config", "metrics"):
        t.add_column(col, overflow="fold")
    for r in runs:
        t.add_row(
            r["run_id"], r["experiment"], r["created_at"][:16].replace("T", " "),
            ", ".join(f"{k}={v}" for k, v in r["config"].items()),
            ", ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}" for k, v in r["metrics"].items()),
        )
    return t


def _cmd_ls(_args) -> int:
    names = sorted(p.name for p in EXPERIMENTS.iterdir() if p.is_dir() and not p.name.startswith("_")) if EXPERIMENTS.exists() else []
    counts: dict[str, int] = {}
    for r in track.list_runs():
        counts[r["experiment"]] = counts.get(r["experiment"], 0) + 1
    t = Table("experiment", "runs")
    for n in names:
        t.add_row(n, str(counts.get(n, 0)))
    console.print(t if names else 'No experiments yet. Start one: uv run lab new "your question"')
    return 0


def _cmd_show(args) -> int:
    matches = [p for p in EXPERIMENTS.iterdir() if p.is_dir() and args.experiment in p.name and not p.name.startswith("_")]
    if len(matches) != 1:
        console.print(f"[red]{len(matches)} experiments match[/red] {escape(repr(args.experiment))}: {escape(str([m.name for m in matches]))}")
        return 1
    exp = matches[0]
    console.print(f"[bold]{exp.name}[/bold]  ({exp / 'README.md'})")
    runs = track.list_runs(exp.name)
    console.print(_runs_table(runs) if runs else "No runs logged yet.")
    return 0


def _cmd_new(args) -> int:
    dest = new_experiment(args.question)
    console.print(f"Created [bold]{dest.relative_to(LAB_ROOT)}[/bold]\nNext: write your hypothesis in its README.md, then edit run.py.")
    return 0


def _cmd_models(args) -> int:
    try:
        if args.action == "pull":
            path = models.pull(args.repo_id, force=args.force, allow_untrusted_org=args.allow_untrusted_org)
            console.print(f"Downloaded to {path}")
        elif args.action == "rm":
            if input(f"Delete {args.repo_id} from the lab cache? [y/N] ").strip().lower() != "y":
                console.print("Kept.")
                return 0
            freed = models.remove_cached(args.repo_id)
            console.print(f"Deleted. Freed {freed / 2**30:.2f} GB.")
        else:
            cached = models.list_cached()
            t = Table("model", "size")
            for repo, size in cached:
                t.add_row(repo, f"{size / 2**30:.2f} GB")
            console.print(t if cached else "No models downloaded. Get one: uv run lab models pull mlx-community/<name>")
            console.print(f"Cache total: {models.cache_usage_bytes() / 2**30:.2f} GB (soft cap 60 GB)")
            models.warn_if_cache_large()
    except (models.UnsafeModelError, models.ModelNotDownloadedError) as e:
        console.print(f"[red]Refused:[/red] {escape(str(e))}")
        return 1
    return 0


def _cmd_site(_args) -> int:
    from lab.site import SITE_DIR, build_site

    try:
        posts = build_site()
    except RuntimeError as e:
        console.print(f"[red]Refused:[/red] {escape(str(e))}")
        return 1
    drafts = [d.name for d in EXPERIMENTS.iterdir() if d.is_dir() and not d.name.startswith("_")
              and d.name not in {p.slug for p in posts}] if EXPERIMENTS.exists() else []
    console.print(f"Built {len(posts)} post(s) into {escape(str(SITE_DIR))}")
    if drafts:
        console.print(f"Hidden as drafts (still have TODO(you)): {escape(', '.join(drafts))}")
    console.print("Preview: uv run python -m http.server 8795 --bind 127.0.0.1 --directory site")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lab", description="LARP Technologies Lab: your local AI research lab.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="start an experiment from a question")
    p.add_argument("question")
    p.set_defaults(fn=_cmd_new)
    sub.add_parser("ls", help="list experiments").set_defaults(fn=_cmd_ls)
    p = sub.add_parser("show", help="show one experiment's runs")
    p.add_argument("experiment")
    p.set_defaults(fn=_cmd_show)
    sub.add_parser("site", help="build the LARP Technologies Lab website from finished experiments").set_defaults(fn=_cmd_site)
    p = sub.add_parser("models", help="list, pull or remove local models")
    p.set_defaults(fn=_cmd_models, action="list", repo_id=None)
    msub = p.add_subparsers(dest="action")
    mp = msub.add_parser("pull", help="download a model (the only command that uses the network)")
    mp.add_argument("repo_id")
    mp.add_argument("--force", action="store_true", help="allow weights over 14 GB")
    mp.add_argument("--allow-untrusted-org", action="store_true", help="allow orgs other than mlx-community")
    mr = msub.add_parser("rm", help="delete a downloaded model")
    mr.add_argument("repo_id")
    args = parser.parse_args(argv)
    args.action = getattr(args, "action", None) or "list"
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
