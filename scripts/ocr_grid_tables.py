"""ocr_grid_tables.py OCR_DIR OUT_MD --title TEXT -- turn OCR boxes of plain grid tables into markdown tables.

For books whose advance tables are pictures with one line per row and a header line (Advance | Type | Cost | Prerequisites, or
Attribute | Simple | ... | Master), such as rt-legends-of-the-expanse-2-9-18. Input: ocr_image_pages.py output (OCR_DIR/pNNN.json).
Output: data/ocr_tables/SLUG.md, one "## pNNN | title" section per table, read by extract_advances.py. Columns come from the header
line, so no positions are needed per table. Prints every row that looks wrong and every box no table used.
Misreads settled on the page image go into data/ocr_tables/SLUG-fixes.json: [page, wrong cell, right cell], which must be used, or
[page, table title, [first row, last row], [new rows]]; {"page": N, "title": T} names a table with a requirements line above it.
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ADV = ["Advance", "Cost", "Type", "Prerequisites"]
NAMES = {"advance": "Advance", "type": "Type", "cost": "Cost", "prerequisite": "Prerequisites", "prerequisites": "Prerequisites", "attribute": "Characteristic",
         "characteristic": "Characteristic", **{x.lower(): x for x in ("Simple", "Intermediate", "Trained", "Expert", "Heroic", "Master")}}
STATS = ["Weapon Skill", "Ballistic Skill", "Strength", "Toughness", "Agility", "Intelligence", "Perception", "Willpower", "Fellowship"]
TYPES = ["Skill", "Talent", "Trait"]


def lines_of(boxes):
    """boxes on one line, top to bottom; a box joins the line whose middle is within half its height"""
    out = []
    for b in sorted(boxes, key=lambda b: (b["y0"] + b["y1"]) / 2):
        mid = (b["y0"] + b["y1"]) / 2
        if out and mid - out[-1][0] < 5:
            out[-1][1].append(b)
        else:
            out.append([mid, [b]])
    return [sorted(bs, key=lambda b: b["x0"]) for _, bs in out]


def tidy(s):
    s = re.sub(r"\s+", " ", s.replace("'", "’")).strip()
    s = re.sub(r"(?<=\w)\((?!s\))", " (", s)
    s = re.sub(r"\)(?=[\w+])", ") ", s)
    s = re.sub(r",(?=\S)", ", ", s) if not re.fullmatch(r"\d,\d{3}", s) else s
    s = re.sub(r"\+ (\d)", r"+\1", s)
    s = re.sub(r"(?<=[A-Za-z])\+(?=\d)", " +", s)
    return re.sub(r"\b(WS|BS|WP|Ag|Int|Per|Fel|S|T)(\d\d)\b", r"\1 \2", s)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ocr_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--title", required=True)
    ap.add_argument("--last", type=int, default=9999, help="last page to read")
    ap.add_argument("--centred", action="store_true", help="headers are centred: all left of Cost/Type is the name, all right of them the prerequisites")
    args = ap.parse_args()
    fixfile = args.out.with_name(args.out.stem + "-fixes.json")
    given = json.loads(fixfile.read_text()) if fixfile.exists() else []
    names = {x["page"]: x["title"] for x in given if isinstance(x, dict)}
    fixes = {(x[0], x[1]): x[2] for x in given if isinstance(x, list) and len(x) == 3}
    rowfix = [x for x in given if isinstance(x, list) and len(x) == 4]
    used, tables, odd = set(), [], []
    for f in sorted(args.ocr_dir.glob("p*.json"), key=lambda f: int(f.stem[1:])):
        page, table, prev, right = int(f.stem[1:]), None, [], 0
        if page > args.last:
            continue
        boxes = []
        for b in json.loads(f.read_text()):              # two cells read as one box
            m = re.match(r"(Cost|\d{3,4}) ?([A-Z\W].*)$", b["text"])
            if m and not re.fullmatch(r"[\d,]+", b["text"]):
                boxes += [dict(b, text=m[1], x1=b["x0"] + 25), dict(b, text=m[2], x0=b["x0"] + 32)]
            else:
                boxes.append(b)
        for line in lines_of([b for b in boxes if b["y1"] - b["y0"] < 20]):      # without page headings and margin titles
            heads = [NAMES.get(re.sub(r"[^a-z]", "", b["text"].lower())) for b in line]
            if sum(h is not None for h in heads) >= 3:
                cols = [(b["x0"], h) for b, h in zip(line, heads) if h]
                if [h for _, h in cols] == ["Advance", "Type", "Prerequisites"]:       # "Cost" not read
                    cols.insert(2, (cols[2][0] - 40, "Cost"))
                if args.centred and cols[0][1] == "Advance":
                    ends = [b["x1"] for b, h in zip(line, heads) if h in ("Cost", "Type")]
                    cols = [(0, "Advance"), *[(x - 6, h) for x, h in cols[1:-1]], (max(ends) - 8, "Prerequisites")]
                title = names.get(page) or " ".join(b["text"] for b in prev if b["x0"] > cols[0][0] - 90 and b["y1"] - b["y0"] < 30)
                table = {"page": page, "title": tidy(title), "cols": cols, "rows": [], "bottom": line[0]["y1"],
                         "margin": 60 if cols[0][1] == "Characteristic" else 12}         # names start left of their centred header
                tables.append(table)
                right = 560
                prev = line
                continue
            line = [b for b in line if b["text"].strip() != str(page)] if args.centred else line
            inside = [b for b in line if b["x0"] < right and b["y1"] - b["y0"] < 30 and (not table or b["x0"] > table["cols"][0][0] - table["margin"]) and b["y0"] < 765]
            if table and inside and inside[0]["y0"] - table["bottom"] < 9 and not re.search(r"Rank ?\d+$|Advances$|^New Talent", inside[0]["text"]):
                row = {h: "" for _, h in table["cols"]}
                for b in inside:
                    h = [h for x, h in table["cols"] if x <= b["x0"] + 8] or [table["cols"][0][1]]
                    if re.search(r"\w", b["text"]):
                        row[h[-1]] = (row[h[-1]] + " " + b["text"]).strip()
                        if b["score"] < 0.9 and h[-1] != "Type":
                            odd.append(f"p{page} low confidence {b['score']}: {b['text']!r}")
                row = {h: tidy(v) for h, v in row.items()}
                if args.centred and (m := re.match(r"(S\w*l|T\w*t) (.+)$", row.get("Type", ""))):      # two cells read as one box
                    row["Type"], row["Prerequisites"] = m[1], (m[2] + " " + row["Prerequisites"]).strip()
                table["bottom"] = max(b["y1"] for b in inside)
                if "Cost" in row and not row["Cost"] and not row["Type"] and table["rows"]:      # a wrapped cell
                    odd.append(f"p{page} wrapped: {row}")
                    for h, v in row.items():
                        table["rows"][-1][h] = (table["rows"][-1][h] + " " + v).strip()
                else:
                    table["rows"].append(row)
            else:
                if table and inside:
                    table = table if re.search(r"^\W*$", inside[0]["text"]) else None
                loose = [b["text"] for b in line if b["y0"] < 765 and b["y1"] - b["y0"] < 60 and not re.search(r"Rank ?\d+$|Advances$", b["text"])]
                if loose:
                    odd.append(f"p{page} outside a table: {loose}")
            prev = line
    for page, title, n, new in rowfix:              # rows n[0] to n[1] of a table (from 0) replaced: [advance, cost, type, prerequisites]
        t = next(t for t in tables if (t["page"], t["title"]) == (page, title))
        t["rows"][n[0]:n[1] + 1] = [dict(zip(ADV, r)) for r in new]
    for t in tables:
        for r in t["rows"]:
            for h, v in r.items():
                if (t["page"], v) in fixes:
                    used.add((t["page"], v))
                    r[h] = fixes[t["page"], v]
            if "Type" in r:
                hit = difflib.get_close_matches(r["Type"], TYPES, 1, 0.5)
                if " " in r["Type"]:
                    odd.append(f"p{t['page']} {t['title']}: more than a type in {r}")
                r["Type"] = hit[0] if hit else r["Type"]
                if not hit or not re.fullmatch(r"\d{3,4}|\d,\d{3}", r["Cost"]) or not r["Advance"] or r["Advance"].count("(") != r["Advance"].count(")") or r["Prerequisites"].count("(") != r["Prerequisites"].count(")"):
                    odd.append(f"p{t['page']} {t['title']}: {r}")
                r["Prerequisites"] = "" if re.fullmatch(r"\W*", r["Prerequisites"]) else r["Prerequisites"]
                r["Cost"] = re.sub(r"^(\d)(\d{3})$", r"\1,\2", r["Cost"])
            else:
                bad = [v for h, v in r.items() if h != "Characteristic" and not re.fullmatch(r"\d{3,4}|\d,\d{3}", v)]
                if bad or r["Characteristic"] not in STATS:
                    odd.append(f"p{t['page']} {t['title']}: {r}")
                r.update({h: re.sub(r"^(\d)(\d{3})$", r"\1,\2", v) for h, v in r.items() if h != "Characteristic"})
        if "Characteristic" in t["rows"][0] and [r["Characteristic"] for r in t["rows"]] != STATS:
            odd.append(f"p{t['page']} {t['title']}: not the nine characteristics in order")
    if set(fixes) != used:
        raise SystemExit(f"fixes not used: {sorted(set(fixes) - used)}")
    out = [f"# Image-only tables: {args.title}", "", "Generated by scripts/ocr_grid_tables.py from OCR of the page images; put corrections into the -fixes.json file, not here.", ""]
    for t in tables:
        head = [h for h in ADV if h in t["rows"][0]] or [h for _, h in t["cols"]]
        out += [f"## p{t['page']} | {t['title']}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r[h] for h in head) + " |" for r in t["rows"]), ""]
    args.out.write_text("\n".join(out))
    for x in odd:
        print("?", x)
    for t in tables:
        print(f"p{t['page']} {t['title']}: {len(t['rows'])} rows")
    print(f"{len(tables)} tables, {sum(len(t['rows']) for t in tables)} rows, {len(odd)} to check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
