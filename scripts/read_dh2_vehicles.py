"""read_dh2_vehicles.py -- vehicle entries of the DH2 books, read by position and font. Writes data/dh2_vehicles.json.

Per page, column by column, in reading order: ["h", size, text], ["p", text], ["vehicle", {...}] and ["weapon", {...}].
Needs PyMuPDF; run by hand, the result is committed. Fonts and helpers as in read_dh2_profiles.py.
"""
import json
import os
import re
import sys

import fitz

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_dh2_profiles import LABEL, is_head, is_text, joined, spaced_name, spans  # noqa: E402

OUT = "data/dh2_vehicles.json"
WHITE = 0xFFFFFF
FIELDS = ["Cruising Speed", "Tactical Speed", "Manoeuvrability", "Size", "Avl", "Carrying Capacity", "Integrity", "Threat"]
FIELD = re.compile(r"(?i)\b(" + "|".join(f.replace(" ", r"\s*") for f in FIELDS) + r")\s*:\s*")


def is_vehicle_title(s):
    return s[2].startswith("CaslonAntique-Italic-SC7") and s[4] == WHITE and s[3] >= 12      # smaller: a second line of the crew or the traits


def is_weapon_name(ss):
    return ss[0][2] == "CaslonAntique-BoldItalic" and ss[0][4] == WHITE and max(s[3] for s in ss) >= 12


def fields(text):
    cut = list(FIELD.finditer(text))
    name = {re.sub(r"\s", "", f).lower(): f for f in FIELDS}
    return {name[re.sub(r"\s", "", m[1]).lower()]: text[m.end():q.start() if q else len(text)].strip() for m, q in zip(cut, cut[1:] + [None])}


def read(page):
    lines = {}
    for s in spans(page):
        lines.setdefault(s[6], []).append(s)
    mid = page.rect.width / 2
    L = sorted(lines.values(), key=lambda v: (v[0][0] > mid - 12, round(v[0][1] / 3), v[0][0]))
    out, now, prev = [], None, None                          # now: the vehicle or weapon whose box is being read
    for ss in L:
        s, x, y = ss[0], ss[0][0], ss[0][1]
        if y > page.rect.height - 35:
            continue
        col = x > mid - 12
        if is_vehicle_title(s):
            now = ["vehicle", {"title": joined(ss, True), "type": "", "stats": "", "bars": []}]
            out.append(now)
        elif is_weapon_name(ss):
            now = ["weapon", {"name": spaced_name(ss), "stats": "", "bars": []}]
            out.append(now)
        elif s[2].startswith("Berylium-Italic") and s[4] == WHITE:
            # the type stands beside the title and can come before it
            v = now if now and now[0] == "vehicle" and abs(now[1].get("y", y) - y) < 6 else None
            if v:
                v[1]["type"] = joined(ss, True)
            else:
                out.append(["type", joined(ss, True)])
        elif s[2].startswith("TimesNewRoman"):
            if now:
                now[1]["stats"] += " " + joined(ss)
        elif s[2].startswith("CaslonAntique") and s[4] == WHITE:
            if now:
                now[1]["bars"].append(joined(ss, True))
        elif is_head(s) and now and now[0] == "vehicle" and re.match(r"(?i)(front|side|rear)\b", joined(ss)):
            now[1]["stats"] += " " + joined(ss)
        elif is_head(s):
            t = joined(ss, True)
            if out and out[-1][0] == "h" and prev and prev[0] == col and y - prev[1] < 20:
                out[-1][2] += " " + t
            else:
                out.append(["h", max(q[3] for q in ss), t])
            now = None
        elif is_text(s):
            t = "".join(q[5] for q in ss).strip()
            bold = "".join(q[5] for q in ss if q[2].startswith("Berylium-Bold")) if s[2].startswith("Berylium-Bold") else ""
            if ":" in bold:
                name = bold.split(":")[0].strip()
                out.append(["p", f"**{name}:** " + t[t.index(":") + 1:].strip()])
            elif not out or out[-1][0] != "p" or t.startswith("•") or prev and re.search(r"[.!?:”)]$", out[-1][1]) and 12 < x - prev[2] < 26:
                out.append(["p", t])
            else:
                out[-1][1] += "\n" + t
            now = None
        prev = (col, y, x)
        if now and "y" not in now[1]:
            now[1]["y"] = y
    done = []
    for it in out:                                           # a type that came before its title
        if it[0] == "vehicle" and done and done[-1][0] == "type":
            it[1]["type"] = done.pop()[1]
        done.append(it)
    for kind, *rest in done:
        if kind not in ("vehicle", "weapon"):
            continue
        d = rest[0]
        d.pop("y", None)
        text = re.sub(r"\s+", " ", d.pop("stats")).strip()
        bars = " ".join(d.pop("bars"))
        if kind == "vehicle":
            d["armour"] = {k: m[1] if (m := re.search(rf"(?i)\b{k}\s*:?\s*(\d+)", text)) else None for k in ("front", "side", "rear")}
            d.update(fields(re.sub(r"(?i)\b(front|side|rear)\s*:?\s*\d+", "", text)))
            m = re.match(r"(?i)\s*crew\s*:?\s*(.*?)\s*(?:vehicle\s*traits\s*:?\s*(.*))?$", bars)
            d["crew"], d["traits"] = (m[1], m[2] or "") if m else ("", bars)
            d["traits"] = re.sub(r"\s+\S+ \((?:Troop|Elite|Master)\).*$", "", d["traits"])       # the creature figure under a living mount
            d["Threat"] = re.sub(r"^(\d+)\b.*$", r"\1", d.get("Threat", ""))
        else:
            cut = list(LABEL.finditer(text))
            for m, q in zip(cut, cut[1:] + [None]):
                d[m[1].lower()] = text[m.end():q.start() if q else len(text)].strip()
            d["special"] = re.sub(r"(?i)^\s*special\s*:?\s*", "", bars).strip()
    return done


def main():
    man = {r["slug"]: r for r in json.load(open("data/extraction_manifest.json"))}
    res = {}
    for b, rec in man.items():
        if not rec["include"] or rec["line"] != "dh2":
            continue
        d = fitz.open(os.path.join("../Warhammer_40k", rec["path"]))
        have = {n for n in range(len(d)) if re.search(r"(?i)tactical\s*speed\s*:", d[n].get_text())}
        want = sorted({m for n in have for m in (n - 1, n, n + 1) if 0 <= m < len(d)})
        if want:
            res[b] = {n + 1: read(d[n]) for n in want}
    json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else OUT, "w"), ensure_ascii=False, indent=1)
    print({b: sum(i[0] == "vehicle" for p in v.values() for i in p) for b, v in res.items()})


if __name__ == "__main__":
    main()
