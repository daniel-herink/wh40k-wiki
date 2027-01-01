"""build_gear_fits.py -- what ammunition and upgrades fit, at the top of their gear pages.

Adds to gear/ammunition.md, weapon-upgrades.md, armour-upgrades.md and vehicle-upgrades.md a list grouped by what the items fit and a
column "Fits" in the alphabetical list. The words are those of the books: the column "Can Upgrade", or "Used With:", "Upgrades:" and
"Applies to:" in the description. data/gear_fits.json has the items where the book says it elsewhere or only implies it ("ours": true),
and groups that the words alone do not give. Runs after the builders of these pages and can be repeated. An item without a group stops
the build.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_io import write_page  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data/gear_fits.json"
LINES = {"Dark Heresy (1st ed.)": "DH1", "Dark Heresy (2nd ed.)": "DH2", "Rogue Trader": "RT", "Deathwatch": "DW", "Black Crusade": "BC", "Only War": "OW"}
OURS = " (our reading)"
MARK = "**By what they fit**"
CLASSES = [("Pistol weapons", r"\bpistols?\b(?! grip)"), ("Basic weapons", r"\bbasic\b"), ("Heavy weapons", r"\bheavy\b")]
FAMILIES = [("Bolt weapons", r"\bbolt\b|\bbolter"), ("Solid Projectile weapons", r"solid projectile|\bSP\b|autogun|autopistol|stub |\bhand cannon|hunting rifle|shotgun"), ("Las weapons", r"\blas\b"), ("Plasma weapons", r"plasma"),
            ("Melta weapons", r"\bmelta\b"), ("Flame weapons", r"\bflame"), ("Launchers", r"\blauncher"), ("Low-Tech and Primitive weapons", r"(?<!non-)\blow-tech|(?<!non-)\bprimitive")]


def ammunition(s):
    g = [("Bolt weapons", r"\bbolt(?:er|gun|s|-class)?\b"), ("Solid Projectile weapons", r"solid projectile|autogun|autopistol|\bstub|hand cannon|hunting rifle|sniper rifle|autocannon|assault cannon|naval pistol"), ("Shotguns", r"shotgun|shotcannon"),
         ("Las weapons", r"\blas|long las|long-las"), ("Plasma weapons", r"plasma"), ("Melta weapons", r"melta|infern(?:o|us) pistol"), ("Flame weapons", r"\bflame"), ("Bows and crossbows", r"bow"), ("Low-Tech weapons", r"low-tech|flintlock|musket"),
         ("Needle, web and other exotic weapons", r"needle|dartcaster|\bweb|exotic|shuriken|crystal caster"), ("Exitus weapons", r"exitus"), ("Vehicle weapons and artillery", r"vehicle-class|mortar|manticore|griffon")]
    return [n for n, rx in g if re.search(rx, s, re.I)], [n for n, _ in g]


def weapon_upgrades(s):
    order = ["Any weapon", "Any ranged weapon", "Any melee weapon", *(n for n, _ in CLASSES), *(n for n, _ in FAMILIES), "Bombs and missiles", "Other"]
    if re.match(r"any weapon\b(?! with| capable)", s, re.I):
        return ["Any weapon"], order
    if re.search(r"\b(?:bombs|missiles)$", s, re.I):
        return ["Bombs and missiles"], order
    s = re.sub(r"\((?:except|without)[^)]*\)", "", s)
    melee = re.search(r"\bmelee\b|close combat", s, re.I)
    got = [n for n, rx in CLASSES if re.search(rx, s, re.I)]
    got += ["Any melee weapon"] if melee else []
    got = got or [n for n, rx in FAMILIES if re.search(rx, s, re.I)]
    if not got and re.search(r"\branged\b|full auto|semi|suppressing fire", s, re.I):
        got = ["Any ranged weapon"]
    return got, order


def armour_upgrades(s):
    order = ["Any armour", "Any armour, with limits", "Power armour", "Carapace armour", "Flak armour", "Mesh armour", "Primitive armour", "Terminator and Centurion armour"]
    s = re.sub(r",? with the exception of power armour", " except", s, flags=re.I)
    got = [n for n, rx in (("Power armour", r"\bpower"), ("Carapace armour", "carapace"), ("Flak armour", "flak"), ("Mesh armour", "mesh"), ("Primitive armour", r"(?<!non-)primitive"), ("Terminator and Centurion armour", "terminator|centurion")) if re.search(rx, s, re.I)]
    if re.search(r"^any$|^any (?:type of )?armou?r(?:$|,)", s, re.I):
        got.insert(0, "Any armour")
    elif re.search(r"non-primitive|any (?:suit of (?!power)|fully )|any armour which", s, re.I):
        got.insert(0, "Any armour, with limits")
    return got, order


def vehicle_upgrades(s):
    order = ["Any vehicle", "Enclosed vehicles", "Tracked vehicles", "Flyers"]
    return (["Flyers"] if "flyer" in s.lower() else ["Enclosed vehicles"] if "Enclosed" in s else ["Tracked vehicles"] if "Tracked" in s else ["Any vehicle"] if re.search("vehicle", s, re.I) else []), order


PAGES = {"ammunition": ammunition, "weapon-upgrades": weapon_upgrades, "armour-upgrades": armour_upgrades, "vehicle-upgrades": vehicle_upgrades}
NOTES = {"ammunition": "Shotguns are Solid Projectile weapons, so ammunition for any Solid Projectile weapon also fits them.", "weapon-upgrades": "An upgrade that is limited to a class stands under the class, also if only some families of that class can take it."}


def unlink(s):
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)


def statements(body):
    """[(game line, words of the book)] of one entry."""
    out, head, line = [], None, []
    for x in unlink(re.sub(r"<!-- errata -->.*?<!-- /errata -->", "", body, flags=re.S)).split("\n"):
        if x.startswith("|"):
            c = [y.strip() for y in x.strip("|").split("|")]
            if head is None:
                head = c
            elif set("".join(c)) <= set("-: "):
                continue
            elif (v := dict(zip(head, c)).get("Can Upgrade", "—")) not in ("—", "–", "-", ""):
                out.append((dict(zip(head, c))["Source"].split()[0], v))
            continue
        head = None
        if x.startswith("#"):
            line = [s for n, s in LINES.items() if n in x] or line
        out += [("/".join(line), re.sub(r"\s*(?:can take this upgrade|can have melee attachments)$", "", m[1].strip())) for m in re.finditer(r"(?:Used [Ww]ith|Upgrades?|Applies to):\**:? *([^.\n]+)", x)]
    return out


def key(s):
    """The same statement in other words: "Any Basic-class Las weapon" = "Any Las weapons of the Basic class"."""
    return frozenset(w.rstrip("s") for w in re.findall(r"[a-z]+", s.lower()) if w not in {"any", "all", "weapon", "weapons", "class", "of", "the", "or", "and", "a", "only", "kinds", "types"})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review", type=Path, help="write all items with their words and groups to this file")
    args = ap.parse_args()
    data, bad, review, told = json.loads(DATA.read_text()), [], [], []
    for page, sort in PAGES.items():
        path = args.out / f"gear/{page}.md"
        text = re.sub(rf"(?ms)^{re.escape(MARK)}\n.*?(?=^\| Item \|)", "", path.read_text())
        m = re.search(r"(?m)^\| Item \| Lines \|(?: Fits \|)?\n\|[-|]+\|\n((?:\|.*\n)+)", text)
        bodies = {b.split("\n", 1)[0]: b.split("\n", 1)[1] for b in re.split(r"(?m)^## ", text)[1:]}
        given, groups, rows, order = dict(data[page]), {}, [], sort("")[1]
        for x in m[1].strip().split("\n"):
            name, anchor, lines = re.match(r"\| \[(.+?)\]\(#([^)]*)\) \| ([^|]*?) \|", x).groups()
            g, said = given.pop(name, {}), {}
            for line, s in [] if "fits" in g else statements(bodies[name]):
                said.setdefault(key(s), (s, []))[1].extend(y for y in line.split("/") if y)
            if "fits" in g:
                fits = g["fits"] + (OURS if g.get("ours") else "")
            elif len(said) == 1:
                fits = next(iter(said.values()))[0]
            else:
                fits = "; ".join(f"{', '.join(dict.fromkeys(ls))}: {s}" for s, ls in said.values())
            words = [g["fits"]] if "fits" in g else [s for s, _ in said.values()]
            into = g.get("groups") or [n for n in order if any(n in sort(s)[0] for s in words)]
            if not fits or not into or set(into) - set(order):
                bad.append(f"{page}: {name}: {fits!r} -> {into}")
            for n in into:
                groups.setdefault(n, []).append(f"[{name}](#{anchor})")
            rows.append(f"| [{name}](#{anchor}) | {lines} | {fits} |")
            review.append(f"{page} | {name} | {fits} | {'; '.join(into)}")
        bad += [f"{page}: {n} is in gear_fits.json but not on the page" for n in given]
        top = [MARK, "", *([NOTES[page], ""] if page in NOTES else []), *(f"- **{n}:** {', '.join(groups[n])}" for n in order if n in groups), "",
               "**All items.** “Fits” follows the wording of the book, in short where the book only says it in the description" + (f";{OURS.replace(' (', ' “').replace(')', '”')} marks items whose book only implies it." if any(OURS in r for r in rows) else "."), ""]
        new = "\n".join([*top, "| Item | Lines | Fits |", "|---|---|---|", *rows]) + "\n"
        write_page(path, text[:m.start()] + new + text[m.end():])
        told.append(f"{len(rows)} {page}")
    if args.review:
        args.review.write_text("\n".join(review) + "\n")
    if bad:
        raise SystemExit("\n".join(bad))
    print("what they fit: " + ", ".join(told))
    return 0


if __name__ == "__main__":
    sys.exit(main())
