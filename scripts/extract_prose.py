#!/usr/bin/env python3
"""extract_prose.py — Text-layer extraction of the 40k RPG PDFs to per-book markdown.

For each included manifest entry this writes raw/<line>/<slug>/<slug>-full.md containing:
  frontmatter (source path, sha256, page count, extractor version)
  <!-- page N --> markers (N = 1-based PDF page index, not the printed folio)
  blocks in reading order, with headings marked by font size

Cleanups, all done at the character level (fitz rawdict), not by regex on finished text:
  - duplicate glyph layers: FFG pages draw text two or three times with small offsets (glow/outline
    effects, text-wrap ghosts). A glyph identical to one already kept within DUP_TOL points
    is dropped. Without this, The Lathe Worlds extracts as "fo fo fo rg rg rg" noise.
  - rotated text (chapter side tabs, vertical captions) is dropped; it is decorative.
  - words are rebuilt from glyph gaps, so small caps ("D AMAGE") and kerned spans join correctly.
  - ligatures (ﬁ ﬂ ﬀ ﬃ ﬄ) are expanded; the stray space FFG's fonts put after them is removed.
  - line-end hyphenation is joined when both halves are lowercase letters (see dehyphenate()).

Reading order: blocks are split into the left column, the right column and full-width blocks;
full-width blocks cut the page into horizontal bands, and each band is read left column, then right.

Idempotent: existing outputs are skipped unless --overwrite. Per-book QA stats go to
raw/<line>/<slug>/<slug>-stats.json.

Usage:
  python scripts/extract_prose.py --manifest data/extraction_manifest.json \
      --collection-dir ../Warhammer_40k --output-dir raw [--only SLUG ...] [--overwrite] [--workers 8] [-v]
"""

import argparse
import concurrent.futures
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import fitz

from pdf_text import page_rawdict

EXTRACTOR_VERSION = "prose-1"
DUP_TOL = 0.5          # points; ghost layers are drawn at the identical position (measured: exact). Real doubled
                       # letters ("ll" in Full) sit ~1.9pt apart, so anything >~1.5 eats genuine text.
SPACE_GAP = 0.18       # fraction of font size; a gap wider than this between glyphs is a space
TAB_GAP = 0.6          # on lines that have real space glyphs, only gaps this wide (table cells) add a space
LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"}
# ... but the space after a word that ends in ff is real ("off the", "staff or"), unless a word ending follows ("eff ects", "off icially")
LIG_SPACE_RE = re.compile(r"(?<!\bMal)(ﬁ|ﬂ|ﬃ|ﬄ|ﬅ|ﬆ|(?<!\b[Oo])(?<!\b(?:[Ss]tu|[Ss]ta|[Ss]ti|[Ss]ni|[Cc]li|[Bb]lu))(?<!\b[Pp]u)(?<!\b[Rr]uno)(?<!\b[Cc]asto)ﬀ|ﬀ(?= ici)) (?=[a-z])")
# Fonts whose ToUnicode maps the ligature glyph to plain "fi"/"fl" still leave the phantom gap after it
# ("fi led", "defl ects"). English words don't end in fi/fl, so join when a lowercase word follows.
# (Deliberately not "ff": "off the", "staff of" are real.)
LIG_PLAIN_SPACE_RE = re.compile(r"\b(?!Malfi )(\w*(?:fi|fl)) (?=[a-z])")
# ... except the planet Malfi ("on Malfi with"); "Malfi an" is still "Malfian"
MALFI_RE = re.compile(r"\b(Mal(?:fi|ﬁ)) (?=ans?\b)")
# Same phantom gap where the font split the ligature itself: "f leet", "eff icient", "Battlef leet".
# Can't be fixed by rule ("Wolf lord" is real), so fix_split_ligatures() joins a pair only when the joined
# word occurs as a whole word elsewhere in the same book.
LIG_SPLIT_RE = re.compile(r"\b(\w*f) ([a-z]+)\b")
NO_JOIN_WORDS = {"or", "and", "to", "nor"}   # "Semi- or Full Auto" is a real suspended hyphen


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class GlyphDeduper:
    """Spatial hash of kept glyphs; is_dup() is true when the same char was already kept nearby."""

    def __init__(self, tol: float):
        self.tol = tol
        self.grid: dict[tuple, list[tuple[float, float]]] = {}

    def is_dup(self, c: str, x: float, y: float) -> bool:
        gx, gy = int(x // self.tol), int(y // self.tol)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for ox, oy in self.grid.get((c, gx + dx, gy + dy), ()):
                    if abs(ox - x) < self.tol and abs(oy - y) < self.tol:
                        return True
        self.grid.setdefault((c, gx, gy), []).append((x, y))
        return False


TIGHT = "\u200b"    # stands for a space glyph that has no width on the page


def resolve_tight_spaces(blocks: list[dict], vocab: dict[str, int]) -> None:
    """Drop a TIGHT mark when the joined word is one the book uses ("horrifi|c") or a piece is a lone letter ("f|idgets");
    otherwise it was a real space ("Lament|will", "void|ships")."""
    def fix(m):
        parts = m[0].split(TIGHT)
        out = parts[0]
        i = 1
        while i < len(parts):
            # longest join first: "Ta|le|nt" is one word although "Ta|le" isn't
            for j in range(len(parts), i, -1):
                ws = [re.search(r"[A-Za-z]+$", out)[0]] + parts[i:j]
                n = vocab.get("".join(ws).lower(), 0)
                lone = any(len(w) == 1 and w not in "aAIO" for w in ws)
                if n and (lone or n >= min(vocab.get(w.lower(), 0) for w in ws)) or lone and j == i + 1:
                    out += "".join(parts[i:j])
                    i = j
                    break
            else:
                out += " " + parts[i]
                i += 1
        return out
    for b in blocks:
        if "lines" in b:
            b["lines"] = [re.sub(rf"[A-Za-z]+(?:{TIGHT}[A-Za-z]+)+", fix, ln).replace(TIGHT, " ") for ln in b["lines"]]


def line_text(chars: list[dict]) -> str:
    """Rebuild a line's text from glyphs.

    If the line carries explicit space glyphs, those are trusted and geometry only adds a space at
    large gaps (tab stops / table cells) — tracked or letter-spaced text (Rites of Battle) otherwise
    comes out as "C ha pt er". Lines with no space glyphs at all fall back to gap detection.
    """
    has_spaces = any(ch["c"] == " " for ch in chars)
    out, last = [], None
    for i, ch in enumerate(chars):
        c = ch["c"]
        x0, x1 = ch["bbox"][0], ch["bbox"][2]
        # a space glyph with no room for it ("horrifi c", "f inely"): the next letter touches the previous one. Tightly
        # set text has real spaces like that too, so it is only marked here; resolve_tight_spaces() decides.
        if c == " " and last is not None and i + 1 < len(chars) and chars[i + 1]["c"].isalpha() and out[-1].isalpha() \
                and -1.0 < chars[i + 1]["bbox"][0] - last < 0.06 * ch["size"]:
            out.append(TIGHT)
            continue
        if last is not None and c != " " and out and out[-1] != " ":
            gap = x0 - last
            if gap > (TAB_GAP if has_spaces else SPACE_GAP) * ch["size"]:
                out.append(" ")
        if c == " " and (not out or out[-1] == " "):
            continue
        out.append(c)
        last = x1
    return "".join(out).strip()


def leading_run(glyphs: list[dict]) -> dict | None:
    """The run of glyphs at the start of a line set in a different font from the rest of the line.

    FFG run-in item headings ("Choke Designed primarily for...", DH2 small caps; "BlINd Blind grenades...",
    RT/OW/BC display face) share a line and a text frame with their body text, so block structure can't
    separate them. Returns {"text", "font", "max_size"} or None. The caller decides whether it is a heading.
    """
    vis = [g for g in glyphs if g["c"].strip()]
    if len(vis) < 4:
        return None
    count: dict[str, int] = {}
    for g in vis:
        count[g["font"]] = count.get(g["font"], 0) + 1
    dominant = max(count, key=count.get)
    if vis[0]["font"] == dominant:
        return None
    n = 0
    while n < len(glyphs) and (not glyphs[n]["c"].strip() or glyphs[n]["font"] != dominant):
        n += 1
    run = glyphs[:n]
    return {"text": line_text(run), "font": vis[0]["font"],
            "max_size": max(g["size"] for g in run if g["c"].strip()), "body_font": dominant}


def _restore_ligature_order(glyphs: list[dict]) -> list[dict]:
    """Swap adjacent glyphs back into stream order when they overlap by < 1pt (kerning/ligature jitter)."""
    out = list(glyphs)
    for i in range(len(out) - 1):
        a, b = out[i], out[i + 1]
        if a["_i"] > b["_i"] and abs(a["bbox"][0] - b["bbox"][0]) < 1.0:
            out[i], out[i + 1] = b, a
    return out


def rejoin_split_lines(blocks: list[dict], overlap: bool) -> int:
    """Some PDFs cut one printed line into two text blocks, even inside a word ("dates b" | "ack to the", RT Into the
    Storm p112), and the second part then landed after the rest of the paragraph. A line that starts exactly where
    a line of another block ends, on the same baseline and in the same size, goes back into that block. With
    `overlap`, the parts may also share letters printed in both ("human" | "ns). The head"); GlyphDeduper drops the copy.
    Returns the number of lines moved; extract_book() keeps the result only on pages where it reads better. Pages with
    ghost layers (hundreds of overlapping fragments, DH1 Heed the Higher Call) are left alone: joining makes them worse."""
    def ends(ln):
        chars = [(c, s["size"]) for s in ln["spans"] for c in s["chars"]]
        return (chars[0], chars[-1], chars) if chars and abs(ln["dir"][1]) <= 0.05 and ln["dir"][0] > 0 else None
    lines = [(b, ln, e) for b in blocks if b.get("type") == 0 for ln in b["lines"] if (e := ends(ln))]
    if len(lines) > 300:
        return 0
    moved = 0
    home = {id(ln): b for b, ln, _ in lines}
    def follows(c, n, prev) -> bool:
        """glyph c (first of a line of n glyphs) continues the line `prev`"""
        end = prev[-1][0]
        if abs(c["bbox"][0] - end["bbox"][2]) <= 0.7 and prev[0][0]["bbox"][0] < c["bbox"][0]:
            return True
        return overlap and any(q["c"] == c["c"] and q["c"].strip() and abs(q["bbox"][0] - c["bbox"][0]) <= 0.3
                   for q, _ in prev[-3:]) and (len(prev) < n or prev[0][0]["bbox"][0] < c["bbox"][0] - 1)

    def mixed(ln, c, size, chars) -> bool:
        """a line beside a drop cap, or part of small caps (two sizes on one baseline): overlap joins scramble these"""
        if any(abs(s - size) > 0.3 for _, s in chars):
            return True
        x0, x1, y = ln["bbox"][0], ln["bbox"][2], c["origin"][1]
        for _, o, ((c2, s2), _, _) in lines:
            if abs(s2 - size) > 0.3 and (abs(o["bbox"][2] - x0) <= 1 or abs(o["bbox"][0] - x1) <= 1) \
                    and (abs(c2["origin"][1] - y) <= 0.6 or s2 > 2 * size and o["bbox"][1] < y < o["bbox"][3]):
                return True
        return False

    for b, ln, ((c, size), _, chars) in sorted(lines, key=lambda t: t[1]["bbox"][0]):
        if overlap and mixed(ln, c, size, chars):
            continue
        for b2, ln2, (_, (p, size2), prev) in lines:
            if home[id(ln2)] is not home[id(ln)] and abs(p["origin"][1] - c["origin"][1]) <= 0.6 \
                    and abs(size - size2) <= 0.3 and follows(c, len(chars), prev):
                src, dst = home[id(ln)], home[id(ln2)]
                src["lines"] = [x for x in src["lines"] if x is not ln]
                dst["lines"].append(ln)
                for x in (src, dst):
                    if x["lines"]:
                        bb = [y["bbox"] for y in x["lines"]]
                        x["bbox"] = (min(v[0] for v in bb), min(v[1] for v in bb), max(v[2] for v in bb), max(v[3] for v in bb))
                home[id(ln)] = dst
                moved += 1
                break
    return moved


def broken_text(blocks: list[dict], vocab: set[str]) -> int:
    """How broken a page's text is: words the book doesn't use elsewhere, stray single letters, and blocks that start
    or stop in mid-sentence."""
    n = 0
    for b in blocks:
        text = " ".join(b.get("lines", [])).strip()
        if not text:
            continue
        n += sum(1 for w in re.findall(r"[A-Za-z’']+", text)
                 if (w not in ("a", "A", "I") if len(w) == 1 else w.lower() not in vocab))
        n += text[0].islower()
        n += text[-1] not in ".!?:”\")"
    return n


def extract_page(page, zones: list[dict] | None = None, join: str = "") -> tuple[list[dict], dict]:
    """Return (blocks, stats). Each block: {bbox, text_lines:[str], size, bold}.

    zones: structured tables on this page (from extract_tables.py). Glyphs on a table's baselines inside its
    x-range are dropped, and a placeholder block {"table": index} is put at the table's top-left, so the
    renderer writes a markdown table there instead of the flattened row text.
    join: "", "abut" or "overlap" (rejoin_split_lines).
    """
    dedup = GlyphDeduper(DUP_TOL)
    stats = {"glyphs": 0, "dup_dropped": 0, "rotated_dropped": 0, "table_dropped": 0}
    blocks = []
    zones = zones or []
    zone_y = [(z["x0"], z["x1"], z["baselines"]) for z in zones]

    def in_table(x: float, base: float) -> bool:
        for x0, x1, ys in zone_y:
            if x0 <= x <= x1 and any(abs(base - y) <= 1.2 for y in ys):
                return True
        return False
    # TEXTFLAGS_TEXT = defaults incl. MEDIABOX_CLIP (drops off-page slug text), CID_FOR_UNKNOWN_UNICODE and
    # PRESERVE_LIGATURES (ﬁ/ﬂ kept as one glyph; clean() expands), without image blocks.
    raw = page_rawdict(page, fitz.TEXTFLAGS_TEXT)
    stats["joined"] = rejoin_split_lines(raw["blocks"], join == "overlap") if join else 0
    for b in raw["blocks"]:
        if b.get("type") != 0:
            continue
        lines, line_sizes, line_leads, line_fonts, line_max, sizes, bold = [], [], [], [], [], [], 0
        line_ends = []          # (right edge, width of the first word)
        line_starts = []        # left edge
        # Group surviving glyphs by baseline. Ghost-layered PDFs (Rites of Battle) make MuPDF emit dozens of
        # tiny "lines" on one baseline ('Dem', 'em', 'emea'...); rendering each separately gives "D em ea no ur".
        rows: dict[float, list[dict]] = {}
        row_sizes: dict[float, list[float]] = {}
        for l in b["lines"]:
            dx, dy = l["dir"]
            n_chars = sum(len(s["chars"]) for s in l["spans"])
            if abs(dy) > 0.05 or dx < 0:
                stats["rotated_dropped"] += n_chars
                continue
            for s in l["spans"]:
                for ch in s["chars"]:
                    stats["glyphs"] += 1
                    if dedup.is_dup(ch["c"], ch["bbox"][0], ch["bbox"][1]):
                        stats["dup_dropped"] += 1
                        continue
                    base = round(ch["origin"][1] * 2) / 2   # 0.5pt baseline buckets
                    if zone_y and in_table(ch["bbox"][0], ch["origin"][1]):
                        stats["table_dropped"] += 1
                        continue
                    key = next((k for k in rows if abs(k - base) <= 1.0), base)
                    rows.setdefault(key, []).append({"c": ch["c"], "bbox": ch["bbox"], "size": s["size"],
                                                     "font": s["font"]})
                    if ch["c"].strip():
                        sizes.append(s["size"])
                        row_sizes.setdefault(key, []).append(s["size"])
                        bold += 1 if ("Bold" in s["font"] or "Semibo" in s["font"] or s["flags"] & 16) else 0
        for key in sorted(rows):
            # Order by x, but never let a glyph jump ahead of its stream predecessor by a hair: ligatures
            # decompose into zero-width glyphs ("fi" -> 'f' + 'i' with x0==x1) and the next glyph often starts
            # 0.3pt left of them, so a plain x-sort turns "fire" into "frie" and "fight" into "fgiht".
            # Only real reordering (ghost-layer fragments, > 1pt out of place) changes stream order.
            seq = rows[key]
            for i, g in enumerate(seq):
                g["_i"] = i
            kept = sorted(seq, key=lambda k: (round(k["bbox"][0] / 1.0), k["_i"]))
            kept = _restore_ligature_order(kept)
            t = line_text(kept)
            if t:
                lines.append(t)
                ls = sorted(row_sizes.get(key, [0.0]))
                line_sizes.append(ls[len(ls) // 2])
                line_leads.append(leading_run(kept))
                line_fonts.append(sorted({g["font"] for g in kept if g["c"].strip()}))
                line_max.append(max((g["size"] for g in kept if g["c"].strip()), default=0.0))
                ink = [g for g in kept if g["c"].strip()]
                word = []
                for g in kept[kept.index(ink[0]):] if ink else []:
                    if not g["c"].strip():
                        break
                    word.append(g)
                line_ends.append((max(g["bbox"][2] for g in ink), word[-1]["bbox"][2] - word[0]["bbox"][0])
                                 if ink else (0.0, 0.0))
                line_starts.append(min((g["bbox"][0] for g in ink), default=0.0))
        if lines:
            sizes.sort()
            blocks.append({"bbox": b["bbox"], "lines": lines, "line_sizes": line_sizes, "line_leads": line_leads,
                           "line_fonts": line_fonts, "line_max": line_max, "line_ends": line_ends, "line_starts": line_starts,
                           "size": sizes[len(sizes) // 2], "bold": bold > len(sizes) / 2})
    # one placeholder per structured table, positioned where the table sits so reading_order() places it
    for i, z in enumerate(zones):
        ys = z["baselines"]
        blocks.append({"bbox": (z["x0"], min(ys) - 8, z["x1"], max(ys)), "table": i, "lines": [],
                       "line_sizes": [], "line_fonts": [], "size": 0.0, "bold": False})
    return blocks, stats


def render_table(t: dict) -> str:
    """Markdown table for one extracted stat table. Section titles ("Las Weapons") become a bold row."""
    head = t["header"]
    esc = lambda v: (v or "").replace("|", "\\|")
    out = [f"<!-- table: {t['kind']} (structured; see tables/*-tables.json) -->", "",
           "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    section = None
    for r in t["rows"]:
        if r.get("section") and r["section"] != section:
            section = r["section"]
            out.append("| " + " | ".join([f"**{esc(section)}**"] + [""] * (len(head) - 1)) + " |")
        out.append("| " + " | ".join(esc(r["cells"].get(c, "")) for c in head) + " |")
    for fn in t.get("footnotes", []):
        out += ["", fn]
    return "\n".join(out)


def narrow_columns(blocks: list[dict], width: float, least: int = 3) -> list[float]:
    """Left edges of the columns of a page set in narrow columns, three or more to the page (DH1 core skills, talents
    and psychic powers), else []. least=2: for a page beside such a page, where art can fill the third column's place
    (DH1 core p121)."""
    edges: list[list[float]] = []          # [left edge, lines]
    for b in sorted((b for b in blocks if b.get("lines")), key=lambda b: b["bbox"][0]):
        x0, _, x1, _ = b["bbox"]
        if not 0.15 * width < x1 - x0 < 0.32 * width:
            continue
        if edges and x0 - edges[-1][0] < 0.05 * width:
            edges[-1][1] += len(b["lines"])
        else:
            edges.append([x0, len(b["lines"])])
    cols = [x for x, n in edges if n >= 8]
    # three columns stand about a quarter of the page apart; ordinary two-column pages nearly half
    if len(cols) < least or any(not 0.2 * width < b - a < 0.34 * width for a, b in zip(cols, cols[1:])):
        return []
    # body text only: character sheets and indexes also have narrow columns, but of short separate entries
    text = [b for b in blocks if b.get("lines")]
    if sum(bool(re.search(r"_{6}|(?:\bo ){3}|\uf06f|photocopy", l)) for b in text for l in b["lines"]) >= 3:
        return []
    prose = [b for b in text if len(b["lines"]) >= 3 and 0.2 * width < b["bbox"][2] - b["bbox"][0] < 0.32 * width]
    if sum(len(b["lines"]) for b in prose) < 0.55 * sum(len(b["lines"]) for b in text):
        return []
    return cols


def reading_order(blocks: list[dict], width: float, cols3: list[float] = ()) -> list[dict]:
    """cols3: the page's narrow_columns(), if it has any."""
    if cols3:
        def span(b):
            """(first column, last column) the block stands in"""
            x0, _, x1, _ = b["bbox"]
            first = max((i for i, c in enumerate(cols3) if x0 >= c - 12), default=0)
            return first, max([first] + [i for i, c in enumerate(cols3) if x1 > c + 20])
        out, top = [], -1e9
        wide = sorted((b for b in blocks if span(b)[1] - span(b)[0] >= len(cols3) - 1), key=lambda b: b["bbox"][1])
        rest = [b for b in blocks if not any(b is w for w in wide)]
        for cut in wide + [None]:
            bottom = cut["bbox"][1] if cut else 1e9
            band = [b for b in rest if top <= b["bbox"][1] < bottom]
            out += sorted(band, key=lambda b: (span(b)[0], b["bbox"][1], b["bbox"][0]))
            if cut:
                out.append(cut)
                top = cut["bbox"][1]
        return out
    mid = width / 2
    def kind(b):
        x0, _, x1, _ = b["bbox"]
        if x1 - x0 > 0.6 * width and x0 < mid - 40 and x1 > mid + 40:
            return "F"
        return "L" if (x0 + x1) / 2 < mid else "R"
    fulls = sorted((b for b in blocks if kind(b) == "F"), key=lambda b: b["bbox"][1])
    cols = [b for b in blocks if kind(b) != "F"]
    out, top = [], -1e9
    for cut in fulls + [None]:
        bottom = cut["bbox"][1] if cut else 1e9
        band = [b for b in cols if top <= b["bbox"][1] < bottom]
        out += sorted((b for b in band if kind(b) == "L"), key=lambda b: (b["bbox"][1], b["bbox"][0]))
        out += sorted((b for b in band if kind(b) == "R"), key=lambda b: (b["bbox"][1], b["bbox"][0]))
        if cut:
            out.append(cut)
            top = cut["bbox"][1]
    leftovers = [b for b in cols if b["bbox"][1] < (fulls[0]["bbox"][1] if fulls else 1e9) and b not in out]
    return out + leftovers


# books set without automatic hyphenation: a hyphen at a line end belongs to the word ("air-to-air", "Lock-On")
REAL_HYPHENS = {"ow-aces-and-eagles"}
keep_hyphens = False      # set by extract_book() for the book at hand
use_indents = False       # --indent-breaks; only for data/paragraph_breaks.json (paragraph_breaks.py)


def dehyphenate(lines: list[str]) -> str:
    text = lines[0]
    for nxt in lines[1:]:
        if keep_hyphens and re.search(r"\w-$", text) and re.match(r"\w", nxt):
            text += nxt
            continue
        m = re.search(r"([a-z])[-\u00ad]$", text)
        first = nxt.split(" ", 1)[0]
        if m and nxt[:1].islower() and first.strip(".,;:") not in NO_JOIN_WORDS:
            text = text[:-1] + nxt
        else:
            text += " " + nxt
    return text


def clean(text: str) -> str:
    # NUL/control chars: DH1 core draws a soft hyphen as \x00 ("oppres\x00 sors"); treat as a hyphen break
    text = re.sub(r"([a-z])\x00 ?([a-z])", r"\1\2", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f]", "", text)
    text = MALFI_RE.sub(r"\1", text)
    text = LIG_SPACE_RE.sub(lambda m: m.group(1), text)
    for k, v in LIGATURES.items():
        text = text.replace(k, v)
    text = LIG_PLAIN_SPACE_RE.sub(lambda m: m.group(1), text)
    return re.sub(r"[ \t]+", " ", text).strip()


def fix_split_ligatures(pages: list[str]) -> tuple[list[str], int]:
    """Join 'f leet' -> 'fleet' when the joined form is attested as a whole word elsewhere in the book."""
    vocab: dict[str, int] = {}
    for t in pages:
        for w in re.findall(r"[A-Za-z]+", t):
            vocab[w.lower()] = vocab.get(w.lower(), 0) + 1
    n = 0

    def join(m):
        nonlocal n
        a, b = m.group(1), m.group(2)
        joined = (a + b).lower()
        # attested joined word, and the pair isn't itself common (guards "of fire" when "offire" is junk anyway)
        if vocab.get(joined, 0) >= 2 and vocab.get(joined, 0) >= vocab.get(b, 0) / 50:
            n += 1
            return a + b
        return m.group(0)

    return [LIG_SPLIT_RE.sub(join, t) for t in pages], n


def heading_level(size: float, bold: bool, body: float, text: str) -> int:
    if len(text) >= 90:
        return 0
    # page folios ("195") and diagram labels ("2 1 3", "6-7 9-0 8" in the DH1 scatter diagram) are set large
    # but are not headings
    if sum(c.isalpha() for c in text) < 3:
        return 0
    if size >= body + 6:
        return 2
    if size >= body + 2.5:
        return 3
    if bold and size >= body + 0.5:
        return 4
    return 0


def is_junk(text: str) -> bool:
    """Unmapped decorative-font glyphs (folio art, chapter ornaments) extract as control/PUA/replacement chars."""
    vis = [c for c in text if not c.isspace()]
    bad = sum(1 for c in vis if c == "\ufffd" or ord(c) < 32 or 0xE000 <= ord(c) <= 0xF8FF)
    return not vis or bad / len(vis) > 0.3


# rule labels of talents, each on its own line above the rules text
LABEL_RE = re.compile(r"\W?(Tier|Prerequisites?|Pre-?[Rr]equisites?|Requirements?|Talent Groups?|Specialisations?|Aptitudes?|"
                      r"Replaces|Alignment|Career)\s*:")


# books whose headings stand in the bold body font on a line of their own, many at body size
HEAD_FONT = {"ow-aces-and-eagles": ("Cambria-Bold",), "dw-the-emperor-s-angels-8-10-2018": ("TimesNewRomanPS-BoldMT", "TimesNewRomanPS-BoldItal"),
             "rt-legends-of-the-expanse-2-9-18": ("TimesNewRomanPS-BoldMT", "TimesNewRomanPS-BoldItal"),
             "rt-necron-character-guide-6-22-17": ("TimesNewRomanPS-BoldMT", "TimesNewRomanPS-BoldItal")}
TWO_LINE_HEADS = {"dw-the-emperor-s-angels-8-10-2018"}      # a heading line right below another one goes on with it


def split_bold_heads(ordered: list[dict], fonts: tuple[str, ...], two_lines: bool = False) -> list[dict]:
    """Each line set wholly in a heading font becomes a block of its own ("head": True); the rest keeps its order. Labels
    ("Prerequisites:"), pull-out sentences and table heads are not headings."""
    keys = ("lines", "line_sizes", "line_leads", "line_fonts", "line_max", "line_ends", "line_starts")
    out = []
    for b in ordered:
        n = len(b.get("lines", []))
        if "table" in b or not n or any(len(b[k]) != n for k in keys):
            out.append(b)
            continue
        is_head = [len(b["line_fonts"][i]) == 1 and b["line_fonts"][i][0] in fonts and re.match(r"[A-Z“]", ln) and not re.search(r"[:.,;]$|\.{4}", ln) and len(ln) <= 60
                   for i, ln in enumerate(b["lines"])]
        cut = 0
        for i in range(n + 1):
            if i == n or is_head[i]:
                if i > cut:
                    out.append({**b, **{k: b[k][cut:i] for k in keys}})
                if two_lines and 0 < i < n and is_head[i - 1]:
                    out[-1]["lines"] = [out[-1]["lines"][0] + " " + b["lines"][i]]
                elif i < n:
                    out.append({**b, **{k: b[k][i:i + 1] for k in keys}, "size": b["line_max"][i], "bold": True, "head": True})
                cut = i + 1
    return out


def label_breaks(lines: list[str], ends: list[tuple[float, float]], right: float) -> set[int]:
    """Indexes of lines that start a new paragraph after a talent's label lines ("Prerequisites: Agility 40"). A label
    goes on over the next line only if that line's first word would not have fitted on this one."""
    out, inside = set(), False
    for i, ln in enumerate(lines):
        if LABEL_RE.match(ln):
            if i:
                out.add(i)
            inside = True
        elif inside:
            end, word = ends[i - 1][0], ends[i][1]
            prev = lines[i - 1].rstrip()
            wraps = end + word + 2 > right and (prev[-1:] in ",(" or not re.match(r"(The|This|A|An|When|Whenever|While|If|You|Your|"
                                                r"Once|After|Through|Many|Some|In|By|With|From|To|Years|All|There|Those)\b", ln))
            if not (wraps or prev.endswith(",") or re.search(r"\b(and|or|of|the|in|any)$", prev)):
                out.add(i)
                inside = False
    return out


def indent_breaks(lines: list[str], starts: list[float]) -> set[int]:
    """Indexes of lines that start a new paragraph marked only by an indent. An indent counts when the lines before and
    after it stand at the same left edge; lines beside a drop cap or a picture are indented in groups and do not. Once
    an indent is known, it also counts on the last line of the block and on paragraphs of a single line."""
    def opens(i):
        return re.search(r"[.!?:”\"’)…]$", lines[i - 1].rstrip()) and re.match(r"[“\"‘'(]?[A-Z0-9]", lines[i])
    sure = {i: starts[i] - starts[i + 1] for i in range(1, len(lines) - 1)
            if 5 < starts[i] - starts[i + 1] < 25 and abs(starts[i - 1] - starts[i + 1]) < 1.5 and opens(i)}
    edges = {(round(starts[i + 1]), round(d)) for i, d in sure.items()}
    return set(sure) | {i for i in range(1, len(lines)) if opens(i) and any(abs(starts[i] - e - d) < 1.5 for e, d in edges)}


def render_block(b: dict, body_size: float, book_body_font: str | None = None,
                 page_tables: list[dict] | None = None) -> str:
    """Split leading heading-sized lines (run-in headings like 'BREAKING A HORDE When...') from body text."""
    if "table" in b:
        return render_table(page_tables[b["table"]]) if page_tables else ""
    if b.get("head"):
        text = clean(b["lines"][0])
        return f"{'#' * (heading_level(b['size'], True, body_size, text) or 5)} {text}"
    lines, sizes = b["lines"], b["line_sizes"]
    n_head = 0
    while n_head < len(lines) and sizes[n_head] >= body_size + 2.5:
        n_head += 1
    parts = []
    if 0 < n_head < len(lines):
        head = clean(" ".join(lines[:n_head]))
        # large-type fragments that aren't headings: bullets, index letters ("D"), diagram labels ("G H")
        if sum(c.isalpha() for c in head) >= 3:
            lvl = heading_level(max(sizes[:n_head]), True, body_size, head) or 4
            parts.append(f"{'#' * lvl} {head}")
        elif head:
            parts.append(head)
        lines = lines[n_head:]
    else:
        n_head = 0          # all-heading or no-heading block: nothing was split off
    if is_junk(dehyphenate(lines)):
        return "\n\n".join(parts)
    leads = b.get("line_leads", [None] * len(b["lines"]))[n_head:]
    fonts = b.get("line_fonts", [[]] * len(b["lines"]))[n_head:]
    maxes = b.get("line_max", [0.0] * len(b["lines"]))[n_head:]
    # the block's body font = the font carrying most lines
    tally: dict[str, int] = {}
    for fs in fonts:
        for f in fs:
            tally[f] = tally.get(f, 0) + 1
    body_font = max(tally, key=tally.get) if tally else None
    ends = b.get("line_ends", [])[n_head:]
    breaks = label_breaks(lines, ends, b["bbox"][2]) if len(ends) == len(lines) else set()
    starts = b.get("line_starts", [])[n_head:]
    if use_indents and len(starts) == len(lines):
        breaks |= indent_breaks(lines, starts)
    # paragraphs: break before every line that opens with a run-in heading or an indent, and around talent labels
    paras, cur, cur_head = [], [], None
    for i, ln in enumerate(lines):
        prev = lines[i - 1] if i else None
        lead = leads[i] if i < len(leads) else None
        # a heading wrapped over two lines: "CHAINAXE (LEGION AND" / "HUMAN VARIANT) Combining the heft..."
        if cur_head and not cur and maxes[i] >= body_size + 1.0:
            if lead and lead["max_size"] >= body_size + 1.0 and ln.startswith(lead["text"].strip()):
                ht = lead["text"].strip()
                cur_head += " " + ht
                if ln[len(ht):].strip():
                    cur.append(ln[len(ht):].lstrip())
                continue
            if body_font and fonts[i] and body_font not in fonts[i] and len(ln) <= 60:
                cur_head += " " + ln
                continue
        h = runin_heading(lead, ln, body_size, prev=prev)
        # the last line of a block may be the next item's heading, its text in the following block (DH1
        # Inquisitor's Handbook p184 "... 15 kg worth of small items." / "Weapon Maintenance Kit" at 16/11.2pt
        # small caps): accept it only when set clearly at heading size
        last_ok = i + 1 == len(lines) and i > 0 and maxes[i] >= body_size + 2.5
        if not h and maxes[i] >= body_size + 1.0 and own_line_heading(
                ln, fonts[i] if i < len(fonts) else [], body_font, prev,
                lines[i + 1] if i + 1 < len(lines) else ("" if last_ok else None)):
            h = ln
        if h:
            if cur or cur_head:
                paras.append((cur_head, cur))
            cur_head, cur = h, [ln[len(h):].lstrip()] if ln[len(h):].strip() else []
        else:
            if i in breaks and (cur or cur_head):
                paras.append((cur_head, cur))
                cur_head, cur = None, []
            cur.append(ln)
    paras.append((cur_head, cur))
    for j, (h, ls) in enumerate(paras):
        if h:
            parts.append(f"#### {clean(h)}")
        if ls:
            text = clean(dehyphenate(ls))
            lvl = heading_level(b["size"], b["bold"], body_size, text) if not parts and j == 0 else 0
            # a one-line block set entirely in a non-body font (DH2 small-caps "shield" placed in its own frame)
            if not lvl and not parts and len(paras) == 1 and standalone_label(b, text, book_body_font):
                lvl = 4
            parts.append(f"{'#' * lvl} {text}" if lvl else text)
    return "\n\n".join(parts)


def standalone_label(b: dict, text: str, book_body_font: str | None) -> bool:
    """One-line block set entirely in a small-caps face (font name '...-SC700'), 1-4 words, no digits or
    sentence punctuation, and not all-caps (table headers "WS BS S", "RANGE ROF CLIP RLD" are all caps).
    DH2 places some item headings ("shield") in their own frame at body size, so size can't identify them.
    Display faces (Celestia, map labels "Cadia") are deliberately excluded: too many non-heading uses."""
    if not book_body_font or len(b["lines"]) != 1:
        return False
    fonts = b.get("line_fonts", [[]])[0]
    if not fonts or book_body_font in fonts or not all(re.search(r"-SC\d", f) for f in fonts):
        return False
    words = text.split()
    if not 1 <= len(words) <= 4 or re.search(r"[.,;:!?]$", text) or sum(c.isalpha() for c in text) < 3:
        return False
    if re.match(r"(?i)chapter [ivxl]+\b", text):      # running page footer "Chapter V: armoury"
        return False
    return not re.search(r"\d", text) and text != text.upper()


def running_key(text: str) -> str:
    """Folio/running-title key: digits, roman page numbers and spacing removed ("43 Chapter II: The War for
    Souls" and "45 Chapter II: The War for Souls" share a key; a bare folio "43" has key "")."""
    return re.sub(r"\s+", " ", re.sub(r"\d+", "", text)).strip(" .|-–—").lower()


def drop_running_heads(all_blocks: list) -> int:
    """Remove page folios and running headers/footers: short blocks in the top or bottom margin whose text,
    digits removed, repeats on at least 4 pages (or is a bare number). They otherwise end up glued onto the
    end of whatever paragraph ran across the page break ("...a two-handed weapon. 43 Chapter II: The War for
    Souls"). Returns the number of blocks removed."""
    def margin_blocks():
        for p, blocks, _ in all_blocks:
            h = p.rect.height
            for b in blocks:
                if "table" in b or not b["lines"] or len(b["lines"]) > 2:
                    continue
                y0, y1 = b["bbox"][1], b["bbox"][3]
                if y1 < h * 0.08 or y0 > h * 0.90:
                    text = " ".join(b["lines"])
                    # a bare number is a folio only when it is one number of at most 3 digits; "9 9 18 27 54" (a
                    # movement table row), "86-100" (hit locations) and "M31" (a timeline date) are content
                    if len(text) <= 80 and not (running_key(text) == "" and not re.fullmatch(r"\s*\d{1,3}\s*", text)):
                        yield blocks, b, running_key(text)

    pages_by_key: dict[str, set[int]] = {}
    nums: dict[str, list[str]] = {}
    for blocks, b, key in margin_blocks():
        pages_by_key.setdefault(key, set()).add(id(blocks))
        m = re.match(r"^\s*(\d{1,3})\b|.*\b(\d{1,3})\s*$", " ".join(b["lines"]))
        if m:
            nums.setdefault(key, []).append(m.group(1) or m.group(2))

    def is_folio_key(k: str) -> bool:
        # a folio sits at the start or end of the line and changes from page to page ("43 Chapter II: ...",
        # "Chapter V: Armoury 117"); "AP: 6" (same number every page) and "Rank 2 Fire Warrior Advances" (number
        # mid-line) are not folios
        ns = nums.get(k, [])
        return len(ns) >= 4 and len(set(ns)) >= 0.75 * len(ns)

    # only folios ("43"), running footers carrying the folio and running chapter titles. Margin text that repeats
    # without a varying page number (talent footnotes "† You may take this talent...", table titles, character-sheet
    # labels "Left Leg") is content and stays.
    drop = {k for k, v in pages_by_key.items()
            if k == "" or (len(v) >= 4 and len(k) >= 4 and (is_folio_key(k) or re.match(r"chapter [ivxl]+\s*:", k))
                           and not k.startswith(("†", "‡", "*")))}
    n = 0
    for blocks, b, key in list(margin_blocks()):
        if key in drop:
            blocks.remove(b)
            n += 1
    return n


def runin_heading(lead: dict | None, line: str, body_size: float, prev: str | None) -> str | None:
    """Accept a line's leading different-font run as a run-in heading when it is
       - set larger than body text (display face, or small caps with an enlarged initial),
       - at least two letters (a drop cap is one letter followed by body-font text),
       - at the start of a paragraph (block start, or the previous line ended a sentence),
       - followed by body text on the same line (a heading-only line is handled as a block heading)."""
    if not lead or lead["max_size"] < body_size + 1.0:
        return None
    h = lead["text"].strip()
    if sum(c.isalpha() for c in h) < 2 or len(h) > 60 or not line.startswith(h) or not line[len(h):].strip():
        return None
    if prev is not None and not re.search(r"[.!?:”\"’)]\s*$", prev):
        return None
    return h


def own_line_heading(line: str, fonts: list[str], body_font: str | None, prev: str | None,
                     nxt: str | None) -> bool:
    """A short line set entirely in a different font from the block's body text, with glyphs larger than body
    text (checked by the caller), at a paragraph start and followed by body text: an item heading that the PDF placed on its own line inside the body text frame
    (DH2 small caps "Choke", RT "BlINd"). Without this, "Choke ..." is glued onto the end of "Blind ...".
    """
    if not body_font or not fonts or body_font in fonts or nxt is None:
        return False
    if len(line) > 60 or sum(c.isalpha() for c in line) < 2 or re.search(r"[.,;]$", line):
        return False
    if prev is not None and not re.search(r"[.!?:”\"’)]\s*$", prev):
        return False
    return True


def fix_drop_caps(ordered: list[dict], body_size: float, vocab: set[str] | None = None) -> int:
    """Re-attach drop caps. FFG sets a chapter's first letter at ~4x body size; MuPDF puts it on whatever line
    shares its baseline (the epigraph attribution: "–Shas'o Haid'ur (Commander Blindside) T") or alone, and
    the paragraph starts "he Tau philosophy...". A trailing single capital on a line whose largest glyph is
    >= 2.5x body, followed (in reading order) by a body-size line starting lower-case, is moved onto that line
    -- only when cap + first word is a word the book uses elsewhere ("he" -> "The"; never "the" -> "Fthe" on
    an already scrambled BC page, or a decorative heading initial onto the heading: DH1 "Sof Mankind")."""
    n = 0
    flat = [(bi, li) for bi, b in enumerate(ordered) for li in range(len(b.get("lines", [])))]
    for k, (bi, li) in enumerate(flat):
        b = ordered[bi]
        line = b["lines"][li]
        m = re.search(r"(?:^|\s)([A-Z])$", line)
        if not m or not b.get("line_max") or b["line_max"][li] < 2.5 * body_size:
            continue
        for bj, lj in flat[k + 1:k + 4]:
            nxt = ordered[bj]["lines"][lj]
            if nxt.strip():
                # the paragraph must sit beside the cap: its block starts within the cap block's height and
                # near its left edge (DH2 core fiction pages: reading order can put another paragraph's
                # lower-case line next, which gave "Bhey paused" for "They paused")
                cb, nb = b["bbox"], ordered[bj]["bbox"]
                beside = cb[1] - 6 <= nb[1] <= cb[3] + 6 and abs(nb[0] - cb[0]) <= 60
                body_line = (ordered[bj].get("line_max") or [0.0] * (lj + 1))[lj] < body_size + 2.5
                w = re.match(r"[a-z’']+", nxt)
                word_ok = vocab is None or (w is not None and (m.group(1) + w.group(0)).lower() in vocab)
                if nxt[:1].islower() and beside and body_line and word_ok:
                    ordered[bj]["lines"][lj] = m.group(1) + nxt
                    b["lines"][li] = line[:m.start()].rstrip()
                    n += 1
                break
    return n


def ocr_tables(slug: str) -> dict[int, list[str]]:
    """{page: [markdown table, ...]} from data/ocr_tables/SLUG.md (scripts/ocr_tables.py)."""
    folder = Path(__file__).resolve().parent.parent / "data" / "ocr_tables"
    files = [folder / f"{slug}.md", folder / f"{slug}-extra.md"]          # -extra: hand-checked, not generated
    text = "\n".join(f.read_text() for f in files if f.exists())
    out: dict[int, list[str]] = {}
    for m in re.finditer(r"(?ms)^## p(\d+) \| ([^\n]+)\n+(.*?)(?=^## p|^# |\Z)", text):
        out.setdefault(int(m[1]), []).append(f"{m[2]}\n\n<!-- table: ocr (image in the PDF; see data/ocr_tables) -->\n\n{m[3].strip()}")
    return out


def ocr_text(slug: str) -> dict[int, str]:
    """{page: text} from data/ocr_text/SLUG.md (scripts/ocr_text.py)."""
    f = Path(__file__).resolve().parent.parent / "data" / "ocr_text" / f"{slug}.md"
    return {int(m[1]): m[2].strip()
            for m in re.finditer(r"(?ms)^## p(\d+)\n(.*?)(?=^## p|\Z)", f.read_text() if f.exists() else "")}


def drop_coded_folio(text: str, pno: int) -> str:
    """Remove a page number set in a font without a character map: "!" is 0, "*" is 9, so '"#(' is 127.
    Only a paragraph that decodes to this page's own number (the PDF page or up to 2 less) goes."""
    def folio(q):
        q = q.strip()
        return bool(q) and all("!" <= c <= "*" for c in q) and 0 <= pno - int("".join(str(ord(c) - 33) for c in q)) <= 2
    return "\n\n".join(q for q in text.split("\n\n") if not folio(q))


def drop_scrambled(text: str, right: str) -> str:
    """Remove the paragraphs that are `right` in a font without a character map: letters shifted by a fixed amount.
    A paragraph goes only when shifting it back gives text found in `right`."""
    def grams(s):
        s = re.sub(r"[^a-z]", "", s.lower())
        return {s[i:i + 4] for i in range(len(s) - 3)}
    have, keep = grams(right), []
    # a title can have its pieces out of order as well: compare its letters only
    titles = {"".join(sorted(re.sub(r"[^a-z]", "", t.lower()))) for t in re.findall(r"(?m)^#+ (.+)$", right)}
    for q in text.split("\n\n"):
        body = q.lstrip("# ")
        hit = False
        if re.search(r"[A-Z][$&'(*+,%][A-Z]{4}", body):        # only some of its words are scrambled
            g = set()
            for w in body.split():
                g |= max(grams(w), grams("".join(chr(ord(c) + 29) if ord(c) < 98 else "" for c in w)), key=lambda s: len(s & have))
            hit = len(g) >= 20 and len(g & have) / len(g) > 0.6
        for n in (29, -2):
            back = "".join(chr(ord(c) + n) if 32 < ord(c) + n < 127 else "" for c in body if not c.isspace())
            g = grams(back)
            hit |= "".join(sorted(re.sub(r"[^a-z]", "", back.lower()))) in titles
            hit |= len(g) >= 4 and len(g & have) / len(g) > 0.6
        if not hit:
            keep.append(q)
    return "\n\n".join(keep)


def extract_book(job: dict) -> dict:
    global keep_hyphens, use_indents
    use_indents = job.get("indents", False)
    keep_hyphens = job["slug"] in REAL_HYPHENS
    import fitz
    src, out_md, rel = Path(job["src"]), Path(job["out_md"]), job["rel"]
    t0 = time.time()
    try:
        doc = fitz.open(str(src))
        pages_out, totals, page_chars = [], {"glyphs": 0, "dup_dropped": 0, "rotated_dropped": 0,
                                             "table_dropped": 0}, []
        # structured tables (extract_tables.py) are written as markdown tables in place of their flattened text.
        # Only tables carrying a zone are used; run extract_tables.py first, then this script.
        tables_by_page: dict[int, list[dict]] = {}
        tj = out_md.parent / "tables" / f"{job['slug']}-tables.json"
        if tj.exists() and not job.get("no_tables"):
            for t in json.loads(tj.read_text())["tables"]:
                if t.get("zone") and t["rows"]:
                    tables_by_page.setdefault(t["page"], []).append(t)
        all_blocks = []
        for pno, p in enumerate(doc, 1):
            page_tables = tables_by_page.get(pno, [])
            blocks, st = extract_page(p, [t["zone"] for t in page_tables])
            for k in totals:
                totals[k] += st[k]
            all_blocks.append((p, blocks, page_tables))
        clean_words: dict[str, int] = {}
        for _, blocks, _ in all_blocks:
            for b in blocks:
                for w in re.findall(rf"(?<![A-Za-z{TIGHT}])[A-Za-z]+(?![A-Za-z{TIGHT}])", " ".join(b.get("lines", []))):
                    clean_words[w.lower()] = clean_words.get(w.lower(), 0) + 1
        for _, blocks, _ in all_blocks:
            resolve_tight_spaces(blocks, clean_words)
        seen: dict[str, int] = {}
        for _, blocks, _ in all_blocks:
            for b in blocks:
                for w in re.findall(r"[A-Za-z’']+", " ".join(b.get("lines", []))):
                    seen[w.lower()] = seen.get(w.lower(), 0) + 1
        known = {w for w, c in seen.items() if c >= 3}
        for i, (p, blocks, page_tables) in enumerate(all_blocks):
            best = broken_text(blocks, known)
            for join in ("abut", "overlap"):
                alt, st = extract_page(p, [t["zone"] for t in page_tables], join)
                resolve_tight_spaces(alt, clean_words)
                if st["joined"] and (score := broken_text(alt, known)) < best:
                    best = score
                    all_blocks[i] = (p, alt, page_tables)
        # body font size = most common block size, weighted by text length
        weight: dict[float, int] = {}
        for _, blocks, _ in all_blocks:
            for b in blocks:
                weight[round(b["size"], 1)] = weight.get(round(b["size"], 1), 0) + sum(map(len, b["lines"]))
        body = max(weight, key=lambda k: weight[k]) if weight else 10.0
        # body font name = font carrying the most lines (FFG books: one body face per book)
        fweight: dict[str, int] = {}
        for _, blocks, _ in all_blocks:
            for b in blocks:
                for fs, ln in zip(b["line_fonts"], b["lines"]):
                    for f in fs:
                        fweight[f] = fweight.get(f, 0) + len(ln)
        body_font = max(fweight, key=lambda f: fweight[f]) if fweight else None
        dropped_running = drop_running_heads(all_blocks)
        totals["running_dropped"] = dropped_running
        page_texts = []
        totals["drop_caps"] = 0
        wc: dict[str, int] = {}
        for _, blocks, _ in all_blocks:
            for b in blocks:
                for ln in b.get("lines", []):
                    for w in re.findall(r"[A-Za-z’']+", ln):
                        wc[w.lower()] = wc.get(w.lower(), 0) + 1
        vocab = {w for w, c in wc.items() if c >= 3}
        three = [narrow_columns(blocks, p.rect.width) for p, blocks, _ in all_blocks]
        cols = [c or (narrow_columns(blocks, p.rect.width, 2) if any(three[max(i - 1, 0):i + 2]) else [])
                for i, (c, (p, blocks, _)) in enumerate(zip(three, all_blocks))]
        for i, (p, blocks, page_tables) in enumerate(all_blocks, 1):
            ordered = reading_order(blocks, p.rect.width, cols[i - 1])
            totals["drop_caps"] += fix_drop_caps(ordered, body, vocab)
            for b in ordered:       # a drop cap alone on its line leaves an empty line behind
                if b.get("lines") and any(not ln for ln in b["lines"]):
                    keep = [j for j, ln in enumerate(b["lines"]) if ln]
                    for key in ("lines", "line_sizes", "line_leads", "line_fonts", "line_max", "line_ends", "line_starts"):
                        if key in b:
                            b[key] = [b[key][j] for j in keep]
            ordered = [b for b in ordered if "table" in b or b.get("lines")]
            if job["slug"] in HEAD_FONT:
                ordered = split_bold_heads(ordered, HEAD_FONT[job["slug"]], job["slug"] in TWO_LINE_HEADS)
            page_texts.append("\n\n".join(x for x in (render_block(b, body, body_font, page_tables) for b in ordered)
                                          if x))
        page_texts = [drop_coded_folio(x, i) for i, x in enumerate(page_texts, 1)]
        for pno, right in ocr_text(job["slug"]).items():      # boxes whose text layer is scrambled or an image
            if right.startswith("<!-- whole page -->"):
                page_texts[pno - 1] = right.split("-->", 1)[1].strip()
                continue
            if right.startswith("<!-- replaces:"):       # paragraphs named by their first letters: slanted notes, out of order
                names, right = right[len("<!-- replaces:"):].split("-->", 1)
                names = [n.strip() for n in names.split(" | ")]
                own = page_texts[pno - 1].split("\n\n")
                bare = [re.sub(r"\s", "", q) for q in own]             # stray spaces are repaired later: compare without them
                hit = [j for j, q in enumerate(bare) if any(q == n.rstrip("$") if len(n) < 6 or n.endswith("$") else q.startswith(n) for n in names)]      # "$": the whole paragraph
                if len(hit) != len(names):
                    raise ValueError(f"p{pno}: {len(hit)} of {len(names)} paragraphs found for data/ocr_text")
                own[hit[0]] = right.strip()
                page_texts[pno - 1] = "\n\n".join(q for j, q in enumerate(own) if j not in hit[1:])
                continue
            if right.startswith("<!-- before own text -->"):        # index entries, then the readable rest
                right = right.split("-->", 1)[1].strip()
                own = [q for q in drop_scrambled(page_texts[pno - 1], right).split("\n\n") if len(q.strip()) > 1]
                page_texts[pno - 1] = "\n\n".join([right, *own])
                continue
            page_texts[pno - 1] = "\n\n".join(x for x in [drop_scrambled(page_texts[pno - 1], right), right] if x)
        for pno, tables in ocr_tables(job["slug"]).items():      # tables drawn as images: at the end of their page
            page_texts[pno - 1] = "\n\n".join(x for x in [page_texts[pno - 1], *tables] if x)
        totals["tables_rendered"] = sum(len(v) for v in tables_by_page.values())
        page_texts, lig_joins = fix_split_ligatures(page_texts)
        for i, body_txt in enumerate(page_texts, 1):
            page_chars.append(len(body_txt))
            pages_out.append(f"<!-- page {i} -->\n\n{body_txt}\n")
        totals["lig_joins"] = lig_joins
        fm = (f"---\nsource_path: \"{rel}\"\nsource_sha256: {sha256(src)}\npages: {doc.page_count}\n"
              f"line: {job['line']}\nbook_type: {job['book_type']}\nauthority: {job['authority']}\n"
              f"extractor: {EXTRACTOR_VERSION}\nbody_font_size: {body}\n---\n\n")
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(fm + "\n".join(pages_out))
        empty = [i + 1 for i, c in enumerate(page_chars) if c < 50]
        stats = {"slug": job["slug"], "pages": doc.page_count, "chars": sum(page_chars),
                 "avg_chars": sum(page_chars) // max(1, doc.page_count), "empty_pages": empty,
                 "body_font_size": body, **totals,
                 "dup_ratio": round(totals["dup_dropped"] / max(1, totals["glyphs"]), 4),
                 "seconds": round(time.time() - t0, 1), "error": None}
    except Exception as e:  # noqa: BLE001 — per-book failure must not kill the batch
        stats = {"slug": job["slug"], "error": f"{type(e).__name__}: {e}", "seconds": round(time.time() - t0, 1)}
    Path(job["out_stats"]).parent.mkdir(parents=True, exist_ok=True)
    Path(job["out_stats"]).write_text(json.dumps(stats, indent=1) + "\n")
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--collection-dir", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--only", nargs="*", help="restrict to these slugs")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--indent-breaks", action="store_true", help="also break paragraphs at first-line indents (see paragraph_breaks.py)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    manifest = json.loads(args.manifest.read_text())
    jobs, skipped = [], 0
    for r in sorted((r for r in manifest if r["include"] and r.get("text_category") == "TEXT"),
                    key=lambda r: (r["priority"], r["path"])):
        if args.only and r["slug"] not in args.only:
            continue
        d = args.output_dir / r["line"] / r["slug"]
        out_md = d / f"{r['slug']}-full.md"
        if out_md.exists() and not args.overwrite:
            skipped += 1
            continue
        jobs.append({"src": str(args.collection_dir / r["path"]), "rel": r["path"], "slug": r["slug"],
                     "line": r["line"], "book_type": r["book_type"], "authority": r["authority"],
                     "indents": args.indent_breaks, "out_md": str(out_md), "out_stats": str(d / f"{r['slug']}-stats.json")})
    print(f"{len(jobs)} books to extract, {skipped} already done (use --overwrite to redo)", flush=True)
    failures = 0
    with concurrent.futures.ProcessPoolExecutor(args.workers) as ex:
        for st in ex.map(extract_book, jobs):
            if st.get("error"):
                failures += 1
                print(f"  FAIL {st['slug']}: {st['error']}", flush=True)
            elif args.verbose:
                print(f"  ok   {st['slug']:50} {st['pages']:4}p {st['avg_chars']:5}c/p "
                      f"dup={st['dup_ratio']:.1%} empty={len(st['empty_pages'])} {st['seconds']}s", flush=True)
    print(f"done: {len(jobs) - failures} ok, {failures} failed", flush=True)
    # books whose PDF text layer lacks ligature glyphs ("ligature_repair": true in the manifest, decided with the
    # user): restore them by corpus dictionary after all books are extracted (the vocabulary is the other books)
    lig_books = [j["slug"] for j in jobs if next((r for r in manifest if r["slug"] == j["slug"]), {}).get(
        "ligature_repair")]
    if lig_books:
        import repair_ligatures
        vocab = repair_ligatures.vocabulary(args.output_dir, set(lig_books))
        for j in jobs:
            if j["slug"] in lig_books and Path(j["out_md"]).exists():
                p = Path(j["out_md"])
                text, fixed, _ = repair_ligatures.repair_text(p.read_text(), vocab)
                p.write_text(text)
                st = json.loads(Path(j["out_stats"]).read_text())
                st["ligature_repairs"] = sum(fixed.values())
                Path(j["out_stats"]).write_text(json.dumps(st, indent=1) + "\n")
                print(f"  ligature repair {j['slug']}: {sum(fixed.values())} words", flush=True)
    # stray spaces inside words ("benef icial", "Battle- Brother"), by the vocabulary of all books
    import repair_spaces
    vocab, n = repair_spaces.vocabulary(args.output_dir), 0
    for j in jobs:
        p = Path(j["out_md"])
        if p.exists():
            text, done = repair_spaces.repair_text(p.read_text(), vocab)
            p.write_text(text)
            n += sum(done.values())
    print(f"  stray spaces repaired: {n}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
