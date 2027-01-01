"""dev_helpers.py -- helpers for reading sources and checking pages during interactive work. Not part of the build.

At the start of a session, or after the Python session was reset:

    import sys; sys.path.insert(0, "/proj/staq7cana0/design_azp_01/devel/c78636/code/wh40k-wiki/scripts")
    from dev_helpers import *

Importing changes the working directory to the repo. Standard library only, so it also works outside the project's Python.
Code that needs PyMuPDF has to run through run(f"{PYB} script.py").
"""
import glob
import json
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
PYB = "/proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python"
SC = str(Path.home() / ".hermes/cache/scratch") + "/"
ARGS = " --manifest data/extraction_manifest.json --raw-dir raw --out entities"
man = {r["slug"]: r for r in json.loads((ROOT / "data/extraction_manifest.json").read_text())}


def run(cmd):
    """Run a shell command in the repo; stderr is appended after "ERR", a failure after "EXIT"."""
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=ROOT)
    return r.stdout + (f"\nERR {r.stderr[-3000:]}" if r.stderr.strip() else "") + (f"\nEXIT {r.returncode}" if r.returncode else "")


def build(name):
    """build("regiment_pages") runs scripts/build_regiment_pages.py on a copy of entities/ and lists the pages that differ.
    Pages that only lost something get it back from a later step: the real pages come from scripts/rebuild_pages.sh."""
    out = f"{SC}try_build"
    run(f"mkdir -p {out} && rsync -a --delete entities/ {out}/entities/")
    return run(f"{PYB} scripts/build_{name}.py{ARGS.replace('--out entities', f'--out {out}/entities')}") + run(f"diff -rq entities {out}/entities")


@lru_cache(maxsize=None)
def paras(book):
    """[(page, paragraph)] of a book. Same reading as load() in build_origin_pages.py; keep the two alike."""
    rec = man[book]
    md = (ROOT / "raw" / rec["line"] / book / f"{book}-full.md").read_text()
    return [(int(p), " ".join(x.replace("‟", "’").replace("„", "‘").split()))
            for p, b in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)
            for x in b.split("\n\n") if x.strip() and not x.strip().startswith("<!--")]


def outline(book, first, last, width=170):
    """Print the paragraphs of a page range, cut to width."""
    for p, x in paras(book):
        if first <= p <= last:
            print(f"[{p}] ({len(x)}) {x[:width]}")


def edit(path, pairs):
    """Replace each old text with its new one. All must occur exactly once, or nothing is written."""
    s = Path(path).read_text()
    for a, b in pairs:
        if s.count(a) != 1:
            raise ValueError(f"{path}: found {s.count(a)} times: {a[:80]!r}")
        s = s.replace(a, b)
    Path(path).write_text(s)


def nq(text):
    """Letters and digits only, link targets dropped: for comparing source text with page text."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\]\([^)]*\)", "]", text).lower())


def show(page, limit=4000, width=250):
    """Print a page below its front matter: show("regiments/kasrkin-ow")."""
    t = (ROOT / "entities" / f"{page}.md").read_text()
    print("\n".join(x[:width] for x in t[t.index("\n# "):].split("\n") if x.strip())[:limit])


def odd(pages):
    """Print paragraphs that start or end in the middle of a sentence."""
    for g in sorted(pages):
        t = Path(g).read_text()
        for x in t[t.index("\n# "):].split("\n\n"):
            if len(x) < 3 or x.lstrip("\n").startswith(("|", "_", "#", "- ", "**", "–", "—", ">")):
                continue
            if not re.search(r"[.!?)”’\"\]:…*]$", x.strip()) or re.match(r"[a-z]", x):
                print("ODD", os.path.basename(g), repr(x[:90]), "...", repr(x[-70:]))


def missing(source, page_text, shortest=22):
    """Sentences of the source text (a string) that do not stand in the page text."""
    have = nq(page_text)
    return [x for z in source.split("\n") if not z.startswith("#") for x in re.split(r"(?<=[.!?”:]) ", z) if len(x) > shortest and nq(x) not in have]


def broken(pattern="entities/**/*.md"):
    """[(page, target)] of links to pages that do not exist."""
    return [(g, x) for g in glob.glob(pattern, recursive=True) for x in re.findall(r"\]\(([^)#\s]+\.md)", Path(g).read_text())
            if not x.startswith("http") and not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(g), x)))]


def check():
    """Lint and link check of the whole wiki; prints the result, returns True if both are clean."""
    lint = run(f"{PYB} scripts/lint_item_pages.py --entities entities --bleed-report {SC}bl.txt")
    bad = broken()
    print(lint[:1500], f"\nbroken links: {len(bad)}", bad[:5])
    return ", 0 problems" in lint and not bad


def commit(message):
    """Commit everything, but only if check() is clean. Never pushes."""
    if not check():
        print("NOT COMMITTED")
        return
    r = subprocess.run("git add -A && git commit -q -F -", shell=True, input=message, capture_output=True, text=True, cwd=ROOT)
    print(r.stderr, run("git log --oneline -1; git show --shortstat --format= HEAD; git status --short | wc -l"))
