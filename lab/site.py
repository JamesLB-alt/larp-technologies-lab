"""`lab site`: turn finished experiments into the LARP Technologies Lab website.

Static HTML only. Safety choices:
  * raw HTML in READMEs is escaped, and links/images may only use http(s), mailto, # or relative paths;
  * every page carries a Content-Security-Policy allowing only the site's own files;
  * no outside fonts, scripts or trackers; the sphere is a local script file;
  * only chart images are published from results/, never raw model outputs, never symlinks;
  * the output folder is only wiped if it was made by this generator.
"""
import html
import re
import shutil
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from pathlib import Path

import markdown

from lab import LAB_ROOT

EXPERIMENTS = LAB_ROOT / "experiments"
SITE_DIR = LAB_ROOT / "site"
MARKER = ".larp-site"
NAME = "LARP Technologies Lab"
_FOLDER = re.compile(r"(\d{4})-(\d{2})-(\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*")
_IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp")  # no .svg: it can carry script
_SAFE_SCHEMES = ("http://", "https://", "mailto:", "#")
_CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "base-uri 'none'; form-action 'none'; object-src 'none'")


@dataclass
class Post:
    slug: str
    title: str
    date: date
    read_minutes: int
    html: str
    images: list[Path] = field(default_factory=list)


def _safe_url(url: str) -> str:
    plain = re.sub(r"[\x00-\x20]", "", html.unescape(url)).lower()
    if plain.startswith(_SAFE_SCHEMES):
        return url
    scheme = re.match(r"[a-z][a-z0-9+.-]*:", plain)
    return "#" if scheme or plain.startswith("//") else url


def render_markdown(text: str) -> str:
    md = markdown.Markdown(extensions=["tables", "fenced_code"])
    md.preprocessors.deregister("html_block")  # raw HTML becomes visible text, never markup
    md.inlinePatterns.deregister("html")
    out = md.convert(text)
    return re.sub(r'(href|src)="([^"]*)"', lambda m: f'{m.group(1)}="{_safe_url(m.group(2))}"', out)


def parse_experiment(folder: Path) -> Post | None:
    """A Post for a finished experiment, or None for drafts and folders that aren't experiments."""
    m = _FOLDER.fullmatch(folder.name)
    readme = folder / "README.md"
    if not m or not readme.is_file() or readme.is_symlink():
        return None
    text = readme.read_text()
    if "TODO(you)" in text:  # unfinished: hypothesis or write-up still has placeholders
        return None
    title_match = re.search(r"^# (.+)$", text, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else folder.name
    body = text.replace(title_match.group(0), "", 1) if title_match else text
    body = re.sub(r"^_Started \d{4}-\d{2}-\d{2}_\s*$", "", body, count=1, flags=re.MULTILINE)  # date is in the header
    results = folder / "results"
    images = sorted(
        p for p in (results.iterdir() if results.is_dir() else [])
        if p.suffix.lower() in _IMAGES and p.is_file() and not p.is_symlink()
    )
    unreferenced = [p for p in images if f"results/{p.name}" not in body]
    if unreferenced:
        body += "\n\n## Charts\n\n" + "\n\n".join(f"![{p.stem}](results/{p.name})" for p in unreferenced)
    words = len(re.findall(r"\w+", body))
    return Post(
        slug=folder.name, title=title, date=date(*map(int, m.groups())),
        read_minutes=max(1, round(words / 220)), html=render_markdown(body), images=images,
    )


def _page(title: str, root: str, main: str, description: str) -> str:
    e = html.escape
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{_CSP}">
<meta name="referrer" content="no-referrer">
<meta name="description" content="{e(description)}">
<title>{e(title)}</title>
<link rel="icon" href="{root}logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
<header class="top">
  <a class="brand" href="{root}index.html"><img src="{root}logo.svg" alt="">LARP</a>
  <nav class="nav">
    <a href="{root}index.html#about">About</a><a href="{root}index.html#research">Research</a>
    <a href="{root}index.html#log">Log</a><a href="{root}index.html#faq">FAQ</a>
  </nav>
</header>
{main}
<footer><span>© {date.today().year} {NAME}</span><span>Not a real company. Probably.</span><span>Built on one laptop.</span></footer>
</body>
</html>
"""


AREAS = [
    ("Evals", "Figuring out whether a model is actually good, or just good at sounding good."),
    ("Small models", "What can a model that fits on a laptop really do? More than you'd think. Less than it claims."),
    ("Interpretability", "Opening the box and poking the neurons to see which ones yelp."),
    ("Whatever's next", "The lab's charter is “whatever got interesting this week.” This box is always open."),
]
FAQ = [
    ("Is this a real lab?", "It has a command-line tool, a database, a logo and a website. You decide."),
    ("What does LARP stand for?", "Officially: Live Action Research Projects. Unofficially: you already know."),
    ("Where does the compute come from?", "One laptop. No GPUs were rented in the making of this lab."),
    ("Are the results peer reviewed?", "Every experiment states its hypothesis before it runs, which is more than some papers do. "
     "Beyond that: no, and please don't cite us."),
    ("Can I join?", "It's a one-person lab for now. Hiring freeze is self-imposed. Also I'm broke."),
]


def _index(posts: list[Post]) -> str:
    e = html.escape
    areas = "".join(
        f'<div class="area"><span class="n">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></div>'
        for i, (t, d) in enumerate(AREAS, 1)
    )
    if posts:
        rows = "".join(
            f'<li><a href="posts/{p.slug}/index.html"><span class="meta">{p.date.strftime("%b %d, %Y").upper()} · '
            f'{p.read_minutes} MIN READ</span><span class="title">{e(p.title)}</span><span class="arrow">→</span></a></li>'
            for p in posts
        )
        log = f'<ul class="log">{rows}</ul>'
    else:
        log = '<p class="empty">No finished experiments yet. The lab is thinking. (Or procrastinating.)</p>'
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in FAQ)
    main = f"""<main>
<section class="hero" aria-label="{NAME}">
  <canvas id="sphere" aria-hidden="true"></canvas>
  <div class="hero-text">
    <h1>LARP Technologies <span>Lab</span></h1>
    <p class="tag">Live Action Research Projects · Est. 2026 · One laptop</p>
  </div>
</section>
<section class="about" id="about">
  <p class="label">(01) About</p>
  <p class="statement">Asking weird questions of small models. <em>On one laptop. For fun.</em></p>
  <p class="small">Every experiment starts with a question and a hypothesis written down before anything runs.
  Then we measure, and write up what surprised us. Sometimes the hypothesis survives.</p>
</section>
<section id="research">
  <p class="label">(02) What we poke at</p>
  <div class="areas">{areas}</div>
</section>
<section id="log">
  <p class="label">(03) Research log</p>
  {log}
</section>
<section class="faq" id="faq">
  <p class="label">(04) FAQ</p>
  {faq}
</section>
</main>
<script src="sphere.js" defer></script>"""
    return _page(NAME, "", main, "Asking weird questions of small models, on one laptop, for fun.")


def _post_page(p: Post) -> str:
    e = html.escape
    main = f"""<main class="post">
  <a class="back" href="../../index.html#log">← Research log</a>
  <h1>{e(p.title)}</h1>
  <p class="meta">{p.date.strftime("%b %d, %Y").upper()} · {p.read_minutes} MIN READ</p>
  <article class="body">{p.html}</article>
</main>"""
    return _page(f"{p.title} · {NAME}", "../../", main, p.title)


def build_site(experiments: Path = EXPERIMENTS, out: Path = SITE_DIR) -> list[Post]:
    out = Path(out)
    if out.exists() and any(out.iterdir()) and not (out / MARKER).is_file():
        raise RuntimeError(f"{out} is not a LARP site folder (no {MARKER} marker); refusing to overwrite it.")
    posts = [p for d in sorted(Path(experiments).iterdir()) if d.is_dir() and (p := parse_experiment(d))]
    posts.sort(key=lambda p: (p.date, p.slug), reverse=True)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("Generated by `lab site`. Safe to delete; rebuilt on every run.\n")
    assets = resources.files("lab") / "site_assets"
    for name in ("style.css", "sphere.js", "logo.svg"):
        (out / name).write_text((assets / name).read_text())
    (out / "index.html").write_text(_index(posts))
    for p in posts:
        dest = out / "posts" / p.slug
        (dest / "results").mkdir(parents=True)
        (dest / "index.html").write_text(_post_page(p))
        for img in p.images:
            shutil.copyfile(img, dest / "results" / img.name)
    return posts
