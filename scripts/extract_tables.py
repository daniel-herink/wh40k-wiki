#!/usr/bin/env python3
"""extract_tables.py — Coordinate-based extraction of stat tables (weapons, armour) from text-layer PDFs.

FFG tables have no ruling lines, so neither fitz.find_tables() nor pymupdf4llm can see them. Instead:

  1. Glyphs are grouped into visual rows by baseline (ghost layers de-duplicated, as in extract_prose.py).
  2. A HEADER row is a row whose words are mostly known column names (Name, Class, Range, RoF, ...).
     Small-caps headers ("N AME C LASS") are normalised before matching.
  3. Column x-extents come from the header words' left edges; each data glyph goes to the column whose
     extent contains its left edge. Touching columns (RoF|Dam, Rld|Special) are then repaired with value
     patterns, because their cells physically overlap in the layout.
  4. Rows with only a Name are section headings ("Las Weapons"); rows with only text in a trailing
     column (e.g. Special "Inaccurate") continue the previous data row; footnote rows ("*", "†") end the table.

Output: raw/<line>/<slug>/tables/<slug>-tables.json — list of tables, each
  {page, header: [...], kind: weapon-ranged|weapon-melee|grenade|armour|other, title, rows: [{cells, section, y}],
   zone: {x0, x1, baselines}}   (zone = page area the table occupies; extract_prose.py renders the table there)

Usage:
  python scripts/extract_tables.py --manifest data/extraction_manifest.json --collection-dir ../Warhammer_40k \
      --output-dir raw [--only SLUG ...] [--pages 130-135] [--overwrite] [--print] [-v]
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import fitz

from pdf_text import page_rawdict

COLUMN_ALIASES = {
    "name": "Name", "class": "Class", "range": "Range", "rof": "RoF", "dam": "Dam", "damage": "Dam", "dmg": "Dam",
    "pen": "Pen", "clip": "Clip", "rld": "Rld", "reload": "Rld", "special": "Special", "qualities": "Special",
    "wt": "Wt", "wt.": "Wt", "weight": "Wt", "kg": "Wt", "cost": "Cost", "availability": "Availability",
    "avail": "Availability", "avail.": "Availability", "avl.": "Availability", "avl": "Availability",
    "req": "Req", "renown": "Renown", "ap": "AP", "type": "Type", "uses": "Uses", "effect": "Effect",
    "rng": "Range", "rating": "Protection", "cost/amount": "Cost", "rank": "Rank", "notes": "Notes", "availabiity": "Availability",   # last: misprint, DH1 Radical's Handbook p155
    "armour type": "Type", "locations": "Locations", "location(s)": "Locations", "covered": "Covered",
}
# multi-word headers, matched before single words
MULTI = [("Location(s) Covered", "Locations"), ("Locations Covered", "Locations"), ("Armour Type", "Type"),
         ("Exotic Weapon", "Name"), ("Upgrade Type", "Upgrades"), ("Can Upgrade", "Upgrades"), ("Overload Roll", "Overload"), ("Max Ag", "MaxAg"), ("Protection Rating", "Protection"), ("Craftsmanship", "Craftsmanship"),
         ("Special + Daemonic Attributes", "Special")]   # BC Tome of Blood Table 2-3: Daemon Weapons
# first header word of tables that don't call their first column "Name" (DH1 Inquisitor's Handbook "Item Cost Wt
# Availability", DW Emperor's Chosen p98 "Weapons Class Range ...")
NAME_WORDS = {"name", "item", "armour", "weapon", "weapons", "upgrade", "substance", "consumable", "drug", "service",
              "other", "relics", "relic"}
WEAPON_CORE = {"Class", "Range", "Dam", "Pen"}
ARMOUR_CORE = {"AP"}
DUP_TOL = 0.5
AVAIL_RE = re.compile(r"(Ubiquitous|Abundant|Plentiful|Common|Average|Scarce|Rare|Very Rare|Extremely Rare|"
                      r"Near Unique|Unique|Initiated|Hero|Respected|Distinguished|Famed)\*?†*")
FOOTNOTE_RE = re.compile(r"^\s*(\*|†|‡|§|Note)")
ROF_RE = re.compile(r"^(S|–|-|—|\d)/(\d+|–|-|—)?/(\d+|–|-|—)?$")
DAM_RE = re.compile(r"^(\d*d\d+(?:\s*[+–-]\s*\d+)?|\d+|—|–|\*|†+|Special)\s*([IREX])?$")
RLD_RE = re.compile(r"^(\d*\s?Full|Half|Free|—|–|-|\d+\s*Full)")


def glyph_rows(page):
    """Return rows: list of (baseline_y, [glyph dicts sorted by x]). Ghost duplicates and rotated text dropped.

    Every glyph carries a `cell` id. FFG's InDesign tables encode cell boundaries in the text layer
    itself — either one PDF text line per cell (DH2/RT/OW/BC) or TAB characters between cells (DH1).
    A new cell starts at each new PDF line and after each tab, which is far more reliable than
    guessing boundaries from x-gaps (cells in touching columns sit < 1pt apart).
    """
    seen: dict[tuple, list[tuple[float, float]]] = {}
    rows: dict[float, list[dict]] = {}
    cell = order = 0
    ghosts: dict[float, int] = {}
    for b in page_rawdict(page, fitz.TEXTFLAGS_TEXT)["blocks"]:
        for l in b.get("lines", []):
            dx, dy = l["dir"]
            if abs(dy) > 0.05 or dx < 0:
                continue
            cell += 1
            for s in l["spans"]:
                prev_ch = None
                for ch in s["chars"]:
                    if ch["c"] == "\t":
                        cell += 1
                        continue
                    x0, y0, x1, y1 = ch["bbox"]
                    # ligature glyphs in ColumbusMT (DH1 Book of Judgement): "ffi" is drawn as f, f, then a
                    # zero-width "i" and a space glyph that starts back inside the previous letter ("Raffi r
                    # Ringleader", "Rifl e" for Raffir / Rifle). A space starting before the previous glyph's end,
                    # right after a zero-width letter, is part of the ligature, not a word space.
                    if not ch["c"].strip() and prev_ch is not None and prev_ch["c"].strip() and \
                            prev_ch["bbox"][2] - prev_ch["bbox"][0] < 0.05 and x0 < prev_ch["bbox"][2] - 0.5:
                        prev_ch = ch
                        continue
                    prev_ch = ch
                    # ghost copies: the same glyph overprinted at (nearly) the same spot. DW Rites of Battle /
                    # Honour the Chapter / Emperor's Chosen draw every table glyph ~10 times, each copy shifted a
                    # few tenths of a point (a shadow effect); copies straddling a rounding boundary used to survive
                    # and split words ("At omizer Ca nnon"). A real repeat of a letter is at least a glyph width away.
                    if ch["c"].strip():
                        gx, gy = int(x0), int(y0)
                        if any((ch["c"], gx + a, gy + b_) in seen and any(
                                abs(x0 - px) < 1.0 and abs(y0 - py) < 1.0 for px, py in seen[(ch["c"], gx + a, gy + b_)])
                               for a in (-1, 0, 1) for b_ in (-1, 0, 1)):
                            base = round(ch["origin"][1] * 2) / 2
                            gk = next((r for r in rows if abs(r - base) <= 1.2), base)
                            ghosts[gk] = ghosts.get(gk, 0) + 1
                            continue
                        seen.setdefault((ch["c"], gx, gy), []).append((x0, y0))
                    else:
                        gx, gy = int(x0), int(ch["origin"][1])
                        if any((" ", gx + a, gy + b_) in seen for a in (-1, 0, 1) for b_ in (-1, 0, 1)):
                            continue      # ghost copy of a space
                        seen[(" ", gx, gy)] = [(x0, y0)]
                    base = round(ch["origin"][1] * 2) / 2
                    key = next((r for r in rows if abs(r - base) <= 1.2), base)
                    order += 1
                    rows.setdefault(key, []).append({"c": ch["c"], "x0": x0, "x1": x1, "size": s["size"],
                                                     "cell": cell, "order": order,
                                                     "bold": "Bold" in s["font"] or bool(s["flags"] & 16)})
    out = [(y, sorted(g, key=lambda c: c["x0"])) for y, g in sorted(rows.items())]
    # ghost-layered rows: each shadow layer is its own fragmentary PDF line, so the PDF's cell ids split words
    # ("Fl" / "am" / "e We" / "ap") and other layers' space glyphs land inside words ("Astart es"). Rebuild from
    # geometry: drop the spaces, read glyphs in x order, start a new cell at a gap wider than half the type size
    # and a new word at a gap wider than 0.15 of it ("Flame" e ends 69.5, "Weapons" W starts 72.3 at 9pt).
    # Decided per row, not per page: DW Rites of Battle p146 ghosts its table but not the body text beside it.
    # Some rows only ghost a few letters ("Cameleoline Tarpaulin"), so a quarter of the glyphs is enough.
    for i, (y, gs) in enumerate(out):
        if not ghosts.get(y, 0):
            continue
        # drop space glyphs that sit on top of a letter -- a ghost copy's own space ("Perinetus-Pattt erern",
        # DH1 Lathe Worlds p67)
        ink = [g for g in gs if g["c"].strip()]
        gs = [g for g in gs if g["c"].strip() or not any(
            min(g["x1"], h["x1"]) - max(g["x0"], h["x0"]) >= 0.8 * (g["x1"] - g["x0"]) for h in ink)]
        out[i] = (y, gs)
        # rebuild from geometry only when the PDF's own cells really are broken: some cell boundary falls between
        # two touching letters (mid-word: OW core p198 "Cli /D" ghost + "Clip/Drop Harness" -> "Cli/D prop arness
        # H"), or, on a heavily ghosted row, a space glyph is as wide as a column gap. Ghosted prose lines whose
        # layers are whole lines (DH1 Lathe Worlds p59) keep their PDF cells; justified prose has word gaps as
        # wide as real column gaps, so geometry would split it.
        heavy = ghosts[y] * 4 >= len(ink)
        wide_space = heavy and any(not g["c"].strip() and g["x1"] - g["x0"] > 0.5 * g["size"] for g in gs)
        if not wide_space and not any(a["cell"] != b["cell"] and b["x0"] - a["x1"] < 0.15 * b["size"]
                                      and a["c"].isalnum() and b["c"].isalnum() for a, b in zip(ink, ink[1:])):
            continue
        # a space glyph that doesn't overlap a letter is a real word space: a gap holding one is not a cell break
        # unless it is wider than 0.58 of the type size (justified prose on DH1 Lathe Worlds p59 has 5.5pt word
        # gaps at 10pt; the narrowest real cell gap seen is 6.0pt, Rapier "6d10+12 E" -> "14" on p64). Spaces
        # overlapping a letter are other layers' strays ("Astart es"). A space glyph wider than half the type size
        # is itself a column gap (DH1 Lathe Worlds p59: "+0.5 kg" and "200" share one PDF cell, 5.6pt space).
        ink = [g for g in gs if g["c"].strip()]
        spaces = [g for g in gs if not g["c"].strip() and g["x1"] - g["x0"] <= 0.5 * g["size"]
                  and not any(h["x0"] < g["x1"] - 0.3 and g["x0"] + 0.3 < h["x1"] for h in ink)]
        gs = ink
        rebuilt, cid, last_x1 = [], None, None
        for g in gs:
            gap = g["x0"] - last_x1 if last_x1 is not None else None
            spaced = (gap is not None and gap <= 0.58 * g["size"]
                      and any(last_x1 - 0.5 <= sp["x0"] and sp["x1"] <= g["x0"] + 0.5 for sp in spaces))
            if cid is None or (gap > 0.5 * g["size"] and not spaced):
                cell += 1
                cid = cell
            elif spaced or gap > 0.15 * g["size"]:
                rebuilt.append({**g, "c": " ", "x0": last_x1, "x1": g["x0"], "cell": cid})
            rebuilt.append({**g, "cell": cid})
            last_x1 = g["x1"] if last_x1 is None else max(last_x1, g["x1"])
        for k, g in enumerate(rebuilt):
            g["order"] = k
        out[i] = (y, rebuilt)
    return out


LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}


def clean_cell(text: str) -> str:
    """Expand ligatures and drop the phantom gap FFG fonts leave after them ("Riﬂ e" -> "Rifle")."""
    text = re.sub(r"([ﬁﬂﬀﬃﬄﬅﬆ]) (?=[a-z])", r"\1", text)
    for k, v in LIGATURES.items():
        text = text.replace(k, v)
    return " ".join(text.split())


def cells_of(glyphs):
    """Group a row's glyphs into text cells [(x0, x1, text, ends_in_space)] using the PDF's own cell ids."""
    by = {}
    for g in glyphs:
        by.setdefault(g["cell"], []).append(g)
    out = []
    for gs in by.values():
        gs.sort(key=lambda g: g["order"])
        raw = "".join(g["c"] for g in gs)
        text = clean_cell(raw)
        if text:
            # a cell starting with a space glyph is a separate word too ("of the" + " Vigil", DW Honour the
            # Chapter p133): flag it on the cell itself, assign_cells_by_cell checks either side
            out.append((min(g["x0"] for g in gs), max(g["x1"] for g in gs), text,
                        raw[-1:].isspace(), raw[:1].isspace()))
    out.sort()
    return out


def assign_cells_by_cell(row_cells, cols, right_edge):
    """Map PDF cells to header columns: a cell belongs to the last column whose header starts at or
    before the cell's left edge (+tolerance for numbers centred under a short header)."""
    starts = [x for x, _ in cols]
    cells = {c: "" for _, c in cols}
    last_x1, last_space = {}, {}
    for x0, x1, text, *rest in row_cells:
        if x0 < starts[0] - 8 or x0 > right_edge:
            continue
        centre = (x0 + x1) / 2
        idx = 0
        for k, s in enumerate(starts):
            if x0 >= s - 4 or (k + 1 < len(starts) and s - 4 <= centre < starts[k + 1] - 2 and x1 - x0 < 30):
                idx = k
        name = cols[idx][1]
        # Availability words are often centred and start left of their header ("Very Rare" under "Avail.")
        if AVAIL_RE.fullmatch(text) and name != "Availability" and "Availability" in cells and \
                idx >= len(cols) - 3:
            name = "Availability"
        # cells that touch are one word split across PDF lines ("Fl" + "amer") -- unless the earlier one ended
        # in a space glyph, which clean_cell strips ("Jaw " + "of", DW Rites of Battle p159)
        touching = name in last_x1 and abs(x0 - last_x1[name]) < 0.6 and not last_space.get(name) \
            and not (len(rest) > 1 and rest[1])
        cells[name] = (cells[name] + ("" if touching else " ") + text).strip()
        last_x1[name] = x1
        last_space[name] = bool(rest and rest[0])
    return cells


def words_of(glyphs, gap_frac=0.22):
    """Split a glyph row into words [(x0, x1, text)] by space glyphs and geometric gaps."""
    words, cur, cx0, last = [], "", None, None
    for g in glyphs:
        is_space = not g["c"].strip()
        if is_space or (last is not None and g["x0"] - last > gap_frac * g["size"]):
            if cur:
                words.append((cx0, last, cur))
            cur, cx0 = "", None
            if is_space:
                last = g["x1"]
                continue
        if not cur:
            cx0 = g["x0"]
        cur += g["c"]
        last = g["x1"]
    if cur:
        words.append((cx0, last, cur))
    return words


def normalise_smallcaps(words):
    """'N AME C LASS R O F' -> 'NAME CLASS ROF': merge a single capital with a following all-caps fragment."""
    out = []
    for w in words:
        if out and len(out[-1][2]) == 1 and out[-1][2].isupper() and w[2].isupper() and w[0] - out[-1][1] < 3:
            out[-1] = (out[-1][0], w[1], out[-1][2] + w[2])
        else:
            out.append(w)
    return out


def parse_header(words):
    """Return [(x0, column_name)] if this row is a table header, else None."""
    words = normalise_smallcaps(words)
    text = " ".join(w[2] for w in words)
    cols, i = [], 0
    while i < len(words):
        matched = False
        for phrase, col in MULTI:
            n = len(phrase.split())
            if " ".join(w[2] for w in words[i:i + n]).lower() == phrase.lower():
                cols.append((words[i][0], col))
                i += n
                matched = True
                break
        if matched:
            continue
        col = COLUMN_ALIASES.get(words[i][2].lower().rstrip(":").rstrip("†‡*"))
        if i == 0 and not col and words[0][2].lower() in NAME_WORDS:
            col = "Name"
        if not col:
            # a header word broken into fragments by doubled (fake-bold) glyphs with stray spaces (DH1 Lathe Worlds
            # p66 "Av ai lability"): rejoin up to 4 following fragments when the result is a column name
            for n in range(2, 5):
                col = COLUMN_ALIASES.get("".join(w[2] for w in words[i:i + n]).lower())
                if col:
                    cols.append((words[i][0], col))
                    i += n
                    break
            if col:
                continue
        if col:
            cols.append((words[i][0], col))
        elif words[i][2].lower() not in {"of"}:
            return None  # a non-header word: not a header row
        i += 1
    if cols and cols[0][1] == "Type" and any(c == "AP" for _, c in cols):
        cols[0] = (cols[0][0], "Name")
    names = {c for _, c in cols}
    if not cols or cols[0][1] != "Name" or len(cols) < 2:
        return None
    # duplicate header words (two-up tables like RT's "Name Name Class Class") are split later
    if len(WEAPON_CORE & names) >= 3 or "AP" in names or "Protection" in names:
        return cols
    # special-issue ammunition with its own damage profile but no Class/Range (OW Shield of Humanity p130
    # "Name Dam Pen Special Wt. Availability": slugs, Manticore missiles, mortar shells)
    if {"Dam", "Pen"} <= names and not names & {"Class", "Range", "RoF", "Clip"} and \
            names & {"Availability", "Wt", "Cost", "Req"}:
        return cols
    if names - {"Name"} <= {"Wt", "Availability", "Cost", "Req", "Renown", "Uses", "Effect", "Upgrades",
                                "Notes", "Rank"} and names & {"Availability", "Wt", "Cost", "Req", "Upgrades"}:
        return cols   # gear / ammunition / upgrade lists
    return None


def split_two_up(cols):
    """RT prints some tables two-up side by side: header 'Name Class ... Name Class ...'. Return list of headers."""
    starts = [i for i, (_, c) in enumerate(cols) if c == "Name"]
    if len(starts) < 2:
        return [cols]
    return [cols[a:b] for a, b in zip(starts, starts[1:] + [len(cols)])]


def kind_of(cols):
    names = {c for _, c in cols}
    if "AP" in names:
        return "armour"
    if "Protection" in names:
        return "force-field"
    if "RoF" in names or "Clip" in names:
        return "weapon-ranged"
    if names & {"Class", "Dam", "Pen"} and "Range" in names:
        return "weapon-thrown-or-grenade"
    if names & {"Class", "Dam", "Pen"} and "Class" in names:
        return "weapon-melee"
    if {"Dam", "Pen"} <= names:
        return "ammunition"   # damage profile without Class/Range: a special ammunition list
    return "gear"


def assign_cells(glyphs, cols, right_edge):
    starts = [x for x, _ in cols]
    cells = {c: "" for _, c in cols}
    for g in glyphs:
        if g["x0"] < starts[0] - 6 or g["x0"] > right_edge:
            continue
        idx = 0
        for k, s in enumerate(starts):
            if g["x0"] >= s - 2.5:
                idx = k
        cells[cols[idx][1]] += g["c"] if g["c"].strip() else " "
    return {k: " ".join(v.split()) for k, v in cells.items()}


def repair(cells):
    """Fix values that share one PDF cell with a neighbour (no tab between them) using value shapes."""
    # letter-spaced type splits words at a wide kerning gap (DH1 Lathe Worlds: "Pi stol", "Heav y", "Me lee",
    # "N/ A"): rejoin a Class / Clip / Rld cell when the space-free text is a known value
    for c in ("Class", "Clip", "Rld"):
        if c in cells and " " in cells[c]:
            joined = cells[c].replace(" ", "")
            if re.fullmatch(r"(Melee|Thrown|Pistol|Basic|Heavy|N/A)[†‡*]*", joined):
                cells[c] = joined
    if "RoF" in cells:   # "S/ –/10" (same letter-spacing): no RoF value has spaces next to its slashes
        cells["RoF"] = re.sub(r"(?<=/)\s+(?=\S)|(?<=\S)\s+(?=/)", "", cells["RoF"])
    # Name | Class glued with no space when a raised footnote mark sat between them ("Praesidium Protectiva†† Melee"
    # -> "Praesidium ProtectivaMelee††"): the mark belongs to the name
    if "Class" in cells and not cells["Class"]:
        m = re.match(r"^(.*?[a-z])(Melee|Thrown|Pistol|Basic|Heavy)([†‡*]*)$", cells["Name"])
        if m:
            cells["Name"], cells["Class"] = m.group(1) + m.group(3), m.group(2)
    # Class | Range: "Melee, Thrown" spilled from the Name cell ("Knife Melee, Thrown")
    if "Class" in cells and not cells["Class"]:
        m = re.match(r"^(.*?)\s+((?:Melee|Thrown|Pistol|Basic|Heavy)(?:,\s*(?:Melee|Thrown))?)$", cells["Name"])
        if m:
            cells["Name"], cells["Class"] = m.group(1), m.group(2)
    # Name | Class | Range: "Haywire Grenade Thrown SBx3" / "Kraken Tooth Dagger Melee/Thrown" (Class empty)
    CLS = r"(?:Melee|Thrown|Pistol|Basic|Heavy|Vehicle|Mounted)(?:\s*(?:[,/]|or)\s*(?:Melee|Thrown))?[†‡*]*"
    RNG = r"(?:SB\s*[x×]\s*\d+m?|\d+\s*[x×]\s*SB|[\d,.]+\s*k?m|—)"
    # Name | Class | Range | RoF | Dam all in Name: "Nail Bomb Thrown SB×3m S/–/– 1d10+1 X" (DH1 Inquisitor's Handbook
    # p122): take the Dam off the end; the rule below splits the rest
    if all(c in cells and not cells[c] for c in ("Class", "Range", "RoF", "Dam")):
        m = re.match(rf"^(.*\s{CLS}\s+{RNG}\s+\S+/\S*/\S*)\s+(\d*d\d+(?:\s*[+–-]\s*\d+)?\s*[IREX][†‡*]*)$", cells["Name"])
        if m:
            cells["Name"], cells["Dam"] = m.group(1), m.group(2)
    if "Class" in cells and not cells["Class"]:
        m = re.match(rf"^(.*?)\s+({CLS})(?:\s+({RNG}))?(?:\s+(\S+/\S*/\S*))?(?:\s+([–—]))?$", cells["Name"])
        if m and m.group(5) and not (m.group(4) and "Dam" in cells and not cells["Dam"]):
            m = None
        if m and (not m.group(4) or (ROF_RE.match(m.group(4)) and m.group(3) and not cells.get("RoF", "x"))):
            cells["Name"], cells["Class"] = m.group(1), m.group(2)
            if m.group(5):   # "Tau Photon Grenade Thrown SBx3m S/–/– –" (RT Tau Character Guide p29): Dam "–" too
                cells["Dam"] = m.group(5)
            if m.group(3) and "Range" in cells and not cells["Range"]:
                cells["Range"] = m.group(3)
            elif m.group(3) and "Range" in cells and "Dam" in cells and not cells["Dam"] and \
                    DAM_RE.match(cells["Range"]):
                # "Melee or Thrown" is wider than the Class column, so the whole row shifted one column left (DH1
                # Inquisitor's Handbook p255 Witch Lance: Name "Witch Lance Melee or Thrown 10m", Range "1d10+4 E")
                cells["Range"], cells["Dam"] = m.group(3), cells["Range"]
            if m.group(4) and "RoF" in cells and not cells["RoF"]:   # "Psyk-Out Grenade Thrown SBx3m S/–/–"
                cells["RoF"] = m.group(4)                               # (DH1 Daemon Hunter): RoF glued too
    # "Melee or Thrown" split between Name and Class -- the cell is wider than the Class column ("Emperor's
    # Whisper Melee or" + "Thrown", DH1 Inquisitor's Handbook p125/p164) or wrapped onto two lines ("Moon Blade
    # Melee or" + "Thrown" on the next line, p100; Class empty when the wrap went to the next row)
    if "Class" in cells:
        m = re.match(r"^(.*?)\s+(Melee|Thrown|Pistol|Basic)\s+or$", cells["Name"])
        if m and re.fullmatch(r"(Melee|Thrown)?", cells["Class"]):
            cells["Name"], cells["Class"] = m.group(1), f"{m.group(2)} or {cells['Class'] or 'Thrown'}"
    # Name | Class: a dash Class set close to a long name, one PDF cell ("Astartes Incendiary Missile –", DW Living
    # Errata p12; the other missiles there print Class "–")
    if "Class" in cells and not cells["Class"]:
        m = re.match(r"^(.*\S)\s+([–—])$", cells["Name"])
        if m:
            cells["Name"], cells["Class"] = m.group(1), m.group(2)
    # Class | Dam: "Mounted 2d10 E" with Dam empty (DW GM Kit p34 Astartes Chainfist; melee table has no Range)
    if "Class" in cells and "Dam" in cells and not cells["Dam"]:
        m = re.match(r"^((?:Melee|Thrown|Pistol|Basic|Heavy|Mounted)[†‡*]*)\s+(\d*d\d+(?:\s*[+–-]\s*\d+)?\s*[IREX][†‡*]*)$",
                     cells["Class"])
        if m:
            cells["Class"], cells["Dam"] = m.group(1), m.group(2)
    # a Dam-shaped value sitting in RoF while Dam is empty, and Class|Range|RoF glued in Class
    # ("Thrown SB×3m S/–/–" + "" + "1d10+3 E" + "", DH1 Inquisitor's Handbook p254 grenades): shift Dam first
    if ("RoF" in cells and "Dam" in cells and not cells["Dam"] and "Range" in cells and not cells["Range"]
            and DAM_RE.match(cells["RoF"]) and re.search(r"\S+/\S*/\S*$", cells.get("Class", ""))):
        cells["Dam"], cells["RoF"] = cells["RoF"], ""
    # Class | Range: "Thrown SBx3", "Vehicle 3,500m", "Melee/Thrown 5m" with Range empty
    if "Class" in cells and "Range" in cells and not cells["Range"]:
        m = re.match(rf"^({CLS})\s+({RNG})$", cells["Class"])
        if m:
            cells["Class"], cells["Range"] = m.group(1), m.group(2)
        # "Vehicle 3000m S/–/–" with Range and RoF empty
        m = re.match(rf"^({CLS})\s+({RNG})\s+(\S+/\S*/\S*)$", cells["Class"].strip())
        if m and "RoF" in cells and not cells["RoF"]:
            cells["Class"], cells["Range"], cells["RoF"] = m.group(1), m.group(2), m.group(3)
    # Clip | Rld: "N/A N/A" / "30 2 Full" with Rld empty
    if "Clip" in cells and "Rld" in cells and not cells["Rld"]:
        m = re.match(r"^(N/A|\d+|—|–)\s+(N/A|\d*\s*Full|Half|Free|—|–)$", cells["Clip"])
        if m:
            cells["Clip"], cells["Rld"] = m.group(1), m.group(2)
    # Dam | Pen: "5d10+10 E 10" with Pen empty
    if "Dam" in cells and "Pen" in cells and not cells["Pen"]:
        m = re.match(r"^(.*\b[IREX])\s+(\d+)$", cells["Dam"])
        if m:
            cells["Dam"], cells["Pen"] = m.group(1), m.group(2)
    # Pen | Clip: "Special 2" with Clip empty (RT Soul Reaver p111 Liquifier Gun: Pen "Special", Clip "2" set close)
    if "Pen" in cells and "Clip" in cells and not cells["Clip"]:
        m = re.match(r"^(Special|\d+|—|–)\s+(\d+|N/A|—|–)$", cells["Pen"])
        if m:
            cells["Pen"], cells["Clip"] = m.group(1), m.group(2)
    # Dam | Pen: "Special Special" / "1d10+5 Special" with Pen empty (RT Lure of the Expanse p133 Eldar Weapons)
    if "Dam" in cells and "Pen" in cells and not cells["Pen"]:
        m = re.match(r"^(Special|\d*d\d+(?:\s*[+–-]\s*\d+)?(?:\s*[IREX])?)\s+(Special)$", cells["Dam"])
        if m:
            cells["Dam"], cells["Pen"] = m.group(1), m.group(2)
    # Wt | Cost: "2.5kg 30" / ".75kg 1,500" with Cost empty (DH1 Book of Judgement: the folio-less cost sits on
    # the weight's baseline closer than the column gap)
    # Special | Wt | Cost shifted one column left: Special "— 1.7kg 100", Wt and Cost empty (DH1 Inquisitor's
    # Handbook p122/p253: the "1.7kg 100" cell starts 4pt left of the Wt header, so it filed under Special)
    if all(c in cells for c in ("Special", "Wt", "Cost")) and not cells["Wt"] and not cells["Cost"]:
        m = re.match(r"^(.*?)\s*([\d.]*\d\s*kg)\s+([\d,]+)$", cells["Special"])
        if m:
            cells["Special"], cells["Wt"], cells["Cost"] = m.group(1), m.group(2), m.group(3)
    if "Wt" in cells and "Cost" in cells and not cells["Cost"]:
        m = re.match(r"^([\d.]*\d\s*kg)\s+([\d,]+|—|–|-)$", cells["Wt"])
        if m:
            cells["Wt"], cells["Cost"] = m.group(1), m.group(2)
    # Wt | Cost | Availability: "10kg 2,000 Very Rare" with both empty (DH1 Inquisitor's Handbook p122 Nomad)
    if all(c in cells for c in ("Wt", "Cost", "Availability")) and not cells["Cost"] and not cells["Availability"]:
        m = re.match(r"^([\d.]*\d\s*kg)\s+([\d,]+)\s+(" + AVAIL_RE.pattern + r")$", cells["Wt"])
        if m:
            cells["Wt"], cells["Cost"], cells["Availability"] = m.group(1), m.group(2), m.group(3)
    # Wt | Availability: "14 kg Extremely Rare" with Availability empty
    if "Wt" in cells and "Availability" in cells and not cells["Availability"]:
        m = re.match(r"^([\d.]+\s*(?:kg)?|—|Varies)\s+([A-Z].+)$", cells["Wt"])
        if m:
            cells["Wt"], cells["Availability"] = m.group(1), m.group(2)
    # Pen | Clip | Rld glued in Pen with Clip and Rld empty: "0 20(×3) Full (each)" (DH1 Inquisitor's Handbook p122
    # / p253 Spectre)
    if all(c in cells for c in ("Pen", "Clip", "Rld")) and not cells["Clip"] and not cells["Rld"]:
        m = re.match(r"^(\d+|—|–)\s+(\d+\s*\(×\d+\)|\d+|N/A)\s+((?:\d\s*)?(?:Full|Half)(?:\s*\(each\))?)$", cells["Pen"])
        if m:
            cells["Pen"], cells["Clip"], cells["Rld"] = m.group(1), m.group(2), m.group(3)
    # Clip | Rld glued in Clip: "200† 2 Full†" with Rld empty (DW Emperor Protects p121); and Clip "24 2Full" with
    # Rld holding the next cells "Scatter, Unreliable 7kg" (DH1 Inquisitor's Handbook p162 Shotcannon)
    if "Clip" in cells and "Rld" in cells:
        m = re.match(r"^(\d+[†‡*]*)\s+(\d\s*Full[†‡*]*|Full[†‡*]*|Half)$", cells["Clip"])
        if m:
            rest = cells["Rld"]
            cells["Clip"], cells["Rld"] = m.group(1), re.sub(r"^(\d)\s*Full", r"\1 Full", m.group(2))
            if rest and "Special" in cells and not cells["Special"]:
                mw = re.match(r"^(.*?)\s*([\d.]+\s*kg)$", rest)
                if mw and "Wt" in cells and not cells["Wt"]:
                    cells["Special"], cells["Wt"] = mw.group(1), mw.group(2)
                else:
                    cells["Special"] = rest
    # Pen | Special: "0 Primitive, Snare," + "Unwieldy" (DH1 Inquisitor's Handbook p164 Man-Catcher: the wrapped
    # quality list started in Pen)
    if "Pen" in cells and "Special" in cells:
        m = re.match(r"^(\d+|—|–)\s+([A-Z][A-Za-z ]+,.*)$", cells["Pen"])
        if m:
            cells["Pen"] = m.group(1)
            cells["Special"] = (m.group(2) + " " + cells["Special"]).strip()
    # Rld | Wt / Rld | Special: "Special 0.1 kg" (DH1 Ascension p138 Digi-las), "Special Reliable" (DH1 Daemon
    # Hunter p68 Digital Laser), "Rld 5 Full" (Ascension p138 Ryza Plasma Gun: the header word "Rld" printed
    # again inside the wrapped row)
    if "Rld" in cells:
        cells["Rld"] = re.sub(r"^Rld\s+(?=\d)", "", cells["Rld"])
        m = re.match(r"^(Special|N/A|\d*\s*Full|Half|—|–)\s+([\d.]+\s*kg)$", cells["Rld"])
        if m and "Wt" in cells and not cells["Wt"]:
            cells["Rld"], cells["Wt"] = m.group(1), m.group(2)
        m = re.match(r"^(Special|N/A)\s+([A-Z][A-Za-z ,()\d]+)$", cells["Rld"])
        if m and "Special" in cells and not cells["Special"]:
            cells["Rld"], cells["Special"] = m.group(1), m.group(2)
    # Wt | Special: "0.1 kg Blast (3)" / "6.5 kg Reliable, Sanctified" with Special empty (DH1 Ascension p138:
    # Wt precedes Special in that table)
    if "Wt" in cells and "Special" in cells and not cells["Special"]:
        m = re.match(r"^([\d.]+\s*kg|—)\s+([A-Z].*)$", cells["Wt"])
        if m:
            cells["Wt"], cells["Special"] = m.group(1), m.group(2)
    # Class | Range: "Exotic 10m" with Range empty (DH1 Inquisitor's Handbook p96 Fedrid Razor Disk)
    if "Class" in cells and "Range" in cells and not cells["Range"]:
        m = re.match(r"^(Exotic|Melee|Thrown|Pistol|Basic|Heavy|Mounted)\s+(\d[\d,.]*\s*m|SB\s*[x×]\s*\d+m?)$", cells["Class"])
        if m:
            cells["Class"], cells["Range"] = m.group(1), m.group(2)
    # Range | RoF | Dam | Pen spilled leftwards into Range (DH1 Inquisitor's Handbook: "100m S/2/– 1d10+3 E" +
    # "" + "", or "120m –/–/10" + "3d10+5 I" + ""): the Range cell holds a two-slash RoF token, which a real Range
    # never does. Re-split the concatenated cells by value shape; only applied when the whole run parses.
    if all(c in cells for c in ("Range", "RoF", "Dam", "Pen")) and re.search(r"\s\S+/\S*/\S*", cells["Range"]):
        parts = [cells[c] for c in ("Range", "RoF", "Dam", "Pen") if cells[c]]
        m = re.match(r"^(\S+)\s+(\S+/\S*/\S*)\s*(\d*d\d+(?:\s*[+–-]\s*\d+)?\s*[IREX])?\s*(\d+|—|–)?$",
                     " ".join(parts))
        if m and ROF_RE.match(m.group(2)) and (m.group(3) or not m.group(4)):
            cells["Range"], cells["RoF"] = m.group(1), m.group(2)
            cells["Dam"], cells["Pen"] = m.group(3) or "", m.group(4) or ""
    # RoF | Dam | Pen: "— 3d10+10 X 10" in RoF with Dam empty (missile rows with no RoF)
    if "RoF" in cells and "Dam" in cells and not cells["Dam"]:
        m = re.match(r"^(—|–|-)\s+(\d*d\d+(?:\s*[+–-]\s*\d+)?\s*[IREX])(?:\s+(\d+|—|–))?$", cells["RoF"])
        if m and (m.group(3) is None or ("Pen" in cells and not cells["Pen"])):
            cells["RoF"], cells["Dam"] = m.group(1), m.group(2)
            if m.group(3):
                cells["Pen"] = m.group(3)
    # Range | Dam: "— 1d10+1 R" or "SB×3 2d10+4 X" with Dam empty
    if "Range" in cells and "Dam" in cells and not cells["Dam"]:
        m = re.match(r"^(\S+)\s+(\d*d\d+.*)$", cells["Range"])
        if m:
            cells["Range"], cells["Dam"] = m.group(1), m.group(2)
    # Pen | Special: "0 Primitive, Unbalanced" with Special empty
    if "Pen" in cells and "Special" in cells and not cells["Special"]:
        m = re.match(r"^(\d+|—|–|\*)\s+(.+)$", cells["Pen"])
        if m:
            cells["Pen"], cells["Special"] = m.group(1), m.group(2)
    # RoF | Dam: "S/–/– 1" + "d10+4 E"  ->  "S/–/–" + "1d10+4 E"
    if "RoF" in cells and "Dam" in cells:
        rof, dam = cells["RoF"], cells["Dam"]
        # "Special† 1d10 R" (DW Mark of the Xenos p35 Spine Fist), "S/3//– 1d10+3 I" (DH1 Inquisitor's Handbook
        # p254 Stub Automatic, doubled slash as printed) with Dam empty
        m = re.match(r"^(Special[†‡*]*|S/\d*/+[–\-\d]*)\s+(\d*d\d+.*)$", rof)
        if m and not dam:
            cells["RoF"], cells["Dam"] = m.group(1), m.group(2)
            rof, dam = cells["RoF"], cells["Dam"]
        m = re.match(r"^(\S+/\S*/\S*)\s+(.+)$", rof)
        if m and ROF_RE.match(m.group(1)):
            cells["RoF"], cells["Dam"] = m.group(1), (m.group(2) + dam).strip()
        elif re.match(r"^\d*d\d", dam) is None and re.match(r"^\S+/\S*/\S*\d$", rof):
            # "S/–/–1" + "d10" (no space glyph)
            cells["RoF"], cells["Dam"] = rof[:-1], rof[-1] + dam
        # RoF | Dam | Pen all in one cell ("S/3/– 1d10+4 E 1", RT Hostile Acquisitions / Tau Character Guide):
        # the Dam | Pen split above ran before Dam was filled, so repeat it here
        if "Pen" in cells and not cells["Pen"]:
            m = re.match(r"^(\d*d\d+\S*\s+[IREX])\s+(\d+)(?:\s+(.+))?$", cells["Dam"])
            if m and not m.group(3):
                cells["Dam"], cells["Pen"] = m.group(1), m.group(2)
    # Dam | Pen: "1d10+" + "2 I 0" -> "1d10+2 I" + "0"
    if "Dam" in cells and "Pen" in cells:
        m = re.match(r"^(\d+)?\s*([IREX])?\s*(\S+)?$", cells["Pen"])
        # only a dice expression cut after its sign ("1d10+"); a bare dash Dam ("–") next to Pen "0" is two cells
        if re.search(r"\dd\d+\s*[+–-]$", cells["Dam"]) and m and m.group(1):
            cells["Dam"] += m.group(1) + (" " + m.group(2) if m.group(2) else "")
            cells["Pen"] = m.group(3) or ""
        m2 = re.match(r"^([IREX])\s+(\S+)$", cells["Pen"])
        if m2 and not re.search(r"[IREX]$", cells["Dam"]):
            cells["Dam"] += " " + m2.group(1)
            cells["Pen"] = m2.group(2)
    # Rld | Special: "2Full Prim" + "itive, Unreliable"
    if "Rld" in cells and "Special" in cells:
        m = re.match(r"^(\d*\s?Full(?:\s*\(each\))?[†‡*]*|Half|Free|—|–|-)\s*(\S.*)?$", cells["Rld"])
        if m and m.group(2):
            cells["Rld"] = m.group(1)
            cells["Special"] = (m.group(2) + cells["Special"]).strip()
        cells["Rld"] = re.sub(r"^(\d)\s*Full$", r"\1 Full", cells["Rld"])
    # Special | Wt: "Primitive, Unreliable 4" + "kg"   or   "Accurate, To" + "xic 1.5 kg"
    if "Special" in cells and "Wt" in cells:
        m = re.match(r"^(.*?)(\s*[\d.]+\s*kg)$", cells["Wt"])
        if m and m.group(1) and not m.group(1)[0].isdigit():
            cells["Special"] = (cells["Special"] + m.group(1)).strip()
            cells["Wt"] = m.group(2).strip()
        m = re.match(r"^(.*\D)\s+([\d.]+\s*kg)$", cells["Special"])
        if m and not cells["Wt"]:   # "Power Field, Sanctified, Unbalanced 1kg" with Wt empty
            cells["Special"], cells["Wt"] = m.group(1), m.group(2)
        m = re.match(r"^(.*\D)\s+([\d.]+)$", cells["Special"])
        if m and cells["Wt"] in ("kg", ""):
            cells["Special"], cells["Wt"] = m.group(1), (m.group(2) + " " + cells["Wt"]).strip()
    # page folio on the same baseline as the last row: "Rare 131"
    for c in ("Availability", "Renown", "Req"):
        if c in cells:
            cells[c] = re.sub(r"(?<=[A-Za-z])\s+\d{1,3}$", "", cells[c])
    # Cost | Availability: "1,20" + "0 Rare"
    if "Cost" in cells and "Availability" in cells:
        # "9000 Unique" / "3500 Very Rare" in Cost with Availability empty (DH1 Daemon Hunter p68)
        m = re.match(r"^([\d,]+|—|–)\s+(" + AVAIL_RE.pattern + r")$", cells["Cost"])
        if m and not cells["Availability"]:
            cells["Cost"], cells["Availability"] = m.group(1), m.group(2)
        m = re.match(r"^(\d+)\s+(.+)$", cells["Availability"])
        if m and re.match(r"^[\d,]+$", cells["Cost"]):
            cells["Cost"] += m.group(1)
            cells["Availability"] = m.group(2)
    # armour AP | Wt: "+1AP 2kg" with Wt empty; Name | Locations: "Khornate Crest Head" with Locations empty
    if "Wt" in cells and not cells["Wt"]:
        # Name | Wt: "Red-Dot Laser Sight +0.5 kg" (DH1 core p142 weapon upgrades)
        m = re.match(r"^(.*[A-Za-z)])\s+([+×]?[\d./]+\s*kg)$", cells["Name"])
        if m:
            cells["Name"], cells["Wt"] = m.group(1), m.group(2)
    if "AP" in cells and "Wt" in cells and not cells["Wt"]:
        m = re.match(r"^(\S+)\s+([\d.]+\s*kg)$", cells["AP"])
        if m:
            cells["AP"], cells["Wt"] = m.group(1), m.group(2)
    loc = next((c for c in ("Locations", "Covered") if c in cells), None)
    if loc and not cells[loc] and "AP" in cells:
        m = re.match(r"^(.*\S)\s+(Head|Body|Arms|Legs|All)$", cells["Name"])
        if m:
            cells["Name"], cells[loc] = m.group(1), m.group(2)
    return cells


def row_is_valid(cells, kind):
    """Reject footer/prose rows that leak into a table's x-range."""
    if not cells.get("Name") or re.search(r"chapter [ivx]+:", " ".join(cells.values()), re.I):
        return False
    # a repeated header line read as a row (DH1 Lathe Worlds p66 "Name" / "Core-Gel —" / ...)
    if cells["Name"].strip().lower() in ("name", "type", "item"):
        return False
    # a "row" whose Name is a long run of prose is a prose line that spilled across several columns (DW Emperor's
    # Chosen p58 "tro-telepathic communication, stated that ..."): no item name is that long
    if len(cells["Name"].split()) >= 20:
        return False
    # a gear "row" whose Wt cell is several lowercase words and no number is prose ("the Battle-Brother", DW
    # Emperor's Chosen p58)
    if kind == "gear" and re.fullmatch(r"[A-Za-z’'-]+(\s+[A-Za-z’'-]+)+", cells.get("Wt", "")) and \
            cells["Name"][:1].islower():
        return False
    if kind.startswith("weapon"):
        return bool(cells.get("Class") or cells.get("Dam"))
    if kind == "armour":
        return bool(cells.get("AP"))
    return True


def is_continuation(cells, cols):
    """A row with text only in trailing descriptive columns continues the previous row."""
    filled = [c for _, c in cols if cells.get(c)]
    return bool(filled) and set(filled) <= {"Special", "Name", "Locations", "Availability"} and not (
        filled == ["Name"])


@dataclass
class ActiveTable:
    cols: list            # [(x0, column_name)]
    table: dict
    right: float
    last_y: float | None = None
    section: str | None = None
    raw: list = field(default_factory=list)   # [(y, {col: text}, is_bold)] one entry per visual baseline
    left_cut: float | None = None              # x below which text belongs to the other column's prose


def anchor_column(header):
    for c in ("Class", "AP", "Protection", "Locations", "Wt", "Availability", "Cost"):
        if c in header:
            return c
    return header[1]


def close_table(a: ActiveTable):
    """Turn per-baseline fragments into logical rows.

    FFG vertically centres a row's data against wrapped cells (two-line names, "Extremely / Rare"),
    so fragments of one row sit on baselines above and below its data line. Each row is anchored on
    its anchor-column cell (Class for weapons, AP for armour); every other fragment joins the nearest
    anchor. Name-only lines far from any anchor are section titles ("Las Weapons").
    """
    t = a.table
    used_ys: set[float] = set()
    # A baseline is a row's data line when it fills several columns. Keying on one column (e.g. Class)
    # fails when that cell spills into Name ("M34 Autocannon Heavy"), merging two weapons into one row.
    need = 2 if len(t["header"]) <= 4 else 3
    if len(t["header"]) == 2:   # Name | Availability gear lists (OW Hammer of the Emperor p124, p127): one value
        need = 1
    def substantive(v):
        return bool(v) and not re.fullmatch(r"[†‡*\s]+", v)
    def n_values(cells):
        # an AP cell that swallowed the Wt cell ("+1AP 2kg", BC Tome of Blood p44) holds two values
        n = sum(1 + bool(re.fullmatch(r"\S+\s+[\d.]+\s*kg", cells.get(c) or "")) for c in t["header"][1:]
                if substantive(cells.get(c)))
        # a Wt glued to the Name cell ("Rendering Apothecarium 20 kg" + "" + "Extremely Rare", BC core p187
        # Tools) is a value too, else the row joins the row above; repair() splits it off later
        if "Wt" in t["header"] and not cells.get("Wt") and \
                re.search(r"[A-Za-z)]\s+[+×]?[\d./]+\s*kg$", cells.get("Name") or ""):
            n += 1
        return n
    anchors = [y for y, cells, *_ in a.raw if n_values(cells) >= need]
    # two anchors closer than half a line are one visual row (baseline jitter) — keep the fuller one
    dedup = []
    for y in anchors:
        if dedup and y - dedup[-1] < 4:
            continue
        dedup.append(y)
    anchors = dedup
    # a row printed as one full data line with wrapped fragments just above and below it, close enough to be
    # one visual row: "Xenarch" + "1d10+3" + "Inaccurate," + "10" / data line / "Death-Arc" + "E" + "Shocking" +
    # "kg" (DH1 Radical's Handbook p202), "50–" / "Mole Mortar ... 50kg" / "200m" (OW core p185). The fragment
    # lines fill enough columns to look like rows of their own, which split one weapon into three (two of them
    # nameless and dropped). A line within 7.5pt of a much fuller line is a wrap of it, not a row.
    nv = {y: n_values(cells) for y, cells, *_ in a.raw}
    anchors = [y for y in anchors
               if not any(0 < abs(y - o) <= 7.5 and nv.get(o, 0) >= nv.get(y, 0) + 3 for o in anchors)]
    # a row whose data is split over two close baselines, neither full enough alone (RT Into the Storm p131: "Heavy
    # Power" + "150" + "Extremely" on one line, "All" + "9" 6pt below, so Heavy Power Armour merged into its
    # neighbours as "Flexsteel Heavy Power" / "Armour Thermal" AP "9 3"). Two lines <= 7pt apart, filling disjoint
    # stat columns that together reach `need`, both >10pt from every anchor, make one anchor (the fuller line).
    spare = [(y, cells) for y, cells, *_ in a.raw if all(abs(y - ay) > 10 for ay in anchors)] if anchors else []
    extra = []
    for (y1, c1), (y2, c2) in zip(spare, spare[1:]):
        if not 0 < y2 - y1 <= 7 or any(abs(y1 - e) < 8 for e in extra):
            continue
        f1 = {c for c in t["header"][1:] if substantive(c1.get(c))}
        f2 = {c for c in t["header"][1:] if substantive(c2.get(c))}
        if f1 and f2 and not f1 & f2 and len(f1 | f2) >= need:
            extra.append(y1 if len(f1) > len(f2) else y2)
    if extra:
        anchors = sorted(anchors + extra)
    if not anchors:
        return
    pitches = sorted(b - a_ for a_, b in zip(anchors, anchors[1:]) if b - a_ > 1)
    rows = {y: {"cells": {c: [] for c in t["header"]}, "section": None, "y": round(y, 1)} for y in anchors}
    section = a.section
    sec_at = []   # (y, title)
    # section titles set in larger type than the data rows ("Flame Weapons" 12pt over 10pt rows, DH2 Enemies Within)
    # are titles even when they sit closer than 0.8 pitch to the first row
    data_sizes = sorted(sz for y, _, _, sz in a.raw if y in rows and sz)
    data_size = data_sizes[len(data_sizes) // 2] if data_sizes else None
    # body prose in larger type than the table rows means the table has ended even when the prose sits inside the
    # table's x-range with no big vertical gap (BC Tome of Blood p80: Kroot weapons table, then the Krootox entry
    # and its stat block). Cut at the first such line that reads as a sentence (several words in one cell).
    if data_size:
        cut = next((y for y, cells, _, sz in a.raw if y not in rows and sz and sz >= 1.05 * data_size
                    and any(len(v.split()) >= 6 for c, v in cells.items() if c != "Special")), None)
        if cut is not None and any(ay < cut for ay in anchors):
            a.raw = [r_ for r_ in a.raw if r_[0] < cut]
            anchors = [ay for ay in anchors if ay < cut]
            for ay in list(rows):
                if ay >= cut:
                    del rows[ay]
    # a one-row table has no pitch to measure; a wrapped name line sits one line (~1.2 x type size) from the data
    # line, so a 12pt default turned 9pt name lines 10.8pt away into section titles (OW Hammer of the Emperor
    # "Hesh-pattern" / "M38 MkII Bolt" / "Pistol"). Use a typical two-line row pitch instead.
    pitch = pitches[len(pitches) // 2] if pitches else max(12.0, 2.4 * (data_size or 5.0))
    for y, cells, bold, size in a.raw:
        if data_size and size and size >= 1.12 * data_size:
            bold = True
        filled = [c for c in t["header"] if cells.get(c)]
        nearest = min(anchors, key=lambda ay: abs(ay - y))
        if y not in rows and filled == ["Name"] and (bold or abs(nearest - y) > 0.8 * pitch):
            nm = cells["Name"]
            if len(nm) <= 40 and nm[:1].isupper() and not nm.lower().startswith(("table ", "name")):
                if sec_at and y - sec_at[-1][0] < 0.8 * pitch and not any(sec_at[-1][0] < ay < y for ay in anchors):
                    sec_at[-1] = (y, sec_at[-1][1] + " " + nm)     # two-line title: "Carapace" / "Armour"
                else:
                    sec_at.append((y, nm))
            continue
        if abs(nearest - y) > 1.6 * pitch:
            continue   # stray text inside the table's x-range (prose/caption)
        # a sentence-length line with text only in Name is body prose running alongside / under the table in the
        # same x-range and type size (DW Emperor's Chosen p58: the Breacher's Bane text joined the Borro's Final
        # Sacrifice row). Real wrapped names are a few words per line.
        # The prose line can spill past the Name column into Wt/Req, so count words over the whole line.
        if y not in rows and cells.get("Name") and sum(len(cells[c].split()) for c in filled) >= 9:
            continue
        # a long line that starts in a short stat column is prose beside the table, not a wrap: no Pen, Dam, Clip
        # or Rld value runs to six words ("this incident, but years later was returned by an unnamed" in Pen, DW
        # Emperor's Chosen p42; "A Furioso Dreadnought may only purchase new Skills and" in Dam, DW First
        # Founding p43)
        if y not in rows and len(filled) == 1 and filled[0] in ("Class", "Range", "RoF", "Dam", "Pen", "Clip", "Rld",
                                                                "AP", "Wt", "Cost") \
                and len(cells[filled[0]].split()) >= 6:
            continue
        # a sentence on a line of its own in a stat column is prose from a sidebar running beside the table
        # ("Early Warning Override: Once per Encounter, the Explorer" / "may make an Overwatch Action as a
        # Reaction.", RT Twilight Crusade p78 beside the XV88 table), not a wrapped cell
        if y not in rows and len(filled) == 1 and filled != ["Name"] and len(cells[filled[0]].split()) >= 5 and (
                re.match(r"^(?:[A-Z][\w'’-]*\s){0,3}[A-Z][\w'’-]*:\s+[A-Z]", cells[filled[0]])
                or re.fullmatch(r"[a-z][^()]*\.", cells[filled[0]])):
            continue
        # a Name-only line more than ~2.5 type lines from every data line is not a wrapped name (FFG centres
        # wrapped names on the data line, so even a four-line name sits within 1.5 lines). Prose rows that spill
        # into stat columns can inflate the measured pitch enough to let body text join the last real row.
        if y not in rows and filled == ["Name"] and data_size and abs(nearest - y) > 3.0 * data_size:
            continue
        # a larger-type line outside the Name column is a prose heading from the next column that falls in the
        # table's x-range ("Iron-Eater Grenade" under OW Hammer of the Emperor p116 landed in Pen; small caps put
        # its median glyph at ~1.12x the 10pt body). Symbol-only fragments (raised footnote marks) are cell content.
        if data_size and size and size >= 1.1 * data_size and filled != ["Name"] and \
                not all(re.fullmatch(r"[†‡*\s]+", cells[c]) for c in filled):
            continue
        for c in filled:
            # a symbol-only fragment (†) fills the closest anchor that is missing that column
            if re.fullmatch(r"[†‡*\s]+", cells[c]):
                # symbols sit 2-3pt ABOVE the data line they belong to; prefer the anchor just below
                below = [ay for ay in anchors if 0 <= ay - y <= 6]
                target = min(below) if below else nearest
                rows[target]["cells"][c].append((y, cells[c]))
            else:
                target = nearest
                # a line finishing an "or" in the row above ("Melee or" / "Thrown", DH1 Inquisitor's Handbook
                # p100 Moon Blade) belongs to that row even when the next row's data line is as close
                above = [ay for ay in anchors if ay < y]
                if above and target > y:
                    pr = rows[max(above)]["cells"]
                    if any(pr.get(col) and re.search(r"\bor$", sorted(pr[col])[-1][1]) for col in {c, "Name"}):
                        target = max(above)
                rows[target]["cells"][c].append((y, cells[c]))
    for ay in anchors:
        section = max(((sy, tt) for sy, tt in sec_at if sy < ay), default=(None, a.section))[1]
        r = rows[ay]
        r["section"] = section
        row_ys = {ay} | {y for parts in r["cells"].values() for y, _ in parts}
        merged = {}
        for c, parts in r["cells"].items():
            text = ""
            # footnote marks print raised (above the baseline) so they sort first; they belong at the end
            marks = "".join(f for _, f in parts if re.fullmatch(r"[†‡*]+", f))
            for _, frag in sorted(p_ for p_ in parts if not re.fullmatch(r"[†‡*]+", p_[1])):
                if text.endswith(("-", "–")) and frag[:1].islower():
                    text = text[:-1] + frag
                elif text.endswith("-") and frag[:1].isupper() and not text.endswith(" -"):
                    text += frag     # wrapped compound keeps its hyphen: "Lathe-" / "Laspistol" (OW Shield of Humanity)
                elif frag[:1] in ",.;)":
                    text += frag
                else:
                    text = (text + " " + frag).strip()
            text = " ".join(text.split())
            if marks:
                # "† , Inaccurate" -> "†, Inaccurate" ; "2d10 E" + "†††" -> "2d10†††E"? keep simple: append
                text = (marks + text) if text.startswith(",") else (text + marks if text else marks)
            merged[c] = text
        r["cells"] = repair(merged)
        if t.get("wt_unit_in_header") and re.fullmatch(r"[\d.]+", r["cells"].get("Wt") or ""):
            r["cells"]["Wt"] += " kg"
        if row_is_valid(r["cells"], t["kind"]):
            # an alternate fire mode printed as an unnamed sub-row under its weapon: "As shotgun 15m ..." under
            # Puritan-14 (DH1 Inquisitor's Handbook p122/p254, Spectre likewise). Name it after the parent the way
            # RT core names "Kroot Rifle (Melee)", and inherit the parent's Class; the range may have been read
            # into the name.
            m = re.match(r"^As (?:an? )?([a-z][\w-]*(?: [a-z][\w-]*)?)(?:\s+(\d+\s*m))?$", r["cells"].get("Name", ""))
            if m and t["rows"]:
                parent = t["rows"][-1]["cells"]
                r["cells"]["Name"] = f"{parent['Name'].rstrip('†‡*')} ({m.group(1).title()})"
                if m.group(2) and "Range" in r["cells"] and not r["cells"]["Range"]:
                    r["cells"]["Range"] = m.group(2).replace(" ", "")
                if "Class" in r["cells"] and not r["cells"]["Class"]:
                    r["cells"]["Class"] = parent.get("Class", "")
                r["alt_profile_of"] = parent["Name"]
            issues = []
            if len(re.findall(r"\d*d\d+", r["cells"].get("Dam", ""))) > 1:
                issues.append("two damage values: probably two rows merged")
            if len(re.findall(r"SB\s*[x×]\s*\d+m?|\d+\s*[x×]\s*SB|\d+\s*m\b", r["cells"].get("Range", ""))) > 1 or \
                    len(re.sub(r"\s*\((\d+ on \w+|\w+ \d+|\d+)\)$", "", r["cells"].get("AP", "")).split()) > 1:
                issues.append("two ranges/AP values: probably two rows merged")
            if issues:
                r["issues"] = issues
            t["rows"].append(r)
            used_ys |= row_ys
    # where the table sits on the page, so extract_prose.py can replace the flattened text with it: the column
    # x-range and every baseline that ended up in the table (header, section titles, fragments of kept rows).
    # Stray lines and rejected rows are left out, so their text stays in the prose.
    # a section title only belongs to the table if a kept row follows it (titles after the last row are the
    # next prose headings: "DEMOLITION CHARGE" under the OW Tools table)
    last_row_y = max((r["y"] for r in t["rows"]), default=t["y"])
    used_ys |= {t["y"]} | {sy for sy, _ in sec_at if sy < last_row_y}
    if t.get("section_y") is not None:
        used_ys.add(t.pop("section_y"))
    t["zone"] = {"x0": round(a.cols[0][0] - 8, 1), "x1": round(a.right, 1),
                 "baselines": sorted(round(y, 1) for y in used_ys)}


def extract_page_tables(page, page_no):
    rows = glyph_rows(page)
    tables: list[dict] = []
    active: list[ActiveTable] = []
    width = page.rect.width
    pending_section = None    # DH1/RT/BC/OW put the section title ("Las Weapons") on the row above each header
    pending_y = None
    footnote_mark = None      # a bare footnote mark on its own line under a table; its text is on the next line

    def close_all():
        for a in active:
            close_table(a)

    for y, glyphs in rows:
        words = words_of(glyphs)
        if not words:
            continue
        # a table set in one column with body prose beside it in the other column: once opened from a header
        # suffix (below), ignore everything left of the table's column
        if active and active[0].left_cut is not None:
            glyphs = [g for g in glyphs if g["x0"] >= active[0].left_cut]
            words = [w for w in words if w[0] >= active[0].left_cut]
            if not words:
                continue
        line = " ".join(w[2] for w in words)
        hdr = parse_header(words)
        left_cut = right_cut = None
        if not hdr and words[0][2].lower() in NAME_WORDS and words[0][0] < width * 0.45:
            # the same in the left column: "Name Wt Availability | to the Degrees of Success ..." (BC core p184).
            # Take the longest header prefix that is followed by a column gap; the table ends where the prose starts.
            for k in range(len(words) - 1, 1, -1):
                # one or two leftover words are more columns, not prose ("Name Cost | Type Prerequisites": the
                # skill and talent advance tables)
                if len(words) - k >= 3 and words[k][0] > width * 0.45 and words[k][0] - words[k - 1][1] > 12:
                    hdr = parse_header(words[:k])
                    if hdr:
                        right_cut = words[k][0] - 14   # the header may share its line with an indented one
                        words = words[:k]
                        line = " ".join(w_[2] for w_ in words)
                        break
        if not hdr and not active:
            # header row sharing its baseline with the other column's prose (BC Tome of Blood p44 "Table 2-4:
            # Protective Devices": left column prose ... | Name Locations Covered AP Wt Availability). Accept the
            # suffix that starts at a "Name" word in the right half of the page.
            for k, w in enumerate(words):
                if k and w[2].lower() in NAME_WORDS and w[2][:1].isupper() and w[0] > width * 0.45 and words[k - 1][1] < w[0] - 15:
                    hdr = parse_header(words[k:])
                    if hdr:
                        left_cut = w[0] - 10
                        words = words[k:]
                        line = " ".join(w_[2] for w_ in words)
                        pending_section, pending_y = None, None   # the line above was the other column's prose
                    break
        if hdr:
            # DH1 repeats the header under each section title ("Solid Projectile Weapons" / Name Class ...).
            # While a table is open that title lands in the previous table as a name-only line; move it to the
            # new table as its section.
            if active and active[0].raw:
                ly, lcells, *_ = active[0].raw[-1]
                if [c for c in active[0].table["header"] if lcells.get(c)] == ["Name"] and y - ly < 30:
                    for a in active:
                        if a.raw and a.raw[-1][0] == ly:
                            a.raw.pop()
                    pending_section, pending_y = lcells["Name"], ly
            close_all()
            active = []
            hdr_right = max(w[1] for w in words)
            # a table whose Name column starts in the right half of the page sits in the right column; text
            # left of it on the same baselines is the left column's prose, not the end of the table (OW Hammer
            # of the Emperor p124/p125: "...such modifications do Tracer Rounds Common")
            if left_cut is None and hdr[0][0] > width * 0.45:
                left_cut = hdr[0][0] - 10
            for cols in split_two_up(hdr):
                t = {"page": page_no, "header": [c for _, c in cols], "kind": kind_of(cols), "rows": [],
                     "header_x": [round(x, 1) for x, _ in cols], "y": round(y, 1)}
                # "Kg" as the weight column's header word: the unit is in the header, cells are bare numbers
                # (RT Into the Storm p144-145 Ork weapons); close_table appends " kg"
                if any(w[2].lower() == "kg" for w in words):
                    t["wt_unit_in_header"] = True
                if pending_section and pending_y is not None:
                    t["section_y"] = pending_y
                tables.append(t)
                right = width if hdr_right > width * 0.6 else min(width, hdr_right + 22)
                if cols[-1][1] == "Special" and hdr_right <= width * 0.6:
                    # a trailing Special column wraps far past its header word (OW GM Kit p39: header ends at 285,
                    # "Razor-Sharp, Tearing, Unwieldy" at 361; BC Tome of Decay p74 to 503). Extend to just before
                    # the other column's body text (larger type than the table, below the header), else the page.
                    hsize = max(g["size"] for g in glyphs)
                    other = [g["x0"] for y_, gs in rows if y_ > y for g in gs
                             if g["x0"] > hdr_right + 30 and g["c"].strip() and g["size"] > 1.1 * hsize]
                    right = (min(other) - 4) if other else width
                if right_cut:
                    right = right_cut
                active.append(ActiveTable(cols, t, right, section=pending_section, left_cut=left_cut))
            for k in range(len(active) - 1):   # two-up: each sub-table ends where the next begins
                active[k].right = active[k + 1].cols[0][0] - 4
            # a trailing Special column must stop at a text column that runs beside it: on a landscape
            # reference sheet (DW GM Kit p34) the "Weapon Jams" sidebar and the "Overwatch" column start 150 and
            # 390pt right of Special's header, inside the region up to the next table, and their lines were
            # read as Special text. Special wraps start at the column's own x; a left edge that recurs on 4+
            # lines below the header, well right of the Special header, is another column.
            for a in active:
                if a.cols[-1][1] != "Special":
                    continue
                sx = a.cols[-1][0]
                starts: dict[int, int] = {}
                for y_, gs in rows:
                    if not (y < y_ <= y + 320):
                        continue
                    for cx0, *_ in cells_of(gs):
                        if not (sx + 60 < cx0 < a.right):
                            continue
                        starts[int(cx0)] = starts.get(int(cx0), 0) + 1
                foreign = [x for x in starts if sum(n for x2, n in starts.items() if abs(x2 - x) <= 2) >= 4]
                if foreign:
                    a.right = min(a.right, min(foreign) - 4)
            pending_section, pending_y = None, None
            continue
        if not active:
            pending_section = line if len(line) < 40 and not line.lower().startswith("table ") else None
            pending_y = y if pending_section else None
            continue
        # a footnote is prose that starts with a symbol; a row of bare symbols ("† † †") is cell content
        if footnote_mark is not None:
            # the previous line was a bare mark at the Name column and this line is the footnote's text: FFG sets a
            # table footnote's leading mark raised, on its own baseline (RT core p132 "††" / "Unlike other melee
            # weapons ... Harlequin's Kiss."; RT Into the Storm p118 "†" / "Varies with Launcher used"). Read
            # together they are one footnote; the mark is not part of the row above (it used to be glued onto it:
            # "Ork Choppa††", "Widower†" - checked against the PDF, those names carry no mark).
            mark, footnote_mark = footnote_mark, None
            # only the part of the line inside the table's columns: on a landscape reference sheet the same
            # baseline carries other columns' text (DW GM Kit p34 "† Full Automatic Weapons", "†† Hordes")
            a0 = active[0]
            inside = [w for w in words if a0.cols[0][0] - 8 <= w[0] <= a0.right]
            sub = " ".join(w[2] for w in inside)
            if inside and not FOOTNOTE_RE.match(sub) and inside[0][0] <= a0.cols[0][0] + 12 and len(inside) >= 2:
                for a in active:
                    mine = " ".join(w[2] for w in words if a.cols[0][0] - 8 <= w[0] <= a.right)
                    if a is a0 or (mine and mine == sub):
                        a.table.setdefault("footnotes", []).append(f"{mark} {sub}")
                continue
        if re.fullmatch(r"[†‡*]+", line.strip()) and len(words) == 1 and \
                abs(words[0][0] - active[0].cols[0][0]) <= 8 and active[0].raw:
            footnote_mark = line.strip()
            continue
        # a footnote mark that starts a real row (RT Dark Kin p13 "††Linked Demiklaives† Melee — — 1d10+12 E ...":
        # the name carries the mark) is a row, not a footnote: it fills the table's last column
        starts_row = len(words) >= 6 and len(active[0].cols) >= 3 and \
            any(w[0] >= active[0].cols[-1][0] - 4 for w in words) and \
            any(w[0] >= active[0].cols[1][0] - 4 and w[0] < active[0].cols[2][0] for w in words)
        if FOOTNOTE_RE.match(line) and not re.fullmatch(r"[†‡*\s]+", line) and not starts_row:
            for a in active:
                sub = " ".join(w[2] for w in words if a.cols[0][0] - 8 <= w[0] <= a.right)
                # a page-wide line is cut to each table's span; a table with no footnote text there gets none
                if sub and FOOTNOTE_RE.match(sub) and not re.fullmatch(r"[†‡*\s]+", sub):
                    a.table.setdefault("footnotes", []).append(sub)
            continue
        # left the table: text starting far left of the Name column, or a large vertical gap
        if words[0][0] < active[0].cols[0][0] - 15 or (active[0].last_y is not None and y - active[0].last_y > 40):
            close_all()
            active = []
            pending_section = line if len(line) < 40 else None
            pending_y = y if pending_section else None
            continue
        for a in active:
            sub = [g for g in glyphs if a.cols[0][0] - 8 <= g["x0"] <= a.right]
            if not sub:
                continue
            cells = assign_cells_by_cell(cells_of(sub), a.cols, a.right)
            if any(cells.values()):
                vis = [g for g in sub if g["c"].strip()]
                bold = sum(g["bold"] for g in vis) > 0.6 * len(vis)
                sizes = sorted(g["size"] for g in vis)
                a.raw.append((y, cells, bold, sizes[len(sizes) // 2] if sizes else None))
                a.last_y = y
    close_all()
    return [t for t in tables if t["rows"]]


def parse_pages(spec, n):
    if not spec:
        return range(n)
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out.extend(range(int(a) - 1, int(b or a)))
    return [p for p in out if 0 <= p < n]


def apply_corrections(slug: str, tables: list[dict], corrections: list[dict]) -> list[str]:
    """Apply data/source_corrections.json (printing errors confirmed by the user) to extracted rows. A row's
    printed values are kept under row["corrected"] = {column: printed} so pages can note them. An entry whose
    printed value no longer matches is reported, not applied (the extraction changed; re-check the entry)."""
    problems = []
    for c in (c for c in corrections if c["slug"] == slug):
        hit = False
        for t in tables:
            if t["page"] != c["page"]:
                continue
            for r in t["rows"]:
                if r["cells"].get("Name", "").rstrip("†‡*") != c["name"]:
                    continue
                v = r["cells"].get(c["column"])
                if v == c["printed"]:
                    r["cells"][c["column"]] = c["corrected"]
                    r.setdefault("corrected", {})[c["column"]] = c["printed"]
                    hit = True
                elif v == c["corrected"]:
                    hit = True
        if not hit:
            problems.append(f"{slug} p{c['page']} {c['name']} {c['column']}: printed {c['printed']!r} not found")
    return problems


def printed_zone(page, t: dict) -> dict | None:
    """Where a hand-transcribed table is printed, so extract_prose.py takes its text out of the prose (DH1 Daemon
    Hunter p133: the whole table ended up in the Astartes Psycannon description). A table line is a run of words
    that all occur in the transcription and that has a column gap in it."""
    key = lambda s: re.sub(r"[^a-z0-9]+", "", s.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff").lower())
    vocab = {key(w) for r in t["rows"] for v in [*r["cells"].values(), r.get("section") or ""]
             for w in re.split(r"[\s/]+", v)}
    vocab |= {key(w) for h in [*t["header"], *COLUMN_ALIASES, "Can Upgrade Location(s) Covered"] for w in h.split()}
    known = lambda w: all(key(x) in vocab or not key(x) for x in re.split(r"[\s/]+", w[2]))
    lines = [(y, normalise_smallcaps(words_of(g))) for y, g in glyph_rows(page)]
    hits = []
    for y, words in lines:
        run = []
        for w in [*words, None]:
            if w is not None and known(w):
                run.append(w)
                continue
            if len(run) >= 2 and any(b[0] - a[1] > 8 for a, b in zip(run, run[1:])):
                hits.append((y, run[0][0], run[-1][1]))
            run = []
    # keep the largest block of neighbouring lines: a stray match elsewhere on the page isn't the table
    groups: list[list[tuple]] = []
    for h in hits:
        if groups and h[0] - groups[-1][-1][0] <= 45:
            groups[-1].append(h)
        else:
            groups.append([h])
    hits = max(groups, key=len, default=[])
    if len(hits) < 2:
        return None
    # wrapped cell fragments ("weapon", "Caster Shells") must match in exact case, or the small-caps heading of an
    # item's own description next to the table would go too (BC core p172 "OVERLOADED FRAME")
    printed = {x for r in t["rows"] for v in [*r["cells"].values(), r.get("section") or ""]
               for x in re.split(r"[\s/]+", v)} | {x for h in t["header"] for x in h.split()}
    hit_ys = {h[0] for h in hits}
    exact = lambda w: all(x in printed or not key(x) for x in re.split(r"[\s/]+", w[2]))
    # left and right edge: only from cells that hold (part of) a transcribed value, so words of a prose column next
    # to the table that happen to be in the vocabulary don't widen the zone (BC core p170 "a weapon can | Mono")
    values = [key(v) for r in t["rows"] for v in [*r["cells"].values(), r.get("section") or ""]] + \
             [key(h) for h in t["header"]]
    edges = []
    for y, words in lines:
        if y not in hit_ys:
            continue
        cells = []
        for w in words:
            if cells and w[0] - cells[-1][-1][1] <= 8:
                cells[-1].append(w)
            else:
                cells.append([w])
        for c in cells:
            k = key("".join(w[2] for w in c))
            if (len(k) >= 3 and any(k in v for v in values)) or all(exact(w) for w in c) and len(k) >= 3:
                edges.append((c[0][0], c[-1][1]))
    if not edges:
        return None
    x0, x1 = min(e[0] for e in edges) - 4, max(e[1] for e in edges) + 4
    top, bottom = min(h[0] for h in hits), max(h[0] for h in hits)
    caption = [key(w) for w in t["title"].split()] if t["title"].startswith("Table ") else None
    ys = []
    for y, words in lines:
        inside = [w for w in words if x0 <= w[0] <= x1]
        # most words, not all: the book may misprint one ("Unwieldly"), but a prose line only shares a few
        joined = key("".join(w[2] for w in inside))   # "Recoil Baffl ing": a ligature splits the word
        if inside and (y in hit_ys and (sum(map(known, inside)) >= 0.5 * len(inside) or joined in values) or top - 14 <= y <= bottom + 14 and all(exact(w) for w in inside)
                       or caption and [key(w[2]) for w in inside] == caption):
            ys.append(round(y, 1))
    return {"x0": round(x0, 1), "x1": round(x1, 1), "baselines": ys}


def load_transcribed(folder: Path, slug: str) -> list[dict]:
    """Tables transcribed by hand from pages with no text layer (data/transcribed_tables/SLUG.md), in the same
    shape as extract_page_tables() output plus "title" and "transcribed"."""
    f = folder / f"{slug}.md"
    if not f.exists():
        return []
    tables = []
    for block in re.split(r"^## ", f.read_text(), flags=re.M)[1:]:
        lines = block.split("\n")
        m = re.fullmatch(r"p(\d+) (\S+?)( replaces)? \| (.+)", lines[0].strip())
        if not m:
            raise ValueError(f"{f}: bad table heading {lines[0]!r}")
        t = {"page": int(m.group(1)), "kind": m.group(2), "title": m.group(4), "transcribed": True, "header": [],
             "rows": [], "footnotes": []}
        if m.group(3):
            t["replaces"] = True
        section = None
        for ln in lines[1:]:
            if ln.startswith("†"):
                t["footnotes"].append(ln.strip())
            if not ln.startswith("|") or ln.startswith("|---"):
                continue
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if not t["header"]:
                t["header"] = cells
            elif len(cells) == 1 and len(t["header"]) > 1:       # a table of names only has one column itself
                section = cells[0]
            elif len(cells) != len(t["header"]):
                raise ValueError(f"{f}: p{t['page']}: {len(cells)} cells, expected {len(t['header'])}: {ln}")
            else:
                t["rows"].append({"cells": dict(zip(t["header"], cells)), "section": section})
        tables.append(t)
    return tables


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--collection-dir", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--pages", help="1-based page spec, only with a single --only")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--print", action="store_true", help="print rows to stdout")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    manifest = json.loads(args.manifest.read_text())
    todo = [r for r in manifest if r["include"] and r.get("text_category") == "TEXT"
            and (not args.only or r["slug"] in args.only)]
    total = 0
    corr_path = args.manifest.parent / "source_corrections.json"
    corrections = json.loads(corr_path.read_text()) if corr_path.exists() else []
    for r in sorted(todo, key=lambda r: (r["priority"], r["path"])):
        out = args.output_dir / r["line"] / r["slug"] / "tables" / f"{r['slug']}-tables.json"
        if out.exists() and not args.overwrite and not args.pages:
            continue
        doc = fitz.open(str(args.collection_dir / r["path"]))
        tables = []
        for i in parse_pages(args.pages, doc.page_count):
            tables += extract_page_tables(doc[i], i + 1)
        if not args.pages:
            extra = load_transcribed(args.manifest.parent / "transcribed_tables", r["slug"])
            # "## p141 gear replaces | ...": the page's layout defeats the extractor, so the hand transcription
            # stands in for every extracted table of that kind on that page
            gone = {(t["page"], t["kind"]) for t in extra if t.get("replaces")}
            for t in extra:
                if t.pop("replaces", False):
                    z = printed_zone(doc[t["page"] - 1], t)
                    if z:
                        t["zone"] = z
                    else:
                        print(f"NO PRINTED ZONE: {r['slug']} p{t['page']} {t['title']}", file=sys.stderr)
            tables = [t for t in tables if (t["page"], t["kind"]) not in gone]
            tables = sorted(tables + extra, key=lambda t: t["page"])   # stable: keeps page order
            for msg in apply_corrections(r["slug"], tables, corrections):
                print("CORRECTION NOT APPLIED:", msg, file=sys.stderr)
        n_rows = sum(len(t["rows"]) for t in tables)
        total += n_rows
        if not args.pages:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"source_path": r["path"], "slug": r["slug"], "line": r["line"],
                                       "tables": tables}, indent=1, ensure_ascii=False) + "\n")
        if args.verbose or args.print:
            kinds = {}
            for t in tables:
                kinds[t["kind"]] = kinds.get(t["kind"], 0) + len(t["rows"])
            print(f"{r['slug']:45} {len(tables):3} tables {n_rows:4} rows  {kinds}", flush=True)
        if args.print:
            for t in tables:
                print(f"--- p{t['page']} {t['kind']} {t['header']}")
                for row in t["rows"]:
                    print(f"   [{row['section'] or ''}] " + " | ".join(row["cells"].get(c, "") for c in t["header"]))
                for fn in t.get("footnotes", []):
                    print(f"   footnote: {fn[:120]}")
    print(f"total rows: {total}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
