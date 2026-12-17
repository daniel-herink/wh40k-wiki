"""Prototype: column-assign weapon-table rows from fitz word/char coordinates.
Usage: proto_weapon_table.py <pdf> <page-1-based> [...more pages]"""
import sys
import fitz

HEADER = ["Name", "Class", "Range", "RoF", "Dam", "Pen", "Clip", "Rld", "Special", "Wt", "Cost", "Availability"]


def chars_by_line(page):
    """Yield (y, [(x0, x1, ch), ...]) per visual line, merged across spans."""
    rows = {}
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                for c in s["chars"]:
                    y = round(c["bbox"][1])
                    rows.setdefault(y, []).append((c["bbox"][0], c["bbox"][2], c["c"]))
    for y in sorted(rows):
        yield y, sorted(rows[y])


def header_cols(chars):
    text = "".join(c for _, _, c in chars)
    if not all(h in text for h in ("Name", "Class", "RoF", "Pen", "Clip", "Rld")):
        return None
    # x-start of each header word
    cols, word, wx = [], "", None
    for x0, x1, ch in chars + [(1e9, 1e9, " ")]:
        if ch.strip() and (not word or x0 - prev_x1 < 2.5):
            word, wx = (word + ch, wx if word else x0)
        else:
            if word in HEADER:
                cols.append((wx, word))
            word, wx = (ch.strip(), x0 if ch.strip() else None)
        prev_x1 = x1
    return cols if len(cols) >= 8 else None


def assign(chars, cols):
    # boundary = a little left of each header start (values are centred/right-aligned
    # under some headers, so use midpoints between header starts as cut points)
    starts = [x for x, _ in cols]
    cuts = [starts[i + 1] - 4 if i + 1 < len(starts) else 1e9 for i in range(len(starts))]
    out = {n: "" for _, n in cols}
    last_x1 = None
    for x0, x1, ch in chars:
        mid = (x0 + x1) / 2
        i = next(k for k, c in enumerate(cuts) if mid < c)
        name = cols[i][1]
        gap = last_x1 is not None and x0 - last_x1 > 1.5
        out[name] += (" " if gap and out[name] else "") + ch
        last_x1 = x1
    return {k: " ".join(v.split()) for k, v in out.items()}


d = fitz.open(sys.argv[1])
for pg in map(int, sys.argv[2:]):
    page = d[pg - 1]
    cols = None
    print(f"===== page {pg}")
    for y, chars in chars_by_line(page):
        hc = header_cols(chars)
        if hc:
            cols = hc
            print("HEADER", [n for _, n in cols])
            continue
        if cols is None:
            continue
        if chars[0][0] < cols[0][0] - 5 or chars[0][0] > 560:
            cols = None  # left the table's x-extent
            continue
        row = assign(chars, cols)
        if not any(row[k] for k in ("Class", "Range", "RoF")) and not row.get("Special"):
            if row["Name"]:
                print("  [section]", row["Name"])
            continue
        print("  ", " | ".join(f"{k}={v}" for k, v in row.items() if v))
