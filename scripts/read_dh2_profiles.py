"""read_dh2_profiles.py -- NPC blocks of the DH2 books, read by position. Writes dh2_profiles.json to the scratch folder.

A block is a figure with numbers around it; every number stands at a fixed distance from the word "WS".
Needs PyMuPDF. Not part of the build yet.
"""
import json
import os
import re

import fitz

SC = os.path.expanduser("~/.hermes/cache/scratch/")
CHARS = {"WS": (4, 10), "BS": (34, 10), "S": (61, 10), "T": (4, 36), "Ag": (33, 36), "Int": (61, 36), "Per": (4, 61), "WP": (34, 61), "Fel": (61, 61), "Ifl": (34, 86)}
ARMOUR = {"Head": (-72, -4), "Right Arm": (-113, 23), "Left Arm": (-32, 23), "Body": (-72, 45), "Right Leg": (-97, 78), "Left Leg": (-49, 78)}
TOTAL = {"Head": (-68, 4), "Right Arm": (-109, 30), "Left Arm": (-29, 29), "Body": (-68, 53), "Right Leg": (-94, 85), "Left Leg": (-46, 85)}
MOVE = ["Half", "Full", "Charge", "Run", "Threat"]
VALUE = re.compile(r"\d+|[–—-]+")


def nearest(words, x, y, dx=9, dy=5):
    hits = [(abs(w[0] - x) + abs(w[1] - y), w[4]) for w in words if abs(w[0] - x) <= dx and abs(w[1] - y) <= dy and VALUE.fullmatch(w[4])]
    return min(hits)[1] if hits else None


def main():
    man = {r["slug"]: r for r in json.load(open("data/extraction_manifest.json"))}
    out = []
    for b, rec in man.items():
        if not rec["include"] or rec["line"] != "dh2":
            continue
        for n, page in enumerate(fitz.open(os.path.join("../Warhammer_40k", rec["path"])), 1):
            words = page.get_text("words")
            for h in (w for w in words if w[4] == "WS"):
                x, y = h[0], h[1]
                if not any(w[4] == "BS" and abs(w[1] - y) < 3 and 20 < w[0] - x < 40 for w in words):
                    continue
                at = lambda d: {k: nearest(words, x + a, y + c) for k, (a, c) in d.items()}  # noqa: E731
                bar = sorted((w for w in words if -146 < w[0] - x < 90 and 105 < w[1] - y < 116), key=lambda w: w[0])
                text = " ".join(w[4] for w in bar)
                move = {k: (m[1] if (m := re.search(rf"(?i)\b{k} (\S+)", text)) else None) for k in MOVE}
                title = " ".join(w[4] for w in sorted((w for w in words if -135 < w[0] - x < 72 and -40 < w[1] - y < -16), key=lambda w: (round(w[1] / 6), w[0])))
                out.append({"book": b, "page": n, "x": round(x), "y": round(y), "title": title, "badge": nearest(words, x + 75, y - 22),
                            "chars": at(CHARS), "armour": at(ARMOUR), "total": at(TOTAL), "move": move})
    json.dump(out, open(SC + "dh2_profiles.json", "w"), ensure_ascii=False, indent=1)
    print(len(out), "blocks")


if __name__ == "__main__":
    main()
