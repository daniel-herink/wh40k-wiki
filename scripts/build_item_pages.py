#!/usr/bin/env python3
"""build_item_pages.py — Generate wiki pages for weapons, armour, force fields, grenades and gear.

Inputs per book (from earlier stages):
    raw/<line>/<slug>/tables/<slug>-tables.json         stat rows (extract_tables.py)
    raw/<line>/<slug>/tables/<slug>-descriptions.json   description links (link_descriptions.py)
    raw/<line>/<slug>/<slug>-full.md                    prose, used to read table titles ("Table 5–16: Tools")
    data/extraction_manifest.json                       line / authority / priority per book
    data/aliases.json (optional)                        {"variant name": "canonical name"}

Page layout (decided with the user, docs/PLAN.md):
  * Own page per item:  entities/weapons/<slug>.md, entities/armour/<slug>.md, entities/force-fields/<slug>.md
  * Category pages:     entities/gear/<category>.md — grenades & missiles, ammunition, drugs & consumables,
                        tools, clothing & personal items, cybernetics, other gear. Each item gets an anchor
                        (### heading) so links can target it: [[gear/tools#auspex-scanner]].
  * Duplicates across lines merge into one item keyed on the normalised name (plus aliases.json). Nothing is
    merged on fuzzy similarity; near-duplicate names are only listed in logs/item_merge_review.txt.
  * "Stats by game line" table: one row per (line, book, page) appearance.
  * Description: text from the earliest official source (line order DH1, RT, DW, BC, OW, DH2), cited.
    Every other source's text is compared by word-level similarity:
        >= REPRINT  (0.90)  -> "Same text in: <source>" note only
        <  REPRINT          -> its own "### <Line>" subsection, verbatim, cited
    Threshold measured on the five core books: 0.90+ pairs differ only by OCR/typo/punctuation
    ("fniely"/"finely", "low-tech"/"feudal"); 0.8x pairs already change rules wording.
  * Category-level text (e.g. "Flak Armour" for Flak Helmet) is shown under "Category notes", never as the
    item's own description. Items with neither get "No description in source." explicitly.

Usage:
    python scripts/build_item_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities \
        [--only SLUG ...] [--clean] [-v]
"""

import argparse
import datetime as dt
import difflib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from link_descriptions import block_starting, text_between, text_under  # noqa: E402
from page_io import heading_anchor, snapshot, write_page  # noqa: E402

LINE_ORDER = ["dh1", "rt", "dw", "bc", "ow", "dh2"]          # publication order of the core lines
LINE_NAMES = {"dh1": "Dark Heresy (1st ed.)", "dh2": "Dark Heresy (2nd ed.)", "rt": "Rogue Trader",
              "dw": "Deathwatch", "bc": "Black Crusade", "ow": "Only War"}
BOOK_TITLES = json.loads((Path(__file__).resolve().parent.parent / "data/book_titles.json").read_text())
LINE_SHORT = {"dh1": "DH1", "dh2": "DH2", "rt": "RT", "dw": "DW", "bc": "BC", "ow": "OW"}
REPRINT = 0.90
SAME_NOTES = json.loads((Path(__file__).resolve().parent.parent / "data/same_text_notes.json").read_text())


def same_notes(apps, name, meta) -> list[str]:
    """What a source listed under "Same text in" changes after all (data/same_text_notes.json)."""
    return [y for a in apps if (x := SAME_NOTES.get(a["slug"], {}).get(a[name])) for y in (f"In {source_label(a, meta)}{not_official(a, meta)}: {x}", "")]



# stat columns shown per page kind, in order; values missing in a line show as "—"
COLUMNS = {
    "weapon": ["Mode", "Class", "Range", "RoF", "Dam", "Pen", "Clip", "Rld", "Special", "Wt", "Cost", "Availability",
               "Req", "Renown", "Rank"],
    "armour": ["Locations", "AP", "Wt", "Cost", "Availability", "Req", "Renown", "Rank", "Notes"],
    "force-field": ["Protection", "Overload", "Wt", "Cost", "Availability", "Req", "Renown"],
    "gear": ["Upgrade Type", "Upgrades", "Install/Repair", "Dam", "Pen", "Special", "Wt", "Cost", "Availability", "Req", "Renown", "Notes"],   # Dam/Pen/Special: special-issue ammunition (OW Shield of Humanity)
    "grenade": ["Class", "Range", "Dam", "Pen", "Special", "Wt", "Cost", "Availability", "Req", "Renown"],
}

# Gear category from the table title; first match wins
GEAR_CATEGORIES = [
    (r"vehicle upgrade", "vehicle-upgrades", "Vehicle Upgrades"),
    (r"grenade|missile|explosive", "grenades-and-missiles", "Grenades, Missiles and Explosives"),
    (r"ammunition|ammo|rounds", "ammunition", "Ammunition"),
    # "Armour and Weapon Upgrades" tables hold both: they count as weapon upgrades, and data/row_overrides.json
    # moves the rows whose text says they go on armour
    (r"^(?!.*weapon).*armou?r.*(upgrade|modification)", "armour-upgrades", "Armour Upgrades"),
    (r"upgrade|downgrade|attachment|modification", "weapon-upgrades", "Weapon Upgrades"),
    (r"drug|consumable", "drugs-and-consumables", "Drugs and Consumables"),      # split by data/drug_pages.json
    (r"tool", "tools", "Tools"),
    (r"^(?:table [\d–-]+: ?)?diseases?$", "diseases", "Diseases"),
    (r"cybernetic|bionic|implant", "cybernetics", "Cybernetics"),
    (r"clothing|personal|worn", "clothing-and-personal-items", "Clothing and Personal Items"),
]
OTHER_GEAR = ("other-gear", "Other Gear")
DRUG_EFFECTS: dict[str, list[str]] = {}      # from data/drug_pages.json
DRUG_PAGES = {"drugs": "Drugs", "poisons": "Poisons", "consumables": "Consumables"}
# lines under the title of a gear page
GEAR_INTRO = {
              "drugs": "Anything taken for its effect on body or mind. The general rules of each line, with overdosing and addiction, stand below the table. “Addictive” names the lines whose books say that the drug causes addiction; "
                       "— means that they do not say so; “Unclear”: Tome of Excess calls the drugs of its section addictive, but does not label this item a drug. The table is a summary: the entry of the drug has the full rules. Related: [Poisons](poisons.md), [Consumables](consumables.md) (alcohol, recaf and lho-sticks too), [Chem-Use](../skills/chem-use-skill.md).",
              "consumables": "Food, drink, smokes, medical supplies, oils and repair materials. Some lines treat alcohol, recaf and lho-sticks as drugs: the rules for excessive use and addiction are on [Drugs](drugs.md). Related: [Poisons](poisons.md), [Services](services.md).",
              "diseases": "Diseases that have rules of their own. Those of Black Crusade count as equipment: they have an Availability and are loaded into weapons and other items. Related rules: Nurgle's Rot as a "
                          "[Gift of the Gods](../corruption-and-mutation/gifts-of-the-gods.md#nurgles-rot) and as a [psychic power](../psychic-powers/nurgles-rot.md), and the psychic power [Disease](../psychic-powers/disease.md). A disease of Rogue Trader: [the Grasping Rot](other-gear.md#the-grasping-rot)."}
GRENADE_NAME_RE = re.compile(r"\b(grenade|missile|bomb|charge|round|shell)s?\b", re.I)


# ─── helpers ────────────────────────────────────────────────────────────────────────────────────────────────

def clean_name(name: str) -> str:
    name = re.sub(r"[†‡*]+", "", name)
    name = name.replace("’", "'")
    # Æ/æ ligature -> Ae/ae (user decision: "Æther Lance" is "Aether Lance"); the printed form stays in the
    # stats table's "(as …)" label and the page's aliases
    name = name.replace("Æ", "Ae").replace("æ", "ae")
    return " ".join(name.split()).strip(" ,;")


# one weapon printed as several rows, one per way of using it: "Arbites Ultima-pattern Power Maul (Low Power)" /
# "(High Power)", "Burna (Melee)" / "(Ranged)". One entity with a Mode column (user decision 2026-12-22).
MODE_RE = re.compile(r"^(.+?)\s*\((Low|High|Melee|Ranged|Thrown|One-handed|Two-handed|Pulse Round|Sniper Round)"
                     r"(?: power)?\)$", re.I)


def norm_key(name: str) -> str:
    n = clean_name(name).lower()
    n = re.sub(r"[-\s]*pattern\b", "", n)
    n = re.sub(r"[^a-z0-9()']+", " ", n)
    return " ".join(n.split())


def display_heading(h: str) -> str:
    """Small-caps headings extract as 'flak aRmouR' / 'FLAK ARMOUR': show them in Title Case."""
    if h.isupper() or h.islower() or re.search(r"[a-z][A-Z]", h):
        def cap(w):
            if w.lower() in ("and", "of", "the"):
                return w.lower()
            w = w.lower()
            i = next((k for k, ch in enumerate(w) if ch.isalpha()), 0)
            return w[:i] + w[i:i + 1].upper() + w[i + 1:]
        return " ".join(cap(w) for w in h.split())
    return h


def slugify(name: str) -> str:
    s = clean_name(name).lower().replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "item"


def word_sim(a: str, b: str) -> float:
    wa, wb = re.findall(r"[a-z0-9]+", a.lower()), re.findall(r"[a-z0-9]+", b.lower())
    if not wa or not wb:
        return 0.0
    return difflib.SequenceMatcher(None, wa, wb, autojunk=False).ratio()


def md_cell(v: str) -> str:
    return (v or "—").replace("|", "\\|")


def norm_cells(cells: dict, header: list[str]) -> dict:
    """Display normalisation only (raw JSON keeps the book's text): RT's 'Covered' column is Locations;
    weights get a consistent ' kg' (RT/DW print the unit in the header, others in the cell)."""
    c = dict(cells)
    if "Covered" in c and not c.get("Locations"):
        c["Locations"] = c.pop("Covered")
    w = c.get("Wt", "")
    if w:
        c["Wt"] = re.sub(r"^([\d.,]+)\s*(kg)?$", r"\1 kg", w.strip())
    return c


TITLE_RE = re.compile(r"Table \d+\s*[–—-]\s*\d+:?\s*[A-Z][\w &,'’()/-]{2,60}")


def table_titles(md_path: Path) -> dict[int, list[str]]:
    """page -> ["Table 5–16: Tools", ...] from the prose extraction."""
    body = md_path.read_text(errors="replace").split("\n---\n", 1)[-1]
    parts = re.split(r"^<!-- page (\d+) -->$", body, flags=re.M)
    out = {}
    for i in range(1, len(parts), 2):
        out[int(parts[i])] = [re.sub(r"\s+", " ", t).strip() for t in TITLE_RE.findall(parts[i + 1])]
    return out


def table_marker_titles(md_path: Path) -> dict[int, list[tuple[str | None, str | None]]]:
    """page -> for each written-back table on that page (in order): (the last table title printed before its
    marker on that page or None, the last "## " section heading before it anywhere in the book or None).
    DW Living Errata p12 has Grenades, Table 13-2 Tau Weapons and Table 13-3 Tyranid Weapons on one page: the
    page's first title must not label all three."""
    body = md_path.read_text(errors="replace").split("\n---\n", 1)[-1]
    parts = re.split(r"^<!-- page (\d+) -->$", body, flags=re.M)
    out = {}
    h2 = None
    for i in range(1, len(parts), 2):
        last, seen = None, []
        # only a title on a line of its own counts (a caption); "(see Table 1-8: Melee Weapons, page 131)" in
        # running prose is a cross-reference (RT Into the Storm p144)
        for m in re.finditer(rf"^({TITLE_RE.pattern})\s*$|^## (.+)$|^<!-- table: ", parts[i + 1], flags=re.M):
            if m.group(1):
                last = re.sub(r"\s+", " ", m.group(1)).strip()
            elif m.group(2):
                h2 = m.group(2).strip()
            else:
                seen.append((last, h2))
        out[int(parts[i])] = seen
    return out


def title_for(titles: dict, page: int) -> str:
    """Nearest table title on this page or up to 3 pages before (continued tables)."""
    for p in range(page, page - 4, -1):
        if titles.get(p):
            t = titles[p][0]
            return re.sub(r"\s*\((cont|continued)\)\s*$", "", t, flags=re.I)
    return ""


NO_STAT_COLS = {"Rank", "Upgrades", "Notes", "Name", "Wt", "Availability", "Cost", "Req", "Renown", "Special"}

# Weapons mounted on Tau battlesuits get their own pages (user decision 2026-12-18): "Burst Cannon (Tau
# Battlesuit)", shared by every suit and book that prints it. A weapon row is a battlesuit weapon when its table
# title or enclosing section is about battlesuits (RT Tau Character Guide "Table 1–7: Tau Battlesuit Weapons
# Systems"; RT Twilight Crusade's XV8/XV88/XV9 sections) or it carries DW's battlesuit mounting quality
# ("Arm Weapon Mounting": DW Living Errata Table 13-2, Mark of the Xenos p11).
BATTLESUIT_SUFFIX = "(Tau Battlesuit)"
BATTLESUIT_CONTEXT_RE = re.compile(r"battlesuit", re.I)


def is_battlesuit_weapon(title: str | None, section_head: str | None, cells: dict) -> bool:
    return bool(BATTLESUIT_CONTEXT_RE.search(title or "") or BATTLESUIT_CONTEXT_RE.search(section_head or "")
                or re.search(r"\bArm Weapon Mounting\b", cells.get("Special") or ""))


def has_stats(cells: dict) -> bool:
    """False for a device printed inside a weapon/armour table with a dash in every stat column (DH2 Enemies
    Without Clone Field / Shimmershield, RT Soul Reaver Shadow Field): it is gear, not a weapon or armour."""
    stat = [v for k, v in cells.items() if k not in NO_STAT_COLS]
    # "N/A" is no stat either: DW relics that aren't weapons print Rld N/A (core p168 Adamantine Mantle)
    return not stat or any(not re.fullmatch(r"[–—\-\s]*|N/A", v or "") for v in stat)


def page_kind(table_kind: str, name: str, title: str, cells: dict | None = None) -> str:
    if (table_kind == "armour" or table_kind.startswith("weapon")) and cells is not None and not has_stats(cells):
        return "grenade" if table_kind.startswith("weapon") and GRENADE_NAME_RE.search(name) else "gear"
    if table_kind == "armour":
        return "armour"
    if table_kind == "force-field" and cells is not None and "Protection" in cells \
            and re.fullmatch(r"[–—\-\s]*", cells["Protection"] or ""):
        return "gear"   # DW Honour the Chapter p137 lists relics with no field rating in the force field table
    if table_kind == "force-field":
        return "force-field"
    if table_kind.startswith("weapon"):
        if re.search(r"grenade|missile|explosive", title, re.I) and not re.search(r"launcher", name, re.I):
            return "grenade"
        if table_kind == "weapon-thrown-or-grenade" and GRENADE_NAME_RE.search(name) and "Melee" not in name:
            return "grenade"
        # a grenade or missile listed in a general ranged-weapons table (DH1 Inquisitor's Handbook p254 Frag / Krak
        # Grenade, DW Final Sanction p20, DH2 Enemies Without p51 Photon Grenade, RT Tau Character Guide p29) is
        # still a grenade: thrown, or a missile/ammunition row with no Class of its own. Kept out: launchers and
        # other guns that fire them, alternate profiles "Pulse Carbine (Photon Grenade)" / "Kroot Rifle (Pulse
        # Round)", and Heavy/Vehicle missiles with their own range (Hunter-Killer, Seeker), which are weapons.
        cls = ((cells or {}).get("Class") or "").strip("†‡* ")
        if GRENADE_NAME_RE.search(name) and not re.search(r"launcher|pod|system|gun(?!metal)|rifle|carbine|cannon|\(", name, re.I) \
                and (re.fullmatch(r"Thrown", cls, re.I) or cls in ("", "—", "–", "-")):
            return "grenade"
        return "weapon"
    return "gear"


def gear_category(title: str, name: str, kind: str) -> tuple[str, str]:
    if kind == "grenade":
        return next((s, l) for _, s, l in GEAR_CATEGORIES if s == "grenades-and-missiles")
    for pat, slug, label in GEAR_CATEGORIES:
        if re.search(pat, title, re.I):
            return slug, label
    return OTHER_GEAR


# ─── collect ────────────────────────────────────────────────────────────────────────────────────────────────

def expand_rows(slug: str, page: int, rows: list[dict], overrides: dict):
    """(row index, row, override) for each item; data/row_overrides.json renames or splits listed rows."""
    listed = overrides.get(slug, {}).get(str(page), {})
    for ri, r in enumerate(rows):
        for o in listed.get(r["cells"].get("Name", ""), [None]):
            yield ri, ({**r, "cells": {"Name": r["cells"]["Name"], **o["cells"]}} if o and "cells" in o else r), o or {}


VARIANT_RULES = json.loads((Path(__file__).resolve().parent.parent / "data/variant_rules.json").read_text())


def collect(manifest, raw_dir: Path, only, aliases, skip_pages=None, overrides=None):
    skip_pages = skip_pages or {}
    items: dict[tuple[str, str], dict] = {}
    book_meta = {}
    for rec in manifest:
        if not rec["include"] or (only and rec["slug"] not in only):
            continue
        if rec["slug"] in VARIANT_RULES:   # replace a class of official items: a page of their own (build_variant_rules.py)
            continue
        if rec["book_type"] == "gm-kit":   # GM's kits only reprint tables: never a source for items (user decision)
            continue
        # errata documents are not entity sources (user decision): they reprint or revise stat lines printed in
        # the real books (DW Living Errata p10 on: optional "fewer dice" weapon tables). Their rows are treated
        # like reprint pages below: dropped where the item is printed in a real book, kept (and logged) where
        # the errata is the only place it appears (DW Living Errata p12 Tyranid weapons). Attaching errata to the
        # original entities as corrections / alternative rules is held until after the fan books.
        errata = rec["book_type"] == "errata"
        d = raw_dir / rec["line"] / rec["slug"]
        tj, dj, md = (d / "tables" / f"{rec['slug']}-tables.json", d / "tables" / f"{rec['slug']}-descriptions.json",
                      d / f"{rec['slug']}-full.md")
        if not (tj.exists() and dj.exists() and md.exists()):
            continue
        book_meta[rec["slug"]] = rec
        tables = json.loads(tj.read_text())["tables"]
        descs = {(e["table"], e["row"]): e for e in json.loads(dj.read_text())["descriptions"]}
        titles = table_titles(md)
        marker_titles = table_marker_titles(md)
        page_counts = defaultdict(int)
        for t in tables:
            page_counts[t["page"]] += 1
        page_seen = defaultdict(int)
        for ti, t in enumerate(tables):
            title = title_for(titles, t["page"])
            k = page_seen[t["page"]]
            page_seen[t["page"]] += 1
            mt = marker_titles.get(t["page"], [])
            aligned = len(mt) == page_counts[t["page"]]
            # several tables on one page: use the title printed just before this one, when the write-back markers
            # line up one-to-one with the extracted tables (otherwise keep the page-level title)
            if page_counts[t["page"]] > 1 and aligned and mt[k][0]:
                title = re.sub(r"\s*\((cont|continued)\)\s*$", "", mt[k][0], flags=re.I)
            section_head = mt[k][1] if aligned else None
            title = t.get("title") or title   # transcribed tables carry their own
            for ri, r, override in expand_rows(rec["slug"], t["page"], t["rows"], overrides or {}):
                raw_name = r["cells"].get("Name", "")
                name = clean_name(raw_name)
                if not name or len(name) > 70:
                    continue
                printed = " ".join(re.sub(r"[†‡*]+", "", raw_name).replace("’", "'").split()).strip(" ,;")
                printed = override.get("printed", printed)
                canon = override.get("name") or aliases.get(name, aliases.get(norm_key(name), name))
                # a section label that is itself a table title ("Table 13–2: Tau Weapons", printed inside the
                # table box on DW Living Errata p12) names this row's table better than the page-level guess
                row_title = r.get("section") if TITLE_RE.fullmatch(r.get("section") or "") else title
                if t["kind"].startswith("weapon") and is_battlesuit_weapon(
                        row_title, f"{section_head or ''} {r.get('section') or ''}", r["cells"]):
                    canon = f"{canon} {BATTLESUIT_SUFFIX}"
                # classify on the canonical name too: DH1/RT list grenades as "Frag", "Krak" under a weapons table
                kind = page_kind(t["kind"], canon, row_title, r["cells"])
                mode = MODE_RE.match(canon) if kind == "weapon" else None
                if mode:
                    canon = mode.group(1)
                    pm = MODE_RE.match(printed)
                    printed_base = pm.group(1) if pm else printed
                key = (kind if kind in ("weapon", "armour", "force-field") else "gear", norm_key(canon))
                cat = gear_category(row_title, name, kind) if key[0] == "gear" else None
                if override.get("category"):
                    cat = next((s, l) for _, s, l in GEAR_CATEGORIES if s == override["category"])
                it = items.setdefault(key, {"name": canon, "kind": kind, "category": cat, "appearances": [],
                                            "names_seen": set()})
                it["names_seen"].add(printed)
                if cat and not it["category"]:
                    it["category"] = cat
                e = descs.get((ti, ri), {})
                if override.get("desc"):
                    d = override["desc"]
                    text = text_under(md, d["page"], d["heading"]) if "heading" in d else \
                        text_between(md, d["page"], *d["between"])
                    if text and "more" in d:          # the entry goes on at the top of the next page
                        more = text_between(md, *d["more"])
                        text = f"{text} {more}" if more else ""
                    if not text:
                        sys.exit(f"row_overrides.json: text not found for {canon} ({rec['slug']} p{d['page']})")
                    e = {"match": "linked" if "heading" in d else "exact", "text": text, "page": d["page"],
                         "heading": d.get("heading")}
                it["appearances"].append({
                    "reprint": errata or t["page"] in skip_pages.get(rec["slug"], ()), "errata": errata,
                    "line": rec["line"], "slug": rec["slug"], "authority": rec["authority"],
                    "priority": rec["priority"], "book_type": rec["book_type"], "page": t["page"],
                    "table_title": row_title, "section": r.get("section"), "cells": {**norm_cells(r["cells"], t["header"]),
                              **({"Mode": mode.group(2).capitalize()} if mode else {})},
                    "name_in_book": printed_base if mode else printed, "footnotes": t.get("footnotes", []), "corrected": r.get("corrected", {}),
                    "desc": re.sub(r"^Type: \w+ Upgrades: .+? Install/Repair Base Difficulty: \S+ ", "", e["text"]) if e.get("match") else None,
                    "desc_page": e.get("page"),
                    "desc_match": e.get("match"), "desc_heading": e.get("heading"),
                    "categories": e.get("categories", []), "kind": kind,
                })
    # errata and reprint pages (data/reprint_pages.json): drop those appearances when the item is printed anywhere else.
    # Reprint pages are only a completeness check (user decision): an item seen ONLY there gets no entity and is
    # reported, because its real row was missed or has another name. An item seen only in errata is kept and reported.
    reprint_only = []
    for key, it in list(items.items()):
        real = [a for a in it["appearances"] if not a["reprint"]]
        if real:
            it["appearances"] = real
        elif it["appearances"]:
            kept = [a for a in it["appearances"] if a["errata"]]
            a = (kept or it["appearances"])[0]
            reprint_only.append(f"{it['name']}  ({a['slug']} p{a['page']})" + ("" if kept else "  MISSING: no entity"))
            it["appearances"] = kept
            if not kept:
                del items[key]
    return items, book_meta, reprint_only


def source_label(a, book_meta) -> str:
    """"RT The Koronus Bestiary": the book's real name, from data/book_titles.json where the file is named differently."""
    rec = book_meta[a["slug"]]
    book = BOOK_TITLES.get(a["slug"]) or book_short(rec["path"].split("/")[-1].rsplit(".pdf", 1)[0].replace(".pdf", ""))
    if re.match(r"[a-z]", book) or "_" in book:
        raise SystemExit(f"{a['slug']}: {book!r} is a file name; add the book's name to data/book_titles.json")
    return f"{LINE_SHORT[a['line']]} {book}"


def cite(a, book_meta, page) -> str:
    """Source and page; a book that is not official says what it is: "RT Eldar Character Guide, p. 47 (fan)"."""
    return f"{source_label(a, book_meta)}, p. {page}" + not_official(a, book_meta)


def not_official(a, book_meta) -> str:
    auth = book_meta[a["slug"]]["authority"]
    return "" if auth == "official" else f" ({auth})"


def source_headings(groups, book_meta) -> list[str]:
    """One heading for each text of an entry, so that the headings alone say where the rules come from (user decision,
    docs/PLAN.md). groups: [(appearance, [appearances with the same text])] -> "Dark Heresy (1st ed.), Rogue Trader".
    The book stands behind the line if another text of the entry is from the same line, or if the book is not official."""
    held = []
    for a, same in groups:
        one = {a["line"]: a}
        for b in same:
            if not not_official(b, book_meta):
                one.setdefault(b["line"], b)
        held.append(one)
    count = Counter(line for one in held for line in one)
    heads = []
    for one in held:
        parts = []
        for line, a in one.items():
            fan = not_official(a, book_meta)
            book = f" – {source_label(a, book_meta).split(' ', 1)[1]}{fan}" if fan or count[line] > 1 else ""
            parts.append(LINE_NAMES[line] + book)
        heads.append(", ".join(parts))
    twice = Counter(heads)
    return [f"{h}, p. {a.get('desc_page') or a['page']}" if twice[h] > 1 else h for h, (a, _) in zip(heads, groups)]


def fan_note(item, book_meta) -> list[str]:
    """Opening line of an item that only fan books have (user decision, docs/PLAN.md)."""
    if not item["appearances"] or any(a["authority"] != "fan" for a in item["appearances"]):
        return []
    books = list(dict.fromkeys(source_label(a, book_meta) for a in item["appearances"]))
    return [f"> **Fan-made:** this item is not from an official rulebook. It appears only in {' and '.join(books)}.", ""]


def book_short(book: str) -> str:
    b = re.sub(r"^(Dark Heresy( Second Edition)?|Rogue Trader|Deathwatch|Black Crusade|Only War)\s*[-–]\s*", "",
               book, flags=re.I)
    b = re.sub(r"^(roguetrader_|deathwatch)", "", b, flags=re.I)
    b = b.replace("corerulebook", "Core Rulebook").replace("_", " ")
    return b.strip() or book


def order_key(a):
    return (a["authority"] != "official", LINE_ORDER.index(a["line"]) if a["line"] in LINE_ORDER else 99,
            a["priority"], a["page"])


# ─── render ─────────────────────────────────────────────────────────────────────────────────────────────────

def stats_table(item, book_meta, cols_all) -> list[str]:
    used = [c for c in cols_all if any(a["cells"].get(c) for a in item["appearances"])]
    if cols_all is COLUMNS["gear"]:   # gear Dam/Pen/Special only when some row has a real value (not just dashes)
        used = [c for c in used if c not in ("Dam", "Pen", "Special") or any(
            not re.fullmatch(r"[–—\-\s]*", a["cells"].get(c) or "") for a in item["appearances"])]
    head = ["Source", "Page", "Authority"] + [{"Upgrades": "Can Upgrade", "Rank": "Min. Rank"}.get(c, c) for c in used]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    corr_notes = []
    for a in sorted(item["appearances"], key=order_key):
        src = source_label(a, book_meta)
        if norm_key(a["name_in_book"]) != norm_key(item["name"]) or "Æ" in a["name_in_book"] or "æ" in a["name_in_book"]:
            src += f" (as “{a['name_in_book']}”)"
        vals = []
        for c in used:
            v = md_cell(a["cells"].get(c, ""))
            if c in a.get("corrected", {}):
                v += " ※"
                corr_notes.append(f"※ {src} p. {a['page']}: {c} printed as “{a['corrected'][c]}”, corrected to "
                                  f"“{a['cells'][c]}” (printing error).")
            vals.append(v)
        out.append("| " + " | ".join([src, str(a["page"]), a["authority"]] + vals) + " |")
    if corr_notes:
        out += [""] + [f"_{n}_" for n in corr_notes]
    return out


RUNIN_LABEL_RE = re.compile(r"(?<=[.!?:])\s+((?:[A-Z][\w'’-]*\s){0,3}[A-Z][\w'’-]*):\s+(?=[A-Z])")


# "Class: Basic (SP) The Creed-9 is a compact autogun…": DH1 Inquisitor's Handbook prints the class on its own line
_CLS = r"(?:Pistol|Basic|Heavy|Melee|Thrown|Exotic|Mounted)(?: \([^)]*\))?"
CLASS_LINE_RE = re.compile(rf"Class: ({_CLS}(?:(?:,| or| and|, or) {_CLS})*)\s+(?=\S)")

CLASS_INLINE = r"**Class:** \1. "   # the same inside a one-paragraph category note


def desc_lines(text: str) -> list[str]:
    """Description paragraph -> markdown lines. A run-in list ("Common pouches include: Clip Pouch: Holds two…
    Medicae Pouch: Contains…", DW Rites of Battle Astartes Combat Webbing) becomes a bullet list with bold labels,
    so it reads as the book's list and isn't mistaken for another item's text. Needs an intro sentence ending in
    ':' and at least three labels; anything else stays one paragraph, verbatim."""
    cls = CLASS_LINE_RE.match(text)
    if cls:       # kept, not dropped: the weapon group in brackets isn't in the stats table
        return [f"**Class:** {cls.group(1)}", ""] + desc_lines(text[cls.end():])
    ms = list(RUNIN_LABEL_RE.finditer(text))
    if len(ms) < 3 or not text[:ms[0].start()].rstrip().endswith(":"):
        return [text]
    out = [text[:ms[0].start()].strip(), ""]
    for m, nxt in zip(ms, ms[1:] + [None]):
        body = text[m.end():nxt.start() if nxt else len(text)].strip()
        out.append(f"- **{m.group(1)}:** {body}")
    return out


def category_notes(apps, book_meta) -> list[str]:
    """Every book's text for the category ("Melta Weapons"), shown whether or not the item has its own
    description; a reprint is listed as "Same text in"."""
    seen, notes = set(), []
    for a in apps:
        for c in a["categories"]:
            if (a["slug"], c["page"], c["heading"]) in seen:
                continue
            seen.add((a["slug"], c["page"], c["heading"]))
            ref = cite(a, book_meta, c["page"])
            twin = next((n for n in notes if word_sim(n["text"], c["text"]) >= REPRINT), None)
            if twin:
                twin["also"].append(ref)
            else:
                notes.append({"head": display_heading(c["heading"]), "ref": ref, "text": c["text"], "also": []})
    out = []
    for n in notes:
        out += [f"**{n['head']}** ({n['ref']}): {CLASS_LINE_RE.sub(CLASS_INLINE, n['text'], count=1)}"
                + (f" _Same text in: {'; '.join(n['also'])}._" if n["also"] else ""), ""]
    return out


RULE_BOXES: list[dict] = []   # data/rule_boxes.json, with "text" filled in by main()


def rule_boxes(items, book_meta, first=False) -> list[str]:
    """Rules boxes that cover a whole class of weapons (DW "Man's Reach Exceeds His Grasp", BC "Using Legion
    Weapons"), printed on each page that has such a weapon from that game."""
    out = []
    for b in RULE_BOXES:
        if bool(b.get("first")) != first:                    # "first": it stands in front of the items of a gear page
            continue
        if b.get("category") and not any(it["category"] and it["category"][0] == b["category"] for it in items):
            continue
        if any(a["kind"] in b["kinds"] and (a["line"] == b["line"] and b["name"] in a["name_in_book"] or any(
                   a["slug"] == x["slug"] and a["page"] >= x["min_page"] for x in b.get("also", [])))
               for it in items for a in it["appearances"]):
            also = "".join(f"; same text in {source_label({**x, 'line': book_meta[x['slug']]['line']}, book_meta)}, "
                           f"p. {x['page']}" for x in b.get("also", []) if x["slug"] in book_meta)
            out += [f"## {b['title']}", "", f"Applies to: {b['applies_to']}.", "", b["text"], "",
                    f"_Source: {source_label(b, book_meta)}, p. {b['page']}{also}_", ""]
    return out


def equivalent_line(it) -> list[str]:
    return [f"Equivalent weapon: [{it['equivalent'][0]}]({it['equivalent'][1]}).", ""] if it.get("equivalent") else []


def description_block(item, book_meta, level="##", grouped=False, seen_text=None) -> list[str]:
    """grouped: the item is one section of a shared page, which prints the category text once at the top."""
    apps = sorted(item["appearances"], key=order_key)
    with_text = [a for a in apps if a["desc"]]
    out = []
    if not with_text and grouped:
        pass
    elif seen_text and all(a["desc"] in seen_text for a in with_text):
        first = seen_text[with_text[0]["desc"]]
        out += [f"{level} Description", "", f"{level}# {source_headings([(with_text[0], with_text[1:])], book_meta)[0]}", "",
                f"Same text as [{first}](#{heading_anchor(first)}).", ""]
    elif not with_text:
        out += [f"{level} Description", "", "_No description in source._", ""]
    else:
        base = with_text[0]
        own = ["",
                f"_Source: {cite(base, book_meta, base['desc_page'])}"
                + (f" (described under “{display_heading(base['desc_heading'])}”)"
                   if base["desc_match"] not in ("exact", "plural", "manual") else "")
                + (" (from the surrounding text; the book gives this item no description of its own)"
                   if base["desc_match"] == "manual" else "")
                + "_", ""]
        same, differs, seen = [], [], {(base["slug"], base["desc_page"])}
        for a in with_text[1:]:
            if (a["slug"], a["desc_page"]) in seen:
                continue
            seen.add((a["slug"], a["desc_page"]))
            sim = word_sim(base["desc"], a["desc"])
            (same if sim >= REPRINT else differs).append((a, sim))
        heads = source_headings([(base, [a for a, _ in same]), *((a, []) for a, _ in differs)], book_meta)
        out += [f"{level} Description", "", f"{level}# {heads[0]}", ""] + desc_lines(base["desc"]) + own
        if same:
            out += ["Same text in: " + "; ".join(f"{source_label(a, book_meta)} p. {a['desc_page']}{not_official(a, book_meta)}"
                                                 for a, _ in same) + ".", ""] + same_notes([a for a, _ in same], "name_in_book", book_meta)
        sub = "#" * (len(level) + 1)
        for (a, sim), head in zip(differs, heads[1:]):
            out += [f"{sub} {head}", ""] + desc_lines(a["desc"]) + ["",
                    f"_Source: {cite(a, book_meta, a['desc_page'])}_", ""]
    cats = [] if grouped else category_notes(apps, book_meta)
    if cats:
        out += [f"{level} Category notes", ""] + cats
    notes, seen_txt = [], []
    for a in apps:
        for fn in a["footnotes"]:
            if footnote_applies(fn, a["cells"]) or "Any Ork weapons in the hands" in fn:      # its sign stands on the title of the table
                body = re.sub(r"^[†‡*]+\s*", "", fn)
                if any(word_sim(body, x) >= REPRINT for x in seen_txt):
                    continue
                seen_txt.append(body)
                notes.append(f"{fn} ({cite(a, book_meta, a['page'])})")
    if notes:
        out += [f"{level} Table notes", ""] + [f"- {n}" for n in notes] + [""]
    return out


def footnote_applies(fn: str, cells: dict) -> bool:
    """A footnote '††† Power Fists add…' applies to a row only if that exact mark run appears in one of the row's
    cells (and not as part of a longer run: '†' must not match a '†††' cell)."""
    m = re.match(r"^([†‡*]+)", fn)
    if not m:
        return False
    mark = m.group(1)
    rx = re.compile(rf"(?<![†‡*]){re.escape(mark)}(?![†‡*])")
    return any(rx.search(v or "") for v in cells.values())


def frontmatter(item, slug, page_type, book_meta, today, extra=None) -> list[str]:
    apps = sorted(item["appearances"], key=order_key)
    lines = sorted({a["line"] for a in apps}, key=lambda l: LINE_ORDER.index(l) if l in LINE_ORDER else 99)
    srcs = []
    for a in apps:
        s = f"{a['line']}/{a['slug']} p{a['page']}"
        if s not in srcs:
            srcs.append(s)
    has_desc = any(a["desc"] for a in apps)
    fm = ["---", f"title: \"{item['name']}\"", f"slug: {slug}", f"type: {page_type}",
          f"created: {today}", f"updated: {today}",
          f"lines: [{', '.join(lines)}]",
          f"tags: [{', '.join([page_type] + [f'line-{l}' for l in lines] + (['no-description'] if not has_desc else []) + (['fan-made'] if fan_note(item, book_meta) else []))}]",
          *(["authority: fan"] if fan_note(item, book_meta) else []),
          "sources:"] + [f"  - \"{s}\"" for s in srcs]
    aka = sorted(n for n in item["names_seen"] if norm_key(n) != norm_key(item["name"]) or n != clean_name(n))
    if aka:
        fm.append(f"aliases: [{', '.join(json.dumps(n, ensure_ascii=False) for n in aka)}]")
    if extra:
        fm += extra
    fm.append("---")
    return fm


def render_item_page(item, slug, page_type, book_meta, today) -> str:
    apps = item["appearances"]
    classes = sorted({a["cells"].get("Class") for a in apps if a["cells"].get("Class")})
    extra = [f"class: [{', '.join(json.dumps(c) for c in classes)}]"] if classes else None
    out = frontmatter(item, slug, page_type, book_meta, today, extra) + ["", f"# {item['name']}", ""]
    out += fan_note(item, book_meta)
    out += ["## Stats by game line", ""] + stats_table(item, book_meta, COLUMNS[item["kind"]]) + [""]
    out += equivalent_line(item) + description_block(item, book_meta) + rule_boxes([item], book_meta)
    return "\n".join(out).rstrip() + "\n"


def render_group_page(title, members, slug, page_type, book_meta, today, rules=()) -> str:
    """Several items on one page (data/page_groups.json): shared category text, then a section per item."""
    apps = sorted((a for it in members for a in it["appearances"]), key=order_key)
    whole = {"name": title, "appearances": apps,
             "names_seen": {n for it in members for n in it["names_seen"] | {it["name"]}}}
    out = frontmatter(whole, slug, page_type, book_meta, today) + ["", f"# {title}", ""]
    shared = category_notes(apps, book_meta)
    if shared:
        out += ["## Description", ""] + shared
    for r in rules:
        out += [f"## {r['heading']}", "", f"Applies to: {r['applies_to']}.", "", r["text"], "",
                f"_Source: {source_label(r, book_meta)}, p. {r['page']}_", ""]
    seen_text: dict[str, str] = {}
    for it in members:
        out += [f"## {it['name']}", ""] + fan_note(it, book_meta) + stats_table(it, book_meta, COLUMNS[it["kind"]]) + [""]
        out += equivalent_line(it)
        out += description_block(it, book_meta, level="###", grouped=True, seen_text=seen_text)
        for a in it["appearances"]:
            if a["desc"]:
                seen_text.setdefault(a["desc"], it["name"])
    out += rule_boxes(members, book_meta)
    return "\n".join(out).rstrip() + "\n"


def render_category_page(cat_slug, label, members, book_meta, today) -> str:
    srcs = sorted({f"{a['line']}/{a['slug']}" for it in members for a in it["appearances"]})
    lines = sorted({a["line"] for it in members for a in it["appearances"]},
                   key=lambda l: LINE_ORDER.index(l) if l in LINE_ORDER else 99)
    out = ["---", f"title: \"{label}\"", f"slug: gear/{cat_slug}", "type: gear-category",
           f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
           f"tags: [gear, {cat_slug}] ", "sources:"] + [f"  - \"{s}\"" for s in srcs] + ["---", "", f"# {label}", ""]
    if cat_slug in GEAR_INTRO:
        out += [GEAR_INTRO[cat_slug], ""]
    more = DRUG_EFFECTS if cat_slug == "drugs" else {}
    out += ["| Item | Lines | Effect in short | Addictive |", "|---|---|---|---|"] if more else ["| Item | Lines |", "|---|---|"]
    for it in members:
        ls = sorted({LINE_SHORT[a["line"]] for a in it["appearances"]}, key=lambda s: list(LINE_SHORT.values()).index(s))
        out.append(f"| [{it['name']}](#{heading_anchor(it['name'])}) | {', '.join(ls)} |" + "".join(f" {x} |" for x in more.get(it["name"], [])))
    out += ["", *rule_boxes(members, book_meta, first=True)]
    for it in members:
        cols = COLUMNS["grenade" if it["kind"] == "grenade" else "gear"]
        out += [f"## {it['name']}", ""] + fan_note(it, book_meta) + stats_table(it, book_meta, cols) + [""]
        out += description_block(it, book_meta, level="###")
        if it.get("see_also"):
            out += ["See also: " + ", ".join(f"[{n}]({link})" for n, link in it["see_also"]) + ".", ""]
    out += rule_boxes(members, book_meta)
    return "\n".join(out).rstrip() + "\n"


# ─── main ───────────────────────────────────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--aliases", type=Path, default=Path("data/aliases.json"))
    ap.add_argument("--reprint-pages", type=Path, default=Path("data/reprint_pages.json"))
    ap.add_argument("--page-groups", type=Path, default=Path("data/page_groups.json"))
    ap.add_argument("--not-duplicates", type=Path, default=Path("data/not_duplicates.json"))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--clean", action="store_true", help="delete generated dirs first")
    ap.add_argument("--review", type=Path, default=Path("logs/item_merge_review.txt"))
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    aliases = json.loads(args.aliases.read_text()) if args.aliases.exists() else {}
    aliases.pop("_comment", None)
    aliases = {**aliases, **{norm_key(k): v for k, v in aliases.items()}}
    manifest = json.loads(args.manifest.read_text())
    rp = json.loads(args.reprint_pages.read_text()) if args.reprint_pages.exists() else {}
    skip_pages = {k: set(v["pages"]) for k, v in rp.items() if not k.startswith("_")}
    ro = args.aliases.parent / "row_overrides.json"
    overrides = json.loads(ro.read_text()) if ro.exists() else {}
    items, book_meta, reprint_only = collect(manifest, args.raw_dir, args.only, aliases, skip_pages, overrides)
    args.review.parent.mkdir(parents=True, exist_ok=True)
    (args.review.parent / "reprint_only_items.txt").write_text(
        "Items found only in errata documents (kept as entities), or only on reprint pages (data/reprint_pages.json;\n"
        "marked MISSING, no entity: find the real row, or add an alias if it is printed under another name).\n\n"
        + "\n".join(sorted(reprint_only)) + "\n")
    for x in json.loads((args.aliases.parent / "items_without_table.json").read_text()):      # described in the text only
        if args.only and x["slug"] not in args.only:
            continue
        rec = book_meta.setdefault(x["slug"], next(r for r in manifest if r["slug"] == x["slug"]))      # the book may have no tables at all
        full = args.raw_dir / rec["line"] / x["slug"] / f"{x['slug']}-full.md"
        if "parts" in x:                                 # [[page, first words]]: the paragraphs with the rules, of a longer text
            found = [block_starting(full, p, s) for p, s in x["parts"]]
            text = " ".join(found) if all(found) else ""
        else:
            text = text_under(full, x["page"], x["heading"])
        known = items.get(("gear", norm_key(x["name"])))
        if not text or bool(known) != x.get("add_to_item", False) and not args.only:      # add_to_item: another book has the item in a table
            sys.exit(f"items_without_table.json: {x['name']}: no text, or already an item, or no item to add to")
        cat = next(((s, l) for s, l in [*((s, l) for _, s, l in GEAR_CATEGORIES), OTHER_GEAR, *DRUG_PAGES.items()] if s == x["category"]))
        new = {"name": x["name"], "kind": "gear", "category": cat, "names_seen": {x["name"]}, "appearances": [{
            "reprint": False, "errata": False, "line": rec["line"], "slug": x["slug"], "authority": rec["authority"], "priority": rec["priority"], "book_type": rec["book_type"], "page": x["page"],
            "table_title": "", "section": None, "cells": x["cells"], "name_in_book": x["name"], "footnotes": [], "corrected": {}, "desc": text, "desc_page": x["page"], "desc_match": "exact",
            "desc_heading": x["heading"], "categories": [], "kind": "gear"}]}
        if known:
            known["appearances"] += new["appearances"]
        else:
            items["gear", norm_key(x["name"])] = new
    split = json.loads((args.aliases.parent / "drug_pages.json").read_text())
    DRUG_EFFECTS.update(split["effects"])
    if bad := set(split["effects"]) ^ set(split["drugs"]):
        sys.exit(f"drug_pages.json: drugs without an effect, or the reverse: {sorted(bad)}")
    for page, label in DRUG_PAGES.items():
        for n in split[page]:
            it = items.get(("gear", norm_key(n)))
            if it:
                it["category"] = (page, label)
            elif not args.only:
                sys.exit(f"drug_pages.json: no gear item {n!r}")
    if lost := [it["name"] for it in items.values() if it["category"] and it["category"][0] == "drugs-and-consumables"]:
        sys.exit(f"drug_pages.json: say on which page these belong: {lost}")
    today = dt.date.today().isoformat()
    sa = args.aliases.parent / "see_also.json"
    for src, targets in (json.loads(sa.read_text()) if sa.exists() else {}).items():
        it = items.get(("gear", norm_key(src)))
        if it and not src.startswith("_"):
            it["see_also"] = []
            for n in targets:
                to = items[("gear", norm_key(n))]
                page = "" if to["category"] == it["category"] else f"{to['category'][0]}.md"
                it["see_also"].append((n, f"{page}#{heading_anchor(n)}"))

    dirs = {"weapon": "weapons", "armour": "armour", "force-field": "force-fields"}
    # keep each page's created/updated dates across rebuilds (scripts/page_io.py); read before --clean wipes them
    previous = snapshot([args.out / d for d in list(dirs.values()) + ["gear"]])
    if args.clean:
        for d in list(dirs.values()) + ["gear"]:
            shutil.rmtree(args.out / d, ignore_errors=True)

    counts = defaultdict(int)
    slugs_used: dict[str, str] = {}
    by_cat = defaultdict(list)
    group_order = {"weapon": 0, "armour": 1, "force-field": 2, "gear": 3}   # name clash: weapon keeps the plain slug
    # on a name clash the item with more source appearances keeps the plain slug (so an established multi-book page
    # isn't renamed when one more book adds a same-named row of another kind); ties fall back to group order
    pg = json.loads(args.page_groups.read_text())["groups"] if args.page_groups.exists() else []
    rb = args.aliases.parent / "rule_boxes.json"
    for b in json.loads(rb.read_text()) if rb.exists() else []:
        if b["slug"] not in book_meta:
            continue
        text = block_starting(args.raw_dir / b["line"] / b["slug"] / f"{b['slug']}-full.md", b["page"], b["starts_with"])
        if not text:
            sys.exit(f"rule_boxes.json: text not found: {b['title']}")
        if b.get("intro"):
            intro = block_starting(args.raw_dir / b["line"] / b["slug"] / f"{b['slug']}-full.md", b["page"], b["intro"])
            text = f"{intro or sys.exit('rule_boxes.json: introduction not found: ' + b['title'])}\n\n{text}"
        if b.get("table"):
            t = json.loads((rb.parent / b["table_file"]).read_text())[f"{b['slug']} {b['table']}"]
            head, rows = t["parts"][0][1:]
            text += "\n\n" + "\n".join([f"**Table {b['table'].replace('-', '–')}: {t['title']}**", "", *("| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *rows])])
        RULE_BOXES.append({**b, "text": text})
    home = {norm_key(n): g["title"] for g in pg if g["group"] == "weapon" for n in g["members"]}
    eq = args.aliases.parent / "equivalents.json"
    for src, to in (json.loads(eq.read_text()) if eq.exists() else {}).items():
        it = items.get(("weapon", norm_key(src)))
        if src.startswith("_") or not it:
            continue
        if ("weapon", norm_key(to)) not in items:
            sys.exit(f"equivalents.json: no such weapon: {to}")
        title = home.get(norm_key(to))
        it["equivalent"] = (to, f"{slugify(title)}.md#{heading_anchor(to)}" if title else f"{slugify(to)}.md")
    grouped_keys = set()
    for g in pg:
        keys = [(g["group"], norm_key(n)) for n in g["members"]]
        missing = [n for n, k in zip(g["members"], keys) if k not in items]
        if missing and not args.only:
            sys.exit(f"page_groups.json: {g['title']}: no such item: {missing}")
        keys = [k for k in keys if k in items]
        if not keys:
            continue
        slug = slugify(g["title"])
        slugs_used[slug] = (g["group"], "group:" + slug)
        grouped_keys.update(keys)
        rules = []
        for r in g.get("rules", []):
            rec = book_meta[r["slug"]]
            text = text_under(args.raw_dir / rec["line"] / r["slug"] / f"{r['slug']}-full.md", r["page"], r["heading"])
            if not text:
                sys.exit(f"page_groups.json: {g['title']}: rules text not found: {r['heading']}")
            rules.append({**r, "line": rec["line"], "text": text})
        path = args.out / dirs[g["group"]] / f"{slug}.md"
        write_page(path, render_group_page(g["title"], [items[k] for k in keys], slug, g["group"], book_meta, today,
                                           rules),
                   previous.get(path))
        counts[g["group"]] += 1
    for (group, key), it in sorted(items.items(), key=lambda kv: (kv[1]["name"].lower(), -len(kv[1]["appearances"]),
                                                                  group_order[kv[0][0]])):
        if (group, key) in grouped_keys:
            continue
        if group == "gear":
            by_cat[it["category"]].append(it)
            continue
        slug = slugify(it["name"])
        # same name in two page groups (DH2 Praesidium Protectiva is a melee weapon row, DH1 Blood of Martyrs an
        # armour row): keyed on (group, key) so the second one gets a "-<group>" suffix instead of a slug clash
        if slug in slugs_used and slugs_used[slug] != (group, key):
            slug = f"{slug}-{group}"
        slugs_used[slug] = (group, key)
        page_type = {"weapon": "weapon", "armour": "armour", "force-field": "force-field"}[group]
        path = args.out / dirs[group] / f"{slug}.md"
        write_page(path, render_item_page(it, slug, page_type, book_meta, today), previous.get(path))
        counts[group] += 1
    for (cat_slug, label), members in sorted(by_cat.items()):
        members.sort(key=lambda it: it["name"].lower().lstrip("‘'"))
        path = args.out / "gear" / f"{cat_slug}.md"
        write_page(path, render_category_page(cat_slug, label, members, book_meta, today), previous.get(path))
        counts[f"gear/{cat_slug}"] = len(members)

    # near-duplicate names for human review (never auto-merged); pairs the user has ruled distinct
    # (data/not_duplicates.json) are left out
    nd = json.loads(args.not_duplicates.read_text()) if args.not_duplicates.exists() else {}
    distinct = {frozenset((norm_key(x), norm_key(y))) for x, y in nd.get("pairs", [])}
    review = []
    by_group = defaultdict(list)
    for (group, key), it in items.items():
        by_group[group].append(key)
    for group, keys in by_group.items():
        keys.sort()
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                r = difflib.SequenceMatcher(None, a, b).ratio()
                if r >= 0.86 and a.split("(")[0].strip() != b.split("(")[0].strip() \
                        and frozenset((a, b)) not in distinct:
                    review.append(f"{group:12} {r:.2f}  {items[(group, a)]['name']!r}  vs  {items[(group, b)]['name']!r}")
    args.review.parent.mkdir(parents=True, exist_ok=True)
    args.review.write_text("Near-duplicate names (NOT merged). Add to data/aliases.json to merge.\n\n"
                           + "\n".join(sorted(review)) + "\n")

    multi = sum(1 for it in items.values() if len({a["line"] for a in it["appearances"]}) > 1)
    nodesc = sum(1 for it in items.values() if not any(a["desc"] for a in it["appearances"]))
    print(f"{len(items)} items from {len(book_meta)} books; {multi} appear in 2+ lines; {nodesc} without own description")
    for k, v in sorted(counts.items()):
        print(f"  {k:40} {v}")
    print(f"  near-duplicate names for review: {len(review)} -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
