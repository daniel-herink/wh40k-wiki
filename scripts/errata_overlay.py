"""errata_overlay.py -- puts the official errata and FAQ on the pages they concern. Used by write_page() in page_io.py.

data/errata.json is written by build_errata.py: {"folder/page": [{"item", "line", "text", "cite", "source"}]}. The printed rules stay as they are;
the corrections stand in a block of their own, at the end of the page or (list pages) at the end of the item's section.
What a page already quotes is left out. Adding twice changes nothing.
"""
import json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data/errata.json"
START, END = "<!-- errata -->", "<!-- /errata -->"
NOTE = "**Errata:** official corrections or answers for this page stand [at its end](#errata-and-faq)."
_data = None


def plain(s):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\]\([^)]*\)", "]", s).lower())


def data():
    global _data
    if _data is None:
        _data = json.loads(FILE.read_text()) if FILE.exists() else {}
    return _data


def strip(text):
    text = re.sub(rf"\n*{START}.*?{END}\n*", "\n\n", text, flags=re.S)
    return text.replace(NOTE + "\n\n", "")


def block(es, level):
    out = []
    for n, e in enumerate(es):
        out += [e["text"], ""]
        if n + 1 == len(es) or es[n + 1]["cite"] != e["cite"]:
            out += [e["cite"], ""]
    return "\n".join([START, "", f"{'#' * level} Errata and FAQ", "", *out, END])


def add(text, path):
    es = data().get(f"{path.parent.name}/{path.stem}")
    if not es:
        return text
    text = strip(text).rstrip() + "\n"
    have = plain(text)
    es = [e for e in es if plain(e["key"]) not in have]
    if not es:
        return text
    for item in dict.fromkeys(e["item"] for e in es if e["item"]):
        m = re.search(rf"(?ms)^## {re.escape(item)}\s*$.*?(?=^## |\Z)", text)
        if not m:
            raise SystemExit(f"errata: no heading {item!r} on {path}")
        text = text[:m.end()].rstrip() + "\n\n" + block([e for e in es if e["item"] == item], 3) + "\n\n" + text[m.end():]
    whole = [e for e in es if not e["item"]]
    if whole:
        text = text.rstrip() + "\n\n" + block(whole, 2) + "\n"
        text = re.sub(r"(?m)^(# .+)\n\n?", lambda m: f"{m[1]}\n\n{NOTE}\n\n", text, count=1)
    new = [s for s in dict.fromkeys(e["source"] for e in es) if f'"{s}"' not in text]
    if new:
        text = re.sub(r'(?m)^(sources:\n(?:  - .*\n)+)', lambda m: m[1] + "".join(f'  - "{s}"\n' for s in new), text, count=1)
    return text.rstrip() + "\n"
