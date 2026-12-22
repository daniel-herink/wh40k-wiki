"""ocr_tables.py OCR_DIR OUT_MD -- turn OCR boxes of the DW core rulebook's image-only tables into markdown tables.

Input is ocr_image_pages.py output (OCR_DIR/pNNN.json, PDF points). Many tables in this book are drawn as image
fragments, so extract_prose.py and extract_tables.py never see them. SPECS gives each table's page, title, header,
height range and column edges, read off the page. Wrapped cells are centred on their row in this book, so text lines
are assigned to rows by fitting each group's middle to the height of the row's label, not by line spacing.

Output: one "## pNNN | title" section per table. OCR misreads found by checking the page images are in FIXES.
Prints every row that looks wrong (empty label, bad cost or type, unbalanced brackets).
"""
import json
import re
import sys
from pathlib import Path

# general clean-up of OCR text
SUBS = [(r"(?<=[a-z])- (?=[A-Z]?[a-z])", "-"), (r"\+ (\d)", r"+\1"), (r"\b(WS|BS|WP|Ag|Int|Per|Fel|T|S)(\d\d)\b", r"\1 \2"), (r"'", "’"),
        (r"(?<=\d) ?[-–] ?(?=\d)", "–"), (r"\(-(\d)", r"(–\1"), (r"(?<= )-(?=\d)", "–"), (r"(?<=\d)d (?=\d)", "d")]
# (page, wrong, right): misreads corrected against the page image
FIXES = [(75, "006", "900"), (67, "Talented (Drive [Ground Vehicles]", "Talented (Drive [Ground Vehicles])"),
         (189, "66-16", "91-99"),
         (193, "+6", "9+"), (132, "Blod Sadd Side", "Blood Soaked Tide"), (132, "TJoxic", "Toxic"),
         (192, "relative strength'", "relative strength")]
# (page, y range, text): whole boxes misread beyond repair, retyped from the page image
RETYPE = [(254, "add  ", "addition to losing his hair, he is blinded for 1d10 Rounds and takes 3 levels of Fatigue."),
          (259, "10", "10+")]
# labels the OCR missed: page, height, left edge, text
MISSED = [(163, 477, 99, "7")]
ADVANCE_PAGES = [61, 62, 63, 64, 65, 66, 67, 68, 71, 75, 79, 83, 84, 87, 91]
LAST_LINE = {84: 372}   # a sidebar follows the last table on this page
ADV = ["Advance", "Cost", "Type", "Prerequisites"]
PAST, CRIT = ["1d5 Result", "Past Experiences"], ["Damage", "Critical Effect"]
D100, POWER, PR = ["d100 Roll", "Effect"], ["Power", "XP Cost", "Prerequisites"], ["PR", "Results"]
SKILL, TALENT = ["Skill Name", "Characteristic", "Descriptor"], ["Talent Name", "Prerequisite", "Benefit"]
GROUP = "† Denotes talent group."
# page, title, header, y range, column left edges, right edge, label column, note
SPECS = [
    (30, "Table 1–4: Black Templars Pasts", PAST, 72, 232, [46, 100], 562, 0, ""),
    (30, "Table 1–5: Blood Angels Pasts", PAST, 281, 452, [46, 104], 562, 0, ""),
    (30, "Table 1–6: Dark Angels Pasts", PAST, 501, 665, [46, 100], 562, 0, ""),
    (31, "Table 1–7: Space Wolves Pasts", PAST, 72, 245, [98, 152], 562, 0, ""),
    (31, "Table 1–8: Storm Wardens Pasts", PAST, 292, 465, [98, 155], 562, 0, ""),
    (31, "Table 1–9: Ultramarines Pasts", PAST, 519, 650, [98, 151], 562, 0, ""),
    (94, "Table 3–1: Basic Skills", SKILL, 72, 330, [46, 199, 353], 562, 0, ""),
    (94, "Table 3–2: Advanced Skills", SKILL, 379, 715, [46, 199, 353], 562, 0, "† Denotes a Skill group."),
    (110, "Table 4–1: Talents", TALENT, 72, 720, [46, 162, 324], 562, 0, GROUP),
    (111, "Table 4–1: Talents, Continued", TALENT, 72, 716, [95, 189, 362], 562, 0, GROUP),
    (112, "Table 4–1: Talents, Continued", TALENT, 72, 720, [46, 143, 332], 562, 0, GROUP),
    (113, "Table 4–1: Talents, Continued", TALENT, 298, 726, [96, 202, 345], 562, 0, GROUP),
    (127, "Table 4–2: Signature Wargear (Master)", ["Effect", "Applies to"], 568, 732, [98, 267], 330, 1, ""),
    (132, "Table 4–3: Traits", ["Trait", "Description"], 72, 664, [46, 148], 562, 0, ""),
    (163, "Table 5–12: Power Armour History", ["Roll", "Result"], 72, 765, [98, 147], 562, 0, ""),
    (188, "Table 6–1: Psychic Phenomena", D100, 72, 765, [46, 104], 562, 0, ""),
    (189, "Table 6–2: Perils of the Warp", D100, 72, 765, [98, 147], 562, 0, ""),
    (191, "Table 6–3: Telepathy Powers", POWER, 140, 252, [96, 178, 219], 325, 1, ""),
    (192, "Table 6–4: Mind Probe", PR, 436, 730, [46, 71], 280, 0, ""),
    (192, "Table 6–5: Mind Scan", PR, 353, 502, [294, 318], 562, 0, ""),
    (193, "Table 6–6: Divination Powers", POWER, 138, 214, [97, 162, 209], 325, 1, ""),
    (193, "Table 6–7: Augury", PR, 484, 610, [98, 122], 325, 0, ""),
    (193, "Table 6–8: Divination", PR, 547, 606, [345, 371], 562, 0, ""),
    (194, "Table 6–9: Lifting the Veil", PR, 238, 410, [46, 73], 280, 0, ""),
    (194, "Table 6–10: Psychometry", PR, 105, 223, [294, 318], 562, 0, ""),
    (194, "Table 6–11: Reading", PR, 472, 739, [294, 314], 562, 0, ""),
    (195, "Table 6–12: Codex Powers", POWER, 166, 277, [97, 185, 226], 325, 1, ""),
    (197, "Table 6–13: Blood Angels Powers", POWER, 662, 736, [97, 175, 217], 325, 1, ""),
    (198, "Table 6–14: Dark Angels Powers", POWER, 662, 736, [46, 115, 158], 275, 1, ""),
    (199, "Table 6–15: Space Wolves Powers", POWER, 675, 736, [97, 186, 229], 325, 1, ""),
    (200, "Table 6–16: Storm Wardens Powers", POWER, 662, 737, [46, 136, 180], 275, 1, ""),
    (201, "Table 6–17: Ultramarines Powers", POWER, 219, 293, [97, 180, 221], 325, 1, ""),
    (367, "Table 13–2: Tau Weapons", ["Name", "Class", "Range", "RoF", "Dam", "Pen", "Clip", "Rld", "Special"],
     656, 740, [98, 162, 227, 266, 305, 361, 399, 430, 462], 562, 0, ""),
]
_n = 8
for _i, _k in enumerate(("Energy", "Explosive", "Impact", "Rending")):
    for _j, (_a, _b) in enumerate((("Arm", "Body"), ("Head", "Leg"))):
        _p, _c, _y = 253 + 2 * _i + _j, [[98, 141], [50, 92]][_j], 409 if (_i, _j) == (3, 0) else 419
        SPECS += [(_p, f"Table 8–{_n}: {_k} Critical Effects – {_a}", CRIT, 84, _y - 4, _c, 562, 0, ""),
                  (_p, f"Table 8–{_n + 1}: {_k} Critical Effects – {_b}", CRIT, _y + 34, 765, _c, 562, 0, "")]
        _n += 2


def clean(s: str) -> str:
    for a, b in SUBS:
        s = re.sub(a, b, s)
    return " ".join(s.split())


def boxes(ocr: Path, page: int) -> list[dict]:
    out = json.loads((ocr / f"p{page}.json").read_text())
    for x in out:
        x["y"] = (x["y0"] + x["y1"]) / 2
        for p, wrong, right in FIXES:
            if p == page and wrong in x["text"] and right not in x["text"]:
                x["text"] = x["text"].replace(wrong, right)
        for p, start, right in RETYPE:
            if p == page and (x["text"] == start or len(start) > 2 and x["text"].startswith(start)):
                x["text"] = right
    out += [{"x0": x, "x1": x + 6, "y0": y - 4, "y1": y + 4, "y": y, "text": t, "score": 1} for p, y, x, t in MISSED if p == page]
    return sorted((x for x in out if x["y"] < 765), key=lambda x: (x["y"], x["x0"]))


def assign(labels, lines):
    """Split `lines` (y, text), in order, into one run per label so that each run's middle is nearest its label."""
    n, m, inf = len(labels), len(lines), 1e9
    best = [[inf] * (m + 1) for _ in range(n + 1)]
    back = [[0] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0
    for i in range(1, n + 1):
        for j in range(m + 1):
            for k in range(max(0, j - 14), j + 1):
                if best[i - 1][k] >= inf:
                    continue
                c = best[i - 1][k] + (7 if k == j else abs((lines[k][0] + lines[j - 1][0]) / 2 - labels[i - 1][0]))
                if c < best[i][j]:
                    best[i][j], back[i][j] = c, k
    runs, j = [], m
    for i in range(n, 0, -1):
        runs.append(lines[back[i][j]:j])
        j = back[i][j]
    return runs[::-1]


def table(bs, y0, y1, cols, x1, label):
    cells = [[] for _ in cols]

    def put(x, text, c):
        cells[c].append((x["y"], text))
    for x in bs:
        if not (y0 < x["y"] < y1 and cols[0] - 8 <= x["x0"] < x1) or x["text"].startswith(("†", "*")):
            continue
        t, first = x["text"], x["x0"] < cols[0] + 9
        num = re.match(r"(\d+\s?[–-]\s?\d+|\d+\+?)\s+(?=[A-Za-z])", t)
        cost = re.fullmatch(r"(.+) ([\d,]{3,6})", t)
        if first and len(cols) == 2 and num and x["x1"] > cols[1] + 20:      # "1–3 race, whether ..."
            put(x, num[1], 0)
            put(x, t[num.end():], 1)
        elif first and len(cols) in (3, 4) and cost:                          # "Mind Probe 750"
            put(x, cost[1], 0)
            put(x, cost[2], 1)
        elif len(cols) == 4 and re.fullmatch(r"[\d,]{3,6}", t):               # a cost set left of its column
            put(x, t, 1)
        else:
            put(x, t, max(i for i, cx in enumerate(cols) if x["x0"] >= cx - 6 or i == 0))
    rows = [[""] * len(cols) for _ in cells[label]]
    for c, lines in enumerate(cells):
        runs = [[ln] for ln in lines] if c == label else assign(cells[label], lines)
        for r, run in zip(rows, runs):
            r[c] = clean(" ".join(t for _, t in run))
    return rows


def advance_tables(ocr: Path, page: int):
    bs = [x for x in boxes(ocr, page) if 40 <= x["x0"] <= 560]
    heads = [x for x in bs if x["text"].strip() == "Advance"]
    caps = [[x for x in bs if 8 < h["y"] - x["y"] < 24 and x["x0"] < 330][-1] for h in heads]
    for i, h in enumerate(heads):
        cols = sorted(x["x0"] for x in bs if abs(x["y"] - h["y"]) < 4)
        end = caps[i + 1]["y0"] - 1 if i + 1 < len(heads) else LAST_LINE.get(page, 765)
        t = caps[i]["text"]
        for a, b in ((r"TECH\S*ARINE", "TECHMARINE"), (r"ULTRA\S*ARINES", "ULTRAMARINES"), (r"TE\S*PLARS", "TEMPLARS"),
                     (r"STOR\S* ", "STORM "), (r"(?<= )[MIΠ∏T]+ARINE", "MARINE")):
            t = re.sub(a, b, t)
        note = next((clean(x["text"]) for x in bs if x["text"].startswith("*") and h["y"] < x["y"] < end), "")
        yield t.title(), table(bs, h["y"] + 5, end, cols, 562, 1), note


def main() -> int:
    ocr, out = Path(sys.argv[1]).expanduser(), Path(sys.argv[2])
    found = [(p, t, ADV, rows, note) for p in ADVANCE_PAGES for t, rows, note in advance_tables(ocr, p)]
    for p, title, head, y0, y1, cols, x1, label, note in SPECS:
        found.append((p, title, head, table(boxes(ocr, p), y0, y1, cols, x1, label), note))
    found.sort(key=lambda f: f[0])
    text = ["# Image-only tables: dw-corerulebook", "",
            "OCR of tables drawn as images in the PDF (scripts/ocr_image_pages.py, scripts/ocr_tables.py). Generated: "
            "correct a misread in FIXES in scripts/ocr_tables.py, not here.", ""]
    for p, title, head, rows, note in found:
        # a name wrapped over two lines whose cost is centred between them comes out as two rows
        merged = []
        for r in rows:
            if merged and re.match(r"\((Master|Hero)\)", r[0]):
                merged[-1] = [clean(f"{a} {b}") for a, b in zip(merged[-1], r)]
            else:
                merged.append(r)
        for r in merged:
            bad = not r[0] or (len(r) == 2 and not r[1]) or any(c.count("(") != c.count(")") for c in r)
            if head is ADV:
                bad |= not re.fullmatch(r"[1-9][\d,]+|Varies\*", r[1]) or r[2] not in ("Skill", "Talent")
            if head is POWER:
                bad |= not re.fullmatch(r"\d{3,4}", r[1])
            if bad:
                print(f"CHECK p{p} {title}: {r}")
        print(f"p{p} {title}: {len(merged)} rows")
        text += [f"## p{p} | {title}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        text += ["| " + " | ".join(c or "—" for c in r) + " |" for r in merged] + [""]
        text += [note, ""] if note else []
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text).rstrip() + "\n")
    print(len(found), "tables,", sum(len(f[3]) for f in found), "rows ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
