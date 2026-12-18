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

COLUMN_ALIASES = {
    "name": "Name", "class": "Class", "range": "Range", "rof": "RoF", "dam": "Dam", "damage": "Dam", "dmg": "Dam",
    "pen": "Pen", "clip": "Clip", "rld": "Rld", "reload": "Rld", "special": "Special", "qualities": "Special",
    "wt": "Wt", "wt.": "Wt", "weight": "Wt", "kg": "Wt", "cost": "Cost", "availability": "Availability",
    "avail": "Availability", "avail.": "Availability", "avl.": "Availability", "avl": "Availability",
    "req": "Req", "renown": "Renown", "ap": "AP", "type": "Type", "uses": "Uses", "effect": "Effect",
    "armour type": "Type", "locations": "Locations", "location(s)": "Locations", "covered": "Covered",
}
# multi-word headers, matched before single words
MULTI = [("Location(s) Covered", "Locations"), ("Locations Covered", "Locations"), ("Armour Type", "Type"),
         ("Max Ag", "MaxAg"), ("Protection Rating", "Protection"), ("Craftsmanship", "Craftsmanship")]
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
    seen = {}
    rows: dict[float, list[dict]] = {}
    cell = order = 0
    for b in page.get_text("rawdict", flags=fitz.TEXTFLAGS_TEXT)["blocks"]:
        for l in b.get("lines", []):
            dx, dy = l["dir"]
            if abs(dy) > 0.05 or dx < 0:
                continue
            cell += 1
            for s in l["spans"]:
                for ch in s["chars"]:
                    if ch["c"] == "\t":
                        cell += 1
                        continue
                    x0, y0, x1, y1 = ch["bbox"]
                    k = (ch["c"], round(x0 / DUP_TOL), round(y0 / DUP_TOL))
                    if k in seen:
                        continue
                    seen[k] = 1
                    base = round(ch["origin"][1] * 2) / 2
                    key = next((r for r in rows if abs(r - base) <= 1.2), base)
                    order += 1
                    rows.setdefault(key, []).append({"c": ch["c"], "x0": x0, "x1": x1, "size": s["size"],
                                                     "cell": cell, "order": order,
                                                     "bold": "Bold" in s["font"] or bool(s["flags"] & 16)})
    return [(y, sorted(g, key=lambda c: c["x0"])) for y, g in sorted(rows.items())]


LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}


def clean_cell(text: str) -> str:
    """Expand ligatures and drop the phantom gap FFG fonts leave after them ("Riﬂ e" -> "Rifle")."""
    text = re.sub(r"([ﬁﬂﬀﬃﬄﬅﬆ]) (?=[a-z])", r"\1", text)
    for k, v in LIGATURES.items():
        text = text.replace(k, v)
    return " ".join(text.split())


def cells_of(glyphs):
    """Group a row's glyphs into text cells [(x0, x1, text)] using the PDF's own cell ids."""
    by = {}
    for g in glyphs:
        by.setdefault(g["cell"], []).append(g)
    out = []
    for gs in by.values():
        gs.sort(key=lambda g: g["order"])
        text = clean_cell("".join(g["c"] for g in gs))
        if text:
            out.append((min(g["x0"] for g in gs), max(g["x1"] for g in gs), text))
    out.sort()
    return out


def assign_cells_by_cell(row_cells, cols, right_edge):
    """Map PDF cells to header columns: a cell belongs to the last column whose header starts at or
    before the cell's left edge (+tolerance for numbers centred under a short header)."""
    starts = [x for x, _ in cols]
    cells = {c: "" for _, c in cols}
    last_x1 = {}
    for x0, x1, text in row_cells:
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
        touching = name in last_x1 and abs(x0 - last_x1[name]) < 0.6
        cells[name] = (cells[name] + ("" if touching else " ") + text).strip()
        last_x1[name] = x1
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
        col = COLUMN_ALIASES.get(words[i][2].lower().rstrip(":"))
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
    if names - {"Name"} <= {"Wt", "Availability", "Cost", "Req", "Renown", "Uses", "Effect"} and \
            names & {"Availability", "Wt", "Cost", "Req"}:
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
    if names & {"Class", "Dam", "Pen"}:
        return "weapon-melee"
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
    CLS = r"(?:Melee|Thrown|Pistol|Basic|Heavy|Vehicle|Mounted)(?:\s*[,/]\s*(?:Melee|Thrown))?[†‡*]*"
    RNG = r"(?:SB\s*[x×]\s*\d+|\d+\s*[x×]\s*SB|[\d,.]+\s*k?m|—)"
    if "Class" in cells and not cells["Class"]:
        m = re.match(rf"^(.*?)\s+({CLS})(?:\s+({RNG}))?$", cells["Name"])
        if m:
            cells["Name"], cells["Class"] = m.group(1), m.group(2)
            if m.group(3) and "Range" in cells and not cells["Range"]:
                cells["Range"] = m.group(3)
    # Class | Range: "Thrown SBx3", "Vehicle 3,500m", "Melee/Thrown 5m" with Range empty
    if "Class" in cells and "Range" in cells and not cells["Range"]:
        m = re.match(rf"^({CLS})\s+({RNG})$", cells["Class"])
        if m:
            cells["Class"], cells["Range"] = m.group(1), m.group(2)
    # Dam | Pen: "5d10+10 E 10" with Pen empty
    if "Dam" in cells and "Pen" in cells and not cells["Pen"]:
        m = re.match(r"^(.*\b[IREX])\s+(\d+)$", cells["Dam"])
        if m:
            cells["Dam"], cells["Pen"] = m.group(1), m.group(2)
    # Wt | Availability: "14 kg Extremely Rare" with Availability empty
    if "Wt" in cells and "Availability" in cells and not cells["Availability"]:
        m = re.match(r"^([\d.]+\s*(?:kg)?|—)\s+([A-Z].+)$", cells["Wt"])
        if m:
            cells["Wt"], cells["Availability"] = m.group(1), m.group(2)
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
        m = re.match(r"^(\S+/\S*/\S*)\s+(.+)$", rof)
        if m and ROF_RE.match(m.group(1)):
            cells["RoF"], cells["Dam"] = m.group(1), (m.group(2) + dam).strip()
        elif re.match(r"^\d*d\d", dam) is None and re.match(r"^\S+/\S*/\S*\d$", rof):
            # "S/–/–1" + "d10" (no space glyph)
            cells["RoF"], cells["Dam"] = rof[:-1], rof[-1] + dam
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
        m = re.match(r"^(\d*\s?Full|Half|Free|—|–|-)\s*(\S.*)?$", cells["Rld"])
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
        m = re.match(r"^(\d+)\s+(.+)$", cells["Availability"])
        if m and re.match(r"^[\d,]+$", cells["Cost"]):
            cells["Cost"] += m.group(1)
            cells["Availability"] = m.group(2)
    return cells


def row_is_valid(cells, kind):
    """Reject footer/prose rows that leak into a table's x-range."""
    if not cells.get("Name") or re.search(r"chapter [ivx]+:", " ".join(cells.values()), re.I):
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
    def substantive(v):
        return bool(v) and not re.fullmatch(r"[†‡*\s]+", v)
    anchors = [y for y, cells, *_ in a.raw if sum(1 for c in t["header"][1:] if substantive(cells.get(c))) >= need]
    # two anchors closer than half a line are one visual row (baseline jitter) — keep the fuller one
    dedup = []
    for y in anchors:
        if dedup and y - dedup[-1] < 4:
            continue
        dedup.append(y)
    anchors = dedup
    if not anchors:
        return
    pitches = sorted(b - a_ for a_, b in zip(anchors, anchors[1:]) if b - a_ > 1)
    pitch = pitches[len(pitches) // 2] if pitches else 12.0
    rows = {y: {"cells": {c: [] for c in t["header"]}, "section": None, "y": round(y, 1)} for y in anchors}
    section = a.section
    sec_at = []   # (y, title)
    # section titles set in larger type than the data rows ("Flame Weapons" 12pt over 10pt rows, DH2 Enemies Within)
    # are titles even when they sit closer than 0.8 pitch to the first row
    data_sizes = sorted(sz for y, _, _, sz in a.raw if y in rows and sz)
    data_size = data_sizes[len(data_sizes) // 2] if data_sizes else None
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
        for c in filled:
            # a symbol-only fragment (†) fills the closest anchor that is missing that column
            if re.fullmatch(r"[†‡*\s]+", cells[c]):
                # symbols sit 2-3pt ABOVE the data line they belong to; prefer the anchor just below
                below = [ay for ay in anchors if 0 <= ay - y <= 6]
                target = min(below) if below else nearest
                rows[target]["cells"][c].append((y, cells[c]))
            else:
                rows[nearest]["cells"][c].append((y, cells[c]))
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
        if row_is_valid(r["cells"], t["kind"]):
            issues = []
            if len(re.findall(r"\d*d\d+", r["cells"].get("Dam", ""))) > 1:
                issues.append("two damage values: probably two rows merged")
            if len(re.findall(r"\d+\s*m\b|SB", r["cells"].get("Range", ""))) > 1 or \
                    len(r["cells"].get("AP", "").split()) > 1:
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

    def close_all():
        for a in active:
            close_table(a)

    for y, glyphs in rows:
        words = words_of(glyphs)
        if not words:
            continue
        line = " ".join(w[2] for w in words)
        hdr = parse_header(words)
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
            for cols in split_two_up(hdr):
                t = {"page": page_no, "header": [c for _, c in cols], "kind": kind_of(cols), "rows": [],
                     "header_x": [round(x, 1) for x, _ in cols], "y": round(y, 1)}
                if pending_section and pending_y is not None:
                    t["section_y"] = pending_y
                tables.append(t)
                right = width if hdr_right > width * 0.6 else min(width, hdr_right + 22)
                active.append(ActiveTable(cols, t, right, section=pending_section))
            for k in range(len(active) - 1):   # two-up: each sub-table ends where the next begins
                active[k].right = active[k + 1].cols[0][0] - 4
            pending_section, pending_y = None, None
            continue
        if not active:
            pending_section = line if len(line) < 40 and not line.lower().startswith("table ") else None
            pending_y = y if pending_section else None
            continue
        # a footnote is prose that starts with a symbol; a row of bare symbols ("† † †") is cell content
        if FOOTNOTE_RE.match(line) and not re.fullmatch(r"[†‡*\s]+", line):
            for a in active:
                a.table.setdefault("footnotes", []).append(line)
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
    for r in sorted(todo, key=lambda r: (r["priority"], r["path"])):
        out = args.output_dir / r["line"] / r["slug"] / "tables" / f"{r['slug']}-tables.json"
        if out.exists() and not args.overwrite and not args.pages:
            continue
        doc = fitz.open(str(args.collection_dir / r["path"]))
        tables = []
        for i in parse_pages(args.pages, doc.page_count):
            tables += extract_page_tables(doc[i], i + 1)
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
