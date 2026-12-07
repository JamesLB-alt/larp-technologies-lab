"""`lab site`: turn finished experiments into the LARP Technologies Lab website.

Static HTML only. Safety choices:
  * raw HTML in READMEs is escaped, and links/images may only use http(s), mailto, # or relative paths;
  * every page carries a Content-Security-Policy allowing only the site's own files;
  * no outside fonts, scripts or trackers; the sphere is a local script file;
  * only chart images are published from results/, never raw model outputs, never symlinks;
  * an experiment's interactive/ folder publishes only top-level .js/.json/.css files (≤ 1 MB), and only
    when it has a lab.js; those scripts load as same-origin modules under the same CSP;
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
# Public Google Form for visitor questions; opens in a new tab.
QUESTION_FORM = "https://example.com/question-form"
# The lab's public source code. With the question form, the only outside links the site makes.
SOURCE_URL = "https://github.com/JamesLB-alt/larp-technologies-lab"
ASK_ENABLED = False  # question box switched off for now; set True to bring every Ask link back
ASK_ATTRS = f'href="{QUESTION_FORM}" target="_blank" rel="noopener noreferrer"'
_FOLDER = re.compile(r"(\d{4})-(\d{2})-(\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*")
_IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp")  # no .svg: it can carry script
_SAFE_SCHEMES = ("http://", "https://", "mailto:", "#")
_INTERACTIVE = (".js", ".json", ".css")
_INTERACTIVE_MAX = 1024 * 1024  # bytes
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
    interactive: list[Path] = field(default_factory=list)


def _interactive_files(folder: Path) -> list[Path]:
    """Publishable files of an experiment's interactive/ folder: only if it has a lab.js."""
    i = folder / "interactive"
    if not i.is_dir() or i.is_symlink() or not (i / "lab.js").is_file() or (i / "lab.js").is_symlink():
        return []
    files = sorted(p for p in i.iterdir()
                   if p.suffix in _INTERACTIVE and not p.name.startswith(".") and p.is_file() and not p.is_symlink())
    if sum(p.stat().st_size for p in files) > _INTERACTIVE_MAX:
        raise ValueError(f"{i} is over 1 MB of .js/.json/.css; refusing to publish it")
    return files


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
        interactive=_interactive_files(folder),
    )


TABS = [("About", "index.html#about"), ("Research", "research.html"), ("Log", "log.html"), ("FAQ", "index.html#faq")]


def _page(title: str, root: str, main: str, description: str, active: str = "", head: str = "") -> str:
    e = html.escape
    nav = "".join(
        f'<a{" class=\"active\"" if label == active else ""} href="{root}{href}">{label}</a>' for label, href in TABS
    ) + (f'<a class="ask" {ASK_ATTRS}>Ask ↗</a>' if ASK_ENABLED else "")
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
<link rel="stylesheet" href="{root}style.css">{head}
</head>
<body>
<header class="top">
  <a class="brand" href="{root}index.html"><img src="{root}logo.svg" alt="">LARP</a>
  <nav class="nav">{nav}</nav>
</header>
{main}
<footer><span>© {date.today().year} {NAME}</span><span>Not a real company. Probably.</span><span>Built on one laptop. <a href="{SOURCE_URL}" target="_blank" rel="noopener noreferrer">Source</a></span></footer>
</body>
</html>
"""


AREAS = [
    ("Evals", "Figuring out whether a model is actually good, or just good at sounding good.",
     "Most of AI research is measurement. Before asking “did it get better?” you have to decide what "
     "“better” means, and that decision quietly sets every number you report. Here we build the tests "
     "first and argue about them a lot."),
    ("Small models", "What can a model that fits on a laptop really do? More than you'd think. Less than it claims.",
     "Everything here runs on one Mac with 24 GB of memory, so the subjects are models up to about 8 billion "
     "parameters. Small models are cheap to poke, quick to retrain, and honest about where reasoning breaks down."),
    ("Interpretability", "Opening the box and poking the neurons to see which ones yelp.",
     "Behaviour tells you what a model does. Looking at its activations tells you why. Small models are the right "
     "size for this: you can actually read what's inside."),
    ("Whatever's next", "The lab's charter is “whatever got interesting this week.” This box is always open.",
     "New topic, new folder, same method. If a question is interesting and fits on a laptop, it qualifies."),
]
METHOD = [
    ("Question", "Something specific enough to be answered by an experiment."),
    ("Hypothesis", "Written down before anything runs. A hypothesis you can't be wrong about isn't one."),
    ("Experiment", "Same data, same settings, one thing changed at a time. Every run is logged."),
    ("Measure", "Decide what counts as right before looking at the answers, not after."),
    ("Write it up", "Especially the part that didn't go to plan. That's usually the interesting part."),
]
FAQ = [
    ("Is this a real lab?", "It has a command-line tool, a database, a logo and a website. You decide."),
    ("What does LARP stand for?", "Officially: Live Action Research Projects. Unofficially: you already know."),
    ("Where does the compute come from?", "One laptop. No GPUs were rented in the making of this lab."),
    ("Are the results peer reviewed?", "Every experiment states its hypothesis before it runs, which is more than some papers do. "
     "Beyond that: no, and please don't cite us."),
    ("Can I join?", "It's a one-person lab for now. Hiring freeze is self-imposed. Also I'm broke."),
    # A third item is a link (label, url) added after the answer. Everything else in the FAQ is plain text.
    ("Can I contribute?", "Absolutely! The whole lab is open source. Got an idea for an experiment, spotted a bug, "
     "or think my physics is wrong? Open a pull request and I'll read every one.", ("See the code on GitHub →", SOURCE_URL)),
]
ASK_FAQ = ("How do I ask a question?", "Use the Ask button. It's a short Google Form: your question, plus a name if you want "
           "credit. No email, no sign-in.")
EMPTY_LOG = '<p class="empty">No finished experiments yet. The lab is thinking. (Or procrastinating.)</p>'
HOME_POSTS = 3


def _log_list(posts: list[Post], prefix: str = "") -> str:
    e = html.escape
    if not posts:
        return EMPTY_LOG
    rows = "".join(
        f'<li><a href="{prefix}posts/{p.slug}/index.html"><span class="meta">{p.date.strftime("%b %d, %Y").upper()} · '
        f'{p.read_minutes} MIN READ</span><span class="title">{e(p.title)}</span><span class="arrow">→</span></a></li>'
        for p in posts
    )
    return f'<ul class="log">{rows}</ul>'


def _areas_grid() -> str:
    e = html.escape
    return '<div class="areas">' + "".join(
        f'<div class="area"><span class="n">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></div>'
        for i, (t, d, _) in enumerate(AREAS, 1)
    ) + "</div>"


def _index(posts: list[Post]) -> str:
    e = html.escape
    faq_items = FAQ[:-1] + [ASK_FAQ] + FAQ[-1:] if ASK_ENABLED else FAQ
    def _answer(item):
        text = e(item[1])
        if len(item) == 3:
            label, url = item[2]
            text += f' <a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(label)}</a>'
        return text

    faq = "".join(f"<details><summary>{e(item[0])}</summary><p>{_answer(item)}</p></details>" for item in faq_items)
    ask = f"""<section class="ask-section" id="ask">
  <p class="label">(04) Ask the lab</p>
  <p class="statement">Got a question? <em>No question is too random.</em></p>
  <p class="small">Drop it in the question box. It's free. Every question gets read, and the ones we can test turn into experiments in the log.</p>
  <a class="ask-button" {ASK_ATTRS}>Ask a question ↗</a>
</section>""" if ASK_ENABLED else ""
    more = f'<a class="more" href="log.html">All posts ({len(posts)}) →</a>' if len(posts) > HOME_POSTS else (
        '<a class="more" href="log.html">Research log →</a>' if posts else "")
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
  <div class="label-row"><p class="label">(02) What we poke at</p><a class="more" href="research.html">Our research →</a></div>
  {_areas_grid()}
</section>
<section id="log">
  <div class="label-row"><p class="label">(03) Latest from the log</p>{more}</div>
  {_log_list(posts[:HOME_POSTS])}
</section>
{ask}
<section class="faq" id="faq">
  <p class="label">({"05" if ASK_ENABLED else "04"}) FAQ</p>
  {faq}
</section>
</main>
<script src="sphere.js" defer></script>"""
    return _page(NAME, "", main, "Asking weird questions of small models, on one laptop, for fun.")


def _research_page() -> str:
    e = html.escape
    areas = "".join(
        f'<div class="area-row"><span class="n">{i:02d}</span><div><h2>{e(t)}</h2><p class="lead">{e(d)}</p>'
        f'<p>{e(more)}</p></div></div>'
        for i, (t, d, more) in enumerate(AREAS, 1)
    )
    method = "".join(
        f'<li><span class="n">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></li>' for i, (t, d) in enumerate(METHOD, 1)
    )
    main = f"""<main class="page">
<header class="page-head">
  <p class="label">Research</p>
  <h1>What we poke at, <em>and how.</em></h1>
</header>
<section class="tight">{areas}</section>
<section>
  <p class="label">The method</p>
  <ol class="method">{method}</ol>
</section>
<section class="ask-row">
  <a class="more big" href="log.html">Read the research log →</a>
  {f'<a class="ask-button" {ASK_ATTRS}>Ask a question ↗</a>' if ASK_ENABLED else ""}
</section>
</main>"""
    return _page(f"Research · {NAME}", "", main, "The research areas and method of LARP Technologies Lab.", active="Research")


def _log_page(posts: list[Post]) -> str:
    years: dict[int, list[Post]] = {}
    for p in posts:
        years.setdefault(p.date.year, []).append(p)
    body = "".join(
        f'<section class="tight"><p class="label">{y}</p>{_log_list(ps)}</section>' for y, ps in years.items()
    ) or f'<section class="tight">{EMPTY_LOG}</section>'
    ask = f"""<section class="ask-row">
  <p class="small">Want to see your question in here?</p>
  <a class="ask-button" {ASK_ATTRS}>Ask a question ↗</a>
</section>""" if ASK_ENABLED else ""
    count = f"{len(posts)} finished experiment{'s' if len(posts) != 1 else ''}"
    main = f"""<main class="page">
<header class="page-head">
  <p class="label">Research log · {count}</p>
  <h1>Every experiment, <em>including the embarrassing ones.</em></h1>
</header>
{body}
{ask}
</main>"""
    return _page(f"Research log · {NAME}", "", main, "Every finished LARP Technologies Lab experiment.", active="Log")


def _post_page(p: Post) -> str:
    e = html.escape
    lab_link = '\n  <a class="lab-link" href="lab.html">Open the interactive lab →</a>' if p.interactive else ""
    main = f"""<main class="post">
  <a class="back" href="../../log.html">← Research log</a>
  <h1>{e(p.title)}</h1>
  <p class="meta">{p.date.strftime("%b %d, %Y").upper()} · {p.read_minutes} MIN READ</p>{lab_link}
  <article class="body">{p.html}</article>
</main>"""
    return _page(f"{p.title} · {NAME}", "../../", main, p.title, active="Log")


def _lab_page(p: Post) -> str:
    """Split view: the experiment's own interactive stage on the left, the full write-up on the right."""
    e = html.escape
    names = {f.name for f in p.interactive}
    head = '\n<link rel="stylesheet" href="lab.css">' if "lab.css" in names else ""
    main = f"""<main class="lab">
  <section class="lab-stage" aria-label="Interactive model">
    <div class="lab-view"><canvas id="lab-canvas" aria-label="3D model, drag to rotate"></canvas></div>
    <div class="lab-controls" id="lab-controls"><p class="lab-loading">Loading the interactive model…</p></div>
  </section>
  <div class="lab-report">
    <a class="back" href="index.html">← Plain write-up</a>
    <h1>{e(p.title)}</h1>
    <p class="meta">{p.date.strftime("%b %d, %Y").upper()} · INTERACTIVE LAB</p>
    <article class="body">{p.html}</article>
  </div>
</main>
<script type="module" src="lab.js"></script>"""
    return _page(f"{p.title} · interactive lab · {NAME}", "../../", main, p.title, active="Log", head=head)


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
    # Never upload local-only files, even if a deploy tool drops secrets into this folder.
    (out / ".vercelignore").write_text(".env*\n.larp-site\n.gitignore\n.vercelignore\n")
    assets = resources.files("lab") / "site_assets"
    for name in ("style.css", "sphere.js", "logo.svg", "vercel.json"):
        (out / name).write_text((assets / name).read_text())
    (out / "fonts").mkdir()
    for name in ("SpaceMono-Regular.ttf", "SpaceMono-OFL.txt"):
        (out / "fonts" / name).write_bytes((assets / "fonts" / name).read_bytes())
    (out / "index.html").write_text(_index(posts))
    (out / "research.html").write_text(_research_page())
    (out / "log.html").write_text(_log_page(posts))
    for p in posts:
        dest = out / "posts" / p.slug
        (dest / "results").mkdir(parents=True)
        (dest / "index.html").write_text(_post_page(p))
        for img in p.images:
            shutil.copyfile(img, dest / "results" / img.name)
        if p.interactive:
            (dest / "lab.html").write_text(_lab_page(p))
            for f in p.interactive:
                shutil.copyfile(f, dest / f.name)
    return posts
