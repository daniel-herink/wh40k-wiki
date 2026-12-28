"""read_rule_tables.py -- the tables of the general rules, read from word positions in the PDFs -> data/rule_tables.json.

The text layer runs the cells of these tables together, so rows and columns are taken from the page: columns from the x of the header cells, rows from
the first column. Cells stand centred on their row or start at its top; both are tried, and the one that leaves no line over is taken.
Needs PyMuPDF. Run by hand when a table is added; the build reads the JSON.
"""
import argparse
import json
import re
from pathlib import Path

import fitz

CAPTION = re.compile(r"Table (\d+)\s*[–—-]\s*(\d+)\s*:?\s*(.*)", re.I)
LIG = {"ﬁ ": "fi", "ﬂ ": "fl", "ﬀ ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}


def clean(s):
    for a, b in LIG.items():
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def words_of(pg):
    """Words from single letters. A letter drawn twice on the same spot (shadows, clipped copies) counts once."""
    seen, chars, gap = {}, [], False
    for bl in pg.get_text("rawdict")["blocks"]:
        for ln in bl.get("lines", []):
            if abs(ln["dir"][1]) > 0.1:                      # the upright text on the page edge
                continue
            for sp in ln["spans"]:
                for c in sp["chars"]:
                    x0, y0, x1, y1 = c["bbox"]
                    y = (y0 + y1) / 2
                    if not c["c"].strip():
                        gap = True
                        continue
                    near = [(round(x0) + i, round(y) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
                    if any(abs(x0 - u) < 1.2 and abs(y - v) < 1.2 for n in near for u, v in seen.get((c["c"], n), ())):
                        gap = False
                        continue
                    seen.setdefault((c["c"], (round(x0), round(y))), []).append((x0, y))
                    if x1 - x0 < 0.05 and chars:             # second letter of a ligature: no width, stays behind the first
                        x0 = x1 = chars[-1][0]
                    chars.append((x0, y0, x1, y1, c["c"], sp["size"], len(chars), gap))
                    gap = False
    lines = []
    for c in sorted(chars, key=lambda c: ((c[1] + c[3]) / 2, c[0])):
        y = (c[1] + c[3]) / 2
        if lines and abs(lines[-1][0] - y) < 2.2:
            lines[-1][1].append(c)
        else:
            lines.append([y, [c]])
    out = []
    for _, cs in lines:
        cs.sort(key=lambda c: (round(c[0], 1), c[6]))
        w = None
        for c in cs:
            if w and c[0] - w[2] < 0.13 * c[5] and not (c[7] and c[0] - w[2] > 0.03 * c[5]):
                w[2], w[4] = max(w[2], c[2]), w[4] + c[4]
            else:
                w = [c[0], c[1], c[2], c[3], c[4]]
                out.append(w)
    return out


def page_lines(pg):
    """[(y, words)]"""
    lines = []
    for w in sorted(words_of(pg), key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if lines and abs(lines[-1][0] - y) < 2.2:
            lines[-1][1].append(w)
        else:
            lines.append([y, [w]])
    return [(y, sorted(ws)) for y, ws in lines]


def frames(pg):
    return [r["rect"] for r in pg.get_drawings() if r["rect"].width > 120 and 40 < r["rect"].height < 740 and r["rect"].width < 540]


def captions(pg, font=None):
    """[(number, title, x, y)]; font: the font of the captions, where references to tables would be taken for captions"""
    out, at = [], [(s["bbox"][0], (s["bbox"][1] + s["bbox"][3]) / 2) for b in pg.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if font and font in s["font"]]
    for y, ws in page_lines(pg):
        for i, w in enumerate(ws):
            if re.fullmatch(r"(?i)table", w[4]) and (i == 0 or w[0] - ws[i - 1][2] > 12):
                run = [w]
                for v in ws[i + 1:]:
                    if v[0] - run[-1][2] > 12:
                        break
                    run.append(v)
                m = CAPTION.match(clean(" ".join(v[4] for v in run)))
                if m and (not font or any(abs(x - w[0]) < 6 and abs(v - y) < 6 for x, v in at)):
                    out.append((f"{m[1]}-{m[2]}", m[3], w[0], y))
    return out


def region(pg, x, y, caps):
    """The frame around the caption, cut at the next caption below it."""
    fs = [f for f in frames(pg) if f.x0 - 4 <= x <= f.x1 and f.y0 - 6 <= y <= f.y1]
    box = min(fs, key=lambda f: f.get_area()) if fs else None
    x0, x1, y1 = (box.x0, box.x1, box.y1) if box else (x - 6, pg.rect.width, pg.rect.height - 40)
    below = [cy for _, _, cx, cy in caps if cy > y + 5 and x0 - 4 <= cx <= x1]
    return x0, x1, min([y1, *[b - 6 for b in below]]), bool(box)


def segments(lines, x0, x1, y0, y1, gap):
    out = []
    for y, ws in lines:
        if not y0 < y < y1:
            continue
        segs = []
        for w in ws:
            if not (x0 - 2 <= w[0] and w[2] <= x1 + 6):
                continue
            if segs and w[0] - segs[-1][1] < gap:
                segs[-1][1], segs[-1][2] = w[2], segs[-1][2] + " " + w[4]
            else:
                segs.append([w[0], w[2], w[4]])
        if segs:
            out.append((y, segs))
    return out


def fonts(pg):
    """[(y, x0, font, letters)] of all spans"""
    return [((s["bbox"][1] + s["bbox"][3]) / 2, s["bbox"][0], s["font"], len(s["text"].strip())) for b in pg.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]


def head_lines(segs, spans, x0, x1):
    """Number of leading lines set in another font than most of the table."""
    count, per = {}, []
    for y, _ in segs:
        c = {}
        for sy, sx, f, n in spans:
            if abs(sy - y) < 3 and x0 - 2 <= sx <= x1:
                c[f] = c.get(f, 0) + n
        per.append(max(c, key=c.get) if c else None)
        for f, n in c.items():
            count[f] = count.get(f, 0) + n
    body = max(count, key=count.get)
    n = 0
    while n < len(per) - 1 and per[n] != body:
        n += 1
    return n


def columns(segs, tol=4):
    """x of the columns: where segments start on at least a fifth of the lines (two lines at least)."""
    xs = sorted(s[0] for _, sg in segs for s in sg)
    groups = []
    for x in xs:
        if groups and x - groups[-1][-1] <= tol:
            groups[-1].append(x)
        else:
            groups.append([x])
    need = max(2, len(segs) * 0.12)
    return [g[0] for g in groups if len(g) >= need]


def split(ys, anchors, mode):
    """Cut the lines ys into len(anchors) runs, so that each run is centred on its anchor or starts at it -> (cost, [(from, to)])"""
    n, m, inf = len(ys), len(anchors), float("inf")
    best = [[inf] * (n + 1) for _ in range(m + 1)]
    back = [[0] * (n + 1) for _ in range(m + 1)]
    best[0][0] = 0
    for a in range(1, m + 1):
        for z in range(n + 1):
            for s in range(z + 1):
                if best[a - 1][s] == inf:
                    continue
                c = 3 if s == z else abs((ys[s] + ys[z - 1]) / 2 - anchors[a - 1]) if mode == "centre" else abs(ys[s] - anchors[a - 1])
                if best[a - 1][s] + c < best[a][z]:
                    best[a][z], back[a][z] = best[a - 1][s] + c, s
    out, z = [], n
    for a in range(m, 0, -1):
        out.append((back[a][z], z))
        z = back[a][z]
    return best[m][n], out[::-1]


# columns that cannot be told from the page alone: x of each column; "anchor": the column with one line per row; "head": the header, typed;
# "stop": first words below the table
BY_HAND = {
    "dh1-core-rulebook 1-7": {"cols": [336, 400, 460, 515], "head": ["Home World", "1–4", "5–8", "9–10"], "nhead": 2},
    "dh1-core-rulebook 1-8": {"cols": [336, 385, 435, 483, 522], "head": ["Ag Bonus", "Half Move", "Full Move", "Charge", "Run"], "nhead": 1},
    "dh1-core-rulebook 7-4": {"cols": [88, 165, 245, 300, 505], "head": ["Complexity", "Difficulty", "Modifier", "Example", "Time"], "nhead": 1},
    "dh1-core-rulebook 7-5": {"cols": [54, 138, 190], "head": ["Action", "Type", "Description"], "nhead": 2},
    "dh1-core-rulebook 7-6": {"cols": [336, 375, 408, 437, 468, 508], "head": ["First Hit", "Second", "Third", "Fourth", "Fifth", "Each Additional Hit"], "nhead": 2},
    "dh1-core-rulebook 7-7": {"cols": [360, 470], "nhead": 1},
    "dh1-core-rulebook 7-29": {"cols": [88, 125, 190, 255], "head": ["AB", "Per Minute", "Per Hour", "Per Day†"], "nhead": 1, "stop": "†"},
    "dh1-core-rulebook 7-30": {"cols": [55, 170], "nhead": 1},
    "dh1-core-rulebook 7-31": {"cols": [55, 98, 160, 225], "head": ["Total", "Carry†", "Lift‡", "Push¥"], "nhead": 1, "stop": "†"},
    "rt-corerulebook 9-7": {"cols": [343, 535], "nhead": 1, "anchor": 1},
    "dh1-core-rulebook 1-18": {"cols": [90, 118], "head": ["Roll", "Result"], "nhead": 1},
    "bc-core-rulebook 2-8": {"cols": [95, 160, 224, 278], "head": ["Skill", "Characteristic", "Affiliation", "Page"], "nhead": 1},
    "dh2-core-rulebook 2-5": {"cols": [62, 134, 196, 257], "nhead": 1}, "dh2-core-rulebook 2-9": {"cols": [64, 127, 228], "head": ["D100 Roll", "Prophecy", "Effect"], "nhead": 1},
    "dh1-core-rulebook 5-1": {"cols": [82, 186, 268, 338], "nhead": 1}, "dh1-core-rulebook 5-3": {"cols": [82, 160, 240], "nhead": 1},
    "dh1-core-rulebook 5-4": {"cols": [88, 176, 264, 360, 470], "head": ["Availability", "Below 1,000", "Below 10,000", "Below 100,000", "100,000 or more"], "nhead": 2},
    "dh1-core-rulebook 5-5": {"cols": [82, 160, 216, 272, 330, 386, 442, 500], "head": ["Population", "Very Rare", "Rare", "Scarce", "Average", "Common", "Plentiful", "Abundant"], "nhead": 2},
    "dh1-core-rulebook 1-3": {"cols": [54, 165, 250, 325, 385, 450], "head": ["Characteristic", "Base", "Feral", "Hive", "Imperial", "Void Born"], "nhead": 2},
    "dh1-core-rulebook 1-4": {"cols": [88, 235, 320, 398, 490], "head": ["Career Path", "Feral World", "Hive World", "Imperial World", "Void Born"], "nhead": 2},
    "dh1-core-rulebook 1-10": {"cols": [88, 135, 200, 268, 345, 410, 484], "head": ["Roll", "Description", "Male", "Female", "Description", "Male", "Female"], "nhead": 2},
    "dh1-core-rulebook 1-11": {"cols": [86, 130, 230, 333, 440], "head": ["Roll", "Feral World", "Hive World", "Imperial World", "Void Born"], "nhead": 1},
    "dh1-core-rulebook 1-12": {"cols": [55, 100, 160, 218, 320, 393, 448], "head": ["Roll", "Skin", "Hair", "Eyes", "Skin", "Hair", "Eyes"], "nhead": 2},
    "dh1-core-rulebook 1-13": {"cols": [52, 98, 215, 314, 420], "head": ["Roll", "Feral World", "Hive World", "Imperial World", "Void Born"], "nhead": 1},
    "rt-stars-of-inequity 1-2": {"cols": [57, 106], "head": ["1d10 Roll", "Star Type"], "nhead": 1},
    "rt-stars-of-inequity 1-4": {"cols": [57, 106], "head": ["1d100 Roll", "Station Type"], "nhead": 1},
    "rt-stars-of-inequity 2-1": {"cols": [339, 385], "head": ["1d10 Roll", "Encounter"], "nhead": 1},
    "rt-stars-of-inequity 2-19": {"cols": [342, 396], "head": ["1d10 Roll", "Hazard"], "nhead": 1},
    "rt-corerulebook 9-34": {"cols": [95, 135], "head": ["Profit Factor", "Examples"], "nhead": 2},
    "rt-corerulebook 9-36": {"cols": [343, 503], "head": ["Component", "Modifier"], "nhead": 2, "anchor": 1},
    "bc-core-rulebook 7-1": {"cols": [99, 178, 222, 317], "nhead": 1},
    "bc-core-rulebook 7-4": {"cols": [296, 440], "nhead": 1, "anchor": 1},
    "bc-core-rulebook 7-5": {"cols": [99, 150, 210], "head": ["Difficulty", "Skill Modifier", "Example"], "nhead": 1},
    "bc-core-rulebook 9-9": {"cols": [48, 99], "head": ["CP Level", "Infamy Bonus"], "nhead": 3},
    "bc-core-rulebook 9-13": {"cols": [99, 463], "nhead": 1, "anchor": 1},
    "ow-core-rulebook 8-1": {"cols": [52, 132, 182, 276], "nhead": 1, "anchor": 1},
    "ow-core-rulebook 8-4": {"cols": [52, 197], "nhead": 1, "anchor": 1},
    "ow-core-rulebook 8-5": {"cols": [103, 155, 213], "head": ["Difficulty", "Skill Modifier", "Example"], "nhead": 1},
    "dh2-core-rulebook 5-2": {"cols": [324, 440], "head": ["Craftsmanship level", "Requisition and repair modifier"], "nhead": 3},
    "dh2-core-rulebook 7-4": {"cols": [324, 458], "nhead": 1, "anchor": 1},
    "dh2-core-rulebook 7-26": {"cols": [323, 368, 424, 482], "head": ["Sum of SB and TB", "Max carrying weight", "Max lifting weight", "Max pushing weight"], "nhead": 3},
    "dh2-core-rulebook 8-11": {"cols": [67, 109], "head": ["Roll", "Result"], "nhead": 2},
}


# read from the page images: cells the positions leave unclear. Every word is checked against the page.
TYPED = {
    "rt-battlefleetkoronus 1-1": (["Torpedoes", "Speed", "Damage", "Crit Rating", "Range"], [
        ["Plasma", "10", "2d10+14", "10", "60"],
        ["Boarding", "10", "2d10+11", "–", "60"],
        ["Melta", "10", "2d10+15", "9+", "60"],
        ["Virus", "10", "2d10+10", "–", "60"],
        ["Vortex", "10", "2d10+5", "6+", "60"]]),
    "rt-battlefleetkoronus 1-3": (["Type", "Craft Rating", "Speed (VUs)", "Squadron Size", "Special Rules"], [
        ["Fury Interceptor (Imperial)", "+10", "10", "20", "Durable: When checking for Squadron losses, a Fury squadron reduces its losses by one to a minimum of zero or gains a +5 bonus on the Upkeep Test."],
        ["Starhawk Bomber (Imperial)", "+0", "6", "10", "Durable: When checking for Squadron losses, a Starhawk squadron reduces its losses by one to a minimum of zero or gains a +5 bonus on the Upkeep Test."],
        ["Shark Assault Boat (Imperial)", "+5", "10", "8", "–"],
        ["Swiftdeath Fighter (Chaos)", "+10", "11", "30", "Fragile: When checking for Squadron losses, a Swiftdeath squadron increases its losses by one to the squadron maximum or suffers –5 penalty on the Upkeep Test."],
        ["Doomfire Bomber (Chaos)", "+0", "7", "15", "Fragile: When checking for Squadron losses, a Doomfire squadron increases its losses by one to the squadron maximum or suffers –5 penalty on the Upkeep Test."],
        ["Dreadclaw Assault Boat (Chaos)", "+5", "11", "15", "–"],
        ["Darkstar Fighter (Eldar)", "+15", "12", "12", "Master Pilots: Eldar Darkstar squadrons do not suffer a penalty if their squadron is below half-strength."],
        ["Eagle Bomber (Eldar)", "+6", "9", "6", "Master Pilots: Eldar Eagle squadrons do not suffer a penalty if their squadron is below half-strength."],
        ["Bloodflayer (Rak’Gol)", "+8 (+4)", "9", "15", "Multi-purpose craft: The Bloodflayer is designed as both an interceptor and an assault craft, but is far better as an assault craft. The Bloodflayer can be launched as a fighter or assault craft, but when used as a fighter, its Rating drops to +4."],
        ["Fighta-bommerz (Ork)", "+8 (+5)", "8", "25", "Multi-purpose craft: The Fighta-bomma is “designed” as both an interceptor and bomber. When used as a bomber, its Rating drops to +5."],
        ["Assault Boats (Ork)", "+8", "10", "15", "–"]]),
    "rt-battlefleetkoronus 1-4": (["Craftsmanship Level", "Power Modifier", "Space Modifier", "SP Modifier", "Morale Modifier"], [
        ["Poor", "-2 to Generated Power or +1 to Power Consumed", "+1", "-1", "-1d5"],
        ["Common", "0", "0", "0", "0"],
        ["Good (choose either Power or Space Modifier but not both)", "+1 to Generated Power or -1 to Power Consumed", "-1", "+1", "+1"],
        ["Best", "+1 to Generated Power or -1 to Power Consumed", "-1", "+2", "+1d5"]]),
    "rt-battlefleetkoronus 1-5": (["Craftsmanship Level", "Strength Modifier", "Damage Modifier", "Crit Rating Modifier", "Range Modifier", "Space Modifier", "SP Modifier", "Morale Modifier"], [
        ["Poor (chose any 2)", "-1", "-1", "+1", "-1", "+1", "-1", "-1d5"],
        ["Common", "0", "0", "0", "0", "0", "0", "0"],
        ["Good (choose any 1)", "0", "+1", "0", "+1", "-1", "+1", "+1"],
        ["Best (chose any 2)", "+1", "+1", "-1", "+1", "-1", "+2", "+1d5"]]),
    "rt-battlefleetkoronus 1-6": (["Components", "Availability"], [
        ["Supplemental Components costing 1 SP, Essential Components", "Scarce"],
        ["Supplemental Components costing 2 SP, Essential Components costing +1 SP", "Rare"],
        ["Supplemental Components costing 3 SP, Essential Components costing +2 SP", "Very Rare"],
        ["Supplemental Components costing 4 SP, Essential Components costing +3 SP", "Extremely Rare"],
        ["Supplemental Components costing 5 SP, Essential Components costing +4 SP", "Near Unique"],
        ["Supplemental Components costing 6 SP, Essential Components costing +5 SP", "Unique"],
        ["Archeotech Components", "Extremely Rare"],
        ["Xenotech Components", "Near Unique"]]),
    "rt-corerulebook 9-1": (["Type of Skill", "Effect on Skill Test"], [
        ["Untrained Basic Skill", "Test at half Characteristic (round down)"], ["Untrained Advanced Skill", "Cannot perform a test with this Skill"],
        ["Trained Basic or Advanced Skill", "Test at full Characteristic"], ["Mastered Basic or Advanced Skill", "Test at full Characteristic +10 or +20"]]),
    "rt-corerulebook 9-36": (["Component", "Modifier"], [
        ["War (macrobatteries, lances, torpedoes)", "–30"], ["Etheric (auspex, vox-networks, communications)", "–20"],
        ["Power (warp drive, generatorium, void-shields)", "–10"], ["Structure (holds, observatories, armour, special structures)†", "+0"]]),
    "bc-core-rulebook 7-5": (["Difficulty", "Skill Modifier", "Example"], [
        ["Easy", "+30", "Attacking a Surprised or Unaware target. Shooting a Massive target. Shooting a target at Point Blank Range."],
        ["Routine", "+20", "Melee attacks against a foe who is outnumbered three to one or more. Attacking a Stunned opponent. Shooting an Enormous target."],
        ["Ordinary", "+10", "Melee attacks against a foe who is outnumbered two to one. Attacking a Prone opponent with a melee weapon. Attacking from higher ground. Shooting a Hulking target. Shooting a target at Short Range."],
        ["Challenging", "+0", "A Standard Attack."],
        ["Difficult", "–10", "Any test whilst Fatigued. Attacking or Dodging whilst in the mud or heavy rain. Shooting a target at Long Range. Shooting a Prone target. Shooting a Scrawny target."],
        ["Hard", "–20", "Shooting into melee combat. Dodging whilst Prone. Making an unarmed attack against an armed opponent. Melee attacks in darkness. Shooting at a target in fog, mist or shadow. Shooting a Puny target. Using a weapon without the correct Talent."],
        ["Very Hard", "–30", "Attacking or Dodging in deep snow. Firing a heavy weapon that has not been Braced. Shooting a Minuscule target. Shooting a target at Extreme range. Shooting at a completely concealed target. Shooting at a target in darkness."]]),
    "bc-core-rulebook 9-9": (["CP Level", "Infamy Bonus"], [
        ["0-20", "The Heretic immediately removes all levels of Fatigue he is currently suffering.<br>The Heretic immediately heals 1d5 Wounds, and any Critical Damage (though the effects of any Critical Damage or Critical Hits are not removed).<br>The Heretic may add a +10 bonus to a single Test before rolling."],
        ["21-60", "The Heretic immediately heals 1d5+1 Wounds and any Critical Damage (though the effects of any Critical Damage or Critical Hits are not removed).<br>The Heretic may reroll any failed Characteristic Test, using the same penalties and bonuses as the original Test. He must use the results of the second roll. Only one re-roll per Test is allowed.<br>The Heretic may add one Degree of Success to a successful Test."],
        ["61-100", "The Heretic immediately heals 1d10 Wounds and any Critical Damage (though the effects of any Critical Damage or Critical Hits are not removed).<br>The Heretic rolls a 10 for his Initiative Roll.<br>The Heretic immediately recovers from being Stunned."]]),
    "dh2-core-rulebook 8-4": (["The Acolytes are trying to…", "3 Degrees of Failure", "1 Degree of Failure", "1 Degree of Success", "3 Degrees of Success"], [
        ["Monitor suspected cultists of the Amethyst Hand to determine if the cult realises it is under investigation. (Awareness test)",
         "The Acolyte accidentally tails the wrong person. The players (wrongly) believe that the cult is unaware of them, and so are not prepared for the next day’s attack.",
         "The Acolyte ends his attempted surveillance prematurely, incorrectly determining that he is about to be discovered or even attacked.",
         "The Acolyte tails the cultist to a meeting of the Amethyst Hand and learns that the cult is indeed aware that someone is investigating them. The Subtlety bonus is 2.",
         "Additionally, the Acolyte overhears the cultists making plans to preemptively strike against the Acolytes."],
        ["Ask around the local taverns and markets to check if anyone is aware of their presence. (Inquiry test)",
         "The GM tells the players that their Subtlety bonus is 1 (when it is really 4); the Acolytes believe that their activities are well-known, causing them to act hastily and recklessly.",
         "After a day, the Acolytes are no wiser. Unfortunately, their reputation as generous spenders and drinkers spreads, decreasing their Subtlety.",
         "Spending a day prowling the local taverns, the Acolytes determine that their presence is mostly unknown. Their current Subtlety bonus is 4.",
         "The Acolytes also discover the name of a certain person who is looking for them—a new potential lead."]]),
}
# single cells: (table, first cell of the row as read) -> the row
ROWS = {
    ("bc-core-rulebook 7-1", "Brace Heavy Weapon Half"): ["Brace Heavy Weapon", "Half", "Miscellaneous", "Prepare to fire a heavy weapon."],
    ("bc-core-rulebook 7-1", "Tactical Advance"): ["Tactical Advance", "Full", "Concentration, Movement", "Move from cover to cover."],
    ("ow-core-rulebook 8-1", "Standard Attack"): ["Standard Attack", "Half", "Attack, Melee or Ranged", "+10 to WS or BS, make one melee or ranged attack."],
    ("dh2-core-rulebook 7-1", "Stand/Mount/"): None,
    ("dh2-core-rulebook 7-1", "Dismount"): ["Stand/Mount/Dismount", "Half", "Movement", "Stand up from being Prone, mount or dismount a riding beast, enter or leave a vehicle, or move within a vehicle."],
    ("bc-core-rulebook 9-11", "Good"): ["Good", "–10", "Heretek-crafted weapon"],
    ("bc-core-rulebook 9-11", "Best"): ["Best", "–20", "Finely-wrought weapon crafted by a Dark Mechanicus Magos"],
}


def check_words(key, rows, pg):
    """Every word of a typed row must stand on the page."""
    have = re.sub(r"[^a-z0-9]", "", clean(" ".join(w[4] for w in words_of(pg))).lower())
    for r in rows:
        for w in re.findall(r"[A-Za-z0-9]+", " ".join(r).replace("<br>", " ")):
            if w.lower() not in have:
                raise SystemExit(f"{key}: {w!r} is not on the page")


def grid(segs, nhead, cols, anchor=0):
    """-> (header, rows, cost per row)"""
    def col(x):
        return max([k for k, c in enumerate(cols) if x >= c - 5] or [0])
    head = [""] * len(cols)
    for _, sg in segs[:nhead]:
        for s in sg:
            head[col(s[0])] += " " + s[2]
    lines = [[] for _ in cols]
    for y, sg in segs[nhead:]:
        cell = {}
        for s in sg:
            cell[col(s[0])] = cell.get(col(s[0]), "") + " " + s[2]
        for k, x in cell.items():
            lines[k].append((y, x))
    anchors = [y for y, _ in lines[anchor]]
    if not anchors:
        return head, [], 99
    best = None
    for mode in ("centre", "top"):
        cost, cells = 0, []
        for k in range(len(cols)):
            if k == anchor:
                cells.append([clean(x) for _, x in lines[k]])
                continue
            c, runs = split([y for y, _ in lines[k]], anchors, mode)
            cost += c
            cells.append([clean(" ".join(x for _, x in lines[k][a:z])) for a, z in runs])
        if best is None or cost < best[0]:
            best = (cost, [list(r) for r in zip(*cells)], mode)
    return [clean(h) for h in head], best[1], round(best[0] / len(anchors), 1)


PAGES = {"dh1-core-rulebook": [(24, 25), (29, 38), (125, 127), (183, 217)], "rt-corerulebook": [(32, 34), (38, 39), (112, 114), (198, 199), (215, 225), (231, 285)], "rt-battlefleetkoronus": [(9, 20), (78, 79), (116, 116), (126, 126), (140, 140)], "rt-stars-of-inequity": [(9, 93), (101, 118), (121, 123)], "bc-core-rulebook": [(36, 45), (72, 79), (234, 259), (276, 278), (305, 310), (349, 351)],
         "ow-core-rulebook": [(30, 40), (101, 109), (162, 164), (241, 272)], "dh2-core-rulebook": [(21, 27), (32, 32), (81, 86), (141, 143), (216, 250), (265, 295)]}

STARTS = {"rt-stars-of-inequity 1-8": [["No Features", "Large Asteroid", "Lesser Moon", "Moon"], ["No Features", "Planetary Rings (Debris)", "Planetary Rings (Dust)", "Lesser Moon", "Moon"]],
          "rt-stars-of-inequity 1-12": [["Inhospitable", "Trapped Water", "Liquid Water", "Limited Ecosystem", "Verdant"]]}
CAPTION_FONT = {"rt-stars-of-inequity": "REQUIEM"}


HEADS = {
    "dh1-core-rulebook 1-6": ["Home World", "Wounds"], "dh1-core-rulebook 7-1": ["Characteristic", "Example Tests"], "dh1-core-rulebook 7-3": ["Difficulty", "Test Modifier"],
    "dh1-core-rulebook 7-8": ["Difficulty", "Skill Modifier", "Example"], "dh1-core-rulebook 7-9": ["Size", "Modifier"], "dh1-core-rulebook 7-28": ["AB", "Half Move", "Full Move", "Charge", "Run"],
    "rt-stars-of-inequity 3-5": ["1d100 Roll", "Result"], "rt-stars-of-inequity 3-6": ["1d100 Roll", "Result"], "rt-stars-of-inequity 3-7": ["1d5 Roll", "Infrastructure"], "rt-stars-of-inequity 3-11": ["1d100 Roll", "Mishap", "Achievement Points Lost"],
    "rt-stars-of-inequity 3-4": ["Highest of Leader’s Int, Per, or Fel Bonus", "Colony Profit Factor Value Modifier"], "rt-corerulebook 9-10": ["Characteristic", "Effect"], "bc-core-rulebook 9-12": ["Infamy Score", "Example"], "dh2-core-rulebook 7-25": ["Condition", "Modifier"],
    "dh2-core-rulebook 8-12": ["ISP Total", "Degree of Madness", "Trauma Modifier", "Disorder"], "dh2-core-rulebook 8-13": ["Roll", "Result"],
    "rt-corerulebook 5-1": ["Availability", "<1,000", "<10,000", "<100,000", "100,000+"], "rt-corerulebook 5-2": ["Availability", "10 million +", "< 10 million", "< 1 million", "< 100,000", "< 10,000"],
    "rt-corerulebook 5-3": ["Craftsmanship", "Time Taken"],
    "dh1-core-rulebook 1-9": ["Career", "Throne Gelt"], "dh1-core-rulebook 1-19": ["Roll", "Primitive", "Low", "High", "Archaic", "Informal"], "rt-corerulebook 1-5": ["Roll", "Profit Factor", "Ship Points", "Example"],
    "ow-core-rulebook 1-7": ["Sum of SB and TB", "Max Carrying Weight", "Max Lifting Weight", "Max Pushing Weight"], "ow-core-rulebook 6-2": ["Availability", "Company or Less", "Single Regiment", "Multiple Regiments"],
}
ABOVE = {"rt-corerulebook 5-1": "Difficulty by Population", "rt-corerulebook 5-2": "Size of Population", "dh1-core-rulebook 5-4": "Difficulty by Population",      # a header over several columns
         "dh1-core-rulebook 5-5": "Difficulty by Population (Base Time by Availability)"}
PARTS = {"Action": 3, "Amount": 3, "Craftsmanship": 3, "Time Spent in Front": 2, "Front Active": 2, "War Conditions": 2}      # first cell of a header inside a table


def finish(key, v):
    """Headers, footnotes and parts: -> the table with "parts": [(subtitle, head, rows)] and "notes"."""
    head, rows, notes = v["head"], [list(r) for r in v["rows"]], []
    if "Critical Effects" in re.sub(r"\s+", " ", v["title"]) or re.search(r"Critical E", v["title"]):
        head = ["Critical Damage", "Critical Effect"]
        v["title"] = re.sub(r"Critical E.*?(?=\s[-–])", "Critical Effects", v["title"])
        v["title"] = next((re.sub(r"[-–] .*", "– " + w, v["title"]) for w in ("Arm", "Body", "Head", "Leg") if re.search(rf"[-–] {w[:3]}", v["title"])), v["title"])
    if not any(head):
        head, rows = rows[0], rows[1:]
    if key == "rt-stars-of-inequity 3-4":                    # header on two lines
        rows = rows[1:]
    if key == "rt-stars-of-inequity 3-7":
        v["title"] = "Infrastructure Requirement"
    first = ""
    if key.startswith("rt-stars-of-inequity") and (m := re.match(r"(.+) (1d100? Roll)$", head[0])):      # the name of the first part above the header
        first, head = m[1], [m[2], *head[1:]]
    if key == "rt-stars-of-inequity 1-19":                   # long names that run into the second column
        rows = [[*r[0].rsplit(" ", 1)] if not r[1] else r for r in rows]
    head = HEADS.get(key, head)
    first = ABOVE.get(key, first)
    if key == "rt-corerulebook 5-3":
        v["title"] = "Craftsmanship and Time Taken"
    if key == "dh2-core-rulebook 5-2":
        v["title"] = "Craftsmanship, Requisition, and Repair"
    rows = [[c.replace("<Expunged>", r"\<Expunged\>") for c in r] for r in rows]
    if key == "dh1-core-rulebook 1-19":                      # an empty column between the first two names
        rows = [[r[0], *[c for c in r[1:] if c]] for r in rows]
    if key == "dh2-core-rulebook 2-5":                       # the daggers stand on lines of their own, above their row
        whole, dagger = [], ""
        for r in rows:
            if r[0] == "†" and not any(r[1:]):
                dagger = "†"
            else:
                whole.append([r[0] + dagger, *r[1:]])
                dagger = ""
        rows = whole
    if key == "bc-core-rulebook 2-8":
        rows = [[*re.match(r"(.+ Lore) (Intelligence)$", r[0]).groups(), *r[2:]] if not r[1] and r[2] else r for r in rows]
    if key == "dh1-core-rulebook 1-16":                      # the name stands a little higher than the rest of its line
        i = next(i for i, r in enumerate(rows) if r[1].endswith(" Shrine World:"))
        rows[i][1], rows[i + 1][1] = rows[i][1].removesuffix(" Shrine World:"), "Shrine World: " + rows[i + 1][1]
    if key == "rt-corerulebook 1-5":
        v["title"] = "Starting Profit Factor and Ship Points"
    if "Names" in v["title"]:                                # "Re-roll on Table ..." across all columns
        rows = [[r[0], " ".join(c for c in r[1:] if c), *[""] * (len(r) - 2)] if sum(map(bool, r)) < 3 else r for r in rows]
    rows = [[*r[0].split(" ", 1), *r[2:]] if key == "ow-core-rulebook 3-21" and not r[1] else r for r in rows]
    if head[0].endswith((" AB", " AGB")):
        head = [head[0].split()[-1], *head[1:]]
    head = [(h.title() if key.startswith("dh2-core-rulebook 2-") else h.capitalize()) if h.isupper() and len(h) > 3 else h for h in head]
    if key == "dh1-core-rulebook 1-6":
        rows = [[a, b + c] for a, b, c in rows]
    if head[:2] == ["Difficulty", "Skill Modifier"]:
        rows = [[*re.match(r"(.+?) ([+–]\d+)$", r[0]).groups(), *r[2:]] if not r[1] else r for r in rows]
    if key == "rt-corerulebook 8-12":                        # labels on three lines, centred on their rows
        whole = []
        for r in rows:
            if r[0] in ("Drive", "Explosion"):
                whole[-1] = [whole[-1][0] + " " + r[0], (whole[-1][1] + " " + r[1]).strip()]
            else:
                whole.append(r)
        rows = whole
    if key == "bc-core-rulebook 9-13":
        i = next(i for i, r in enumerate(rows) if r[0].startswith("Having damaged"))
        rows[i - 1:i + 2] = [[rows[i][0], " ".join(r[1] for r in rows[i - 1:i + 2])]]
    while rows and (rows[-1][0].startswith(("†", "FP=", "FB=")) or key == "dh1-core-rulebook 5-2" and not rows[-1][1]):
        notes.insert(0, " ".join(c for c in rows.pop() if c))
    if key == "rt-stars-of-inequity 1-27":                   # footnotes on four lines
        i = next(i for i, r in enumerate(rows) if r[0].startswith("†These"))
        notes = re.split(r" (?=††)", " ".join(r[0] for r in rows[i:]))
        rows = rows[:i]
    if key == "rt-stars-of-inequity 1-7":
        i = next(i for i, r in enumerate(rows) if r[1].startswith("High Gravity"))
        if rows[i][2]:
            raise SystemExit(f"{key}: the empty cell is filled now: {rows[i]}")
        rows[i][1] = rows[i][1].replace(" 1d5–1 (Minimum 1) ", " ")
        rows[i][2] = "1d5–1 (Minimum 1)"                     # stands a line too high for its row; read from the page image
    if key in ("dh1-core-rulebook 1-10", "dh1-core-rulebook 1-12"):      # two worlds side by side, two below each other
        rows = [[re.sub(r" ?—(?:Imperial World|Void Born)—", "", c) for c in r] for r in rows]      # the lower captions end up in the row above
        rows = [r for r in rows if any(r)]
        i = next(i for i, r in enumerate(rows) if r[0] == "Roll")
        if i != 5 or len(rows) != 11 or not all(all(r) for r in rows):
            raise SystemExit(f"{key}: {rows}")
        v.update(head=head[:4], notes=[], parts=[[w, head[:4], [[r[0], *r[a:a + 3]] for r in rs]] for w, rs, a in (
            ("Feral World", rows[:i], 1), ("Hive World", rows[:i], 4), ("Imperial World", rows[i + 1:], 1), ("Void Born", rows[i + 1:], 4))])
        v["rows"] = [r for p in v["parts"] for r in p[2]]
        return v
    parts, sub = [[first, head, []]], ""
    for n, r in enumerate(rows):
        if first and n + 1 < len(rows) and re.fullmatch(r"1d100? Roll", rows[n + 1][0]):
            sub = r[0]
        elif first and re.fullmatch(r"1d100? Roll", r[0]):
            parts.append([sub, r if all(r) else [a or b for a, b in zip(r, head)], []])
        elif not any(r[1:]) and key == "dh1-core-rulebook 7-5":
            sub = r[0]
        elif r[0] in PARTS and r[1] in ("Type", "Modifier"):
            parts.append([sub, r[:PARTS[r[0]]], []])
        else:
            parts[-1][2].append(r[:len(parts[-1][1])])
    if key in STARTS:                                        # rows of unequal height: cut where the results begin
        for p, starts in zip(parts, STARTS[key]):
            t = " ".join(r[1] for r in p[2])
            at = [m.start() for s in starts if (m := re.search(rf"(?:^|(?<=\. )){re.escape(s)}:", t))] + [len(t)]
            if len(starts) != len(p[2]) or len(at) != len(starts) + 1 or at != sorted(at) or at[0]:
                raise SystemExit(f"{key}: results not found: {at}")
            p[2][:] = [[r[0], t[a:z].strip()] for r, a, z in zip(p[2], at, at[1:])]
    v.update(head=head, rows=rows, notes=notes, parts=parts)
    v["rows"] = [r for p in parts for r in p[2]]
    if any(len(r) != len(p[1]) for p in parts for r in p[2]) or any("" in p[1] for p in parts):
        raise SystemExit(f"{key}: rows and header do not agree: {head}")
    return v


def by_alignment(segs):
    """Black Crusade, Advances by Alignment: five blocks with lists of unequal length in five columns; blocks and columns by position."""
    names = [("Khorne", 185), ("Nurgle", 290), ("Slaanesh", 400), ("Tzeentch", 517), ("Unaligned", 999)]
    cells = {n: [[], [], [], [], []] for n, _ in names}
    for y, sg in segs[1:]:
        for a, _, t, *_ in sg:
            n = next(n for n, z in names if y < z)
            cells[n][sum(a >= x for x in (140, 205, 280, 378, 482)) - 1 if a >= 140 else 0].append(t) if a >= 140 else cells.setdefault("", []).append(t)
    cells = {n: [[clean(t) for t in xs] for xs in c] if n else c for n, c in cells.items()}
    if cells.pop("") != [n for n, _ in names]:
        raise SystemExit("bc-core-rulebook 2-5: alignments not found")
    rows = [[n, ", ".join(c[0]), ", ".join(c[1]), ", ".join(c[2] + c[3] + c[4]).replace("Blasphemous, Incantation", "Blasphemous Incantation")] for n, c in cells.items()]
    return ["Alignment", "Characteristic", "Skills", "Talents"], rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--pdf-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--book", help="read only this book again and keep the other tables of --out")
    args = ap.parse_args()
    man = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    out = {k: v for k, v in json.loads(args.out.read_text()).items() if k.split()[0] != args.book} if args.book else {}
    for b, rs in PAGES.items():
        if args.book and b != args.book:
            continue
        d = fitz.open(args.pdf_root / man[b]["path"])
        for p in (p for a, z in rs for p in range(a, z + 1)):
            pg = d[p - 1]
            caps, lines, spans = captions(pg, CAPTION_FONT.get(b)), page_lines(pg), fonts(pg)
            for num, title, x, y in caps:
                if re.match(r"[a-z]", title) or re.search(r"\.$| lists | will ", title):       # a sentence that starts with the name of a table
                    continue
                x0, x1, y1, framed = region(pg, x, y, caps)
                segs = segments(lines, x0, x1, y + 5, y1, 7)
                if f"{b} {num}" == "bc-core-rulebook 2-5":
                    head, rows = by_alignment(segs)
                    out[f"{b} {num}"] = finish(f"{b} {num}", {"page": p, "title": title, "head": head, "rows": rows, "cost": 0})
                    continue
                if not framed or len(segs) < 3:
                    continue
                h = BY_HAND.get(f"{b} {num}", {})
                stop = next((i for i, (_, sg) in enumerate(segs) if h.get("stop") and sg[0][2].startswith(h["stop"])), len(segs))
                segs, n = segs[:stop], h.get("nhead") or head_lines(segs, spans, x0, x1)
                cols = h.get("cols") or columns(segs[n:])
                if f"{b} {num}" == "dh1-core-rulebook 1-18":  # the roll runs into the result
                    segs = [(sy, [[s[0], s[0] + 24, m[1]], [122, s[1], m[2]]] if len(sg) == 1 and (m := re.match(r"(\d\d–\d\d) (.+)", (s := sg[0])[2])) else sg) for sy, sg in segs]
                if not cols:
                    continue
                head, rows, cost = grid(segs, n, cols, h.get("anchor", 0))
                head = h.get("head", head)
                key = f"{b} {num}"
                if key in TYPED:
                    head, rows, cost = *TYPED[key], 0
                    check_words(key, rows, pg)
                fixed = [ROWS.get((key, r[0]), r) for r in rows]
                check_words(key, [r for r in fixed if r and r not in rows], pg)
                rows = [[c.replace("The armi is", "The arm is") for c in r] for r in fixed if r]
                if re.search(r"\(Cont", title):                # the second page of a table
                    first, more = out[key], finish(key, {"title": title, "head": head, "rows": rows})
                    first["parts"][-1][2].extend(more["rows"])
                    first["rows"] = [r for q in first["parts"] for r in q[2]]
                    continue
                out[key] = {"page": p, "title": title, "head": head, "rows": rows, "cost": cost}
                finish(key, out[key])
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(out)} tables")


if __name__ == "__main__":
    main()
