"""creature_dev.py -- helpers for interactive work on the creature pages: from creature_dev import *

F, J            the page builder and the list of entries
entries()       the entries of J
problems()      try every entry, list those that cannot be read, write nothing
pg(title)       file of the page with this title
tb(title, rx)   lines of that page that match rx
load(), save(d) the entry list as (d, {(title, book): entry}), and writing it back
ed(by, title, book, [old, new], ...)   add text repairs to an entry
near(book, pages, rx, before, length)  source text around a pattern
rows(book, a, z, width), hl(book, a, z)   source paragraphs, headings
section(e)      the part of a page that comes from one entry
coverage(books) characteristics against the rows in the text; profile text that stands on no page
A build takes about 170 s and commit() about 90 s: run them in separate calls, a call ends after 300 s.
verify(books)   characteristics on the pages against those measured by position (profiles.json of survey_profiles.py)
"""
import glob
import json
import os
import re
from pathlib import Path

from dev_helpers import *  # noqa: F401,F403
from build_item_pages import source_label
from dev_helpers import PYB, man, run

F, J = "scripts/build_creature_pages.py", "data/creature_entries.json"
SCRATCH = os.path.expanduser("~/.hermes/cache/scratch/")
LINE = {"dh1": "Dark Heresy (1st ed.)", "rt": "Rogue Trader", "dw": "Deathwatch", "bc": "Black Crusade", "ow": "Only War"}


def entries():
    return json.loads(Path(J).read_text())["creatures"]


def problems():
    return run(f"{PYB} {F} --manifest data/extraction_manifest.json --raw-dir raw --out entities --list-problems")


def pages():
    return sorted(glob.glob("entities/creatures/*.md") + glob.glob("entities/npcs/*.md"))


def pg(title):
    return next((g for g in pages() if json.loads(re.search(r"(?m)^title: (.*)$", Path(g).read_text())[1]) == title), None)


def tb(title, rx, width=330):
    print("--", title)
    for x in Path(pg(title)).read_text().split("\n"):
        if re.search(rx, x):
            print("  ", x[:width])


def book_name(b):
    return source_label({"slug": b, "line": man[b]["line"]}, man).split(" ", 1)[1]


def verify(books, measured=SCRATCH + "profiles.json"):
    measured, n, bad = json.loads(Path(measured).read_text()), 0, []
    norm = lambda x: re.sub(r"[^a-z0-9]", "", x.replace("ﬁ", "fi").replace("ﬃ", "ffi").replace("ﬀ", "ff").lower())    # noqa: E731
    for e in entries():
        if e["book"] not in books or not e["profile"]:
            continue
        t, head = Path(pg(e["title"])).read_text(), f"\n## {LINE[man[e['book']]['line']]}\n"
        more = f"{head.rstrip()} – "                          # two books of one game line: the source under the profile tells them apart
        if more in t:
            parts = re.split(r"(?=\n## )", t)
            t = next(x for x in parts if x.startswith(more) and re.search(r"(?m)^_Source: .*p\. ", x) and book_name(e["book"]) in x.split("\n")[1])
        t = t[t.index(head):] if head in t else t
        row = re.search(r"\| WS \| BS .*\n\|[-|]+\n\|(.*)\|", t)[1].split("|")
        page = [re.sub(r" ?\(.*?\)", "", v).strip() for v in row][:9]
        hits = [r for r in measured if r["book"] == e["book"] and e["page"] <= r["page"] <= e["page"] + 3 and norm(e["profile"]) in norm(r["title"])]
        n += bool(hits)
        if not any(["—" if re.fullmatch(r"[–—-]+", v.strip()) else v.strip() for v in r["val"]][:9] == page for r in hits):
            bad.append((e["title"], page, hits[0]["val"] if hits else "not measured"))
    return n, bad


def load():
    d = json.loads(Path(J).read_text())
    return d, {(e["title"], e["book"]): e for e in d["creatures"]}


def save(d):
    Path(J).write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")


def ed(by, title, book, *pairs):
    e = by[title, book]
    e["edit"] = e.get("edit", []) + [list(x) for x in pairs if list(x) not in e.get("edit", [])]


def near(book, at, rx, before=60, length=420):
    for q, x in paras(book):
        if q in at:
            for m in list(re.finditer(rx, x))[:2]:
                print(f"\n[{book} {q}] …{x[max(0, m.start() - before):m.start() + length]!r}")


def rows(book, a, z, width=150):
    print(f"\n######## {book} {a}-{z}")
    for q, x in paras(book):
        if a <= q <= z:
            print(f"[{q}] ({len(x)}) {x[:width]!r}" + (f" … {x[-width // 2:]!r}" if len(x) > width else ""))


def hl(book, a, z, width=44):
    print("\nHEADS", book, [(q, x.lstrip("# ")[:width]) for q, x in paras(book) if a <= q <= z and x.startswith("#")])


def section(e):
    t = Path(pg(e["title"])).read_text()
    t = t[t.index("\n# "):]
    parts = [x for x in re.split(r"(?=\n## )", t) if re.search(rf"(?m)^_Source: .*{re.escape(book_name(e['book']))}, p", x)]
    heads = tuple("\n## " + x for x in LINE.values())
    return "".join(parts) if parts and parts[0].startswith(heads) else t


def coverage(books):
    squeeze = lambda x: re.sub(r"[^a-z0-9]", "", re.sub(r"\]\([^)]*\)", "]", x).lower())                             # noqa: E731
    n, bad = 0, []
    for e in entries():
        if e["book"] in books and "chars" in e:
            n += 1
            want = "".join(str(v) for v in e.get("bonus", {}).values()) + "".join(re.sub(r"\D", "", v) for v in e["chars"])
            have = [re.sub(r"\D", "", x) for q, x in paras(e["book"]) if e["page"] - 1 <= q <= e["page"] + 5 and re.fullmatch(r"[\d()_*–—\- ]{15,}", x)]
            if want not in have:
                bad.append((e["title"], e["book"], e["page"], e["chars"], e.get("bonus")))
    print(n, "profiles; row differs:", bad)
    every = squeeze("\n".join(Path(g).read_text() for g in pages() + glob.glob("entities/creature-categories/*.md")))
    for b in sorted(books):
        for q, x in paras(b):
            if re.search(r"(Movement|Move): ?\d|^(Talents|Traits|Skills|Weapons|Gear): ", x):
                parts = [y for y in re.split(r"(?<=[.;,)]) ", re.sub(r"[†*]", "", x)) if len(squeeze(y)) > 18 and not re.search(r"\d+m\b|[Pp]en |Reload|Rld|\d[dD]\d|:", y)]
                if lost := [y for y in parts if squeeze(y) not in every]:
                    print("NOT ON A PAGE", b, q, len(lost), "of", len(parts), [y[:80] for y in lost[:2]])


def status(build_output, pairs):
    """Write the counts of a build into STATUS.md; pairs = [(old text, new text)], each found exactly once."""
    m = re.search(r"(\d+) creatures, (\d+) named characters, (\d+) in several", build_output)
    t = Path("STATUS.md").read_text()
    t = re.sub(r"\| Creatures \| \d+ from", f"| Creatures | {m[1]} from", t)
    t = re.sub(r"\| Named characters \| \d+ from", f"| Named characters | {m[2]} from", t)
    t = re.sub(r"plus an index; \d+ span", f"plus an index; {m[3]} span", t)
    n = len(glob.glob("entities/**/*.md", recursive=True))
    t = re.sub(r"- \d+ pages in entities/\. Lint: \d+ pages", f"- {n} pages in entities/. Lint: {n} pages", t, count=1)
    for a, b in pairs:
        if t.count(a) != 1:
            raise ValueError(f"STATUS.md: found {t.count(a)} times: {a[:80]!r}")
        t = t.replace(a, b)
    Path("STATUS.md").write_text(t)
