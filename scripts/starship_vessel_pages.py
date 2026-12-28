"""starship_vessel_pages.py -- turns the vessels of starship_vessels.py into pages (entities/starships/). Used by build_starship_pages.py."""
import re

import starship_vessels as ships
from build_item_pages import slugify

CLASH = {"Sabre", "Iconoclast Class Destroyer", "Rak’Gol Marauder"}      # another page has this slug
RACES = [("Ork", r"\bork\b|kroozer|\brok\b|deffstorm|wurldbreaka|rippa|attack ship|brute ram"), ("Dark Eldar", r"torture-class|corsair-class|soul reaver"),
         ("Eldar", r"eldar|hellebore|hemlock|nightshade|aurora|eclipse|shadow|wraithship|dragonship|elissar|aconite|solaris|crow spirit"), ("Stryxis", r"stryxis"), ("Rak’Gol", r"rak’gol"), ("Kroot", r"kroot"), ("Yu’vath", r"void wasp|whisperer$"),
         ("Chaos", r"chaos|soulcage|hellbringer|devastation|retaliator|pestilaan|slaughter|carnage|hades|infidel|iconoclast class destroyer|debaser|gift of despair|dark lancer|promise of sedition|the reaver")]
POS = r"(?:Prow|Port|Starboard|Dorsal|Keel|Aft|Fore)"
ITEM = re.compile(r"(?<=[.)\]!?*†]) (?=(?:\d+x? )?[†*“‘]*[A-Z][^.:;()•]{1,70}(?::| \((?:Macrobattery|Lance|Torpedo|Launch|Landing)))| (?=• )")
LABEL = re.compile(r"^(?!A space station requires)((?:\d+x? )?[†*“‘]*[A-Z][^.:;()•]{1,70}):(?= )")
SECTIONS = [(r"essentialcomponents", "Essential Components"), (r"(?:supplemental|optional)components", "Supplemental Components"), (r"arm[ae]ments?andord.*", "Armament and Ordnance"), (r"modifiersumm.*", "Modifier Summary"),
            (r"specialrules?andmodifiersumm.*", "Special Rules and Modifier Summary"), (r"specialrulesandcomplications|(?:ship)?complicationsandspecialrules", "Complications and Special Rules")]


def short(name):
    return re.sub(r"^Implacable Flame.*", "Implacable Flame", re.split(r"[—–] ?Flagship|–Karrad", name)[0].strip())


def slug_of(name):
    return slugify(name) + ("-starship" if name in CLASH else "")


def heading(h):
    k = ships.key(h)
    for rx, t in SECTIONS:
        if re.fullmatch(rx, k):
            return t
    t = re.sub(r"(?:^|(?<=[ “-]))[a-z]", lambda m: m[0].upper(), h.lower().strip(": "))
    t = re.sub(r"(?<= )(Of|To|The|And|In)\b", lambda m: m[0].lower(), t)
    return t.replace("Rak’gol", "Rak’Gol").replace("Warspheres", "Warspheres")


# lists whose line breaks are lost in the text layer: a new item starts at these words
GM_KIT = re.compile(r" (?=Strelov \d|(?<!or )Geller Field|(?:Multiple|Single) Void|Ship Master|M(?:ark |–)1\.r|Pressed-crew|Voidsmen Q|M–\d{3}|(?<!2x )(?<!Armoured )(?:Port|Starboard|Prow|Dorsal|Keel) [A-Z]|Armoured Prow|Munitorium|Temple-shrine|2x |Yu’vath Gravity|\*+ ?[A-Z]|Incomprehensible|Intersystem Vessel)")
BREAKS = [("Gellar field. ", "Single Void"), ("Shadow Field Generator ", "Torture Holds:"), ("Shadow Field Generator ", "6 Phantom"), ("Single Void Shield Array ", "Air Pumps:"), ("Multiple Void Shield Array ", "Vitae Pattern")]


def relined(xs, book):
    if book == "rt-thegamemasterskit-sourcebook":
        xs = [y for x in xs for y in GM_KIT.split(x)]
    for a, b in BREAKS:
        xs = [y for x in xs for y in x.replace(a + b, a.strip() + "\n" + b).split("\n")]
    return xs


def shaped(xs):
    """Run-on lists -> one item per line. Nothing but white space and the bold marks may change."""
    out, whole = [], []
    for x in xs:                                             # a sentence cut by the column break
        if whole and x[0].islower() and not re.search(r"[.!?:]$", whole[-1]):
            whole[-1] += " " + x
        else:
            whole.append(x)
    for x in whole:
        parts = [p for p in ITEM.split(x) if p]
        if re.sub(r"\s", "", "".join(parts)) != re.sub(r"\s", "", x):
            raise SystemExit(f"text lost: {x[:80]!r}")
        for p in parts:
            p = p.strip()
            out.append("- " + p[1:].strip() if p.startswith("•") else LABEL.sub(r"**\1:**", p))
    text = []
    for n, p in enumerate(out):
        text += ([""] if n and not (p.startswith("- ") and out[n - 1].startswith("- ")) else []) + [p]
    return text


def linker(index):
    """index: [(component, link)] -> function that links component names, the longest first. Only whole names: "Boyz Barracks" is not the Component "Barracks"."""
    alt = {}
    for name, to in index:
        n = re.sub(r"^(?:Mark|M)[– -](?=\d)", "\0", name)
        n = re.escape(n).replace(r"\-", "-").replace(r"\ ", " ")
        n = re.sub(r"[- ]pattern", "\1", n, flags=re.I)
        n = re.sub("[–-]", "\2", n)
        n = re.sub("Gell[ae]r", "Gell[ae]r", n).replace("Auger", "Aug[eu]r").replace("Strelov", "Str?elov").replace("Voidsmen", "Voids?m[ae]n").replace("Retro\2thrusters", "Retro[ –-]?thrusters")
        n = n.replace("Compartmentalised", "Compartmentali[sz]ed").replace("stabilised", "stabili[sz]ed").replace("Saturnine", "Saturn?ine")
        n = n.replace("\\\0", "\0").replace("\0", "(?:Mark|M)[ –-]").replace("\1", "[ –-]pattern").replace("\2", "[ –-]")
        alt.setdefault(n + ("?" if n.endswith("s") else "s?"), to)
    rxs = sorted(alt, key=len, reverse=True)
    rx = re.compile(r"(?<![\w\[-])(?:" + "|".join(f"({r})" for r in rxs) + r")(?![\w\]-])", re.I)

    def put(m):
        before = re.search(r"([A-Za-z‘’'-]+) $", m.string[:m.start()])
        if before and before[1][0].isupper() and not re.fullmatch(POS + r"|Craftsmanship|Two|Three", before[1]):
            return m[0]                                      # part of a longer name
        if re.match(r" (?!Prow|Port|Starboard|Dorsal|Keel|Strelov|Gell|Multiple|Single|Ship|Pressed|Voidsmen|Temple|Munitorium|Armoured|Mark|M–|Vitae)[A-Z][a-z]+", m.string[m.end():]):
            return m[0]
        return f"[{m[0]}]({alt[rxs[m.lastindex - 1]]})"
    return lambda s: rx.sub(put, s)


def race(v):
    s = f"{short(v['name'])} {v['stats'].get('Hull', '')} {v['stats'].get('Class', '')}".lower()
    if short(v["name"]) in ("The Reaver", "Optimus Nemesis", "Iniquity Reaver Ship"):
        return "Chaos"
    return next((r for r, rx in RACES if re.search(rx, s)), "Imperial")


def hull_of(v, hulls):
    """hulls: {slug: name} -> slug of the official hull page for the ship's class"""
    c = re.sub(r"[^a-z ]", " ", v["stats"].get("Class", "").lower())
    hits = [s for s in hulls if re.search(rf"\b{re.escape(s.split('-class')[0].replace('-', ' '))}\b", c) and "-class" in s]
    return hits[0] if len(hits) == 1 else "lunar-class-cruiser" if re.search(r"\bgothic\b", c) else None
