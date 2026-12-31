"""build_skill_pages.py -- entities/skills/: one page per skill with a section per game line, and an index.

The core rulebooks are read by skill_reader.py, the expanded uses of The Inquisitor's Handbook (p. 225-245) by expanded() below.
Skills that later game lines merged ("Climb" -> "Athletics") link to each other through SUCCESSORS. --check writes nothing.

Usage: python scripts/build_skill_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_reader  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import LINE_NAMES, LINE_ORDER, source_label  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

FOLDER = "skills"
IH = "dh1-the-inquisitor-s-handbook"
SUCCESSORS = {"Climb": "Athletics", "Swim": "Athletics", "Contortionist": "Acrobatics", "Lip Reading": "Awareness", "Search": "Awareness", "Barter": "Commerce", "Evaluate": "Commerce", "Disguise": "Deceive", "Gamble": "Logic", "Ciphers": "Linguistics",
              "Literacy": "Linguistics", "Secret Tongue": "Linguistics", "Speak Language": "Linguistics", "Chem-Use": "Medicae", "Navigation": "Navigate", "Drive": "Operate", "Pilot": "Operate", "Concealment": "Stealth", "Shadowing": "Stealth",
              "Silent Move": "Stealth", "Tracking": "Survival", "Wrangling": "Survival", "Demolition": "Tech-Use"}
GROUPED = {"Common Lore", "Forbidden Lore", "Scholastic Lore", "Ciphers", "Secret Tongue", "Speak Language", "Linguistics", "Trade", "Tactics", "Navigation"}
ITEM = re.compile(r"(?:^|(?<=[.”)] ))([A-Z][\w’'/-]*(?: (?:of|the|and|[A-Z(][\w’'/)-]*))*): (?=[A-Z])")
NOT_ITEM = re.compile(r"(?:Example|Skill Use|Note|Special|Skill Groups?)$")
TAIL = re.compile(r"(?<=[.”)]) (?=(?:The GM (?:can|may)|A successful|Using \w+ Lore|Scholastic Lore |This knowledge|A Ciphers Test|When (?:using|making)))")


# Tables of The Inquisitor's Handbook that the PDF text runs together: first words of the paragraph -> head and rows. The words are checked against the paragraph.
D = {30: "Easy (+30)", 20: "Routine (+20)", 10: "Ordinary (+10)", 0: "Challenging (+0)", -10: "Difficult (–10)", -20: "Hard (–20)", -30: "Very Hard (–30)"}
TABLES = {
    "Injury Level Damage Removed": [("Injury Level", "Damage Removed"), ("Light", "Intelligence Bonus"), ("Heavy", "1 point"), ("Critical", "1 point")],
    "—Difficulty by Type— Injury Level Energy": [("Injury Level", "Energy", "Explosive"), ("Light", D[0], D[-10]), ("Heavy", D[-10], D[-20]), ("Critical", D[-10], D[-30])],
    "—Difficulty by Type— Injury Level Impact": [("Injury Level", "Impact", "Rending"), ("Light", D[10], D[0]), ("Heavy", D[0], D[-10]), ("Critical", D[-10], D[-20])],
    "Unit Difficulty Bionic Arm": [("Unit", "Difficulty"), ("Bionic Arm", D[0]), ("Bionic Locomotion", D[-10]), ("Bionic Respiratory System", D[-20]), ("† Chem Gland", D[-10]), ("Concealed Weapon Bionic", D[0]), ("† Hermetic Infusion", D[-30]),
                                   ("**Implant Systems**", ""), ("Augur Array", D[0]), ("Ballistic Mechadendrite", D[-10]), ("Cortex Implant", D[-20]), ("Cybernetic Senses", D[-10]), ("Manipulator Mechadendrite", D[0]), ("Medicae Mechadendrite", D[-10]),
                                   ("Mind Impulse Unit", D[0]), ("Optical Mechadendrite", D[0]), ("Utility Mechadendrite", D[0]), ("† Injector Rig", D[10]), ("† Mining Helot Augmetics", D[20]), ("† Rite of Setesh", D[-30]), ("† Vehicle Interface Circuitry", D[10])],
    "Quality Difficulty Poor": [("Quality", "Difficulty"), ("Poor", D[-10]), ("Common", D[0]), ("Good", D[10])],
    "Facility Difficulty": [("Facility", "Difficulty"), ("Dreadful (in the field)", D[-20]), ("Poor (field medicae tent, Rogue Trader)", D[-10]), ("Common (hospital)", D[0]), ("Good (quality hospital)", D[10]), ("Excellent (Inquisitor’s personal hospital)", D[20])],
    "Type Difficulty Energy": [("Type", "Difficulty"), ("Energy", D[0]), ("Explosive", D[-10]), ("Impact", D[0]), ("Rending", D[-10])],
    "Degrees Result of Success One": [("Degrees of Success", "Result"), ("One", "The general strength of the phenomena (more or less powerful than you)."), ("Two or more", "The precise strength, nature and origin of the phenomena.")],
    "Scholastic Lore Related Skill": [("Scholastic Lore", "Related Skill"), ("Astromancy", "Navigation"), ("Beasts", "Survival & Wrangling"), ("Chymistry", "Chem-Use"), ("Cryptology", "Cipher"), ("Imperial Creed", "Invocation"), ("Judgement", "Intimidate & Interrogate"),
                                      ("Numerology", "Barter, Evaluate, & Logic"), ("Occult", "Invocation"), ("Tactica Imperialis", "Command")],
    "Table 9-3: Trade Skill Lore. Degrees": [("Degrees of Success", "Trade Lore"), ("Standard success", "Basic facts about an item, its name and properties."), ("One degree", "Process and materials used to create the item, its classification or group, or stellar region where created."),
                                             ("Two degrees", "Origin of components used in construction, detailed information about its characteristics, or planet of creation."), ("Three degrees or more", "Substitutes for the item, means of amplifying its effects, or name of its creator.")],
    "Difficulty Example Easy": [("Difficulty", "Example"), (D[30], "Engraving an aquila into a weapon or armour; repairing cosmetic damage."), (D[20], "Combining armour types; affixing specialised sights or scopes."), (D[10], "Adapting parts from one weapon to another; minor repairs."),
                                (D[0], "Adding basic weapon upgrades (see Dark Heresy page 141); basic repairs."), (D[-10], "Removing the Unreliable or Primitive quality; complex or major repairs."), (D[-20], "Adding cameleoline coating to armour; creating combi-weapons."),
                                (D[-30], "Modifying power armour or crafting power weapons.")],
    "Degrees Information Gained of Success Standard": [("Degrees of Success", "Information Gained"), ("Standard success", "Basic or unconfirmed information concerning the subject."), ("One degree", "Complete general knowledge on the topic."),
                                                       ("Two degrees", "Broad knowledge on the matter, with some specific details."), ("Three degrees or more", "Complete detailed information.")],
    "Standard No additional information": [("Degrees of Success", "Information Gained"), ("Standard Success", "No additional information."),
        ("One Degree", "If present at the location, the Acolyte discovers evidence of related resources, though not their exact nature. For example, a search for platinum ore would reveal the existence of another valuable ore in the area, but not its type."),
        ("Two Degrees", "The Acolyte finds one other material related to the search or incomplete information on one find only partially related to it. Thus, prospecting for industrial crystal formations might reveal evidence of emeralds or the possible existence of promethium pockets."),
        ("Three or more Degrees", "In addition to the results of the original search, the Acolyte discovers facts about another resource in the area. So, for example, while positively verifying that an area contains no water, the Acolyte also discovers sounding echoes from a system of oddly regular subterranean caverns.")],
}
CAPTION = re.compile(r"Table 9-[24]: [\w &]+|Degrees Information Gained of Success")


def handbook(rows):
    """The Handbook's paragraphs with its tables as tables and the page on implants (235) in reading order."""
    out, seen = [], set()
    for p, x in rows:
        if not 225 <= p <= 245 or CAPTION.fullmatch(x):
            continue
        k = next((k for k in TABLES if x.startswith(k)), None)
        if k:
            words = lambda s: sorted(re.findall(r"[a-z]+", s.lower()))                                          # noqa: E731
            t, head = TABLES[k], "degrees of success" if k.startswith("Standard No") else ""
            want = words(re.sub(r"—Difficulty by Type—|Table 9-3: Trade Skill Lore\.", "", x) + " " + head + (" information gained" if head else ""))
            if words(" ".join(c for r in t for c in r)) != want:
                raise SystemExit(f"p. {p}, {k}: the words differ from the page")
            seen.add(k)
            x = "\n".join(["| " + " | ".join(t[0]) + " |", "|" + "---|" * len(t[0]), *("| " + " | ".join(r) + " |" for r in t[1:])])
        out.append((p, x))
    if gone := set(TABLES) - seen:
        raise SystemExit(f"tables not found: {gone}")
    at = lambda s: next(n for n, (p, x) in enumerate(out) if p == 235 and x.startswith(s))                      # noqa: E731
    a, z = at("Fenswick"), at("back down to Challenging")
    fenswick = (235, " ".join(x for _, x in out[a:z + 1]))
    del out[a:z + 1]
    tables = [out.pop(at(s)) for s in ("| Unit", "† Described", "| Quality", "| Facility")]
    n = at("The Medicae skill also allows")
    text = out.pop(n)[1].removesuffix("Failed Tests").strip()
    if out[n - 1][1] != "#### Example":
        raise SystemExit("p. 235: the example is not where it was")
    out[n - 1:n] = [(235, text), *tables, (235, "#### Example"), fenswick]
    n = at("A failed Medicae Test to install")
    out[n] = (235, "**Failed Tests:** " + out[n][1])
    return out


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + "-skill"


def mended(xs):
    """Paragraphs cut by a column, a page or a sidebar are joined again."""
    out = []
    for x in xs:
        open_ = next((n for n in range(len(out) - 1, -1, -1) if not re.search(r"[.!?:”)|]$", out[n])), None)
        if x.startswith("|") or not out:
            out.append(x)
        elif re.match(r"[a-z(]", x):
            n = open_ if open_ is not None else len(out) - 1
            out[n] += " " + x
        elif open_ == len(out) - 1:
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def bullets(xs, name):
    """The groups of a skill ("Archaic: ... Beasts: ...") -> a list."""
    out = []
    for x in xs:
        at = [m for m in ITEM.finditer(x) if not NOT_ITEM.search(m[1])] if name in GROUPED and not x.startswith("|") else []
        if not at or len(at) < 2 and at[0].start():
            out.append(x)
            continue
        if at[0].start():
            out.append(x[:at[0].start()].strip())
        rows, tail = [], ""
        for m, q in zip(at, at[1:] + [None]):
            body = x[m.end():q.start() if q else len(x)].strip()
            if not q and (t := TAIL.search(body)):
                body, tail = body[:t.start()], body[t.end():]
            rows.append(f"- **{m[1]}:** {body}")
        if out and out[-1].startswith("- **"):
            out[-1] += "\n" + "\n".join(rows)
        else:
            out.append("\n".join(rows))
        if tail:
            out.append(tail)
    return out


def shaped(e):
    """Takes aptitudes, groups and the Skill Use line out of the text of an entry."""
    text, e["aptitudes"], e["groups"], e["use"] = [], "", "", ""
    for x in mended([x for x in e["text"] if not x.startswith("<<LEAD>>") and not x.startswith("Aptitudes:")]):
        if m := re.search(r"\s*\bSkill Use: (.*)$", x):
            if m.start() == 0 and (n := re.match(r"(.*?[a-z)])\. (?=[A-Z])(.*)$", m[1], re.S)) and e["line"] == "dh2":
                e["use"], x = n[1], n[2]
            else:
                e["use"], x = e["use"] or m[1].strip(" ."), x[:m.start()]
        if e["name"] == "Trade" and (m := re.match(r"Skill Groups?: (.*?)\.? (Trade Skills allow .*)$", x)):
            e["groups"], x = m[1], m[2]
        elif m := re.match(r"Skill Groups?: (.*?)(?:\. (Other .*?\.)$|\.$|(?<=[a-z)]) (?=(?:Many|The|Mere|Forbidden|Secret|Speak|Scholastic|Tactics|Explorers|Characters|Trade Sk)\b[^,]*? (?:groups|\w+|Lore|Tongue|Language|is|use|utilise)\b)|$)(.*)$", x, re.S):
            e["groups"], x = m[1].strip(" .") + (f". {m[2]}" if m[2] else ""), m[3].strip()
        if x.strip():
            text.append(x.strip())
    e["aptitudes"] = next((x.removeprefix("Aptitudes: ") for x in e["text"] if x.startswith("Aptitudes:")), "")
    e["text"] = bullets(text, e["name"])
    e["uses"] = [(u, bullets(mended(xs), "")) for u, xs in e["uses"]]
    return e


def expanded(rows, names):
    """The Inquisitor's Handbook p. 225-245 -> {skill: ([intro], [(use, page, [paragraphs])], first, last)}, [sidebars]"""
    known, out, side = {skill_reader.sq(n): n for n in names}, {}, []
    now, part, broken = None, None, None
    SIDE = {"pursuits", "apursuitdissected", "slowingpursuit", "distance", "morethanhumanunnaturalcharacteristicstestandskillsexplained", "gmnoteusingawareness"}
    for p, x in handbook(rows):
        x = re.sub(r"(?<=[a-z.]) 2[234]\d$", "", x)          # the page number
        h = x.lstrip("# ").strip()
        m = re.match(r"([A-Z][\w -]+?)((?: \([\w ]+\))?) \(((?:Basic|Advanced)[^)]*)\)", h) if x.startswith("#") or len(x) < 60 else None
        if m and skill_reader.sq(m[1]) in known:
            n = known[skill_reader.sq(m[1])]
            now = out.setdefault(n, {"intro": [], "uses": [], "first": p, "last": p})
            now["last"] = p
            part = now["intro"]
            if m[2]:
                now["uses"].append((f"Trade{m[2]}", p, []))
                part = now["uses"][-1][2]
            continue
        if x.startswith("#"):
            k = skill_reader.sq(h)
            if h in skill_reader.CHARS.split("|") or now is None:
                continue
            if k in SIDE:
                side.append((h, p, []))
                broken, part = broken if broken is not None else part, side[-1][2]
            elif k == "example":
                part.append("**Example:**")
            else:
                now["uses"].append((h, p, []))
                now["last"], part, broken = p, now["uses"][-1][2], None
            continue
        if now is None:
            continue
        if part and part[-1] == "**Example:**":
            part[-1] += " " + x
            continue
        if broken is not None and re.match(r"[a-z]", x):     # goes on behind a sidebar
            part, broken = broken, None
        part.append(x)
        now["last"] = p
    return out, side


SUPP = json.loads((Path(__file__).resolve().parent.parent / "data/skill_supplements.json").read_text())


def supplement(rows, e):
    """The paragraphs of one entry of data/skill_supplements.json; its table, if it has one, stands where the page has it."""
    hits = [n for n, (p, x) in enumerate(rows) if p == e["page"] and (x.startswith(e["start"]) if e.get("inline") else x.startswith("#") and x.lstrip("# ") == e["start"])]
    if len(hits) != 1:
        raise SystemExit(f"{e['book']} p. {e['page']}: {e['start']!r} found {len(hits)} times")
    n, last = hits[0], e["page"]
    if e.get("inline"):
        xs = [rows[n][1]]
    else:
        end = next((k for k in range(n + 1, len(rows)) if rows[k][1].startswith("#")), len(rows))
        xs, last = [x for _, x in rows[n + 1:end]], rows[end - 1][0]
    if e.get("only"):
        xs, last = xs[:e["only"]], rows[n + e["only"]][0]
    if e.get("also"):
        more = [x for p, x in rows if p == e["also"][0] and x.startswith(e["also"][1])]
        if len(more) != 1:
            raise SystemExit(f"{e['book']}: {e['also']} found {len(more)} times")
        xs[-1], last = f"{xs[-1]} {more[0]}", e["also"][0]
    if e.get("cut"):
        if xs[0].count(e["cut"]) < 1:
            raise SystemExit(f"{e['book']} p. {e['page']}: no {e['cut']!r}: {xs[0][:300]}")
        xs[0] = xs[0].split(e["cut"], 1)[1]
    t = SUPP["tables"].get(e.get("name") or e["start"])
    if t:
        letters = lambda s: sorted(re.sub(r"[^a-z0-9]", "", s.lower()))                                         # noqa: E731
        if e.get("name"):                                    # printed at the top of the next page
            page = [x for p, x in rows if p == e["page"] + 1]
            cells, last = page[:next(k for k, x in enumerate(page) if x.startswith("#"))], last + 1
            cells[0] = cells[0].split("Examples ", 1)[1]
            if len(letters(" ".join(cells))) - len(letters(" ".join(c for r in t for c in r))) not in range(-3, 4):
                raise SystemExit(f"{e['name']}: the table differs from the page")
            at = len(xs)
        else:
            at = next(k for k, x in enumerate(xs) if x.startswith(t[0][0]))
            z = next((k for k in range(at, len(xs)) if xs[k].startswith("The GM may")), len(xs))
            if letters(" ".join(xs[at:z])) != letters(" ".join(c for r in t for c in r)):
                raise SystemExit(f"{e['start']}: the table differs from the page")
            del xs[at:z]
        xs.insert(at, "\n".join(["| " + " | ".join(t[0]) + " |", "|" + "---|" * len(t[0]), *("| " + " | ".join(r) + " |" for r in t[1:])]))
    return mended(xs), last


def mastered(rows):
    """Ascension p. 102-104 -> [(level, heading, [paragraphs])]"""
    a = next(n for n, (p, x) in enumerate(rows) if p == 102 and x == "## Mastered Skills")
    z = next(n for n, (p, x) in enumerate(rows) if p == 104 and x == "## New Skill Groups")
    more = next(n for n, (p, x) in enumerate(rows) if p == 104 and x == "#### Creating Other Mastered Skills")
    out, table = [(2, "", [])], False
    for p, x in rows[a + 1:z] + rows[more:more + 2]:
        if x.startswith("#"):
            table, h = False, x.lstrip("# ")
            if h == "Example":
                out[-1][2].append("**Example:**")
            else:
                out.append((2 if x.startswith("## ") else 3, h, []))
            continue
        table = table or x.startswith("Table 4–1")           # says the same as the "Replaces" lines
        if table or x.startswith(("“", "–")):
            continue
        xs = out[-1][2]
        if xs and xs[-1] == "**Example:**":
            xs[-1] += " " + x
        elif x.startswith("Replaces: "):                     # the description can follow in the same paragraph: it opens with the name of the skill
            m = re.search(rf"(?i),? (?={re.escape(out[-1][1].removesuffix(' Mastery'))}(?: mastery|s) (?:is|reflects|represents|are)\b)", x)
            xs.append("**Replaces:** " + (x[:m.start()] if m else x).removeprefix("Replaces: ").strip(" ,") + ".")
            xs += [x[m.end():]] if m else []
        else:
            xs.append(x)
    return out


CRAFT = {                                                    # heading the table goes under: (first words of its paragraph, title, rows)
    "Difficulty": ("Difficulty Modifier Examples", "Table 9–4: Crafting Difficulties", [("Difficulty", "Modifier", "Examples"), ("Easy", "+30", "Engraving a name onto a weapon; copying the text of a pamphlet."),
        ("Routine", "+20", "Fitting armour to a specific individual; demolishing an internal wall."), ("Ordinary", "+10", "Composing a map from pictrecords; preparing a meal from a stocked larder."), ("Challenging", "0", "Repairing a stone doorway; razing a small structure."),
        ("Difficult", "–10", "Painting a portrait; repairing an engine; creating a tailored piece of clothing from animal hide."), ("Hard", "–20", "Repairing a data-slate; designing a small vehicle; adding vision enhancement to a helmet visor."),
        ("Very Hard", "–30", "Repairing a cogitator; designing a building; improving upon an STC design.")]),
    "Duration": ("Duration Time Range Time Interval", "Table 9–5: Crafting Durations", [("Duration", "Time Range", "Time Interval", "Examples"), ("Minutes", "2d10 × 5 minutes", "5 minutes", "A quick sketch; cooking a meal."),
        ("Hours", "2d10 × 1 hour", "1 hour", "Repairing a security system; repairing minor damage."), ("Shifts", "2d10 × 6 hours", "6 hours", "Adding a fire selector to a weapon; designing a jacket."), ("Days", "2d10 × 1 day", "1 day", "Creating a custom set of armour; repairing major damage."),
        ("Weeks", "2d10 × 1 week", "1 week", "Complex improvements to a basic item; sculpting a small statue."), ("Months", "2d10 × 1 month", "1 month", "Duplicating an illuminated text; complex item designs."), ("Years", "2d10 × 1 year", "1 year", "Erecting a structure; vehicle designs and improvements.")]),
    "Cost": ("Material Cost in Thrones Examples", "Table 9–6: Material Costs", [("Material", "Cost in Thrones", "Examples"), ("Stone", "10 per block", "Rockcrete, granite, common stone."), ("Exotic Stone", "50 per block", "Marble, slate, veined ouslite."),
        ("Basic Metals", "30 per plate/beam", "Iron, steel, crude armour, building structure."), ("Average Metals", "50 per plate/beam", "Plasteel, basic alloys, building structure."), ("Exotic Metals", "100 per plate/beam", "Adamantine, crysteel, complex alloys."),
        ("Composites", "75 per plate", "Ceramite, composite armour."), ("Simple Components", "20 per item", "Gears, simple mechanisms."), ("Average Components", "50 per item", "Weapon parts, vehicle parts."), ("Complex Components", "75 per item", "Auspex parts, explosive collars."),
        ("Exotic Components", "150 per item", "Cogitator parts, photo-goggles."), ("Wood", "5 per sheet/plank", "Barrels, planking, mining supports."), ("Exotic Wood", "15 per sheet/plank", "Nalwood, steelbark."), ("Simple Bio Components", "250 per organism", "Basic tissue, muscle."),
        ("Complex Bio Components", "1000+ per organism", "Complex tissues, nerves, brain.")]),
    "Step Five: Complete the Task": ("Degrees Overall Craftsmanship of Success", "Table 9–7: Determining Craftsmanship", [("Degrees of Success", "Overall Craftsmanship"), ("–5 or less", "Failure: The project fails and all materials lost."),
        ("–1 to –4", "Poor: Though functional, this item will not perform reliably."), ("0 to 4", "Common: The finished result is of average quality."), ("5 to 14", "Good."), ("15+", "Best.")]),
}


def crafting(rows):
    """The Inquisitor's Handbook p. 246-249 -> markdown lines"""
    parts, seen = [("", [])], set()
    for p, x in rows:
        if not 246 <= p <= 249 or re.match(r"(?:#* ?Table 9[–-]\d: |“|— ?Arch)", x):
            continue
        if x.startswith("#"):
            h = x.lstrip("# ")
            if h not in ("Crafting Rules", "rafting ules C R", "Using Crafting Rules"):
                parts.append((h, []))
            continue
        k = next((k for k, t in CRAFT.items() if x.startswith(t[0])), None)
        if k:
            words = lambda s: sorted(re.findall(r"[a-z]+|\d+", s.lower()))                                      # noqa: E731
            if words(x) != words(" ".join(c for r in CRAFT[k][2] for c in r)):
                raise SystemExit(f"{IH} p. {p}: {CRAFT[k][1]} differs from the page")
            seen.add(k)
            continue
        parts[-1][1].append(re.sub(r"(?<=[.]) 24\d$", "", x))
    if seen != set(CRAFT):
        raise SystemExit(f"crafting tables not found: {set(CRAFT) - seen}")
    out = []
    for h, xs in parts:
        xs = mended(xs)
        if h == "Example":
            xs[0] = "**Example:** " + xs[0]
        elif h:
            out += [("## " if h.startswith(("Step", "Using")) else "### ") + h, ""]
        for x in xs:
            a, b, c = x.partition(" Dividing Tasks: ")
            out += [a.rstrip(":") + ("." if b else ""), ""] + (["**Dividing tasks:** " + c, ""] if b else [])
        if h in CRAFT:
            _, title, t = CRAFT[h]
            out += [f"**{title}**", "", "| " + " | ".join(t[0]) + " |", "|" + "---|" * len(t[0]), *("| " + " | ".join(r) + " |" for r in t[1:]), ""]
    return out


def pursuits(rows):
    """The sidebar on p. 225 -> markdown lines"""
    a = next(n for n, (p, x) in enumerate(rows) if p == 225 and x == "#### Pursuits")
    z = next(n for n, (p, x) in enumerate(rows) if n > a and p == 226)
    out = []
    for _, x in rows[a + 1:z]:
        if x == "#### Example":
            out.append("**Example:**")
        elif x.startswith("#"):
            out += ["## " + x.lstrip("# "), ""]
        elif out and out[-1] == "**Example:**":
            out[-1:] = ["**Example:** " + x, ""]
        else:
            out += [x, ""]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    skills = {}
    for b in skill_reader.RANGE:
        for e in skill_reader.read(b, paragraphs(args.raw_dir, meta[b])):
            e |= {"book": b, "line": meta[b]["line"]}
            skills.setdefault(e["name"], []).append(shaped(e))
    more, side = expanded(paragraphs(args.raw_dir, meta[IH]), skill_reader.OLD)
    text_of = {b: paragraphs(args.raw_dir, meta[b]) for b in {e["book"] for e in SUPP["entries"] + SUPP["new"]} | {"dh1-ascension"}}
    extra, same = {}, {}
    for e in SUPP["entries"]:
        xs, last = supplement(text_of[e["book"]], e)
        if not any(q["line"] == meta[e["book"]]["line"] for q in skills[e["skill"]]):
            raise SystemExit(f"{e['skill']}: no section for {e['book']}")
        extra.setdefault((e["skill"], meta[e["book"]]["line"]), {}).setdefault(e["book"], []).append((e.get("title") or e["start"], xs, e["page"], last))
        if e.get("same"):
            same[e["book"], e.get("title") or e["start"]] = ["", f"Same text in: {e['same']}."]
    for e in SUPP["new"]:
        xs, last = supplement(text_of[e["book"]], e)
        xs[0] = xs[0].removeprefix(e["lead"])
        skills[e["name"]] = [{**e, "line": meta[e["book"]]["line"], "last": last, "text": xs, "aptitudes": "", "groups": "", "use": "", "uses": [], "modifiers": [], "other": [], "tables": []}]
    today = datetime.date.today().isoformat()
    folder, pages, old = args.out / FOLDER, {}, {}
    link = lambda n: f"[{n}]({slug(n)}.md)"                                                                     # noqa: E731
    cite = lambda b, a, z: f"_Source: {source_label({'slug': b, 'line': meta[b]['line']}, meta)}, p. {a}" + (f"–{z}" if z > a else "") + "_"      # noqa: E731
    for name, es in skills.items():
        es.sort(key=lambda e: LINE_ORDER.index(e["line"]))
        lines = [e["line"] for e in es]
        src = [f"{e['line']}/{e['book']} p{p}" for e in es for p in range(e["page"], e["last"] + 1)]
        if name in more:
            src += [f"dh1/{IH} p{p}" for p in range(more[name]["first"], more[name]["last"] + 1)]
        src += [f"{e['line']}/{b} p{p}" for e in es for b, us in extra.get((name, e["line"]), {}).items() for _, _, a, z in us for p in range(a, z + 1)]
        out = ["---", f"title: {json.dumps(name)}", f"slug: {slug(name)}", "type: skill", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
               "tags: [" + ", ".join(["skill", *(f"line-{x}" for x in lines)]) + "]", "sources:", *(f'  - "{s}"' for s in dict.fromkeys(src)), "---", "", f"# {name}", ""]
        if name in SUCCESSORS:
            out += [f"**In later game lines:** part of {link(SUCCESSORS[name])}", ""]
        if former := [n for n, s in SUCCESSORS.items() if s == name]:
            out += [f"**Covers these skills of earlier game lines:** {', '.join(map(link, former))}", ""]
        if name in ("Trade", "Acrobatics"):
            out += ["**See also:** " + ("[Crafting](crafting.md), the rules for making and improving items (DH1)" if name == "Trade" else "[Pursuits](pursuits.md), the rules for chases (DH1)"), ""]
        cols = [("Characteristic", "characteristic"), ("Type", "kind"), ("Aptitudes", "aptitudes"), ("Skill use", "use")]
        cols = [c for c in cols if any(e[c[1]] for e in es)]
        out += ["## At a glance", "", "| Game line | " + " | ".join(h for h, _ in cols) + " |", "|" + "---|" * (len(cols) + 1)]
        out += [f"| {e['line'].upper()} | " + " | ".join(e[k] or "—" for _, k in cols) + " |" for e in es] + [""]
        for e in es:
            out += [f"## {LINE_NAMES[e['line']]}", ""]
            if e["groups"]:
                out += [f"**Skill groups:** {e['groups']}", ""]
            out += [y for x in e["text"] for y in ((re.sub(r"\s*\| \|", " |\n|", x) if x.startswith("|") else x), "")]
            for t in e["tables"]:
                out += ["| Degrees of success | Result |", "|---|---|", *(f"| {a} | {b} |" for a, b in t), ""]
            for u, xs in e["uses"]:
                out += [f"### {u} ({e['line'].upper()})", ""] + [y for x in xs for y in (x, "")]
                out += modifier_table([m for w, m in e["modifiers"] if w == u])
            rest = [m for w, m in e["modifiers"] if w not in {u for u, _ in e["uses"]}]
            if rest:
                out += [f"### Example modifiers ({e['line'].upper()})", ""] + modifier_table(rest)
            for h, _, xs in e["other"]:
                h = h.capitalize() if h.isupper() or re.search(r"[a-z][A-Z]", h) else h
                out += [f"### {h} ({e['line'].upper()})", ""] + [y for x in mended(xs) for y in (x, "")]
            out += [cite(e["book"], e["page"], e["last"]), ""]
            if e["line"] == "dh1" and name in more:
                m = more[name]
                out += ["### More uses from The Inquisitor's Handbook", ""] + [y for x in mended(m["intro"]) for y in (x, "")]
                for u, _, xs in m["uses"]:
                    out += [f"#### {u}", ""] + [y for x in mended(xs) for y in (x, "")]
                out += [cite(IH, m["first"], m["last"]), ""]
            for b, us in extra.get((name, e["line"]), {}).items():
                fan = ["_Fan-made material._", ""] if meta[b]["authority"] == "fan" else []
                for u, xs, a, z in us:
                    out += [f"### {u} ({e['line'].upper()})", ""] + fan + [y for x in xs for y in (x, "")] + [cite(b, a, z), *same.get((b, u), []), ""]
        pages[f"{slug(name)}.md"] = "\n".join(out)
    known = {skill_reader.sq(n): n for n in skills} | {"slightofhand": "Sleight of Hand", "driving": "Drive"}
    to = lambda m: f"[{m[0]}]({slug(known[skill_reader.sq(m[0])])}.md)" if skill_reader.sq(m[0]) in known else m[0]           # noqa: E731
    src = [f"dh1/dh1-ascension p{p}" for p in (102, 103, 104)]
    out = ["---", "title: Mastered Skills", "slug: mastered-skills", "type: skill-rules", f"created: {today}", f"updated: {today}", "lines: [dh1]", "tags: [skill, line-dh1]", "sources:", *(f'  - "{s}"' for s in src), "---", "", "# Mastered Skills", ""]
    for level, h, xs in mastered(text_of["dh1-ascension"]):
        out += ["#" * level + " " + h, ""] if h else []
        for x in mended(xs):
            if x.startswith("**Replaces:**"):
                x = "**Replaces:** " + re.sub(r"[A-Z][\w-]*(?: (?:of )?[A-Z][\w-]*)*(?![^(]*\))", to, x.removeprefix("**Replaces:** "))
            out += [x, ""]
    out += [cite("dh1-ascension", 102, 104)]
    pages["mastered-skills.md"] = "\n".join(out)
    ih = paragraphs(args.raw_dir, meta[IH])
    for s, title, body, a, z, see in (("crafting", "Crafting", crafting(ih), 246, 249, "Trade"), ("pursuits", "Pursuits", pursuits(ih), 225, 225, "Acrobatics")):
        pages[f"{s}.md"] = "\n".join(["---", f"title: {title}", f"slug: {s}", "type: skill-rules", f"created: {today}", f"updated: {today}", "lines: [dh1]", "tags: [skill, line-dh1]", "sources:", *(f'  - "dh1/{IH} p{p}"' for p in range(a, z + 1)), "---", "",
                                       f"# {title}", "", f"**See also:** {link(see)}", "", *(["The rules down to the first source line are for Dark Heresy (1st ed.); [Only War](#only-war) and [Dark Heresy (2nd ed.)](#dark-heresy-2nd-ed) have their own, further down.", ""] if s == "crafting" else []), *body, cite(IH, a, z)])
    lines = [x for x in LINE_ORDER if any(e["line"] == x for es in skills.values() for e in es)]
    out = ["---", "title: Skills", f"slug: {FOLDER}", "type: index", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", "tags: [skill, index]", "sources:", *(f'  - "{meta[b]["line"]}/{b}"' for b in skill_reader.RANGE), "---", "", "# Skills", "",
           "Black Crusade, Only War and Dark Heresy (2nd ed.) merged many skills of the earlier game lines; the last column names the later skill. Ascension (DH1) joins several skills into one: [Mastered Skills](mastered-skills.md). Rules: [Using Skills](using-skills.md), [Crafting](crafting.md) (DH1, OW, DH2), [Pursuits](pursuits.md) (DH1).", "", "| Skill | Game lines | Characteristic | Later skill |", "|---|---|---|---|"]
    out += [f"| {link(n)} | {', '.join(e['line'].upper() for e in es)} | {', '.join(dict.fromkeys(e['characteristic'] for e in es))} | {link(SUCCESSORS[n]) if n in SUCCESSORS else '—'} |" for n, es in sorted(skills.items())]
    pages[f"{FOLDER}.md"] = "\n".join(out)
    if args.check:
        print(len(pages), "pages;", len(more), "skills in The Inquisitor's Handbook; sidebars:", [(h, p) for h, p, _ in side])
        return 0
    old = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    for f, t in pages.items():
        write_page(folder / f, re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n", old.get(folder / f, ""))
    print(f"{len(skills)} skills from {sum(map(len, skills.values()))} entries, {len(more)} with uses from The Inquisitor's Handbook, and an index")
    return 0


def modifier_table(boxes):
    return [y for m in boxes for y in ["| Modifier | Example |", "|---|---|", *(f"| {k} | {x} |" for k, x in m), ""]]


if __name__ == "__main__":
    sys.exit(main())
