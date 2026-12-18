"""pdf_text.py — Shared text-layer helpers for extract_tables.py and extract_prose.py.

page_rawdict(page, flags) wraps page.get_text("rawdict") and repairs glyphs whose font has no ToUnicode entry.

Why: some RT books (Into the Storm: 1029 glyphs on 60 pages, mostly the armoury tables) embed Times New Roman
as an Identity-H subset whose ToUnicode CMap only lists the glyphs used in the first place the subset was
built. MuPDF then returns the raw glyph id as the character (TEXT_CID_FOR_UNKNOWN_UNICODE), so "S/–/–" comes
out as "S\\x12±\\x12±", "1d10+3" as "1d10\\x0e3", "Rifle" as "RiÀe" and "Lasgun" as "/asgun".

Glyph ids in these subsets are the original Times New Roman glyph ids, which are the same in every FFG book.
TNR_GID below was measured from the ToUnicode maps of every Times New Roman Identity-H font in the corpus
(all books in the manifest): every ASCII glyph is unicode - 29, and the high ids listed never disagree between
books. Only glyphs MuPDF reports as unmapped (U+FFFD when the CID fallback flag is off) are rewritten, so
correctly mapped text is never touched. Small-caps (SC700) variants use a different glyph order and are left
alone, as are other fonts (no corpus-wide evidence for their glyph order).
"""
from __future__ import annotations

import re

import fitz

# Times New Roman glyph id -> unicode, high ids (measured; see module docstring)
TNR_HIGH = {0x82: "†", 0x87: "•", 0x8A: "®", 0x8B: "©", 0xAB: "…", 0xB1: "–", 0xB2: "—", 0xB3: "“",
            0xB4: "”", 0xB5: "‘", 0xB6: "’", 0xBF: "ﬁ", 0xC0: "ﬂ", 0xF2: "½"}
TNR_FONT_RE = re.compile(r"^TimesNewRomanPS(MT|-BoldMT|-ItalicMT|-BoldItalicMT)$")


def tnr_gid_to_unicode(gid: int) -> str | None:
    if 3 <= gid <= 97:
        return chr(gid + 29)
    return TNR_HIGH.get(gid)


def _page_has_tnr_type0(page) -> bool:
    for f in page.get_fonts():
        if f[2] == "Type0" and TNR_FONT_RE.match(f[3].split("+")[-1]):
            return True
    return False


def page_rawdict(page, flags: int = fitz.TEXTFLAGS_TEXT) -> dict:
    """page.get_text("rawdict", flags) with unmapped Times New Roman glyph ids translated (see docstring)."""
    raw = page.get_text("rawdict", flags=flags)
    if not (flags & fitz.TEXT_CID_FOR_UNKNOWN_UNICODE) or not _page_has_tnr_type0(page):
        return raw
    # The two flag settings can group glyphs into different blocks/spans, so glyphs are matched by position
    # (origin + font), not by walking both structures in parallel.
    def key(s, c):
        return (s["font"], round(c["origin"][0], 2), round(c["origin"][1], 2))

    probe = page.get_text("rawdict", flags=flags & ~fitz.TEXT_CID_FOR_UNKNOWN_UNICODE)
    unmapped = {key(s, c) for b in probe["blocks"] for l in b.get("lines", []) for s in l["spans"]
                if TNR_FONT_RE.match(s["font"]) for c in s["chars"] if c["c"] == "\ufffd"}
    if not unmapped:
        return raw
    for b in raw["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if not TNR_FONT_RE.match(s["font"]):
                    continue
                for c in s["chars"]:
                    if len(c["c"]) == 1 and key(s, c) in unmapped:
                        u = tnr_gid_to_unicode(ord(c["c"]))
                        if u is not None:
                            c["c"] = u
    return raw
