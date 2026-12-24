#!/usr/bin/env python3
"""read_shaded_tables.py -- first reading of the fan books' item tables -> markdown for data/transcribed_tables/.

These tables have drawn cells: line segments above the header give the column edges, and every other row is shaded, so
row bands are the shaded cells and the gaps between them. The rotated Dark Heresy sheets have no drawing: there a row
is a line of text and a column starts at its header word. Output is printed for review, then kept and edited by hand
in data/transcribed_tables/SLUG.md (read by extract_tables.py); this script does not write there.

Usage: python scripts/read_shaded_tables.py --manifest data/extraction_manifest.json --collection-dir ../Warhammer_40k \
           --out DIR [--only SLUG ...]
"""
import argparse
import json
import re
from pathlib import Path

import fitz

NAMES = {"name": "Name", "class": "Class", "range": "Range", "rof": "RoF", "dam": "Dam", "damage": "Dam", "pen": "Pen", "pen.": "Pen",
         "mag": "Clip", "clip": "Clip", "ammo": "Ammo", "capacity": "Clip", "cap": "Clip", "rld": "Rld", "reload": "Rld", "special": "Special", "spcl": "Special",
         "notes": "Availability", "wt": "Wt", "weight": "Wt", "cost": "Cost", "cost/round": "Cost", "availability": "Availability",
         "avail": "Availability", "locations": "Locations", "ap": "AP", "type": "Type"}


def words_of(page):
    m = page.rotation_matrix
    out = []
    for x0, y0, x1, y1, w, *_ in page.get_text("words"):
        r = fitz.Rect(x0, y0, x1, y1) * m
        r.normalize()
        out.append((r.x0, r.y0, r.x1, r.y1, w))
    return out


def cells_of(page):
    m, out = page.rotation_matrix, []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(x["text"] for x in ln["spans"]).strip()
            r = fitz.Rect(ln["bbox"]) * m
            r.normalize()
            if t:
                out.append((r.x0, r.y0, r.x1, r.y1, t))
    return out


def text_lines(ws, tol=4):
    rows = []
    for w in sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if rows and abs(rows[-1][0] - y) < tol:
            rows[-1][1].append(w)
        else:
            rows.append([y, [w]])
    return [(y, sorted(r)) for y, r in rows]


def headers(ws):
    """[(y0, y1, [(x0, column)])]: a line holding "Name" and another column word; side-by-side text is cut off."""
    out = []
    for y, line in text_lines(ws, 3):
        for i, w in enumerate(line):
            if w[4].lower() != "name":
                continue
            cols = [(w[0], "Name", w[2])]
            for v in line[i + 1:]:
                n = NAMES.get(v[4].lower())
                if n == "Name":
                    break
                if n and n not in [c[1] for c in cols]:
                    cols.append((v[0], n, v[2]))
            if len(cols) > 1:
                out.append((w[1], w[3], cols))
    return out


def grid(page, h):
    """Column edges and row bands of the drawn table under header h, or None."""
    y0, y1, cols = h
    rects = [d["rect"] for d in page.get_drawings()]
    ruled = sorted({round(r.x0) for r in rects if r.width < 1.5 and r.height > 5 and abs(r.y0 - y0) < 6})
    if len(ruled) > 4:                                       # vertical rules (Bolters): each row has its own pieces
        bands, y = [], y1 - 2
        for a, b in sorted({(r.y0, r.y1) for r in rects if r.width < 1.5 and r.height > 5 and abs(r.x0 - ruled[0]) < 2 and r.y0 > y1 - 3}):
            if a - y > 12:
                break
            bands.append((a, b))
            y = b
        return ruled, bands
    seg = sorted((r.x0, r.x1) for r in rects if r.height < 1.5 and r.width > 12 and abs(r.y0 - y0) < 6)
    seg = [s for s in seg if s[1] > cols[0][0] - 12]
    run = []
    for s in seg:
        if run and s[0] - run[-1][1] > 3:
            if run[0][0] <= cols[0][0] + 2 <= run[-1][1]:
                break
            run = []
        run.append(s)
    if len(run) < 2:
        return None
    left, right = run[0][0], run[-1][1]
    edges = [a for a, _ in run] + [right]
    shade = sorted({(round(r.y0, 1), round(r.y1, 1)) for r in rects
                    if r.height > 7 and r.y0 > y1 - 3 and any(abs(r.x0 - e) < 1.3 for e in edges[:-1]) and any(abs(r.x1 - e) < 1.3 for e in edges[1:])})
    ends = sorted(r.y0 for r in rects if r.height < 1.5 and r.width > 12 and r.y0 > y1 + 6 and abs(r.x0 - left) < 2)
    bands, y = [], None
    line = max([r.y1 for r in rects if r.height < 1.5 and r.width > 12 and y1 - 3 < r.y0 < y1 + 8 and r.x0 >= left - 2 and r.x1 <= right + 2] + [y1])
    if shade and 6 < shade[0][0] - line < 60:                # the first row is not a shaded one
        bands.append((line, shade[0][0]))
    for a, b in shade:
        if y is not None and a - y > 200:
            break
        if y is not None and a - y > 6:
            bands.append((y, a))
        if y is None or a >= y - 1:
            bands.append((a, b))
            y = b
    if y is not None:
        end = next((e for e in ends if e > y + 6), None)
        if end and end - y < 60:
            bands.append((y, end))
    return edges, bands


def cell(ws):
    return " ".join(w[4] for _, line in text_lines(ws) for w in line).replace("|", "/")


def read(page):
    ws, out = words_of(page), []
    hs = headers(ws)
    for n, h in enumerate(hs):
        y0, y1, cols = h
        g = grid(page, h)
        rows = []
        if g:
            edges, bands = g
            names = []
            for a, b in zip(edges, edges[1:]):
                t = [c[1] for c in cols if a - 2 <= (c[0] + c[2]) / 2 < b]
                names.append(t[0] if t else "?")
            for i in range(len(names) - 1, 0, -1):           # an edge inside a cell: join it to the column on its left
                if names[i] == "?" and not any(edges[i] - 2 <= (w[0] + w[2]) / 2 < edges[i + 1] and abs(w[1] - y0) < 4 for w in ws):
                    del names[i], edges[i]
            for a, b in bands:
                rows.append([cell([w for w in ws if x0 - 1 <= (w[0] + w[2]) / 2 < x1 and a <= (w[1] + w[3]) / 2 < b]) for x0, x1 in zip(edges, edges[1:])])
        else:
            names = [c[1] for c in cols]
            xs = [c[0] for c in cols] + [1e9]
            stop = min([k[0] for k in hs if k[0] > y1 + 2] + [1e9])
            mids = [(c[0] + c[2]) / 2 for c in cols]
            for y, line in text_lines([c for c in cells_of(page) if y1 < (c[1] + c[3]) / 2 < stop], 3):
                row = [""] * len(cols)
                for x0, _, x1, _, t in line:                 # each cell is a text line of its own, set left or centred
                    i = min(range(len(cols)), key=lambda i: min(abs(x0 - cols[i][0]), abs((x0 + x1) / 2 - mids[i])))
                    row[i] = (row[i] + " " + t).strip()
                rows.append(row)
        out.append((names, [r for r in rows if any(r)], bool(g)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--collection-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    for r in json.loads(args.manifest.read_text()):
        if r["authority"] != "fan" or not r["include"] or args.only and r["slug"] not in args.only:
            continue
        out = []
        for p in fitz.open(args.collection_dir / r["path"]):
            for names, rows, drawn in read(p):
                if rows:
                    out += [f"## p{p.number + 1} {'drawn' if drawn else 'lines'} | ", "", "| " + " | ".join(names) + " |", "|" + "---|" * len(names)]
                    out += ["| " + " | ".join(c or "–" for c in row) + " |" for row in rows] + [""]
        if out:
            (args.out / f"{r['slug']}.md").write_text("\n".join(out))
            print(r["slug"], sum(x.startswith("## ") for x in out), "tables", flush=True)


if __name__ == "__main__":
    main()
