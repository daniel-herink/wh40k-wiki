"""starship_vessels.py -- reads the ready-made starships and stations of the official Rogue Trader books.

SHIPS names every vessel with the heading it starts at; a stretch ends at the next vessel or at a heading in STOP. The two-column layout puts some boxes
under the wrong vessel; MOVE says where they belong.
"""
import re

key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())                                       # noqa: E731
BK, EA = "rt-battlefleetkoronus", "rt-edgeoftheabyss"
# book: (page ranges, [heading as printed = name])
SHIPS = {
    "rt-corerulebook": ([(210, 212)], ["Wolfpack Raider", "Onslaught Ork Raider", "Wayfarer Station", "Sabre"]),
    "rt-intothestorm": ([(166, 169)], ["Eternal Praetorian", "Measured Response", "Bounty of Scintilla", "Sovereign Venture"]),
    BK: ([(64, 67), (80, 84), (88, 111)], [
        "The Gryphon", "The Sirius", "The Gethsemane", "Cobras of Wrath of Saint Drusus Squadron", "Sword Frigates of Triumph Squadron", "Kroozer", "Attack Ship", "Brute Ram Ship", "Rok", "Hammer Battlekroozer",
        "Hellebore", "Hemlock", "Nightshade", "Aurora", "Eclipse Cruiser", "Shadow Cruiser", "Shadowhunter", "Wraithship", "Dragonship", "The Sword of Elissar", "Stryxis Xebec", "Rak’Gol Butcher", "Rak’Gol Mauler", "Rak’Gol Mangler",
        "Kroot Warsphere", "Soulcage Slaveship", "Hellbringer Planetary Assault Ship", "Devastation Class Cruiser", "Retaliator Class Grand Cruiser", "Pestilaan Light Cruiser", "Slaughter Class Cruiser", "Carnage Class Cruiser",
        "Hades Class Heavy Cruiser", "Infidel Class Raider", "Iconoclast Class Destroyer"]),
    "rt-lure-of-the-expanse": ([(135, 141)], ["Adeptus Mechanicus Probe", "Chains of Dusk", "Fel Hand", "Grace of Sopha", "Hammer of Truth", "Maxim’s Gambit", "Nihontu", "Ordained Destiny", "Colossus", "Shard of Dawn"]),
    "rt-the-soul-reaver": ([(138, 139)], ["Torture-class Cruiser", "Corsair-class Escort", "The Soul Reaver"]),
    "rt-twilight-crusade": ([(116, 120)], ["The Ardent Bane", "Sacrament of Judgement", "Gilded Claw", "Deffstorm", "Shadow’s Edge"]),
    "rt-warpstorm-1-the-frozen-reaches": ([(68, 71)], ["Aegis", "The Bulwark", "Ordained Destiny", "Da Rippa’", "Ork Rok (Damaris Version)", "Ork Rok Production Facility", "System Defence Craft", "The Reaver", "Starweaver"]),
    "rt-warpstorm-2-citadel-of-skulls": ([(68, 69)], ["Debaser", "Gift of Despair", "Dark Lancer"]),
    "rt-warpstorm-3-fallen-suns": ([(68, 73)], ["The Whisper of Anaris", "Annihilator—Flagship of House Amardi", "Freedom’s Price— Flagship of House Feckward", "Aegis", "Optimus Nemesis–Karrad Vall’s Flagship", "Iniquity Reaver Ship", "Crow Spirit Cruiser"]),
    EA: ([(57, 58), (63, 64), (75, 76), (80, 81), (90, 90), (104, 104), (107, 107), (110, 110), (113, 113), (115, 116)], [
        "Da Wurldbreaka", "Memory of Lament", "Rak’Gol Marauder", "Stryxis Caravan Vessel", "Promise of Sedition", "Emperor’s Vow—Flagship of the Winterscale Dynasty", "Implacable Flame—Flagship of",
        "Necessary Expenditure—Flagship of the House of Saul", "Bansidhe—Flagship and Home of the Armengardes", "The Cerberus—Flagship in the (Eventual) Grand Fleet of Trask"]),
    "rt-faithandcoin": ([(54, 54)], ["Da Kaptin’s Kroozer"]),
    "rt-hostileacquisitions": ([(82, 82), (85, 86), (89, 89), (93, 94)], ["Shield VII", "Intervention", "Precedent", "Omnissiah’s Vigil", "Vengeful Martyr", "Nameless Saint"]),
    "rt-thegamemasterskit-sourcebook": ([(26, 27)], ["The Hand of Redemption", "System Ship", "Void Wasp", "The Whisperer"]),
}
FIELDS = ["Hull", "Class", "Dimensions", "Mass", "Crew", "Acceleration", "Accel", "Speed", "Manoeuvrability", "Detection", "Void Shields", "Armour", "Hull Integrity", "Morale", "Crew Population", "Crew Rating", "Turret Rating",
          "Weapon Capacity", "Space", "Power", "SP Total Cost"]
FIELD = re.compile(rf"(?<![\w-])({'|'.join(sorted(FIELDS, key=len, reverse=True))})(?::| (?=Ambition)|\. (?=\d))\s*")
SECTION = re.compile(r"^(essential components|supplemental components|optional components|special rules? and (?:modifier summary|complications)|(?:ship )?complications and special rules|modifier summ[ae]ry|complications"
                     r"|arm[ae]ments? and ord[ie]?nance|additional bonuses and penalties|additional rules|game statistics)\b:?\s*", re.I)


def split(text):
    """-> [(ship, [(section, page, [paragraphs])])], [headings that belong to no ship]"""
    out, stray = [], []
    for book, (ranges, names) in SHIPS.items():
        want, cur, sec = {key(n): n for n in names}, None, None
        for a, z in ranges:
            cur = None
            for p, x in text[book]:
                if not a <= p <= z:
                    continue
                if x.startswith("#"):
                    h = x.lstrip("# ").strip()
                    if key(h) in want:
                        cur = dict(book=book, name=want.pop(key(h)), secs=[("", p, [])])
                        out.append(cur)
                    elif cur:
                        cur["secs"].append((h, p, []))
                    else:
                        stray.append((book, p, h))
                elif cur:
                    m = SECTION.match(x)
                    if m and len(x) > len(m[0]) + 10:
                        cur["secs"].append((m[1], p, []))
                        x = x[m.end():]
                    cur["secs"][-1][2].append(x)
        if want:
            raise SystemExit(f"{book}: no heading for {list(want.values())}")
    return out, stray


# heading of a box -> the vessel it is about (the layout puts it under a neighbour)
MOVE = {(BK, "usingthesirius"): "The Sirius", (BK, "usingthehellebore"): "Hellebore", (BK, "usingshadowhunters"): "Shadowhunter", (BK, "usingsoulcages"): "Soulcage Slaveship", (BK, "excrucian"): "Devastation Class Cruiser",
        (BK, "eternallament"): "Slaughter Class Cruiser", (BK, "mortisexastra"): "Carnage Class Cruiser", (BK, "talonsquadron"): "Infidel Class Raider"}
# sections that are not about a vessel: general text, or components and rules of a race, which have pages of their own
OTHER = re.compile(r"exampleroguetradervessel|ranksinthebattlefleet|spacehulks|craftworldships|thestryxis|stryxisvessels|stryxiscomponents|xenoswarpengine|phaserealityfield|ghostfieldarray|stryxisenvironmental.*|ghosteyedeep.*"
                   r"|stryxisweaponry|stryxisspecialrules|therakgol|rakgol(?:components|weapons|specialrules|weaponryspecialrules)|drives|warpdriveand.*|lifesustainerandcrew.*|howlercannons|roarerbeam|clangertorpedotubes|raiderlandingbay"
                   r"|thekroot|chaosreavers|reaversintheexpanse|karradvall|thesaynayclan|chaoscomponentsandweaponry|eldarcomponents|eldarstarships|npcpilots|vehicles|raider|orkonslaughtraider|usingtheorksof.*|endeavourpurge.*|fromtherephenid.*"
                   r"|objective\d.*|murderousspectres|physiology|lostandthedamned|thelostandthedamned|thedamnedhosts|ofiniquity|wrathumboldt|barsapine.*|theadeptusmechanicus|thewillofthemachinegod|administratum|yuvath.*|immateriumenergyarc"
                   r"|voidskeinrupturecannon")
NOISE = re.compile(r"^(?:[a-z\d]|\d['(]|Fleet Communiqué .*|dge and Hawk.*|Your sister, Victoria|>>>>>.*|TELEPATHIC DUCT.*|\+\+\+\+\+.*|Transmit\?.*)$", re.S)
VALUE = {                                                    # what belongs to the field; the rest is the description, run on
    "Crew": r"(?:10000 crew, 80000.*?approx\.|300,000\+ Kroot, approx\.|.*)", "Accel": r"(?:No max acceleration determined in Imperial records|10 gravities max sustainable acceleration \(minimum\)\.|Unknown max acceleration|Unknown|unknown|varies wildly\.|NA|–|1\.5 gravities, max sustainable(?= Ork)|.*?(?:acceleration|accel(?:eration)?)\b\.?)", "Weapon Capacity": r"(?:See below|(?:(?:Prow|Port|Starboard|Dorsal|Keel|Aft|Fore) \d+\*?|\d+ (?:Prow|Port|Starboard|Dorsal|Keel|Aft|Fore))"
    r"(?:[,;]? (?:(?:Prow|Port|Starboard|Dorsal|Keel|Aft|Fore) \d+\*?|\d+ (?:Prow|Port|Starboard|Dorsal|Keel|Aft|Fore)))*)", "Space": r"(?:[–—-]+|\d+(?: \(Used: \d+\))?)", "Power": r"(?:[–—-]+|\d+(?: \(Used: \d+\))?)", "Crew Population": r"(?:N/A|\d+)",
    "Morale": r"(?:N/A|\d+)", "Turret Rating": r"\d+", "SP Total Cost": r"\d+", "Crew Rating": r"(?:[A-Z]\w+ \(\d+\)|\(\d+\) [A-Z]\w+|Veteran)", "Void Shields": r"(?:[–—-]+|\d+)", "Hull Integrity": r"\d+"}
COLUMNS = ["Speed", "Manoeuvrability", "Detection", "Void Shields", "Armour", "Hull Integrity", "Morale", "Crew Population", "Crew Rating", "Turret Rating", "Weapon Capacity", "Space", "Power"]


def profile(s):
    """-> {field: value}, the text before, between and behind the fields"""
    s = re.sub(r"\bHull integrity:", "Hull Integrity:", s).replace("Crew Morale:", "Morale:").replace("Weapon Capacity:Dorsal", "Weapon Capacity: Dorsal").replace("Port 2 Starboard 2", "Port 2, Starboard 2")
    s = s.replace("Dimensions and statistics: ", "").replace("approx. Mass; 6", "approx. Mass: 6").replace("acceleration (minimum) ", "acceleration (minimum). ")
    ms, got, rest = list(FIELD.finditer(s)), {}, []
    if not ms:
        return {}, [s]
    rest.append(s[:ms[0].start()].strip())
    for n, m in enumerate(ms):
        k, v = {"Acceleration": "Accel"}.get(m[1], m[1]), s[m.end():(ms[n + 1].start() if n + 1 < len(ms) else len(s))].strip()
        if k == "Crew" and "Speed" in got:
            k = "Crew Rating"
        if k in VALUE:
            x = re.match(VALUE[k] + r"(?![\w,])", v, re.S if k == "Crew" else re.I if k == "Weapon Capacity" else 0)
            if not x:
                raise SystemExit(f"{k}: {v[:120]!r} not understood")
            rest.append(v[x.end():].strip(" ."[:1]))
            v = x[0]
        if k in got:
            raise SystemExit(f"{k} twice: {got[k]!r}, {v[:60]!r}")
        got[k] = v.rstrip(" ;")
    return got, [r for r in rest if r]


# paragraphs the layout puts into another box: (book, vessel, start) -> (vessel, heading); None: rules of the race, not of the ship
PARA = [(BK, "Pestilaan Light Cruiser", "Originally, the Monarch of Whispers", "Retaliator Class Grand Cruiser", "Monarch of Whispers"), (BK, "Rak’Gol Mauler", "Numerous Imperial vessels have recorded", "Rak’Gol Mauler", "Carmine Claw"),
        (BK, "Iconoclast Class Destroyer", "Iconoclasts are a favoured vessel", "Iconoclast Class Destroyer", ""), (BK, "Dragonship", "As the Eldar decline", "Dragonship", "Ghostships"), (BK, "Stryxis Xebec", "when used has a 40 percent", None, None),
        (BK, "Brute Ram Ship", "Brute Ram Ships are a completely", "Brute Ram Ship", "Using Brute Ram Ships"), (BK, "Hammer Battlekroozer", "All the guidelines that apply to using Kill", "Hammer Battlekroozer", "Using the Hammer"),
        *(("rt-lure-of-the-expanse", "Colossus", x, None, None) for x in ("Optional Ship Components", "A rare and ancient variation of the Titanforge", "Type Strength Damage", "Excess Void Armour", "For some captains, there is no such",
          "Some captains place opulence", "Table 3-2", "Supplemental Component Appropriate", "2 Excess Void Armour", "Gilded Hull Raiders"))]      # components: on their own pages
CUT = re.compile(r" ?(SHIP COMPLICATIONS AND SPECIAL RULES|SPECIAL RULES AND COMPLICATIONS|ADVENTURE SEEDS|Special Rules and Complications|GhosTships|Rescue HazaRds and RewaRds)$")


def vessels(text):
    """[{book, name, stats, text, secs: [(heading, [paragraphs])], pages}]"""
    raw, _ = split(text)
    by = {(v["book"], v["name"]): v for v in raw}
    for v in raw:
        v["new"], v["pages"], v["stats"], v["text"] = [], set(), {}, []
    left = []
    for v in raw:
        for h, p, xs in v["secs"]:
            k, xs = key(h), [x for x in xs if not NOISE.match(x)]
            if OTHER.fullmatch(k):
                if (v["name"], k) == ("Sword Frigates of Triumph Squadron", "usingthesword"):
                    raise SystemExit("unexpected")
                left.append((v["book"], p, h))
                continue
            to = by[v["book"], MOVE[v["book"], k]] if (v["book"], k) in MOVE else v
            keep = []
            for x in xs:
                hit = next((q for q in PARA if (q[0], q[1]) == (v["book"], v["name"]) and x.startswith(q[2])), None)
                if hit:
                    if hit[3]:
                        w = by[v["book"], hit[3]]
                        w["pages"].add(p)
                        if hit[4]:
                            w["new"].append((hit[4], [x]))
                        else:
                            w["text"].append(x)
                    continue
                cut = CUT.search(x)
                if cut and k not in ("supplementalcomponents",):      # the heading of the next box stands at the end of the line
                    keep.append(x[:cut.start()])
                    to["new"].append((h, keep))
                    keep, h = [], cut[1]
                    continue
                if cut:
                    x = x[:cut.start()]
                if re.search(r"(?:^|\. )Speed: ?[\d–—]|^Hull: |uses the following profile: Hull|^(?:Crew Rating|Weapon Capacity|SP Total Cost|Class): ?\S", x) and "Tactical Speed" not in x:
                    got, rest = profile(x)                   # a profile always belongs to the vessel it stands under
                    if set(got) & set(v["stats"]):
                        raise SystemExit(f"{v['name']}: second profile {set(got) & set(v['stats'])}")
                    v["stats"].update(got)
                    v["text"] += rest
                    v["pages"].add(p)
                elif re.match(r"(?:The following|These) modifiers apply", x) and k.startswith("using"):
                    v["new"].append(("Modifier summary", [x]))
                elif k in ("", "thechordatradedynasty", "gamestatistics"):
                    v["text"].append(x)
                    v["pages"].add(p)
                else:
                    keep.append(x)
            if keep:
                to["new"].append((h, keep))
                to["pages"].add(p)
    for v in raw:                                            # Faith and Coin runs the components on behind the profile
        for x in [x for x in v["text"] if x.startswith("Essential Components: Orky")]:
            a, z = x.split(" Prow Weapons: ")
            v["text"].remove(x)
            v["new"] += [("Essential Components", [a[len("Essential Components: "):]]), ("Supplemental Components", ["Prow Weapons: " + z])]
    for v in raw:
        v["secs"], v["pages"] = v.pop("new"), sorted(v["pages"])
        whole = []
        for x in v["text"]:                                  # a sentence cut by the column break
            if whole and not re.search(r"[.!?:”)]$", whole[-1]):
                whole[-1] += " " + x
            else:
                whole.append(x)
        v["text"] = whole
    return raw, left
