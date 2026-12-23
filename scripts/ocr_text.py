"""ocr_text.py OCR_DIR OUT_MD -- lore boxes of the DW core rulebook whose text layer is missing or scrambled.

The boxes' fonts have no usable character map: the text layer holds letters shifted by a fixed amount, with spaces lost.
The words come from OCR (scripts/ocr_image_pages.py); lines the OCR garbled are retyped from the page image and were
checked against the shifted text layer. scripts/extract_prose.py puts the result on its page and drops the scrambled
paragraphs it replaces. Generated: correct a misread in FIXES or LINES here, not in the output."""
import json
import re
import statistics
import sys
from pathlib import Path

# page: left, right, top, bottom of the box
BOX = {
    8: (30, 570, 50, 725),
    40: (45, 520, 560, 765),
    44: (35, 505, 580, 715),
    46: (30, 510, 508, 755),
    49: (75, 560, 465, 775),
    55: (340, 602, 538, 760),
    72: (65, 490, 95, 500),
    76: (75, 470, 128, 660),
    80: (25, 535, 60, 700),
    84: (55, 535, 408, 770),
    88: (50, 562, 60, 700),
    142: (45, 518, 545, 715),
    167: (5, 325, 555, 775),
    165: (90, 560, 620, 768),
    286: (40, 520, 590, 770),
    287: (78, 555, 550, 775),
    291: (100, 540, 70, 705),
    310: (40, 572, 515, 712),
    311: (38, 290, 520, 775),
    313: (90, 548, 450, 775),
    318: (50, 515, 498, 765),
    320: (50, 560, 245, 768),
    321: (120, 500, 105, 520),
    330: (60, 535, 505, 765),
    332: (45, 512, 95, 632),
    339: (50, 548, 300, 778),
    342: (60, 515, 480, 778),
    349: (80, 546, 380, 708),
    356: (28, 525, 5, 345),
    357: (370, 602, 425, 640),
}
# (page, start of the garbled line, right text); "" drops the line
LINES = [
    (8, "And they'shall", ""), (320, "SEALED", ""), (320, "DATA", ""), (349, "SEALED", ""), (349, "DATA", ""),
    (49, "LEMANRUSS", "LEMAN RUSS"),
    (80, "There aresen", "“There are some secrets of the Deathwatch even I dare not seek out...”"), (80, "-Buist", "–Quist"),
    (84, "go t m e", "bodily health. These warriors would give their last drop of blood that a Space Marine might continue to fight,"),
    (88, "ECa nc", "–Cato Sicarius, Captain of the Ultramarines 2nd Company"),
    (88, "wo 'w hen", "body, his devastating weaponry and, most"),
    (88, "npye d", "importantly of all, the doctrine under which"),
    (286, "aps    s p", "appear blind were it not for their distorted, sunken and empty eye sockets."),
    (291, "2Gtn", "26th to 30th Millennia—The Age of Strife"),
    (313, "las Gn", "clad in hulking Terminator armour, or in lightweight Scout armour with chameleonic cloaks. Occasionally, several"),
    (320, "ofoa e", "of a Watch Commander by the name of Israfil. This dour warrior led his forces against a myriad of"),
    (339, "ade e", "addition, the truth is known to those from whom it would be impossible to hide, such as the Navigators who"),
    (339, "Theg  ie", "The primary reason for this secrecy is, in part, to protect the vital supply line enabled by the Warp Gate between"),
    (342, "nu  e s", "findings openly with the Crusade forces."),
    (349, "dae   nn", "daemonic entity within the Charon Stars."),
    (356, "foe   e", "The members of the Mal'caor Shi high command (collectively 'the Transcendence') are named herein, by the order of"),
    (356, "Aun'El Basel", "Aun'El Basel'kyth"), (356, "Aun'Ui Kol", "Aun'Ui Kol'denh"),
]
# (page, before line starting with, text): lines the OCR skipped
INSERT = [(356, "Confirmed presence Velen", "Aun'O Tsualal"), (313, "Although counted as", "The Deathwatch and the Codex Astartes")]
FIXES = [("í", "i"), ("é", "e"), ("á", "d"), ("Lion ElJonson", "Lion El'Jonson"), ("of reined mind", "of refined mind"),
         ("SpaceMarine, f or", "Space Marine, for"), ("SpaceMarine", "Space Marine"),
         ("will ght", "will fight"), ("Chapter'sgenetic", "Chapter's genetic"), ("the-Adeptus", "the Adeptus"),
         ("indomitablecourage,hisgenetically", "indomitable courage, his genetically"), ("fragementsof", "fragements of"),
         ("ferce", "fierce"), ("inally abate", "finally abate"), ("afficted", "afflicted"), ("bearingno", "bearing no"),
         ("armourpainted", "armour painted"), ("destabitisation", "destabilisation"), ("fatatism", "fatalism"),
         ("Dark Angets", "Dark Angels"), ("Israfl", "Israfil"), ("riisks", "risks"), ("Abborred", "Abhorred"),
         ("of itselfa threat", "of itself—a threat"), ("advisor, fre caste", "advisor, fire caste"), ("Corvinus'Crusade", "Corvinus' Crusade"),
         ("aquia-topped", "aquila-topped"), ("brougt", "brought"),
         ("Millennium..", "Millennium..."), (" — ", "—")]
HEAD = re.compile(r"\d+(st|nd|th) .*Millenni(a|um)—|(Aun|Shas|Kor)'\w+ [A-Z][\w' ]+$|Renegade Space Marines$|"
                  r"The Deathwatch and the Codex Astartes$")
EACH_LINE = {321}
# boxes the OCR could not read, typed from the page image and checked against the shifted text layer
TYPED = {
    309: """#### QUARANTINED WORLDS

There are some worlds in the galaxy that are known to harbour life forms so dangerous or vile that the Imperium has imposed a quarantine upon them, that none may set foot upon the surface. Many of these are classified as Death Worlds, planets that teem with life forms so predatory that even the most seasoned and well-equipped explorer is likely to be slain within minutes of disembarking his lander. Other quarantined worlds might harbour the remains of long extinct alien civilisations, and be host to thousands of sealed tombs within which lay relics too dangerous to be allowed to fall into the wrong hands. Some worlds harbour microscopic life so deadly that to simply breathe the air would cause one to die horribly within minutes.

Many of these worlds are guarded by lonely Watch Stations, but there are simply too many of them across the galaxy for all of them to be watched over in this way. Around these are placed beacons, warning any approaching spacecraft that to trespass further is to invite the retribution of the Inquisition. Those foolish enough to ignore these warnings rarely survive whatever it is the beacons are warning against, but their identities are logged nonetheless, so that the Inquisition might hunt down any survivors and punish them for their crime. Many are the bands of outcasts, rebels and pirates that have somehow survived the perils of a Death World, only to be hunted down and slain by a Deathwatch Kill-team.""",
    340: """+Vessels of Note

Belial—Emperor Class Battleship

Execution – Eternal Oberon Class Battleship

Proclamation of Wrath – Vengeance Class Grand Cruiser [lost with all hands 786.M41]

Eternal Requiem – Exorcist Class Grand Cruiser

Caelestis Dictatio – Mars Class Battlecruiser""",
    354: """#### LORD COMMANDER EBONGRAVE

Sebiascor Ebongrave was a capable, even heroic officer who distinguished himself among the cavalry of the Dhkasin Hussars and became a trusted advisor to Warmaster Tetrarchus before being given command of the Canis Salient. Ebongrave has not borne his role well. This once-dashing cavalryman is a bitter, greying man who rarely leaves his fortified situation rooms in the Achilian Bastion. He has become increasingly paranoid and has ordered purges of regimental commanders, naval officer classes and Imperial governors, sometimes at the vaguest suggestion of Tau sympathies or ideological weakness. No matter how impossible the fight against the Tyranids becomes, he refuses to countenance diverting troops and ships from fighting the Tau. Some believe he is losing his grip on reality, while others think he sees reality all too well and is the only man who appreciates just how devious his xenos foes really are.

#### THE 14TH MORTRESSAN HIGHLANDERS

When Ebongrave needs people he can trust to execute their fellow Imperial citizens or soldiers, he calls upon the 14th Mortressan. Recruited from the Calixian Death world of Mortressa, these veterans believe that life is meaningless and that only the manner of a man’s death matters. They have no compunction or guilt about what they do, a psychological foible that Ebongrave values greatly. Mortressans serve in the Field Purgation Platoons who root out ideological failings among Guard regiments, and in the execution details in the Black Zone. The guardsman standing watch over an interrogation cell in Sepulchre Sigma is likely to hail from Mortressa.""",
}
INDEX = {394: 278, 395: 330, 396: 278, 397: 328}       # page: left edge of the second column; replaces the whole page
TITLED = {167, 8, 142, 286, 287, 291, 165, 40, 44, 46, 49, 310, 55, 311, 318, 320, 321, 72, 330, 76, 332, 80, 339, 84, 342, 88, 349, 356, 357}      # the box's first line is its title
# the organisation chart on p15, typed from the page image
CHART = """#### ORGANISATION

At the core of the Codex Astartes is the organisation of the Chapter. A Chapter comprises ten Companies, each consisting of a hundred Space Marines.

| Headquarters | Members |
|---|---|
| Armoury | Techmarines & Servitors, Whirlwinds, Vindicators, Predators |
| Headquarters Staff | Master of the Chapter, Senior Officers, Administrative Staff, Support Personnel |
| Librarians | Chief Librarian, Epistoleries, Codiciers, Lexicaniums |

| Group | Company | Officers | Squads | Support |
|---|---|---|---|---|
| Veterans | 1st (Veteran) Company | Captain, Chaplain, Apothecary, Standard Bearer | 20 Terminator or 10 Veteran | Dreadnoughts, Rhinos, Land Raiders |
| Battle Companies | 2nd–5th Companies | Captain, Chaplain, Apothecary, Standard Bearer | 6 Tactical, 2 Assault, 2 Devastator | Dreadnoughts, Rhinos, Bikes, Land Raiders |
| Reserve Companies | 6th–7th Companies | Captain, Chaplain, Apothecary, Standard Bearer | 10 Tactical | Dreadnoughts, Rhinos, Land Raiders |
| Reserve Companies | 8th Company | Captain, Chaplain, Apothecary, Standard Bearer | 10 Assault | Dreadnoughts, Rhinos, Land Raiders, Bikes |
| Reserve Companies | 9th Company | Captain, Chaplain, Apothecary, Standard Bearer | 10 Devastator | Dreadnoughts, Rhinos |
| Scouts | 10th (Scout) Company | Captain, Chaplain, Apothecary | Scouts | — |

Battle Companies form the main battle strength of a Chapter, with the other Companies providing support. Once a campaign is underway, casualties in the Battle Companies are replaced from the Reserve Companies to keep them near to full strength. Most Chapters prefer not to commit their entire force to any one campaign as heavy losses could effectively destroy the Chapter."""


def page_text(ocr: Path, page: int) -> str:
    x0, x1, y0, y1 = BOX[page]
    bs = sorted((b for b in json.loads((ocr / f"p{page}.json").read_text())
                 if x0 <= b["x0"] < x1 and y0 <= b["y0"] <= y1 and b["x1"] <= x1 + 25), key=lambda b: b["y0"])
    lines = []
    for b in bs:
        t = b["text"].strip()
        new = [r for p, s, r in LINES if p == page and t.startswith(s)]
        t = new[0] if new else t
        if b["score"] < 0.9 and not new:
            print(f"CHECK p{page}: {t}")
        if not t:
            continue
        lines += [(b["y0"] - 13, s) for p, s0, s in INSERT if p == page and t.startswith(s0)]
        for a, c in FIXES:
            t = t.replace(a, c)
        lines.append((b["y0"], t))
    gap = statistics.median(b[0] - a[0] for a, b in zip(lines, lines[1:]) if b[0] - a[0] > 6)
    paras, prev = [], None
    for i, (y, t) in enumerate(lines):
        head = bool(HEAD.match(t)) or (i == 0 and page in TITLED)
        new = (prev is None or head or prev[2] or page in EACH_LINE or re.match(r"[–-](Cato|Quist|Extract)", t)
               or re.match(r"–Cato", prev[1]) or (y - prev[0] > 1.4 * gap and re.search(r"[.!?:\"”'’]$", prev[1])))
        if new:
            paras.append(f"#### {t}" if head else t)
        elif re.search(r"[a-z][-/]$", paras[-1]):       # Tech-|Priests keeps its hyphen, comm-|grabs too
            paras[-1] += t
        else:
            paras[-1] += " " + t
        prev = (y, t, head)
    s = "\n\n".join(paras)
    s = re.sub(r"(^|[\s(—])'", r"\1‘", s, flags=re.M).replace("'", "’")
    s = re.sub(r'(^|[\s(—])"', r"\1“", s, flags=re.M).replace('"', "”")
    return re.sub(r"(?m)^-(?=[A-Z])", "–", s)


INDEX_END = 610      # playtester credits follow on p397; their text layer is good


def index_text(ocr: Path, page: int) -> str:
    """"Entry, page" lines of the book's index, down the left column and then the right."""
    out = ["<!-- whole page -->" if page != 397 else "<!-- before own text -->"]
    bs = [b for b in json.loads((ocr / f"p{page}.json").read_text()) if 30 < b["y0"] < (INDEX_END if page == 397 else 765) and b["x1"] < 572]
    for lo, hi in ((0, INDEX[page]), (INDEX[page], 612)):
        rows = []
        for b in sorted((b for b in bs if lo <= b["x0"] < hi), key=lambda b: b["y0"] + b["y1"]):
            y = (b["y0"] + b["y1"]) / 2
            if rows and y - rows[-1][0] < 5:
                rows[-1][1].append(b)
            else:
                rows.append((y, [b]))
        for _, r in rows:
            t = " ".join(b["text"].strip() for b in sorted(r, key=lambda b: b["x0"]))
            m = re.fullmatch(r"(.*?\D) ?(\d+(?:[-–, ]+\d+)*)", t)
            out.append(f"{m[1].strip()}, {m[2]}" if m else {"1": "I", "IⅢ": "M"}.get(t, t))
    return "\n\n".join(out).replace("'", "’")


def main() -> int:
    ocr, out = Path(sys.argv[1]).expanduser(), Path(sys.argv[2])
    text = [f"# Lore boxes read by OCR: {out.stem}", "", "Generated by scripts/ocr_text.py; correct misreads there.", ""]
    pages = {p: page_text(ocr, p) for p in BOX}
    pages[15] = CHART.strip()
    pages.update(TYPED)
    pages.update({p: index_text(ocr, p) for p in INDEX})
    for p in sorted(pages):
        text += [f"## p{p}", "", pages[p], ""]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text))
    print(len(pages), "pages,", sum(map(len, pages.values())), "characters ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
