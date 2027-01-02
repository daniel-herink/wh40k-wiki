"""Shared helper for page generators: write a page without churning its dates.

Generated pages carry `created:` / `updated:` in their frontmatter. A full rebuild (`--clean`) regenerates every
page, so stamping today's date on each one turns every rebuild into a 1,000+ file diff that hides the real
changes. write_page() keeps the existing page's `created`, and keeps its `updated` too unless the rest of the
page actually changed.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import errata_overlay  # noqa: E402
import paragraph_breaks  # noqa: E402
import quality_links  # noqa: E402
import rule_links  # noqa: E402
import skill_links  # noqa: E402


def heading_anchor(heading: str) -> str:
    """The anchor a Markdown viewer gives a heading: punctuation goes without a trace ("Auspex/Scanner" -> auspexscanner), a space becomes a hyphen. Not the slug of a file name."""
    return re.sub(r"[^\w\- ]", "", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()).replace(" ", "-")


def page_title(text: str) -> str:
    """The title in the front matter of a page. Entries have it in quotes, some general rules pages (using-talents.md) do not."""
    title = re.search(r"(?m)^title: (.*)$", text)[1]
    return json.loads(title) if title.startswith('"') else title


ENTITIES = Path(__file__).resolve().parent.parent / "entities"


def guard():
    """Later steps add to the pages of earlier ones, so one builder on its own strips entities/. Only rebuild_pages.sh may write there.
    Checked on import: the builders empty their folder before the first write_page()."""
    args = sys.argv[1:]
    if not Path(sys.argv[0]).name.startswith("build_") or os.environ.get("WIKI_REBUILD") or {"--check", "--list-problems"} & {a.split("=")[0] for a in args}:
        return
    out = next((a.split("=", 1)[1] if "=" in a else b for a, b in zip(args, [*args[1:], ""]) if a.split("=")[0] == "--out"), None)
    if out and Path(out).resolve() == ENTITIES:
        sys.exit(f"{Path(sys.argv[0]).name}: a single step would strip what later steps add to entities/. Run scripts/rebuild_pages.sh, "
                 "or give --out a copy of entities/ (dev_helpers.build() does that). WIKI_REBUILD=1 overrides.")


guard()
BROKEN = re.compile(r"\b(hand|face|ship|air|ground|surface)(?:-to|to-)(hand|face|ship|air|ground|surface)\b", re.I)      # "hand-to-hand" cut at a line end

DATE_RE = re.compile(r"^(created|updated): (\S+)$", re.M)


def _strip_dates(text: str) -> str:
    return DATE_RE.sub(r"\1: -", text)


LABELS = json.loads((Path(__file__).resolve().parent.parent / "data/label_lists.json").read_text())
AFTER_LIST = re.compile(r"(?<=[.!?]) (?=All of the materials in this kit )")      # text that follows a list, not its last entry


def tidy_lists(text: str, slug: str) -> str:
    """Lists the PDF text runs together ("...: • one • two", "Adept: ... Arbitrator: ...") -> markdown lists."""
    out = []
    labels = LABELS.get(slug, [])
    label_re = re.compile(rf"(?:(?<=^)|(?<=[\w.!?:)–] ))({'|'.join(map(re.escape, sorted(labels, key=len, reverse=True)))}): ?(?=\S)") if labels else None
    front = text.startswith("---")
    for line in text.split("\n"):
        if front or line.startswith(("|", "#", "_Source")):
            front = front and not (line == "---" and out)
            out.append(line)
            continue
        if re.search(r"(?:^|\s)[•●▪]", line):
            head, *items = re.split(r"\s*(?:(?<=\s)|^)[•●▪]\s*", line)
            pad = "  " if head.startswith("- ") else ""
            tail = ""
            if items and AFTER_LIST.search(items[-1]):
                items[-1], tail = AFTER_LIST.split(items[-1], 1)
            if head.strip():
                out += [head.rstrip()] + ([] if pad else [""])
            elif len(out) > 1 and out[-1] == "" and out[-2].startswith("- "):       # the list goes on in this paragraph
                out.pop()
            out += [f"{pad}- {i.strip()}" for i in items if i.strip()] + (["", tail] if tail else [])
            continue
        hits = list(label_re.finditer(line)) if label_re else []
        if len(hits) >= 3:
            if line[:hits[0].start()].strip():
                out += [line[:hits[0].start()].strip(), ""]
            out += [f"- **{m[1]}:** {line[m.end():n.start() if n else len(line)].strip()}" for m, n in zip(hits, hits[1:] + [None])]
            continue
        out.append(line)
    return "\n".join(out)


DEEDS = Path(__file__).resolve().parent.parent / "data/deed_links.json"                      # written by build_deed_pages.py


def add_deeds(text: str, path: Path) -> str:
    """Deathwatch Specialities and Chapters: a line under the title with their Deeds and Chapter Trappings."""
    line = json.loads(DEEDS.read_text()).get(f"{path.parent.name}/{path.stem}") if DEEDS.exists() else None
    text = re.sub(r"\n\n[^\n]*<!--deeds-->", "", text)                                          # the line of an earlier run; links may have changed it
    return re.sub(r"(?m)^(# .+)$", lambda m: f"{m[1]}\n\n{line}<!--deeds-->", text, count=1) if line else text


VERSIONS = json.loads((Path(__file__).resolve().parent.parent / "data/other_versions.json").read_text())


def add_versions(text: str, path: Path) -> str:
    """A line under the title (and the fan-made note) with the same role in other books."""
    text = re.sub(r"\n\n[^\n]*<!--versions-->", "", text)                                       # the line of an earlier run
    me = f"{path.parent.name}/{path.stem}"
    others = [b if a == me else a for a, b in VERSIONS["pairs"] if me in (a, b)]
    if not others:
        return text
    links = []
    for p in others:
        name, kind, book = VERSIONS["pages"][p]
        links.append(f"[{name}](../{p}.md) ({kind}, {book})")
    line = f"**Other version{'s' * (len(links) > 1)}:** {'; '.join(links)}<!--versions-->"
    return re.sub(r"(?m)^# .+$(?:\n\n> \*\*Fan-made:.*$)?", lambda m: f"{m[0]}\n\n{line}", text, count=1)


def write_page(path: Path, text: str, old: str | None = None) -> bool:
    """Write text to path, preserving dates from `old` (the page's previous content; read from path if None).
    Returns True if the content (ignoring dates) changed."""
    text = BROKEN.sub(r"\1-to-\2", text)
    text = errata_overlay.add(add_versions(add_deeds(text, path), path), path)
    text = skill_links.add(quality_links.add(rule_links.add(paragraph_breaks.add(tidy_lists(text, path.stem)), path.parent.name), path), path)
    if old is None and path.exists():
        old = path.read_text()
    if old:
        prev = dict(DATE_RE.findall(old))
        changed = _strip_dates(old) != _strip_dates(text)
        if "created" in prev:
            text = re.sub(r"^created: \S+$", f"created: {prev['created']}", text, count=1, flags=re.M)
        if not changed and "updated" in prev:
            text = re.sub(r"^updated: \S+$", f"updated: {prev['updated']}", text, count=1, flags=re.M)
    else:
        changed = True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return changed


def snapshot(dirs: list[Path]) -> dict[Path, str]:
    """Read existing pages before a --clean wipe, so write_page can still see their dates."""
    out = {}
    for d in dirs:
        if d.exists():
            for f in d.rglob("*.md"):
                out[f] = f.read_text()
    return out
