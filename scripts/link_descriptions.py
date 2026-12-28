#!/usr/bin/env python3
"""link_descriptions.py — Attach each table row's description paragraph(s) from the prose extraction.

FFG armoury chapters give every item a stat row in a table plus a description in the body text, headed by
the item name. Heading styles differ per line; after prose extraction they appear as:
    "#### Laspistol" + paragraph            DH1: separate heading block
    "lasPIstol Compact and reliable, ..."   DH2/RT: small-caps run-in heading (case scrambled)
    "LASGUN Produced in the trillions ..."  BC/OW: all-caps run-in heading
A run-in heading is the leading run of tokens that are NOT normal sentence-case words; body text always
starts with a normally capitalised word. Each paragraph is split into (heading, body).

Match levels, tried in order; the level used is recorded so pages can show / review it:
  exact           heading == name (compared case-, space-, hyphen- and ligature-insensitively)
  paren-variant   "Hellgun (Lucius)" vs "Lucius Hellgun" / "Hellgun"
  multi           heading lists several items with "and": "FLINTLOCK PISTOL AND FLINTLOCK MUSKET",
                  "SHOTGUN (HUMAN AND LEGION)" — every name word must appear in the heading
  munition        "KRAK" for "Krak Grenade"/"Krak Missile" (name = heading + grenade/missile/round...)
  plural          "Needle Pistols" for "Needle Pistol"
  pattern-base    "HELLGUN" for "Hellgun (Lucius)": the item family's description
Also accepted as exact: "(Lucius-Pattern)" == "(Lucius)", and "Stimm (Drug)" == "Stimm".
Category text is matched separately (heading = the row's table section, or "<words> WEAPONS/ARMOUR/..." of
the same kind whose words all occur in the name, e.g. "LEGION BOLT WEAPONS" for "Legion Bolter") and stored
as category_text — never as the item's own description. Partial-name matches ("Lasgun" for "Hot-shot Lasgun")
are deliberately not attempted.
Nearest page to the table wins within --window pages; ties prefer the stronger level.
A description runs until the next paragraph that has a heading. Interleaved table-row paragraphs and folios
are skipped. Separately, each row's table section ("Primitive Armour") is matched the same way and stored
separately (see category text below): many armour/gear tables only have a category description.

Output: raw/<line>/<slug>/tables/<slug>-descriptions.json
Usage:  python scripts/link_descriptions.py --manifest data/extraction_manifest.json --raw-dir raw \
            [--only SLUG ...] [--window 12] [--report logs/descriptions_report.txt] [-v]
"""

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repair_spaces  # noqa: E402

PAGE_RE = re.compile(r"^<!-- page (\d+) -->$", re.M)
STAT_RE = re.compile(r"\b\d*d\d+\s*(?:[+–-]\s*\d+)?\s*[IREX]\b|\bS/[\d–-]*/[\d–-]*|\b\d+(?:\.\d+)?\s?kg\b")
QUOTE_MAP = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"})
STOP = {"and", "or", "the", "of", "a", "weapons", "weapon", "variant", "variants", "pattern", "human", "s"}
SENTENCE_WORD = re.compile(r"^[A-Z][a-z][a-z'’,.;:!?)-]*$|^(A|I)$|^[“\"‘(][A-Z][a-z]")


def compact(s: str) -> str:
    s = s.translate(QUOTE_MAP).lower()
    s = re.sub(r"[-\s]*pattern\b", "", s)          # "(Lucius-Pattern)" == "(Lucius)"
    s = re.sub(r"-\s*\)", ")", s)
    return re.sub(r"[^a-z0-9()]", "", re.sub(r"[†‡*]+", "", s))


def words(s: str) -> list[str]:
    s = s.translate(QUOTE_MAP).lower()
    s = re.sub(r"[†‡*]+", "", s)
    ws = re.findall(r"[a-z0-9]+", s.replace("-", ""))
    return [w[:-1] if w.endswith("s") and len(w) > 3 else w for w in ws]   # crude singular


def split_heading(text: str, lowercase_heads_ok: bool = False, known: list[str] | None = None) -> tuple[str, str]:
    """Split a run-in heading from its body. `known` = compacted item names in this book; a paragraph that
    starts with a known item name in Title Case ("Las Carbine A lighter, cut down ...") has that name as its
    heading even though the case pattern alone can't tell heading from sentence."""
    if known:
        toks = text.split(" ")
        for n_words in range(min(6, len(toks) - 1), 0, -1):
            cand = " ".join(toks[:n_words])
            if compact(cand) in known and toks[n_words][:1].isupper():
                # the heading may continue past the known name ("FLINTLOCK PISTOL AND FLINTLOCK MUSKET",
                # "Webber WeaPons"): keep consuming heading-styled tokens (not normal sentence words)
                k = n_words
                while k < len(toks) - 1 and toks[k] and not SENTENCE_WORD.match(toks[k]) and \
                        (toks[k].isupper() or re.search(r"[a-z][A-Z]", toks[k]) or toks[k] in ("&", "and", "AND")):
                    k += 1
                return " ".join(toks[:k]), " ".join(toks[k:])
    toks = text.split(" ")
    i = 0
    while i < len(toks) and toks[i] and not SENTENCE_WORD.match(toks[i]):
        i += 1
    head = " ".join(toks[:i]).strip(" :.–-")
    if not head or len(head) > 80 or not re.search(r"[A-Za-z]{3}", head):
        return "", text
    # a lower-case-only start is just a continued sentence from the previous column, not a heading.
    # DH2's small caps extract as lower case with stray capitals ("flame WeaPons", "hand flamer"), so an
    # all-lowercase run counts as a heading only when the body then starts with a capitalised sentence and the
    # block was rendered from a larger font (render marks those with a leading run of >=2 heading words).
    if head == head.lower() and not re.search(r"[A-Z]", head):
        if not (lowercase_heads_ok and 1 <= len(toks[:i]) <= 6 and i < len(toks)):
            return "", text
    return head, " ".join(toks[i:])


ROW_TOKEN = re.compile(r"^(\d+(\.\d+)?|—|–|-|kg|[\d.]+kg|Head|Arms|Body|Legs|All|Arms,|Body,|Legs,|"
                       r"Common|Average|Scarce|Rare|Very|Extremely|Near|Unique|Plentiful|Abundant|Ubiquitous)$")


def looks_like_row(blk: str) -> bool:
    """A table row that leaked into prose: mostly numbers, locations, weights, availability words."""
    toks = blk.split()
    if not 3 <= len(toks) <= 40:
        return False
    hits = sum(1 for t in toks if ROW_TOKEN.match(t))
    return hits >= 0.5 * len(toks) and any(re.match(r"\d", t) for t in toks)


AVAIL_WORDS = r"(Ubiquitous|Abundant|Plentiful|Common|Average|Scarce|Rare|Very Rare|Extremely Rare|Near Unique|Unique)"


def is_cell_tail(body: str) -> bool:
    """Body is only an availability word (+ footnote / chapter footer): a leaked table cell, not prose."""
    b = re.sub(r"Chapter [IVX]+:.*$", "", body).strip()
    b = re.sub(r"[†‡*].*$", "", b).strip()
    return bool(re.fullmatch(AVAIL_WORDS, b)) or bool(re.fullmatch(r"(Melee|Thrown|Pistol|Basic|Heavy)\b.*", b)
                                                     and STAT_RE.search(b))


def split_embedded(blk: str, known: set) -> list[str]:
    cuts = [0]
    for m in re.finditer(r"(?<=[.!?”\"])\s+(?=\S)", blk):
        start = m.end()
        # a closing quote mid-sentence ('MkII “Crusade” pattern Power Armour uses ...', DW Emperor's Chosen p66) is
        # followed by a lower-case word: not a sentence end, so no heading can start there
        if blk[m.start() - 1] in "”\"" and blk[start:start + 1].islower():
            continue
        toks = blk[start:].split(" ", 7)
        for n in range(min(6, len(toks) - 1), 0, -1):
            cand = " ".join(toks[:n])
            nxt = toks[n] if n < len(toks) else ""
            # embedded heading = known name in a heading case pattern, followed by a capitalised sentence word
            heading_like = not SENTENCE_WORD.match(toks[0]) and nxt[:1].isupper()
            is_cat = re.fullmatch(r"(?i)(\S+\s+){0,2}(armour|weapons|fields|grenades|drugs|tools|ammunition)", cand) \
                and any(re.search(r"[a-z][A-Z]|^[A-Z]{2,}", t) for t in toks[:n])
            if heading_like and (compact(cand) in known or is_cat):
                cuts.append(start)
                break
    cuts.append(len(blk))
    return [blk[a:b].strip() for a, b in zip(cuts, cuts[1:]) if blk[a:b].strip()]


def split_labelled(blk: str, known: set) -> list[str]:
    """Split a block at run-in "Name:" labels of known items (RT Twilight Crusade p77-78, p93: "The XV88 battlesuit
    is equipped with the following weapons: Twin-linked Heavy Rail Rifle: The larger and more brutal cousin ...
    Twin-linked Smart Missile System: Utilising missiles ..."). Each piece starts "Name: text"; split_heading then
    takes the name as the heading. Only labels whose name (case-insensitive) is a table item in this book count, so
    rules labels ("Blacksun Filtration Systems:") stay in place."""
    cuts = [0]
    for m in re.finditer(r"(?:^|(?<=[.:!?”\"])\s+)((?:[A-Z][\w'’-]*\s+){0,5}[A-Z][\w'’-]*):\s+(?=[A-Z])", blk):
        name = m.group(1)
        # "Weapon Systems One suit is equipped ...: Burst Cannon:" - the label is the last 1-5 words before ':'
        toks = name.split()
        for n in range(len(toks)):
            if compact(" ".join(toks[n:])) in known:
                start = m.start(1) + len(" ".join(toks[:n])) + (1 if n else 0)
                if start > 0:
                    cuts.append(start)
                break
    cuts.append(len(blk))
    return [blk[a:b].strip() for a, b in zip(cuts, cuts[1:]) if blk[a:b].strip()]


def load_paragraphs(md: Path, lowercase_heads_ok: bool = False, known: set | None = None) -> list[dict]:
    body = md.read_text(errors="replace").split("\n---\n", 1)[-1]
    parts = PAGE_RE.split(body)[1:]
    paras = []
    for i in range(0, len(parts), 2):
        page = int(parts[i])
        for blk in re.split(r"\n\s*\n", parts[i + 1]):
            blk = blk.strip()
            if not blk:
                continue
            # a structured table written back by extract_prose.py ends any description; never part of one
            if blk.startswith(("<!-- table:", "|")):
                paras.append({"page": page, "head": "", "body": "", "skip": True, "table": True})
                continue
            m = re.match(r"^(#+)\s+(.*)$", blk)
            if m:
                h = m.group(2)
                # "New Weapon: Ion Rifle" / "NEW WEAPON: Pulse Weapons" (RT Twilight Crusade p114): the label names
                # the kind of rule; the item is after the colon. Talent/trait labels are left for later phases.
                h = re.sub(r"(?i)^new\s+(weapon|armour|armor|gear|grenade|item|equipment)\s*:\s*", "", h)
                # DH1 doubles some headings ("Las Weapons LAS WEAPONS"; "Long Las Solid Projectile Weapons" where
                # the next section title merged in). Keep the known item name if the heading starts with one.
                if known:
                    # only trim when the remainder is clearly a different heading merged in (Title-Case words
                    # ending in Weapons/Armour/Gear), not part of this one ("Hellpistol & Hellgun (...)")
                    hw = h.split(" ")
                    for n_words in range(min(6, len(hw) - 1), 0, -1):
                        rest = " ".join(hw[n_words:])
                        if compact(" ".join(hw[:n_words])) in known and \
                                re.fullmatch(r"([A-Z][\w-]*\s+)*(Weapons|Armour|Gear|Grenades|Ammunition)", rest):
                            h = " ".join(hw[:n_words])
                            break
                half = h.split(" ")
                if len(half) % 2 == 0 and compact(" ".join(half[: len(half) // 2])) == compact(" ".join(half[len(half) // 2:])):
                    h = " ".join(half[: len(half) // 2])
                paras.append({"page": page, "head": h, "body": "", "block": True})
                continue
            # a table row is short and dense with stat tokens; prose can mention "150kg" and "200 kg" too
            n_stat = len(STAT_RE.findall(blk))
            if (n_stat >= 2 and n_stat * 60 >= len(blk)) or re.fullmatch(r"\d{1,3}", blk) or looks_like_row(blk):
                paras.append({"page": page, "head": "", "body": "", "skip": True})
                continue
            # DH2 sometimes flows several items into one block: "... crowd clearly. magboots Heavy and bulky ...".
            # Split before an embedded known item name that follows sentence-ending punctuation.
            for piece in split_embedded(blk, known) if known else [blk]:
                for sub in split_labelled(piece, known) if known else [piece]:
                    m_lab = re.match(r"^((?:[A-Z][\w'’-]*\s+){0,5}[A-Z][\w'’-]*):\s+(.*)$", sub, re.S)
                    if known and m_lab and compact(m_lab.group(1)) in known:
                        paras.append({"page": page, "head": m_lab.group(1), "body": m_lab.group(2), "block": False})
                        continue
                    head, rest = split_heading(sub, lowercase_heads_ok, known)
                    paras.append({"page": page, "head": head, "body": rest, "block": False})
    merged = []
    for p in paras:
        if merged and p.get("block") and merged[-1].get("block") and not merged[-1]["body"] and \
                merged[-1]["head"].count("(") > merged[-1]["head"].count(")"):
            sep = "" if merged[-1]["head"].endswith("-") else " "
            merged[-1]["head"] += sep + p["head"]
            continue
        merged.append(p)
    paras = merged
    for p in paras:
        p["hc"] = compact(p["head"]) if p["head"] else ""
        p["hw"] = [w for w in words(p["head"]) if w not in STOP] if p["head"] else []
    return paras


CATEGORY_WORDS = {"weapon": "weapon", "grenade": "weapon", "missile": "weapon", "launcher": "weapon",
                  "armour": "armour", "armor": "armour", "field": "force", "gear": "gear", "drug": "gear",
                  "tool": "gear", "consumable": "gear", "cybernetic": "gear", "implant": "gear", "bionic": "gear",
                  "ammunition": "gear", "upgrade": "gear", "clothing": "gear"}
MUNITION_WORDS = {"grenade", "missile", "round", "shell", "charge", "bomb"}


def wmatch(a: str, b: str) -> bool:
    """word a matches word b: equal, or one is a prefix of the other ('bolt' ~ 'bolter') when >=4 chars."""
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))


def covered(ws, by) -> bool:
    return all(any(wmatch(w, x) for x in by) for w in ws)


def item_level(name: str, p: dict) -> str | None:
    """Does paragraph p's heading name THIS item (not just its category)?"""
    if not p["head"]:
        return None
    n = compact(name)
    if p["hc"] == n:
        return "exact"
    hc_untagged = re.sub(r"\((drug|implant|bionic|cybernetic|tool|weapon|armour|upgrade|ammunition)s?\)$", "", p["hc"])
    if hc_untagged == n:
        return "exact"
    if p["hc"] == n + "s" or p["hc"] == n + "es":      # plural heading: "Needle Pistols" for "Needle Pistol"
        return "plural"
    m = re.match(r"^(.*?)\s*\((.+)\)$", name)
    if m:
        base, paren = compact(m.group(1)), compact(m.group(2))
        if p["hc"] in (paren + base, base + paren):
            return "paren-variant"
        # "Hellgun (Lucius)" under heading "HELLGUN": the parenthesis is a manufacturer pattern (RT/BC) or a
        # variant ("Chainaxe (Legion)"); the base heading describes the item family.
        if p["hc"] == base and not re.fullmatch(r"(melee|thrown|\d.*)", paren):
            return "pattern-base"
    nw = [w for w in words(name) if w not in STOP]
    hw_all = words(p["head"])
    hw = p["hw"]
    # heading that lists several items: "FLINTLOCK PISTOL AND FLINTLOCK MUSKET", "SHOTGUN (HUMAN AND LEGION)"
    if ("and" in hw_all or "&" in p["head"]) and nw and covered(nw, hw):
        return "multi"
    # "HELLPISTOL & HELLGUN (LUCIUS-PATTERN)" for "Hellgun (Lucius)": split the list, re-attach the parenthesis
    if "&" in p["head"] or " and " in p["head"].lower():
        m2 = re.match(r"^(.*?)(\(.*\))?$", p["head"])
        tail = m2.group(2) or ""
        for part in re.split(r"\s*(?:&|\band\b)\s*", m2.group(1), flags=re.I):
            if compact(part + " " + tail) == n or compact(part) == n:
                return "multi"
    # munition type heading under grenades/missiles: "KRAK" for "Krak Grenade" / "Krak Missile"
    extra = [w for w in nw if not any(wmatch(w, h) for h in hw)]
    if hw and covered(hw, nw) and extra and set(extra) <= MUNITION_WORDS and len(hw) >= 1:
        return "munition"
    return None


def category_level(name: str, kind: str, section: str | None, p: dict) -> bool:
    """Does p's heading describe the category this item belongs to ("LEGION BOLT WEAPONS", "Primitive Armour")?"""
    if not p["head"]:
        return False
    if section and p["hc"] == compact(section):
        return True
    hw_all = words(p["head"])
    cats = [CATEGORY_WORDS[w] for w in hw_all if w in CATEGORY_WORDS]
    if not cats or cats[-1] != kind.split("-")[0]:
        return False
    rest = [w for w in hw_all if w not in CATEGORY_WORDS and w not in STOP]
    nw = [w for w in words(name) if w not in STOP]
    return bool(rest) and covered(rest, nw)


# words that name a type of weapon or are filler in a full title: not enough on their own to identify an item
GENERIC = set("""pattern mark mk type class series model forge weapon gun pistol rifle lasgun laspistol las carbine long
 compact heavy light shotgun autogun autopistol stub revolver automatic hand cannon bolt bolter boltgun flamer launcher
 grenade missile plasma melta meltagun needle web webber sword blade knife axe hammer maul staff spear dagger power chain
 shock force armour suit helm cloak coat vest shield combat service assault device kit set human best good poor common
 advanced basic primitive unarmed improvised greater lesser""".split())


def title_words(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", re.sub(r"['’]", "", s.lower())) if w not in STOP]


def same_word(a: str, b: str) -> bool:
    """Equal, singular/plural, or (long words only) one misprint apart: "Palantine" / "Palatine"."""
    if a == b or re.sub(r"(es|s)$", "", a) == re.sub(r"(es|s)$", "", b) or a + "s" == b or b + "s" == a:
        return True
    return min(len(a), len(b)) >= 7 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.87


def base_words(name: str) -> list[str]:
    return title_words(re.sub(r"\(.*?\)", "", name))


def contained(name: str, head: str) -> int:
    """How well the item's words fit inside a heading: 2 = together and in order ("Creed-9" in "Hax-Orthlack
    Creed-9 Autogun"), 1 = all there in another order ("Crossbow, Heavy" / "Heavy Crossbow"), 0 = no. At least one
    word has to be distinctive, so "Lasgun" never claims "Drusus Prime Pattern Lasgun"; a reordered match may be
    all generic words only when the heading has no others."""
    n, h = base_words(name), title_words(head)
    if not n or len(h) < len(n):
        return 0
    distinctive = any(w not in GENERIC and len(w) > 2 or w.isdigit() for w in n)
    if not distinctive and len(h) != len(n):
        return 0
    if any(all(same_word(a, b) for a, b in zip(n, h[i:])) for i in range(len(h) - len(n) + 1)):
        return 2
    return 1 if len(n) > 1 and all(any(same_word(a, b) for b in h) for a in n) else 0


# headings that open a class of items inside a chapter ("Ranged Weapons", "Melee Weapons", "Armour", "Gear")
SECTION_CLASSES = [
    ("ranged", r"(new )?ranged weapons?"),
    ("melee", r"(new )?melee weapons?"),
    ("grenade", r"grenades?( ?(and|&|,) ?(missiles?|explosives?))?|explosives"),
    ("armour", r"(new )?armou?r"),
    ("gear", r"(infantry |general )?gear(, tools( and| &) ammunition)?|wargear|tools|ammunition|ammo|clothing( and personal gear)?"
             r"|(drugs?|consumables)( ?(and|&|,) ?.*)?|cybernetics|bionics|implants.*|services|miscellany|servitors"
             r"|familiars|servo[-–]skulls|weapon (upgrades|customisation)|battlefield rations"),
    (None, r"force fields?|(chapter )?relics|.*\bchapter\b.*"),
]
# item classes a table of this kind should not take its text from while there is another choice. A preference, not a
# ban: some books leave out the later class headings, so everything after "Melee Weapons" would count as melee.
CONFLICTS = {"weapon-ranged": {"melee", "armour", "gear"}, "weapon-melee": {"ranged", "armour", "gear", "grenade"},
             "weapon-thrown-or-grenade": {"armour", "gear"}, "armour": {"ranged", "melee", "grenade"},
             "gear": {"ranged", "melee"}, "ammunition": {"melee", "armour"}}


def mark_sections(paras):
    """Give every paragraph its class and the page its section opened on, from the class heading above it. A
    chapter can hold several of each: the Inquisitor's Handbook repeats "Ranged Weapons" for every kind of world."""
    cls, start = None, 0
    for p in paras:
        h = " ".join(p["head"].lower().split()) if p["head"] else ""
        if h:
            for c, pat in SECTION_CLASSES:
                if re.fullmatch(pat, h):
                    if c != cls or p["page"] > start + 1:   # small-caps headings are extracted twice
                        cls, start = c, p["page"]
                    break
        p["cls"], p["sec_page"] = cls, start


def own_section(paras, kind, page):
    """Page where the table's own section opens: the last section of a fitting class at or before the table."""
    want = {"weapon-ranged": {"ranged"}, "weapon-melee": {"melee"}, "weapon-thrown-or-grenade": {"melee", "grenade"},
            "armour": {"armour"}, "gear": {"gear"}, "ammunition": {"gear"}}.get(kind, set())
    return max((p["sec_page"] for p in paras if p["cls"] in want and p["page"] <= page), default=None)


def pair_contained(paras, rows, lo, hi, taken=frozenset()) -> dict[int, int]:
    """Chapter-wide pairing of still-unmatched items with still-unclaimed headings by contained().
    rows: [(row id, name, table kind, page)]. A heading goes to an item of its own class first,
    then to the item with the longest matching name; an item with several equally good headings is left unpaired
    and shows up in the pairing report. Headings in `taken` are another item's exact name ("Heavy Rail Rifle" is not the text for "Rail Rifle")."""
    heads = [i for i, p in enumerate(paras) if p["head"] and not p.get("skip") and lo <= p["page"] <= hi
             and p["hc"] not in taken]
    claims = {}
    for i in heads:
        fits = [((paras[i]["cls"] not in CONFLICTS.get(kind, ()), contained(n, paras[i]["head"]),
                  len(base_words(n))), rid) for rid, n, kind, _ in rows if contained(n, paras[i]["head"])]
        if fits:
            top = max(f[0] for f in fits)
            for f in fits:
                if f[0] == top and usable(paras, i):
                    claims.setdefault(f[1], []).append(i)
    out = {}
    where = {rid: own_section(paras, kind, page) for rid, _, kind, page in rows}
    kinds = {rid: kind for rid, _, kind, _ in rows}
    for rid, hs in claims.items():
        hs = [i for i in hs if where[rid] and paras[i]["sec_page"] == where[rid]] or \
            [i for i in hs if paras[i]["cls"] not in CONFLICTS.get(kinds[rid], ())] or hs   # own section first
        short = min(len(title_words(paras[i]["head"])) for i in hs)
        best = [i for i in hs if len(title_words(paras[i]["head"])) == short]
        if len({paras[i]["hc"] for i in best}) == 1:
            out[rid] = best[0]
    return out


RANK = {"exact": 0, "plural": 1, "paren-variant": 2, "pattern-base": 3, "multi": 4, "munition": 5, "contained": 6}


def usable(paras, i) -> bool:
    # cached per paragraph: find_item/find_category ask about the same paragraphs for every table row
    # (RT core: 231k calls, 50 of 66 s before caching)
    p = paras[i]
    if "_usable" not in p:
        if not p["block"] and (looks_like_row(p["body"]) or is_cell_tail(p["body"]) or STAT_RE.search(p["body"][:60])):
            p["_usable"] = False
        else:
            p["_usable"] = bool(collect(paras, i).strip())
    return p["_usable"]


def find_item(paras, name, page, lo, hi, kind=None):
    best = None
    home = own_section(paras, kind, page)
    for i, p in enumerate(paras):
        if p.get("skip") or not lo <= p["page"] <= hi:
            continue
        lvl = item_level(name, p)
        if lvl and usable(paras, i):
            key = (RANK[lvl], p["cls"] in CONFLICTS.get(kind, ()), not (home and p["sec_page"] == home),
                   abs(p["page"] - page))
            if best is None or key < best[0]:
                best = (key, i, lvl)
    return best


# rules sections whose heading contains "Weapon" but that describe no class of items
RULES_HEADINGS = {"weaponjams", "weaponjam", "clearingajam", "weaponcraftsmanship", "weaponspecialqualities",
                  "weaponqualities", "weapontraining"}
# a heading that covers a whole class of items, not one item or a weapon quality
CLASS_HEADING_RE = re.compile(r"\S\s+(weapons|armour)$|^(launchers|grenades|missiles)\b|\b(grenades|missiles)$|^weapons of\b", re.I)


def section_key(s: str) -> str:
    return re.sub(r"s$", "", re.sub(r"weapons?$", "", compact(s))) or compact(s)


def section_rank(section: str | None, head: str) -> int | None:
    """0: the heading of this table section ("Flame" / "Flame Weapons" -> "FLAME WEAPONS", "Launcher Weapons" ->
    "LAUNCHERS", "Grenades" -> "GRENADES & MISSILES"). 1: the bare word, which can also be a weapon quality
    ("FLAME"), so it is used only when there is no rank 0."""
    if not section:
        return None
    plain = re.sub(r"\s*\(.*\)$", "", head)
    for part in [plain] + re.split(r"\s*(?:,|&|\band\b)\s*", plain, flags=re.I):
        if part and section_key(part) == section_key(section):
            return 0 if CLASS_HEADING_RE.search(part) or compact(part) == compact(section) and " " in part.strip() else 1
    return None


def is_epigraph(text: str) -> bool:
    """A quotation printed under a chapter heading ("Target sighted. ..."), not a description."""
    return bool(re.match(r"[“\"](?:\S+\s+){3}", text)) and not re.match(r"[“\"][^”\"]{1,30}[”\"]", text)


def find_categories(paras, name, kind, section, page, lo, hi) -> list[int]:
    """Paragraphs describing the item's category: the heading of its table section ("Melta Weapons"), then a
    heading that shares the item's own words ("LEGION BOLT WEAPONS"). The nearest of each. A heading that only
    says "LEGION GRENADES" says nothing about which weapon it covers; those are in manual_descriptions.json."""
    best = {}
    for i, p in enumerate(paras):
        if p.get("skip") or not lo <= p["page"] <= hi or not p["head"] or p["hc"] in RULES_HEADINGS:
            continue
        rank = section_rank(section, p["head"])
        by_name = rank is None and category_level(name, kind, section, p) \
            and not re.fullmatch(r"(astartes|legion)(weapon|grenade|armour)s?", p["hc"])
        if (rank is not None or by_name) and usable(paras, i) and not is_epigraph(collect(paras, i)):
            k = "section" if rank is not None else "name"
            key = (rank or 0, abs(p["page"] - page))
            if k not in best or key < best[k][0]:
                best[k] = (key, i)
    return [best[k][1] for k in ("section", "name") if k in best]


def collect(paras, i):
    pieces = [paras[i]["body"]] if paras[i]["body"] else []
    k = i + 1
    while k < len(paras):
        p = paras[k]
        if p.get("table"):
            break
        if p.get("skip"):
            k += 1
            continue
        if p["head"]:
            break
        if p["page"] > paras[i]["page"] + 1:
            break
        pieces.append(p["body"])
        k += 1
    return trim_trailer(" ".join(x for x in pieces if x).strip())


# a whole table that flowed in behind the text (fan books): "...of the weapon. Name Availability Searchlight Plentiful..."
TABLE_RUN_RE = re.compile(r"\s+Name (?:Class|Type|Locations|Availability)(?: (?:Class|Type|Range|RoF|Dam|Pen|Mag|Rld|Reload|Count|Special|Notes|AP|"
                          r"Availability|Covered|Locations))*(?=\s|$)(?:.*?(?:Unique|Rare|Scarce|Common|Average|Plentiful)(?=\s+[a-z])|.*$)")


def trim_trailer(text: str) -> str:
    text = TABLE_RUN_RE.sub("", text)      # text that goes on in lower case after the table's last row is kept
    # a table caption or footer that flowed into the same column ends the description:
    # "...gangs and criminals. Table 5–7: Ranged Weapons (cont)" / "...Chapter V: armoury"
    # A caption can land mid-sentence ("the name given Table 5-8: Melee Weapons"), so it is cut wherever it appears,
    # except a cross-reference: "roll on Table 5–3: Hallucinogen Effects from page 146" / "(see Table 6-2: ...)"
    # (DH2 Enemies Within p45 Psychotroke Grenade was truncated at "roll on"), or a title with a page behind it:
    # "using Table 7-2: Multiple Hits (see page 240), each location is struck twice".
    text = re.sub(r"(?<!\bon)(?<!\bsee)(?<!\bin)(?<!\bfrom)(?<!\(see)(?<!\bboth)(?<!\beither)\s+\bTable \d+\s*[–—-]\s*\d+\s*:"
                  r"(?![^.|]{3,110}?(?:\(see |,? (?:on )?page \d)).*$", "",
                  " " + text).strip()
    text = re.sub(r"\s*\b\d{0,3}\s*Chapter [IVXL]+\s*:\s*\w+\s*\d{0,3}\s*$", "", text)
    text = re.sub(r"(?<=[.!?”])\s+\d{2,3}$", "", text.strip())   # the page number printed below the column
    return text.strip()


def mend_end(text: str, md: Path, ends: list[dict]) -> str:
    """The end of a description that breaks off or runs on (data/description_ends.json, checked by hand): `end` is how the
    linked text ends, `cut` a caption behind it, `add` [page, opening words] of the paragraphs that finish it, `text`
    words missing from the extracted text."""
    for e in ends:
        if not text.endswith(e["end"]):
            continue
        e["used"] = True
        text = text.removesuffix(e.get("cut", "")).rstrip()
        for page, start in e.get("add", []):
            part = next((b for b in (" ".join(x.split()) for x in re.split(r"\n\s*\n", page_text(md, page))) if b.startswith(start)), "")
            if not part:
                print(f"  WARNING description end not found: {e['slug']} {e['name']!r} p{page} {start!r}", file=sys.stderr)
            text += " " + part
        return trim_trailer(f"{text} {e.get('text', '')}")
    return text


def page_text(md: Path, page: int) -> str:
    parts = PAGE_RE.split(md.read_text(errors="replace").split("\n---\n", 1)[-1])[1:]
    return next((parts[i + 1] for i in range(0, len(parts), 2) if int(parts[i]) == page), "")


def text_under(md: Path, page: int, heading: str) -> str:
    """Prose under an exact heading line (with or without #), up to the next heading, table or other caption."""
    blocks = [b.strip() for b in re.split(r"\n\s*\n", page_text(md, page)) if b.strip()]
    # spaces don't count: small caps extract with stray ones ("POWE R FIELD"), and extractor fixes move them
    tight = lambda s: "".join(s.lstrip("# ").split()).lower()
    same = lambda b: tight(b) == tight(heading)
    for i in range(len(blocks)):
        out = []
        if same(blocks[i]):
            for b in blocks[i + 1:]:
                if same(b) and not out:
                    continue
                if b.startswith(("#", "|", "<!--")) or len(b) < 60:
                    break
                out.append(b)
        if out:
            # an entry cut off by the page break goes on at the top of the next page, in lower case
            if out[-1] == blocks[-1] and not re.search(r"[.!?”\")]\s*$", out[-1]):
                top = page_text(md, page + 1).strip().split("\n\n")[0].strip()
                if top[:1].islower():
                    out.append(top)
            return trim_trailer(" ".join(" ".join(out).split()))
    return ""


def block_starting(md: Path, page: int, start: str) -> str:
    """The one paragraph on a page that opens with `start`."""
    return next((" ".join(b.split()) for b in re.split(r"\n\s*\n", page_text(md, page))
                 if b.strip().startswith(start)), "")


def text_between(md: Path, page: int, start: str, end: str) -> str:
    """One entry of a run-in list: from after the label in `start` ("Augur: The skull") up to `end`. A `start`
    without a label ("Another sign of the Enoulians") is part of the text and is kept."""
    t = " ".join(page_text(md, page).split())
    i = t.find(start)
    j = (t.find(end, i + 1) if end else len(t)) if i >= 0 else -1       # "" = to the end of the page
    if j <= 0:
        return ""
    return (t[i:j].split(": ", 1)[1] if ": " in start else t[i:j]).strip()


def chapter_range(chapters, page, window) -> tuple[int, int, int]:
    """(chapter number, first page, last page) of the chapter holding `page`. A book with no chapters is one long
    chapter, so there the old page window still applies."""
    c = next((c for c in chapters or [] if c["start"] <= page <= c["end"]), None)
    if not c or c["source"] == "whole book":
        return 0, page - window, page + window
    return c["chapter"], c["start"], c["end"]


def link_book(rec, raw_dir: Path, window: int, manual_links: dict | None = None, chapters: list | None = None, ends: list | None = None):
    manual_links = manual_links or {}
    d = raw_dir / rec["line"] / rec["slug"]
    tj, md = d / "tables" / f"{rec['slug']}-tables.json", d / f"{rec['slug']}-full.md"
    if not tj.exists() or not md.exists():
        return None
    tables = json.loads(tj.read_text())["tables"]
    # DH2 sets item headings in small caps that extract as lower case ("hand flamer Also known as ...")
    known = {compact(r["cells"]["Name"]) for t in tables for r in t["rows"] if r["cells"].get("Name")}
    known |= {compact(r["section"]) for t in tables for r in t["rows"] if r.get("section")}
    known |= {compact(re.sub(r"\s*\(.*\)$", "", r["cells"]["Name"])) for t in tables for r in t["rows"] if r["cells"].get("Name")}
    paras = load_paragraphs(md, lowercase_heads_ok=rec["line"] == "dh2", known=known)
    item_names = {compact(r["cells"]["Name"].strip("†‡* ")) for t in tables for r in t["rows"] if r["cells"].get("Name")}
    mark_sections(paras)
    names_in = {}
    for t in tables:
        names_in.setdefault(chapter_range(chapters, t["page"], window), set()).update(
            compact(r["cells"].get("Name", "").strip("†‡* ")) for r in t["rows"])
    out = []
    by_chapter = {}
    for ti, t in enumerate(tables):
        for ri, r in enumerate(t["rows"]):
            name = r["cells"].get("Name", "").strip("†‡* ")
            ch = chapter_range(chapters, t["page"], window)
            if name and not find_item(paras, name, t["page"], *ch[1:], t["kind"]) \
                    and (rec["slug"], compact(name)) not in manual_links:
                by_chapter.setdefault(ch, []).append(((ti, ri), name, t["kind"], t["page"]))
    loose = {}
    for ch, rows in by_chapter.items():
        loose.update(pair_contained(paras, rows, *ch[1:], taken=names_in[ch] if ch[0] else item_names))
    for ti, t in enumerate(tables):
        for ri, r in enumerate(t["rows"]):
            name = r["cells"].get("Name", "")
            e = {"table": ti, "row": ri, "name": name, "kind": t["kind"], "table_page": t["page"],
                 "section": r.get("section"), "match": None}
            ch, lo, hi = chapter_range(chapters, t["page"], window)
            e["chapter"] = ch
            hit = find_item(paras, name, t["page"], lo, hi, t["kind"])
            if not hit and (ti, ri) in loose:
                hit = (None, loose[(ti, ri)], "contained")
            if not hit:
                hit = find_item(paras, name, t["page"], t["page"] - window, t["page"] + window, t["kind"])
                if hit:
                    e["other_chapter"] = True
            if hit:
                _, i, lvl = hit
                text = collect(paras, i)
                e.update(match=lvl, page=paras[i]["page"], heading=paras[i]["head"], text=text, chars=len(text))
                if len(text) < 40:
                    e["issues"] = ["very short description"]
                elif len(text) > 3500:
                    e["issues"] = ["very long description: may have run into following text"]
            cats = find_categories(paras, name, t["kind"], r.get("section"), t["page"], lo, hi)
            # a "category" heading that is itself an item in this book's tables is that item's description, not
            # a category note for its neighbours (DH1 Inquisitor's Handbook p184: the left column's "Weapon/Gear
            # Storage" heading sat above the rations table; DH1 GM Kit p32 "Tox-jack" on the other poisons). Kept
            # when the item's own name contains it: "Power Armour" is the real category of Light Power Armour.
            own = compact(name.strip("†‡* "))
            cats = [i for i in cats if not (paras[i]["hc"] in item_names and paras[i]["hc"] not in own)]
            e["categories"] = [{"heading": paras[i]["head"], "page": paras[i]["page"], "text": collect(paras, i)}
                               for i in cats]
            manual = manual_links.get((rec["slug"], own))
            for pg, head in (manual or {}).get("categories", []):
                text = text_under(md, pg, head)
                if not text:
                    print(f"  WARNING manual category not found: {rec['slug']} {head!r} p{pg}", file=sys.stderr)
                elif compact(head) not in [compact(c["heading"]) for c in e["categories"]]:
                    e["categories"].append({"heading": head, "page": pg, "text": text})
            if manual and manual.get("no_text"):  # the entry is a stat line only, already in the table: no description
                e.pop("issues", None)
                e.update(match=None, page=None, heading=None, text=None, chars=0)
                manual = None
            if manual and "page" not in manual:   # categories only
                manual = None
            if manual and ("heading" in manual or "between" in manual):
                # hand-checked link by heading or list label; replaces any automatic match
                text = text_under(md, manual["page"], manual["heading"]) if "heading" in manual \
                    else text_between(md, manual["page"], *manual["between"])
                if text and manual.get("also"):   # rest of the entry, printed after a box
                    # one opening text on the same page, or a list of [page, opening text]
                    also = manual["also"]
                    for pg, start in [[manual["page"], also]] if isinstance(also, str) else also:
                        extra = block_starting(md, pg, start)
                        if not extra:
                            print(f"  WARNING manual 'also' text not found: {rec['slug']} {start!r} p{pg}", file=sys.stderr)
                        text += " " + extra
                if text:
                    e.pop("issues", None)
                    e.update(match="linked" if "heading" in manual else "exact", page=manual["page"],
                             heading=manual.get("display") or manual.get("heading"), text=text, chars=len(text))
                else:
                    print(f"  WARNING manual description not found: {rec['slug']} {name!r} p{manual['page']}",
                          file=sys.stderr)
            elif manual and not e["match"]:
                # an item whose text sits in a lore paragraph with no heading of its own (data/manual_descriptions.json:
                # each entry quotes the paragraph's opening words so the link is checked against the prose)
                j = next((k for k, p in enumerate(paras) if p["page"] == manual["page"]
                          and p["body"].lstrip().startswith(manual["starts_with"])), None)
                if j is None:
                    print(f"  WARNING manual description not found: {rec['slug']} {name!r}: "
                          f"p{manual['page']} {manual['starts_with']!r}", file=sys.stderr)
                else:
                    text = collect(paras, j) if manual.get("follow") else trim_trailer(paras[j]["body"].strip())
                    e.update(match="manual", page=paras[j]["page"], heading=None, text=text, chars=len(text))
            # an item with its own description only gets text for a whole class of items; the looser matches
            # (a neighbouring heading, a run of items under one heading) are for items that have nothing else
            if e["match"]:
                picked = [compact(h) for _, h in (manual_links.get((rec["slug"], own)) or {}).get("categories", [])]
                e["categories"] = [c for c in e["categories"] if compact(c["heading"]) in picked or (
                    CLASS_HEADING_RE.search(re.sub(r"\s*\(.*\)$", "", c["heading"]))
                    and len(c["text"]) >= 80 and "Class:" not in c["text"])]
            # the item's own description is not also its category's
            e["categories"] = [c for c in e["categories"]
                               if not (e["match"] and (c["text"] == e.get("text")
                                                       or compact(c["heading"]) == compact(e.get("heading") or "")))]
            if e["categories"]:
                c = e["categories"][0]
                e.update(category_heading=c["heading"], category_page=c["page"], category_text=c["text"])
            out.append(e)
    for e in out if ends else []:
        for part in [e] + e["categories"]:
            for k in ("text", "category_text"):
                if part.get(k):
                    part[k] = mend_end(part[k], md, ends)
    for x in ends or []:
        if not x.get("used"):
            print(f"  WARNING description end not used: {x['slug']} {x['name']!r}", file=sys.stderr)
    # words broken over a paragraph or page break ("razor-" / "sharp") meet only here
    vocab = repair_spaces.cached_vocabulary(d.parent.parent)
    for e in out:
        for part in [e] + e["categories"]:
            for k in ("text", "category_text"):
                if part.get(k):
                    part[k] = repair_spaces.repair_text(part[k], vocab)[0]
        if e.get("text"):
            e["chars"] = len(e["text"])
    (d / "tables" / f"{rec['slug']}-descriptions.json").write_text(
        json.dumps({"slug": rec["slug"], "line": rec["line"], "descriptions": out}, indent=1, ensure_ascii=False) + "\n")
    used = {(e["page"], compact(e.get("heading") or "")) for e in out if e["match"]}
    used |= {(c["page"], compact(c["heading"])) for e in out for c in e["categories"]}
    spans = {chapter_range(chapters, t["page"], window) for t in tables if t["rows"]}
    spare = [{"chapter": ch, "page": p["page"], "heading": p["head"]} for ch, lo, hi in sorted(spans)
             for i, p in enumerate(paras) if p["head"] and p.get("block") and lo <= p["page"] <= hi
             and (p["page"], p["hc"]) not in used and usable(paras, i)]
    return out, spare


def pairing_report(slug, out, spare) -> list[str]:
    """Items and headings left without a partner, per chapter, with the closest headings for each item."""
    lines = []
    for ch in sorted({e["chapter"] for e in out}):
        items = [e for e in out if e["chapter"] == ch and not e["match"] and e["name"]]
        heads = {h["heading"]: h["page"] for h in spare if h["chapter"] == ch}
        far = [e for e in out if e["chapter"] == ch and e.get("other_chapter")]
        if not (items or far):
            continue
        lines += ["", f"## {slug} chapter {ch}: {len(items)} items without a description, {len(heads)} unused headings"]
        for e in items:
            w = set(title_words(e["name"])) - GENERIC
            near = sorted(heads, key=lambda h: (-len(w & set(title_words(h))),
                                                -difflib.SequenceMatcher(None, compact(e["name"]), compact(h)).ratio()))[:3]
            near = [h for h in near if w & set(title_words(h))
                    or difflib.SequenceMatcher(None, compact(e["name"]), compact(h)).ratio() >= 0.6]
            lines.append(f"  item p{e['table_page']:<4} {e['name']}"
                         + (f"   closest: {'; '.join(f'{h} (p{heads[h]})' for h in near)}" if near else ""))
        lines += [f"  other-chapter match p{e['table_page']} {e['name']} -> p{e['page']} {e['heading']}" for e in far]
        lines += [f"  heading p{p:<4} {h}" for h, p in heads.items()]
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--window", type=int, default=12)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--workers", type=int, default=4, help="books linked in parallel")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    manual_links = {}
    mp = args.manifest.parent / "manual_descriptions.json"
    if mp.exists():
        for m in json.loads(mp.read_text()):
            manual_links[(m["slug"], compact(m["name"]))] = m
    ep = args.manifest.parent / "description_ends.json"
    ends = json.loads(ep.read_text()) if ep.exists() else []
    lines, tot, tot_hit, tot_cov = [], 0, 0, 0
    cp = args.manifest.parent / "chapters.json"
    chapters = json.loads(cp.read_text()) if cp.exists() else {}
    pairing = ["Descriptions and items that could not be paired, by chapter (link_descriptions.py)."]
    recs = [rec for rec in json.loads(args.manifest.read_text())
            if rec["include"] and not (args.only and rec["slug"] not in args.only)]
    # books are independent: link them in parallel (one process per book), report in manifest order
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        results = list(ex.map(link_book, recs, [args.raw_dir] * len(recs), [args.window] * len(recs),
                              [manual_links] * len(recs), [chapters.get(r["slug"]) for r in recs],
                              [[e for e in ends if e["slug"] == r["slug"]] for r in recs]))
    for rec, res in zip(recs, results):
        if res is None:
            continue
        res, spare = res
        pairing += pairing_report(rec["slug"], res, spare)
        hit = [e for e in res if e["match"]]
        cov = [e for e in res if e["match"] or e.get("category_text")]
        kinds = {}
        for e in hit:
            kinds[e["match"]] = kinds.get(e["match"], 0) + 1
        by_kind = {}
        for e in res:
            k = e["kind"].split("-")[0]
            a, b = by_kind.get(k, (0, 0))
            by_kind[k] = (a + bool(e["match"]), b + 1)
        tot += len(res); tot_hit += len(hit); tot_cov += len(cov)
        lines.append(f"{rec['slug']:22} item text {len(hit):4}/{len(res):<4} ({len(hit) / max(1, len(res)):.0%})  "
                     f"+category-only {len(cov) - len(hit):3}  levels={kinds}  by kind="
                     + ", ".join(f"{k} {a}/{b}" for k, (a, b) in by_kind.items()))
        for e in res:
            if not e["match"]:
                lines.append(f"    UNMATCHED p{e['table_page']} [{e['kind']}] {e['name']}"
                             + (f"  (category: {e['category_heading']})" if e.get("category_text") else ""))
            elif e.get("issues"):
                lines.append(f"    {e['issues'][0]} p{e['page']}: {e['name']} ({e['chars']} chars)")
    lines.append(f"TOTAL item text {tot_hit}/{tot} ({tot_hit / max(1, tot):.0%}); item or category text {tot_cov}/{tot}")
    text = "\n".join(lines)
    print(text if args.verbose else "\n".join(l for l in lines if not l.startswith("    ")))
    if args.report:
        args.report.write_text(text + "\n")
        (args.report.parent / "description_pairing.txt").write_text("\n".join(pairing) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
