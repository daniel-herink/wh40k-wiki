"""errata_reader.py -- the six errata documents as single entries, for the errata overlay.

read(line, rows) -> [{"line", "doc", "p", "book", "page", "name", "kind", "text": [paragraphs]}]; kind: "errata" or "faq".
A paragraph starts an entry if it names a page near its beginning or asks a question; everything else goes on with the entry before it.
"""
import re

DOCS = {"dh1": "dh1-darkheresy-errata-v3-0", "rt": "rt-errata-v-1-4-hq", "dw": "dw-living-errata-v1-1", "bc": "bc-errata-english-cs3-hq", "ow": "ow-only-war-living-errata-v1-0-hqfin", "dh2": "dh2-dark-heresy-2nd-ed-faq-v12"}
CORE = {"dh1": "dh1-core-rulebook", "rt": "rt-corerulebook", "dw": "dw-corerulebook", "bc": "bc-core-rulebook", "ow": "ow-core-rulebook", "dh2": "dh2-core-rulebook"}
BOOKS = {"THE INQUISITOR’S HANDBOOK ERRATA": "dh1-the-inquisitor-s-handbook", "Lure of the": "rt-lure-of-the-expanse", "Into the Storm": "rt-intothestorm", "Battlefleet": "rt-battlefleetkoronus", "Hostile Acquisitions": "rt-hostileacquisitions",
         "The Koronus": "rt-thekoronusbestiary", "Stars of": "rt-stars-of-inequity", "Rites of Battle": "dw-ritesofbattle", "GM Kit": "bc-game-master-s-kit", "Hand of Corruption": "bc-hand-of-corruption", "Hammer of the Emperor": "ow-hammer-of-the-emperor",
         "Dark Heresy Game Master’s Kit": "dh2-gamemaster-s-kit-book", "Forgotten Gods": "dh2-forgotten-gods", "Enemies Within": "dh2-enemies-within", "Enemies Without": "dh2-enemies-without", "Enemies Beyond": "dh2-enemies-beyond",
         "Dark Heresy Core Rulebook": "dh2-core-rulebook"}
FAQ = re.compile(r"(?i)^(?:frequently(?: asked questions)?|asked questions)$")
# headings that belong to the text of an entry; all others only divide the document
INSIDE = {"Duplicated Skills and Talents", "Telepathic Connection", "The Power of Fate", "Small Units and Attack Dice", "Ammunition and Specialist Equipment", "Multiple Hits and Vehicles", "DISPOSABLE LAUNCHER", "Lr Ll", "Shiv"}
JUNK = re.compile(r"(?i)^\++$|fantasy ?flight|^(?:fantasy|flight|games|usa|tm|™)$|games? workshop|all rights reserved|permission of the pub|product code|free downloads|roseville|1975 west|^respective logos|^symbols, vehicles|^uk and other|^to their respective|"
                  r"^by any means|^in any form|^under license|^units and unit|^only war, and all|^inc\. all|^swers to rule|^to rule queries|^for more information|special thanks|^this (?:is the (?:living )?errata|section includes)|^the following are (?:corr|quest)|^elcome acolytes|"
                  r"^you can also raise|^2 innocence|^chapter [ivx]+: [\w :,]+$|^“(?:abandoning|the burden of command|no, i don)|^–(?:magos|commander|corporal)|^version")
PAGE = r"\((?:[Pp]ages?|p\.) ?(\d+)|\((\d{3})\)|\b[Pp]ages? (\d+)"
START = re.compile(rf"^(?=.{{0,150}}?(?:{PAGE}))|^(?:The revisions to the psychic rules|Brazen Myrmidon:|Fatigue \(GM|Replace the Cerebus|Tau Battlesuit Weapon Systems:|The Adepta Sororitas starting gear|The Skills Interrogation and Survival|The Starting Skills and Starting Talents|Appendix I: Combat)")
GOES_ON = ("Special: ", "Replace the Traits entry", "Travel Encounters", "Acquisitions. The Example", "If the character dies", "–30 penalty", "Upgrade.” This text", "Question: Can these talents", "Question: Can a character combine this talent", "Question: Can this talent be", "Question: With 2 degrees", "Question: Would using this power",
           "This section presents a modified")
SPLIT = re.compile(r"(?<=[.”?]) (?=Question: )|(?<=[.”]) (?=(?!See |This |The )[A-Z][\w’/ -]{2,60} \((?:pages?|p\.?) ?\d+[^)]*\): )")
STOP = {"dw": "Appendix I: Deathwatch Weapons"}              # weapon tables with fewer dice: see TABLES in build_errata.py


def read(line, rows):
    out, book, kind, now = [], CORE[line], "errata", None
    for p, x in rows:
        if x.startswith("#"):
            h = x.lstrip("# ").strip()
            if h == STOP.get(line):
                break
            if h == "Telepathic Connection":                 # RT p. 5: a box of its own, for p. 162 of the core rulebook
                now = {"line": line, "doc": DOCS[line], "p": p, "to": p, "book": book, "page": 162, "name": h, "kind": kind, "text": [f"**{h}**"]}
                out.append(now)
            elif h in INSIDE or h.startswith("Special: "):
                now["text"].append(h if h.startswith("Special") else f"**{h}**")
            elif FAQ.match(h):
                kind, now, book = "faq", None, CORE[line]
            elif h in BOOKS:
                book, now = BOOKS[h], None
            continue
        if JUNK.search(x):
            continue
        for y in SPLIT.split(x):
            goes_on = y.startswith(GOES_ON) or not (START.match(y) or y.startswith("Question:")) or now and re.match(r"[a-z(]", y)
            if goes_on:
                if not now:
                    raise SystemExit(f"{DOCS[line]} p. {p}: belongs to no entry: {y[:80]!r}")
                now["text"].append(y)
                now["to"] = p
                continue
            m = re.search(PAGE, y)
            name = re.split(r" ?\((?:[Pp]ages?|p\.?)? ?\d", y)[0] if line != "dh1" and kind == "errata" else ""
            now = {"line": line, "doc": DOCS[line], "p": p, "to": p, "book": book, "page": int(m[1] or m[2] or m[3]) if m else None, "name": name[:80], "kind": kind, "text": [y]}
            out.append(now)
    return out
