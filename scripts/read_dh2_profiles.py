"""read_dh2_profiles.py -- NPC entries of the DH2 books, read by position and font. Writes data/dh2_profiles.json.

The text of the extraction scrambles these pages: a profile is a figure with numbers around it, and every weapon stands in a box.
Here a page is read column by column into items, in reading order:
  ["h", size, text]   heading        ["p", text]   paragraph, "**Name:**" where the book prints a bold lead
  ["block", {...}]    figure: title, tier, wounds, chars, bonus, armour, total, move, threat, weapons
Every number of a figure stands at a fixed distance from the word "WS". Needs PyMuPDF; run by hand, the result is committed.
"""
import collections
import json
import os
import re
import sys

import fitz

OUT = "data/dh2_profiles.json"
CHARS = {"WS": (4, 10), "BS": (34, 10), "S": (61, 10), "T": (4, 36), "Ag": (33, 36), "Int": (61, 36), "Per": (4, 61), "WP": (34, 61), "Fel": (61, 61), "Ifl": (34, 86)}
ARMOUR = {"Head": (-72, -4), "Right Arm": (-113, 23), "Left Arm": (-32, 23), "Body": (-72, 45), "Right Leg": (-97, 78), "Left Leg": (-49, 78)}
TOTAL = {"Head": (-68, 4), "Right Arm": (-109, 30), "Left Arm": (-29, 29), "Body": (-68, 53), "Right Leg": (-94, 85), "Left Leg": (-46, 85)}
LABEL = re.compile(r"(?i)\b(class|rng|rof|dmg|pen|clip|rld|wt|avl)\b\s*")
LIG = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "\u00ad": "", "\u00a0": " "}


def fix(t):
    for a, b in LIG.items():
        t = t.replace(a, b)
    return t


def spans(page):
    """[(x, y, font, size, colour, text, line number)]"""
    out, n = [], 0
    for bl in page.get_text("dict")["blocks"]:
        for ln in bl.get("lines", []):
            n += 1
            for s in ln["spans"]:
                if s["text"].strip():
                    out.append((s["bbox"][0], s["bbox"][1], s["font"].split("+")[-1], round(s["size"], 1), s["color"], fix(s["text"]), n, s["bbox"][2]))
    return out


def near(S, x, y, ok, dx=10, dy=6):
    hits = sorted((abs(s[0] - x) + abs(s[1] - y), s[5].strip()) for s in S if abs(s[0] - x) <= dx and abs(s[1] - y) <= dy and ok(s))
    return hits[0][1] if hits else None


def figure(S, h, end):
    """The figure whose "WS" stands at h; end = y of the first text below it."""
    x, y, used = h[0], h[1], set()
    inside = [s for s in S if x - 148 < s[0] < x + 98 and y - 40 < s[1] < end]
    val = lambda s: s[2].startswith("Berylium-Bold") and s[3] == 13.0 or s[5].strip() == "†"                                       # noqa: E731
    big = lambda s: s[2] == "CaslonAntique-Bold" and s[3] == 15.0                                           # noqa: E731
    small = lambda s: s[2] == "CaslonAntique-Bold" and s[3] == 7.0                                          # noqa: E731
    f = {"chars": {k: near(inside, x + a, y + b, val) for k, (a, b) in CHARS.items()}}
    # the armour of the head and of the arms can share a span with the letter in front of it: "h 1", "al 3"
    f["total"] = {k: near(inside, x + a, y + b, big, 9, 8) for k, (a, b) in TOTAL.items()}
    f["armour"] = {k: near(inside, x + a, y + b, small, 11, 7) for k, (a, b) in ARMOUR.items()}
    f["bonus"] = {k: v for k, (a, b) in CHARS.items() if (v := near([s for s in inside if s[0] > x - 5], x + a + 15, y + b - 8, small, 6, 5))}
    row = lambda a, b: " ".join(s[5] for s in sorted((s for s in inside if a < s[1] - y < b), key=lambda s: s[0]))      # noqa: E731
    bar = re.sub(r"\s", "", row(104, 117)).lower()           # "C", "Harge", "12": small capitals in pieces
    f["move"] = [m[1].upper() if (m := re.search(rf"{k}(\d*ab|\d+|[–—-])", bar)) else None for k in ("half", "full", "charge", "run")]
    f["threat"] = m[1] if (m := re.search(r"threat(\d+†?|[–—-])", bar)) else None
    title = sorted((s for s in inside if s[2].startswith("CaslonAntique-Bold-SC700") and s[3] in (13.0, 9.1) and s[1] < y - 10), key=lambda s: (s[6], s[0]))
    f["title"] = joined(title, True) if title else ""
    f["wounds"] = near(inside, x + 75, y - 22, lambda s: s[2] == "Berylium-Bold-SC700" and s[3] == 12.0, 16, 8)
    # weapons: a box starts at its name, set in white 13/9.1 points
    lines = collections.defaultdict(list)
    for s in inside:
        if s[1] > y + 116:
            lines[s[6]].append(s)
    names = []
    for n, ss in lines.items():
        if ss[0][2] == "CaslonAntique-BoldItalic" and max(s[3] for s in ss) >= 9.0 and ss[0][4] == 0xFFFFFF:
            names.append((ss[0][1], spaced_name(ss)))
    names.sort()
    f["weapons"] = []
    for (top, name), z in zip(names, names[1:] + [(end, "")]):
        w = {"name": name}
        box = [ss for ss in lines.values() if top - 4 <= ss[0][1] < z[0] - 4]
        stats = " ".join(joined(ss) for ss in sorted((b for b in box if b[0][2].startswith("TimesNewRoman")), key=lambda b: (round(b[0][1] / 5), b[0][0])))
        stats = re.sub(r"\s+", " ", stats)
        cut = list(LABEL.finditer(stats))
        for m, q in zip(cut, cut[1:] + [None]):
            w[m[1].lower()] = stats[m.end():q.start() if q else len(stats)].strip()
        sp = " ".join(joined(ss, True) for ss in sorted((b for b in box if b[0][2].startswith("CaslonAntique") and "SC7" in b[0][2] and b[0][4] == 0xFFFFFF), key=lambda b: (b[0][1], b[0][0])))
        w["special"] = re.sub(r"(?i)^\s*special\s*:?\s*", "", re.sub(r"\s+", " ", sp)).strip()
        f["weapons"].append(w)
    return f


def joined(ss, case=False):
    """The spans of one line as text. Two spans with a gap between them are two words. case: the size of the type, not the
    letters of the font, says what is a capital ("DesoleuM BounTy HunTer")."""
    top = max(s[3] for s in ss)
    out, prev = "", None
    for s in ss:
        t = s[5] if s[3] >= 6 else " "                       # the sum behind a damage or range, set in 5.2 points, is left out
        if case:
            t = t.upper() if s[3] > top * 0.8 and len(t.strip()) <= 2 else t if s[3] > top * 0.8 and not re.search(r"[a-z][A-Z]", t) else t.lower()
        if prev and s[0] - prev[7] > 1.6 and not out.endswith(" ") and not t.startswith(" "):
            t = " " + t
        out, prev = out + t, s
    return re.sub(r"\s+", " ", out).strip()


def spaced_name(ss):
    """"S", " h o t g u n" -> "Shotgun": the letters are set apart, a word starts with larger type."""
    out = ""
    for s in ss:
        t = s[5]
        if s[3] == 13.0:
            wide = len(re.sub(r"[^A-Za-z]", "", t)) > 3 and not re.search(r"\b\w \w \w\b", t)
            out += " " + (t.strip() if wide else re.sub(r"(?<=\w) (?=\w)", "", t.strip()).upper() if len(t.strip()) < 3 else t.strip())
        else:
            words = re.split(r" {2,}", t.strip())
            out += ("  " if t.startswith("  ") else "") + " ".join(re.sub(r" ", "", w) for w in words).lower()
    out = re.sub(r"\s+", " ", re.sub(r" ?- ?(?=\w)", "-", out)).strip()
    out = re.sub(r" (?=[)’])", "", out)
    return re.sub(r"(?<=[a-z])(of|and)(?= [A-Z])", r" \1", out)   # "Axeof Khorne", "Clawsand Teeth": the small word is set without a gap


def is_head(s):
    return s[2].startswith("CaslonAntique-SC700") and s[4] == 0x190000 and s[3] not in (11.0, 7.7)


def is_text(s):
    return s[2].startswith("Berylium") and s[3] in (10.0, 7.0) and s[4] in (0, 0x000000)


def read(page):
    S = spans(page)
    mid = page.rect.width / 2
    W = [s for s in S if s[5].strip() == "WS" and s[2] == "CaslonAntique-BoldItalic" and any(t[5].strip() == "BS" and abs(t[1] - s[1]) < 3 and 20 < t[0] - s[0] < 40 for t in S)]
    texts = collections.defaultdict(list)
    for s in S:
        if is_text(s) or is_head(s):
            texts[s[6]].append(s)
    lines = []                                               # (column, y, x, kind, spans)
    figs = []
    for h in W:
        below = [ss[0][1] for ss in texts.values() if h[0] - 160 < ss[0][0] < h[0] + 90 and ss[0][1] > h[1] + 118]
        figs.append((h, min(below, default=page.rect.height - 60)))
    for ss in texts.values():
        s = ss[0]
        if any(h[0] - 150 < s[0] < h[0] + 98 and h[1] - 40 < s[1] < end - 1 for h, end in figs):
            continue
        lines.append((int(s[0] > mid - 12), s[1], s[0], "h" if is_head(s) else "p", ss))
    for h, end in figs:
        lines.append((int(h[0] - 60 > mid - 12), h[1] - 30, h[0], "block", figure(S, h, end)))
    lines.sort(key=lambda v: (v[0], round(v[1]), v[2]))
    out, prev = [], None
    for col, y, x, kind, ss in lines:
        if kind == "block":
            out.append(["block", ss])
        else:
            t = joined(ss, True) if kind == "h" else "".join(s[5] for s in ss)
            if kind == "h":
                size = max(s[3] for s in ss)
                if out and out[-1][0] == "h" and prev and prev[0] == col and y - prev[1] < 20:
                    out[-1][2] += " " + t.strip()
                else:
                    out.append(["h", size, t.strip()])
            else:
                bold = ""
                for s in ss:                                 # a bold lead at the start of the line
                    if not s[2].startswith("Berylium-Bold"):
                        break
                    bold += s[5]
                done = out and out[-1][0] == "p" and re.search(r"[.!?:”)…]$", out[-1][1].rstrip())      # beside a picture the lines start further and further in
                new = not out or out[-1][0] != "p" or bold.strip() or t.lstrip().startswith("•") or done and prev and prev[0] == col and 12 < x - prev[2] < 26 and prev[3] == "p" and not re.match(r"[a-z(+]", t.lstrip())
                carry = out and out[-1][0] == "p" and re.fullmatch(r"\*\*[^*]+\*\*", out[-1][1])      # a bold name over two lines: "Uncanny" / "Aim:"
                if bold.strip() and (bold.rstrip().endswith(":") or t[len(bold):].lstrip().startswith(":")):
                    name = bold.strip().rstrip(": ")
                    if carry:
                        name = out.pop()[1].strip("*") + " " + name
                    t = f"**{name}:** " + t[len(bold):].lstrip(" :")
                    new = True
                elif bold.strip() and len(bold.strip()) == len(t.strip()) and done:
                    t, new = f"**{t.strip()}**", True
                elif bold.strip():                           # a bold reference inside a sentence: "Table 8-16: Mutations"
                    new = not out or out[-1][0] != "p"
                if new:
                    out.append(["p", t.strip()])
                else:
                    out[-1][1] += "\n" + t.strip()
        prev = (col, y, x if kind != "p" or not prev or prev[3] != "p" or abs(x - prev[2]) > 0 else prev[2], kind)
    return out


def main():
    man = {r["slug"]: r for r in json.load(open("data/extraction_manifest.json"))}
    res = {}
    for b, rec in man.items():
        if not rec["include"] or rec["line"] != "dh2":
            continue
        d = fitz.open(os.path.join("../Warhammer_40k", rec["path"]))
        have = {n for n in range(len(d)) if re.search(r"\bWS\b\s+BS\b", d[n].get_text()) or "WS" in d[n].get_text().split()}
        want = sorted({m for n in have for m in (n - 1, n, n + 1) if 0 <= m < len(d)})
        res[b] = {n + 1: read(d[n]) for n in want}
    json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else OUT, "w"), ensure_ascii=False, indent=1)
    print({b: sum(i[0] == "block" for p in v.values() for i in p) for b, v in res.items()})


if __name__ == "__main__":
    main()
