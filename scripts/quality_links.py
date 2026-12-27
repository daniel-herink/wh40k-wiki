"""quality_links.py -- links from any page to entities/qualities/. Used by write_page() in page_io.py.

Linked are the entries of "Special" columns ("Blast (3), Tearing") and qualities named in a text ("the Tearing quality", "Good craftsmanship").
The names come from data/qualities.json, so the order in which the pages are built does not matter.
"""
import json
import re
from pathlib import Path

FOLDER = "qualities"
DATA = json.loads((Path(__file__).resolve().parent.parent / "data/qualities.json").read_text())
SQ = re.compile(r"[^a-z0-9]")
LINK = re.compile(r"(\[[^\]]*\]\([^)]*\))")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + "-quality"


NAMES = {SQ.sub("", n.lower()): n for n in DATA["names"]}
NAMES |= {SQ.sub("", a.lower()): n for a, n in DATA["aliases"].items()}
SPELL = sorted({*DATA["names"], *DATA["aliases"]}, key=len, reverse=True)
NAME = "|".join(re.escape(n).replace(r"\-", "[- ]?").replace(r"\ ", "[- ]?") for n in SPELL)
VALUE = r"(?: ?(?:\([^()]*\)|\[[^\[\]]*\])| \d+(?![\w.]))?"
ENTRY = re.compile(rf"(?i)(?<![\w-])({NAME})(?![\w-])({VALUE})")
WHOLE = re.compile(rf"(?i)[\s†*.+]*(?:{NAME})(?![\w-]){VALUE}(?:[\s†*.]+(?:{NAME})(?![\w-]){VALUE})*[\s†*.‡]*")
WORD = r"(?:[Ww]eapon )?(?:[Ss]pecial )?[Qq]ualit(?:y|ies)\b"
PROSE = re.compile(rf"(?<![\w-])((?:{NAME}){VALUE}(?:(?:, (?:and |or )?| and | or ){'(?:'}{NAME}){VALUE})*)(?= {WORD})")
CRAFT = re.compile(r"(?<![\w-])((?:Poor|Common|Good|Best|Exceptional|Master)[- ][Cc]raftsmanship)(?![\w-])")


def to(name):
    return f"../{FOLDER}/{slug(NAMES[SQ.sub('', name.lower())])}.md"


def cell(text):
    """One cell of a Special column: an entry links only if it is nothing but names and values."""
    parts = re.split(r"([,;] ?(?![^(\[]*[)\]]))", text)
    return "".join(ENTRY.sub(lambda m: f"[{m[1]}]({to(m[1])}){m[2]}", x) if WHOLE.fullmatch(x) and "](" not in x else x for x in parts)


def prose(line, own):
    def group(m):
        armour = re.search(r"(?i)\barmou?r (?:with|that has|also has|has) (?:the )?$", m.string[:m.start()])

        def one(n):
            if not n[1][0].isupper():
                return n[0]
            k = to("Primitive (Armour)") if armour and n[1] == "Primitive" else to(n[1])
            return n[0] if k.endswith("/" + own) else f"[{n[1]}]({k}){n[2]}"
        return ENTRY.sub(one, m[0])
    parts = LINK.split(line)
    out = "".join(x if n % 2 else PROSE.sub(group, x) for n, x in enumerate(parts))
    if own != "craftsmanship.md" and f"{FOLDER}/craftsmanship.md" not in out:
        parts = LINK.split(out)
        for n in range(0, len(parts), 2):
            parts[n], hit = CRAFT.subn(rf"[\1](../{FOLDER}/craftsmanship.md)", parts[n], count=1)
            if hit:
                break
        out = "".join(parts)
    return out


def add(text, path):
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    head, body = (front[0], text[front.end():]) if front else ("", text)
    out, cols = [], None
    for line in body.split("\n"):
        if line.startswith("|"):
            if cols is None:                                 # the head of a table
                cols = [n for n, h in enumerate(line.split("|")) if h.strip().lower() in ("special", "qualities")]
            elif cols and not re.fullmatch(r"[|:\- ]+", line):
                c = line.split("|")
                for n in cols:
                    if n < len(c):
                        c[n] = cell(c[n])
                line = "|".join(c)
        else:
            cols = None
            if not line.startswith(("#", "_Source")):
                line = prose(line, path.name if path.parent.name == FOLDER else "")
        out.append(line)
    return head + "\n".join(out)
