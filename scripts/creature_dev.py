"""creature_dev.py -- helpers for interactive work on the creature pages: from creature_dev import *

F, J            the page builder and the list of entries
entries()       the entries of J
problems()      try every entry, list those that cannot be read, write nothing
pg(title)       file of the page with this title
tb(title, rx)   lines of that page that match rx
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
