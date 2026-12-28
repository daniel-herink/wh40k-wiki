"""ocr_tables.py OCR_DIR OUT_MD -- turn OCR boxes of a book's image-only tables into markdown tables. OUT_MD is
data/ocr_tables/SLUG.md; the specs below are for dw-corerulebook, KORONUS for rt-thekoronusbestiary.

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
FIXES = [(138, "itselflargely", "itself—largely"), (280, "0⁻6", "9-0"), (213, "+24", "+2†"), (213, "÷", "‡"), (223, "To aand", "Tooth and"), (33, "proud", "Proud"),
         (207, "−", "-"), (75, "006", "900"), (67, "Talented (Drive [Ground Vehicles]", "Talented (Drive [Ground Vehicles])"),
         (189, "66-16", "91-99"),
         (193, "+6", "9+"), (132, "Blod Sadd Side", "Blood Soaked Tide"), (132, "TJoxic", "Toxic"),
         (192, "relative strength'", "relative strength")]
# (page, y range, text): whole boxes misread beyond repair, retyped from the page image
RETYPE = [(254, "add  ", "addition to losing his hair, he is blinded for 1d10 Rounds and takes 3 levels of Fatigue."),
          (259, "10", "10+")]
# labels the OCR missed: page, height, left edge, text
MISSED = [(163, 477, 99, "7"), (206, 619, 48, "1"), (218, 316, 165, "1"), (218, 450, 165, "1"), (223, 176, 487, "2"),
          (138, 96, 56, "1")]
# tables whose row label stands beside the first line of its group, not its middle: heights where the rows start
BANDS = {"Table 8–4: Combat Difficulty Summary": [72, 132, 212, 328, 340, 424, 542]}
# whole tables retyped from the page image: title -> header, rows
WHOLE = {"Table 5–3: Craftsmanship and Requisition Costs": (["Craftsmanship Upgrade", "Requisition Multiplier", "Renown Requirement"],
         [["Common to Exceptional", "x 1.5", "Respected"], ["Exceptional to Master", "x 1.5", "Distinguished"], ["Common to Master", "x 2", "Distinguished"]])}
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
# rules tables; boxes that run over a column edge are split there
RULES = [
    (70, "Deathwatch Apothecary Characteristic Advances", ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"],
     480, 591, [46, 138, 231, 323, 415], 480, 0, ""),
    (74, "Deathwatch Assault Marine Characteristic Advances", ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"],
     391, 502, [46, 138, 231, 323, 415], 480, 0, ""),
    (78, "Deathwatch Devastator Marine Characteristic Advances", ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"],
     421, 532, [46, 138, 231, 323, 415], 480, 0, ""),
    (82, "Deathwatch Librarian Characteristic Advances", ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"],
     428, 539, [46, 138, 231, 323, 415], 480, 0, ""),
    (86, "Deathwatch Tactical Marine Characteristic Advances", ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"],
     440, 551, [46, 138, 231, 323, 415], 480, 0, ""),
    (90, "Deathwatch Techmarine Characteristic Advances", ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"],
     73, 184, [46, 138, 231, 323, 415], 480, 0, ""),
    (123, "Luminen Charge Difficulty", ["Difficulty", "Example"],
     188, 298, [98, 170], 300, 0, ""),
    (164, "Table 5–13: Power Unit Critical Effects", ["Critical Damage", "Result"],
     569, 725, [46, 91], 262, 0, ""),
    (191, "Astrotelepathy Range", ["Psy Rating", "Result"],
     639, 738, [98, 159], 320, 0, ""),
    (386, "Random Encounters", ["Total Score", "Encounter"],
     608, 738, [46, 104], 560, 0, ""),
    (11, "Table A–1: Percentage Roll Examples", ["“Tens” Die", "“Ones” Die", "Result"],
     672, 735, [98, 169, 240], 330, 0, ""),
    (27, "Table 1–1: Specialities", ["Speciality", "Description", "Page", "Restrictions"],
     566, 740, [346, 397, 476, 504], 600, 2, ""),
    (28, "Table 1–2: Fate Points", ["Dice Result", "Fate Points"],
     574, 618, [46, 153], 280, 0, ""),
    (28, "Table 1–3: Movement in Metres per Round", ["Ag Bonus", "Half Move", "Full Move", "Charge", "Run"],
     84, 210, [294, 344, 395, 444, 483], 570, 0, ""),
    (33, "Table 1–10: Example Demeanours", ["D10 Roll (Optional)", "Name", "Description"],
     386, 740, [346, 395, 448], 570, 0, ""),
    (35, "Table 1–11: Space Marine Names", ["1d10 Roll", "Black Templar", "Blood Angel", "Dark Angel", "Space Wolf", "Storm Warden", "Ultramarine"],
     280, 405, [98, 152, 221, 287, 352, 418, 484], 560, 0, ""),
    (59, "Table 2–2: Ranks", ["Rank", "XP Level"],
     72, 172, [98, 204], 330, 0, ""),
    (102, "Table 3–3: Scholastic Lore", ["Degrees of Success", "Result"],
     231, 335, [295, 381], 560, 0, ""),
    (104, "Table 3–4: Psyniscience", ["Degrees of Success", "Result"],
     383, 490, [295, 381], 560, 0, ""),
    (135, "Table 4–4: Size", ["Size", "Modifier", "Concealment", "Base Movement"],
     598, 668, [344, 383, 427, 488], 570, 0, ""),
    (140, "Table 5–1: Availability and Requisition", ["Availability", "Requisition Point Range"],
     386, 525, [46, 146], 280, 0, ""),
    (141, "Table 5–2: Renown", ["Renown Rating", "Renown Rank"],
     72, 240, [98, 173], 330, 0, ""),
    (141, "Table 5–3: Craftsmanship and Requisition Costs", ["Craftsmanship Upgrade", "Requisition Multiplier"],
     700, 740, [99, 250], 330, 0, ""),
    (144, "Table 5–4: Haywire Field Effects", ["Roll", "Field Strength"],
     588, 740, [46, 85], 520, 0, ""),
    (179, "Table 5–21: Cybernetic Replacement Craftsmanship", ["Renown Rating", "Craftsmanship"],
     84, 210, [346, 421], 565, 0, ""),
    (204, "Table 7–1: Skill Tests", ["Type of Skill", "Effect on Skill Test"],
     72, 170, [47, 153], 280, 0, ""),
    (204, "Table 7–2: Characteristics Tests", ["Characteristic", "Example Tests"],
     334, 530, [46, 110], 280, 0, ""),
    (205, "Table 7–3: Test Difficulty", ["Difficulty", "Test Modifier"],
     72, 232, [97, 204], 330, 0, ""),
    (206, "Table 7–4: Structured Time Movement (Metres/Round)", ["AB", "Half Move", "Full Move", "Charge", "Run"],
     600, 735, [48, 68, 120, 169, 213], 280, 1, ""),
    (206, "Table 7–5: Narrative Time Movement", ["AB", "Per Minute", "Per Hour", "Per Day†"],
     155, 290, [294, 347, 400, 454], 565, 0, "† Assumes 10 hours of walking."),
    (207, "Table 7–6: Treacherous Environment Agility Modifiers", ["Condition", "Difficulty"],
     613, 738, [98, 204], 330, 0, ""),
    (209, "Table 7–7: Carrying, Lifting & Pushing Weights", ["Sum of SB and TB", "Max Carrying Weight", "Max Lifting Weight", "Max Pushing Weight"],
     108, 368, [345, 399, 452, 506], 570, 0, ""),
    (213, "Table 7–8: Cohesion Modifiers", ["Modifier", "Cohesion Bonus"],
     72, 134, [98, 204], 330, 0, "† Only the highest applies. ‡ Only the highest applies."),
    (214, "Table 7–9: Support Range", ["Rank", "Support Range"],
     667, 740, [294, 402], 560, 0, ""),
    (217, "Table 7–10: Codex Solo Mode Abilities", ["Name", "Required Rank", "Effects"],
     218, 336, [98, 169, 220], 330, 0, ""),
    (218, "Table 7–11: Chapter Solo Mode Abilities", ["Chapter", "Name", "Required Rank", "Effects"],
     225, 462, [47, 105, 164, 211], 280, 0, ""),
    (222, "Table 7–12: Codex Attack Patterns", ["Name", "Action", "Cost", "Sustained"],
     72, 146, [294, 350, 405, 459], 560, 0, ""),
    (223, "Table 7–13: Chapter Attack Patterns", ["Chapter", "Name", "Action", "Cost", "Sustained"],
     72, 212, [346, 394, 447, 486, 512], 560, 2, ""),
    (224, "Table 7–14: Codex Defensive Stances", ["Name", "Action", "Cost", "Sustained"],
     372, 447, [46, 107, 161, 209], 280, 0, ""),
    (225, "Table 7–15: Chapter Defensive Stances", ["Chapter", "Name", "Action", "Cost", "Sustained"],
     156, 282, [346, 403, 447, 482, 511], 560, 2, ""),
    (230, "Table 7–16: Oaths", ["Oath", "Prerequisite", "Benefit", "Squad Mode Abilities"],
     576, 736, [46, 162, 278, 392], 560, 0, ""),
    (232, "Table 7–17: Mission Complications", ["Dice Roll", "Complication"],
     72, 196, [294, 341], 565, 0, ""),
    (238, "Table 8–1: Combat Actions", ["Action", "Type", "Subtype(s)", "Description"],
     72, 541, [46, 125, 168, 263], 560, 0, ""),
    (240, "Table 8–2: Multiple Hits", ["First Hit", "Second Hit", "Third Hit", "Fourth Hit"],
     686, 736, [46, 123, 200, 277], 340, 0, ""),
    (245, "Table 8–3: Hit Locations", ["Roll", "Location"],
     662, 737, [345, 452], 560, 0, ""),
    (248, "Table 8–4: Combat Difficulty Summary", ["Difficulty", "Skill Modifier", "Example"],
     72, 765, [47, 105, 157], 280, 1, ""),
    (248, "Table 8–5: Cover Examples", ["Cover Type", "Armour Points"],
     664, 736, [294, 439], 560, 1, ""),
    (250, "Table 8–6: Target Size Modifiers", ["Size", "Modifier"],
     601, 736, [47, 213], 280, 1, ""),
    (252, "Table 8–7: Effects of Zero Characteristic Score", ["Characteristic", "Effect"],
     84, 312, [294, 367], 565, 0, ""),
    (271, "Table 9–1: Encounter Difficulty", ["Difficulty", "XP Award"],
     72, 159, [345, 451], 560, 0, ""),
    (271, "Table 9–2: Detailed Experience for Missions", ["Objective/Difficulty", "XP Award"],
     662, 737, [346, 451], 560, 0, ""),
    (274, "Table 9–3: Setting Kill Markers", ["Objective Difficulty", "Kill Markers"],
     72, 110, [46, 153], 280, 0, ""),
    (274, "Table 9–4: Setting Requisition", ["Objective/Difficulty", "Requisition"],
     662, 737, [295, 401], 560, 0, ""),
    (277, "Table 9–5: Dispositions by Skill", ["Difficulty", "Modifier", "Charm", "Command", "Deceive", "Intimidate"],
     650, 737, [98, 150, 190, 281, 373, 465], 560, 0, ""),
    (278, "Table 9–6: Fear Test Difficulties", ["Degree of Fear", "Test Modifier"],
     72, 122, [295, 401], 560, 0, ""),
    (278, "Table 9–7: The Shock Table", ["Roll", "Result"],
     458, 735, [46, 86], 560, 0, "Roll a d100 and add +10 for every Degree of Failure."),
    (279, "Table 9–8: The Insanity Track", ["Insanity Points", "Trauma Modifier", "Effect"],
     72, 188, [346, 414, 497], 565, 0, ""),
    (280, "Table 9–9: Battle Trauma", ["Roll", "Battle Trauma"],
     72, 134, [294, 403], 560, 0, ""),
    (360, "Table 13–1: Example Horde Magnitudes", ["Magnitude", "Descriptive Size and Equivalent", "To Hit Modifier"],
     687, 736, [294, 356, 433], 560, 0, ""),
]
SPECS += RULES
_n = 8
for _i, _k in enumerate(("Energy", "Explosive", "Impact", "Rending")):
    for _j, (_a, _b) in enumerate((("Arm", "Body"), ("Head", "Leg"))):
        _p, _c, _y = 253 + 2 * _i + _j, [[98, 141], [50, 92]][_j], 409 if (_i, _j) == (3, 0) else 419
        SPECS += [(_p, f"Table 8–{_n}: {_k} Critical Effects – {_a}", CRIT, 84, _y - 4, _c, 562, 0, ""),
                  (_p, f"Table 8–{_n + 1}: {_k} Critical Effects – {_b}", CRIT, _y + 34, 765, _c, 562, 0, "")]
        _n += 2


# RT Koronus Bestiary: two pages of small d10 tables in two columns, and one page of ordinary tables
KORONUS_TRAITS = {130: "Table 4–3: Flora Species Traits", 134: "Table 4–6: Fauna Species Traits"}
KORONUS_NOTES = {"Active Trap Species Traits": "Rolls as printed: 5 appears twice and 6 is missing.",
                 "Exotic Species Traits": "Rolls as printed: 7 appears twice and 9 is missing.",
                 "Ocean World Species Traits (p134)": "Rolls as printed: 5 is missing."}
KORONUS = [
    (138, "Table 4–11: Unusual Xenos Communication", ["Roll 1d5", "Method of Communication"], 73, 290, [56, 111], 562, 0, ""),
    (138, "Table 4–12: Primitive Xenos Social Structures", ["Roll 1d10", "Social Structure"], 358, 735, [56, 112], 562, 0, ""),
]


def trait_tables(ocr: Path, page: int):
    """(title, header, rows, note) of each small table; one cut off by the column's end goes on in the next column."""
    out = []
    bs = [x for x in boxes(ocr, page) if x["y"] > 58 and x["x0"] < 560]
    for lo, hi in ((0, 285), (285, 560)):
        col = [x for x in bs if lo <= x["x0"] < hi]
        heads = [x for x in col if re.match(r"(Dice )?Roll \(?1d10", x["text"])]
        titles = [max((x for x in col if 6 < h["y"] - x["y"] < 18), key=lambda x: x["y"]) for h in heads]
        if out and heads:            # rows above the first title belong to the last table of the column before
            out[-1][2].extend(table(col, 58, titles[0]["y"] - 5, [lo + 6 if lo else 54, 330 if page == 134 else 391], hi, 0))
        for i, (h, t) in enumerate(zip(heads, titles)):
            end = titles[i + 1]["y"] - 5 if i + 1 < len(heads) else 765
            c0 = h["x0"]
            c1 = min(x["x0"] for x in col if h["y"] + 5 < x["y"] < end and x["x0"] > c0 + 25)
            note = KORONUS_NOTES.get(t["text"]) or KORONUS_NOTES.get(f"{t['text']} (p{page})", "")
            out.append((f"{KORONUS_TRAITS[page]} – {clean(t['text'])}", ["Roll 1d10", "Species Trait"],
                        table(col, h["y"] + 5, end, [c0, c1], hi, 0), note))
    return out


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


def split_boxes(bs, cols, modifiers):
    """Split a box holding several cells ("Easy +30", "Black Templars Righteous Zeal 1") at the space nearest each
    column edge it runs over. `modifiers`: the second column holds test modifiers, so "Difficult-10" is two cells."""
    out, queue = [], [dict(x) for x in bs]
    while queue:
        x = queue.pop(0)
        t = x["text"]
        c = max((i for i, cx in enumerate(cols) if x["x0"] >= cx - 6), default=0)
        nxt = cols[c + 1] if c + 1 < len(cols) else None
        mod = re.fullmatch(r"(.*[A-Za-z]) ?([+–-]\d+)", t) if modifiers and c == 0 and nxt else None
        num = len(cols) == 2 and c == 0 and re.match(r"\d+\s?[–-]\s?\d+ ", t)      # table() splits these
        cut = None
        if mod:
            cut = (mod[1], mod[2])
        elif nxt and not num and x["x1"] > nxt + 4 and " " in t:
            w = (x["x1"] - x["x0"]) / len(t)
            i = min((m.start() for m in re.finditer(" ", t)), key=lambda i: abs(x["x0"] + (i + 1) * w - nxt))
            if abs(x["x0"] + (i + 1) * w - nxt) < 14:
                cut = (t[:i], t[i + 1:])
        if cut:
            out.append(dict(x, text=cut[0], x1=nxt - 1))
            queue.insert(0, dict(x, text=cut[1], x0=nxt))
        else:
            out.append(x)
    return out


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
    slug = out.stem
    if slug == "rt-thekoronusbestiary":
        specs, found = KORONUS, [(p, *t) for p in KORONUS_TRAITS for t in trait_tables(ocr, p)]
    else:
        specs = SPECS
        found = [(p, t, ADV, rows, note) for p in ADVANCE_PAGES for t, rows, note in advance_tables(ocr, p)]
    for p, title, head, y0, y1, cols, x1, label, note in specs:
        bs = boxes(ocr, p)
        if any(title == r[1] for r in RULES):
            bs = split_boxes([x for x in bs if y0 < x["y"] < y1 and cols[0] - 8 <= x["x0"] < x1], cols,
                             "Modifier" in head[1])
        if title in BANDS:
            rows, starts = [], BANDS[title] + [y1]
            for a, b in zip(starts, starts[1:]):
                rows.append([clean(" ".join(x["text"] for x in bs if a < x["y"] < b and x["x0"] >= cx - 6
                                            and (i + 1 == len(cols) or x["x0"] < cols[i + 1] - 6))) for i, cx in enumerate(cols)])
        else:
            rows = table(bs, y0, y1, cols, x1, label)
        if any(title == r[1] for r in RULES):
            rows = [[re.sub(r"^-(?=\d+$)", "–", c) for c in r] for r in rows]
        head, rows = WHOLE.get(title, (head, rows))
        found.append((p, title, head, rows, note))
    found.sort(key=lambda f: f[0])
    text = [f"# Image-only tables: {slug}", "",
            "OCR of tables drawn as images in the PDF (scripts/ocr_image_pages.py, scripts/ocr_tables.py). Generated: "
            "correct a misread in FIXES in scripts/ocr_tables.py, not here.", ""]
    for p, title, head, rows, note in found:
        # a name wrapped over two lines whose cost is centred between them comes out as two rows
        merged = []
        for r in rows:
            if merged and (re.match(r"\((Master|Hero)\)", r[0]) or merged[-1][0].endswith(",")):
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
