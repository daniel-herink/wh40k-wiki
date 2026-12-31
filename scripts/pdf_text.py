"""pdf_text.py — Shared text-layer helpers for extract_tables.py and extract_prose.py.

page_rawdict(page, flags) wraps page.get_text("rawdict") and repairs glyphs whose font has no ToUnicode entry.

Why: some books embed a font as an Identity-H subset whose ToUnicode CMap only lists the glyphs used in the
first place the subset was built. MuPDF then returns the raw glyph id as the character
(TEXT_CID_FOR_UNKNOWN_UNICODE):
  * Times New Roman, RT Into the Storm (1029 glyphs on 60 pages, mostly the armoury tables): "S/–/–" comes out
    as "S\\x12±\\x12±", "1d10+3" as "1d10\\x0e3", "Rifle" as "RiÀe" and "Lasgun" as "/asgun".
  * ColumbusMT (body font), DH1 Book of Judgement (8672 glyphs): every full stop is "\\x0e", so table weights
    read "2\\x0e5kg" and the prose has no sentence ends.

Glyph ids in these subsets are the original font's glyph ids, which are the same in every FFG book. The maps
below were measured from the ToUnicode maps of every Identity-H font of that family in the corpus (all books in
the manifest); only ids that never disagree between books are listed. Times New Roman: every ASCII glyph is
unicode - 29. ColumbusMT: unicode - 32, except the two quote glyphs. Only glyphs MuPDF reports as unmapped
(U+FFFD when the CID fallback flag is off) are rewritten, so correctly mapped text is never touched. Small-caps
(SC700) variants use a different glyph order and are left alone, as are other fonts (no corpus-wide evidence
for their glyph order).
"""
from __future__ import annotations

import re

import fitz

# Times New Roman glyph id -> unicode, high ids (measured; see module docstring)
TNR_HIGH = {0x82: "†", 0x87: "•", 0x8A: "®", 0x8B: "©", 0xAB: "…", 0xB1: "–", 0xB2: "—", 0xB3: "“",
            0xB4: "”", 0xB5: "‘", 0xB6: "’", 0xBF: "ﬁ", 0xC0: "ﬂ", 0xF2: "½"}
TNR_FONT_RE = re.compile(r"^TimesNewRomanPS(MT|-BoldMT|-ItalicMT|-BoldItalicMT)$")

# ColumbusMT glyph id -> unicode (measured over every regular / bold / italic subset; see module docstring)
COLUMBUS_IDS = {0x3: " ", 0x7: "’", 0x40: "‘", 0x67: "'", 0x68: "“", 0x6C: "ﬁ", 0x6D: "ﬂ", 0x6E: "–",
                0x6F: "†", 0x70: "‡", 0x73: "•", 0x76: "”", 0x78: "…", 0x88: "—", 0x89: "Æ", 0x8E: "æ",
                0x93: "÷", 0x94: "®", 0x95: "ç", 0x98: "©", 0x9A: "™", 0x9D: "#", 0xB7: "á", 0xBC: "ã",
                0xBD: "é", 0xBF: "ë", 0xC0: "è", 0xC3: "ï", 0xC6: "ó", 0xCC: "û", 0xD0: "!", 0xD1: '"'}
COLUMBUS_ASCII = set(range(0x5, 0x5E)) - {0x7, 0x20, 0x3C, 0x3E, 0x40, 0x5C}   # ids seen in the corpus maps
COLUMBUS_FONT_RE = re.compile(r"^ColumbusMT(-Bold|-Italic|-BoldItalic)?$")


def tnr_gid_to_unicode(gid: int) -> str | None:
    if 3 <= gid <= 97:
        return chr(gid + 29)
    return TNR_HIGH.get(gid)


def columbus_gid_to_unicode(gid: int) -> str | None:
    if gid in COLUMBUS_IDS:
        return COLUMBUS_IDS[gid]
    if gid in COLUMBUS_ASCII:
        return chr(gid + 32)
    return None


# Caslon Antique (DH2 Core: summaries and captions on 16 pages): unicode - 29, and the two ligatures. Read off the pages.
CASLON_FONT_RE = re.compile(r"^CaslonAntique(-Bold|-Italic)?$")


def caslon_gid_to_unicode(gid: int) -> str | None:
    return {0x6F: "ﬁ", 0x70: "ﬂ", 0x8B: "—"}.get(gid) or (chr(gid + 29) if 3 <= gid <= 97 else None)


# (span font-name pattern, glyph id -> unicode)
# REQUIEM Inquisitor (chapter titles and drop capitals; RT Koronus Bestiary, RT Navis Primer, DW Honour the Chapter, DH1 Lathe Worlds):
# unicode - 15. Read off the titles, which the running text and the table of contents repeat.
REQUIEM_FONT_RE = re.compile(r"^REQUIEM-Inquisitor$")


def requiem_gid_to_unicode(gid: int) -> str | None:
    return {0x20: " ", 0x9F: "Æ", 0xB6: "–", 0xBA: "’", 0xBB: "’"}.get(gid) or (chr(gid + 15) if 17 <= gid <= 107 else None)


REPAIRS = [(REQUIEM_FONT_RE, requiem_gid_to_unicode), (TNR_FONT_RE, tnr_gid_to_unicode), (COLUMBUS_FONT_RE, columbus_gid_to_unicode), (CASLON_FONT_RE, caslon_gid_to_unicode)]


def _repair_for(font: str):
    for rx, fn in REPAIRS:
        if rx.match(font):
            return fn
    return None


def _page_has_repairable_type0(page) -> bool:
    for f in page.get_fonts():
        # some PDFs name the font "ColumbusMT-Identity-H"; its spans say plain "ColumbusMT"
        if f[2] == "Type0" and _repair_for(f[3].split("+")[-1].removesuffix("-Identity-H")):
            return True
    return False


# DH2 Enemies Within: a ligature glyph is mapped to its last letter only ("fight" -> "ight"), but keeps its width. Widths
# in units of the font size, measured over the book: i 0.23, fi 0.45, ffi 0.70; l 0.21, fl 0.46, ffl 0.70; f 0.25, ff 0.49.
WIDE_FONT_RE = re.compile(r"^Berylium-Regular$")      # the body font only: heading fonts have other widths
WIDE = {"i": ((0.60, "ﬃ"), (0.37, "ﬁ")), "l": ((0.60, "ﬄ"), (0.37, "ﬂ")), "f": ((0.40, "ﬀ"),)}


def _restore_wide_ligatures(raw: dict) -> None:
    for b in raw["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if not WIDE_FONT_RE.match(s["font"]) or abs(l["dir"][1]) > 0.01:
                    continue
                cs = s["chars"]
                for c, n in zip(cs, cs[1:] + [None]):
                    if c["c"] not in WIDE or n and n["bbox"][2] - n["bbox"][0] < 0.01:      # other books: the rest follows with no width
                        continue
                    w = (c["bbox"][2] - c["bbox"][0]) / s["size"]
                    c["c"] = next((lig for least, lig in WIDE[c["c"]] if w >= least), c["c"])


# OW Aces and Eagles: the space and the hyphen are mapped to other characters, but keep their own width (units of the font
# size, measured over the book): Cambria "!" 0.22 is a space, 0.29 a real one; Cambria-Bold "G" 0.34 is a hyphen, 0.65 a real one.
NARROW = {"Cambria": {"!": (0.25, " "), "=": (0.40, "-")}, "Cambria-Bold": {")": (0.30, " "), "G": (0.45, "-")},
          "Cambria-Italic": {'"': (0.30, " "), "G": (0.45, "-"), "=": (0.40, "-")}, "Calibri-Bold": {"&": (0.30, " ")}}


def _restore_narrow_glyphs(raw: dict) -> None:
    for b in raw["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if (table := NARROW.get(s["font"])) is None or abs(l["dir"][1]) > 0.01:
                    continue
                for c in s["chars"]:
                    if c["c"] in table and 0.01 < (c["bbox"][2] - c["bbox"][0]) / s["size"] < table[c["c"]][0]:
                        c["c"] = table[c["c"]][1]
                cs = s["chars"]
                for a, c, z in zip([None, *cs], cs, cs[1:]):       # "-10" is a minus, "5-10" is not
                    if c["c"] == "-" and z["c"].isdigit() and (a is None or a["c"] in " ("):
                        c["c"] = "–"


def page_rawdict(page, flags: int = fitz.TEXTFLAGS_TEXT) -> dict:
    """The page's text with all repairs: unmapped glyph ids, ligatures mapped to one letter, spaces and hyphens mapped to other characters."""
    raw = _mapped_rawdict(page, flags)
    _restore_wide_ligatures(raw)
    _restore_narrow_glyphs(raw)
    return raw


def _mapped_rawdict(page, flags: int) -> dict:
    """page.get_text("rawdict", flags) with unmapped glyph ids of known fonts translated (see docstring)."""
    raw = page.get_text("rawdict", flags=flags)
    if not (flags & fitz.TEXT_CID_FOR_UNKNOWN_UNICODE) or not _page_has_repairable_type0(page):
        return raw
    # The two flag settings can group glyphs into different blocks/spans, so glyphs are matched by position
    # (origin + font), not by walking both structures in parallel.
    def key(s, c):
        return (s["font"], round(c["origin"][0], 2), round(c["origin"][1], 2))

    probe = page.get_text("rawdict", flags=flags & ~fitz.TEXT_CID_FOR_UNKNOWN_UNICODE)
    unmapped = {key(s, c) for b in probe["blocks"] for l in b.get("lines", []) for s in l["spans"]
                if _repair_for(s["font"]) for c in s["chars"] if c["c"] == "\ufffd"}
    if not unmapped:
        return raw
    for b in raw["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                fn = _repair_for(s["font"])
                if fn is None:
                    continue
                for c in s["chars"]:
                    if len(c["c"]) == 1 and key(s, c) in unmapped:
                        u = fn(ord(c["c"]))
                        if u is not None:
                            c["c"] = u
    return raw
