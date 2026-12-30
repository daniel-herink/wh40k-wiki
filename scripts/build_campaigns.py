"""build_campaigns.py -- entities/campaigns/: rules for campaigns, nemeses, encounters and experience of all lines (layout approved by the user, docs/GM_TOOLS_LAYOUT.md).

Works as build_generators.py, whose functions it uses; a page here has sections, one for each line or part: (heading or "", tag for its headings, [stretches]). Tables: data/campaign_tables.json.
--check DIR writes the pages there instead, with left_out.txt, and prints what looks cut.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_generators as gen  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_ow_rules import see_also  # noqa: E402
from build_rules_pages import md  # noqa: E402
from page_io import write_page  # noqa: E402

HA, GB, TD, BC, BK = "rt-hostileacquisitions", "dh2-gamemaster-s-kit-book", "bc-tome-of-decay", "bc-core-rulebook", "bc-game-master-s-kit"
D1, AS, RT, OW, D2 = "dh1-core-rulebook", "dh1-ascension", "rt-corerulebook", "ow-core-rulebook", "dh2-core-rulebook"
EB, JR, OR, DK = "dh2-enemies-beyond", "dw-jerichoreach", "dw-outerreach", "dw-game-master-s-kit"
EI, EO = "dh2-enemies-within", "dh2-enemies-without"
TEMPLATES = {EI: {85: "the gathering storm", 90: "a bloody harvest", 97: "the spiralled descent", 104: "the illuminated pathway", 108: "at the heart of madness", 115: "the inner workings", 122: "contempt of court", 127: "breaking the mould"},
             EO: {81: "disastrous dealings", 86: "lost contact", 92: "the great hunt", 99: "from the shadows", 105: "relics of the past", 112: "the enemy of my enemy", 123: "night’s dark masters", 129: "dance of treachery"},
             EB: {83: "flotsam and jetsam", 89: "chains of supply", 95: "awakening darkness", 99: "the red monk", 104: "a voice from the dark", 111: "new wounds, old blood", 117: "the spiralling towers", 121: "the lingering stench", 127: "the soul harvest"}}
SPOILER = "**For the Game Master only:** this page gives away plots."


def templates(book):
    return [("", "", [(book, p, f"Investigation Template: {name}", p, None)]) for p, name in TEMPLATES[book].items()]


PAGES = {
    "nemeses": ("Nemeses", "recurring enemies: the Nemesis Path (RT), Crafting a Nemesis (DH2)", [
        ("Rogue Trader", "RT", [(HA, 111, "Chapter IV: The Nemesis Path", 125, "fleshiNg out a Nemesis")]), ("Dark Heresy (2nd ed.)", "DH2", [(GB, 26, "Nemeses", 31, None)])]),
    "launching-a-black-crusade": ("Launching a Black Crusade", "Infamy goals, forces, Crusade Map and turns (BC)", [
        ("", "", [(BC, 268, "An Epic Destiny", 270, "Compacts")]), ("", "", [(BK, 32, "bringers OF ruin", 32, None)]), ("", "", [(TD, 75, "Launching a Black Crusade", 86, None)])]),
    "experience-awards": ("Experience Awards", "experience and other rewards, all lines", [
        ("Dark Heresy (1st ed.)", "DH1", [(D1, 229, "EXPERIENCE POINTS", 230, "Fate Points"), (AS, 194, "Ascension and Experience Points", 194, None)]), ("Rogue Trader", "RT", [(RT, 292, "REWARDS: THE MEASURE OF SUCCESS", 293, "MASS COMbATS")]),
        ("Black Crusade", "BC", [(BC, 267, "EXPERIENCE POINTS", 267, "INFAMY")]), ("Only War", "OW", [(OW, 293, "EXPERIENCE POINTS", 294, None)]), ("Dark Heresy (2nd ed.)", "DH2", [(D2, 372, "reWards", 374, None)])]),
    "building-encounters": ("Building Encounters", "types of NPC, encounter level, threat threshold (DH2)", [("", "", [(D2, 381, "nPC tyPes", 381, "nPC Profiles"), (D2, 383, "building Combat enCounters", 384, None)])]),
    "warp-breaches": ("Warp Phenomena and Breaches", "where the Warp breaks through, random phenomena (DH2)", [("", "", [(EB, 137, "The Warp and Realspace", 139, None)])]),
    "military-campaigns": ("Military Campaigns", "planetary invasion and defence by phases (OW)", [("", "", [(OW, 300, "Campaigns", 302, "RUNNING MASSIVE BATTLES")])]),
    "mission-complications": ("Mission Complications", "complications of the salients and the Outer Reach, building blocks for missions (DW)", [
        ("", "", [(JR, 54, "Hadex Complications", 55, None)]), ("", "", [(JR, 108, "Complications", 109, None)]), ("", "", [(JR, 166, "Orpheus Salient Complications", 168, None)]),
        ("", "", [(OR, 46, "OUTER REACH COMPLICATIONS", 47, None)]), ("", "", [(DK, 28, "Mission Building", 31, None)])]),
    "investigation-templates-hereticus": ("Investigation Templates: Ordo Hereticus", "8 outlines (DH2)", templates(EI)),
    "investigation-templates-xenos": ("Investigation Templates: Ordo Xenos", "8 outlines (DH2)", templates(EO)),
    "investigation-templates-malleus": ("Investigation Templates: Ordo Malleus", "9 outlines (DH2)", templates(EB)),
    "deathwatch-missions": ("Deathwatch Missions", "13 outlines: Acheros, Canis and Orpheus Salients, Outer Reach (DW)", [
        ("", "", [(JR, 49, "turning point: stigmartus command station", 53, None)]), ("", "", [(JR, 101, "Canis Mission Concepts", 107, None)]), ("", "", [(JR, 158, "Orpheus Missions", 165, None)]),
        ("", "", [(OR, 42, "Dead Cabal Missions", 46, "OUTER REACH COMPLICATIONS")])]),
}
SEE = {
    "nemeses": "[Criminal Reputation](../rules/criminal-reputation.md), [Adversary Upgrades](../generators/adversary-upgrades.md)", "launching-a-black-crusade": "[Infamy](../rules/infamy.md)",
    "experience-awards": "[Missions](../rules/missions.md) (experience and Renown in Deathwatch), [Fate Points](../rules/fate-points.md)", "building-encounters": "[Adversary Upgrades](../generators/adversary-upgrades.md)",
    "warp-breaches": "[Psychic Phenomena](../psychic-rules/psychic-phenomena.md), [Daemon Generator](../generators/daemon-generator.md)", "military-campaigns": "[Missions](../rules/missions.md)",
    "mission-complications": "[Missions](../rules/missions.md), [Deathwatch Missions](deathwatch-missions.md)", "deathwatch-missions": "[Missions](../rules/missions.md), [Mission Complications](mission-complications.md)",
    **{f"investigation-templates-{o}": "[Exploration and Investigation](../rules/exploration-and-investigation.md), [Sub-Plots](../generators/sub-plots.md)" for o in ("hereticus", "xenos", "malleus")}}
BACK = {"rules/criminal-reputation": "nemeses", "rules/infamy": "launching-a-black-crusade", "rules/fate-points": "experience-awards", "psychic-rules/psychic-phenomena": "warp-breaches", "rules/missions": "mission-complications",
        "rules/exploration-and-investigation": "investigation-templates-hereticus"}
gen.UNDER.update({
    "nemesis": "Nemesis Path Choices", "crusade-6": "Drawing New Crusade Forces", "crusade-7": "Enemy Reinforcements", "crusade-8": "Map Events (Optional)", "xp-dh1": "Encounter Difficulty", "xp-rt": "Detailed Method", "xp-bc": "DETAILED METHOD",
    "xp-ow": "DETAILED METHOD", "xp-dh2": "detailed method", "threat": "threat threshold", "phenomena": "The Thin Veil", "hadex-3": "using hAdex complicAtions", "hadex-4": "Temporal Complications", "hadex-5": "Spatial Complications",
    "hadex-6": "Daemonic Complications", "canis": "Complications", "orpheus": "Orpheus Salient Complications", "outer": "OUTER REACH COMPLICATIONS"})
gen.HEAD.update({"Chapter IV: The Nemesis Path": "The Nemesis Path", "Chapter II:": "", "Complications": "Canis Salient Complications", "bringers OF ruin": "Bringers of Ruin", "The Final Fate M": "The Final Fate", "Command HQ": "Command HQ"})
gen.LEVEL.update({"MIssIOn OVerVIeW": 3, "nPC tyPes": 2, "building Combat enCounters": 2, "balanCing enCounters": 2})
gen.PAGE_HEAD[(TD, 75, "Launching a Black Crusade")] = "Launching a Black Crusade (Tome of Decay)"
gen.TEXT = [
    (D1, 229, r"^## Experience Points$", ""), (D1, 230, r"^#+ Table 8–1: Encounter Difficulty$", "#### Encounter Difficulty"),
    (JR, 54, r"^Table 1-4: Temporal Complications$", "#### Temporal Complications"), (JR, 55, r"^Table 1-5: Spatial Complications$", "#### Spatial Complications"), (JR, 55, r"^Table 1-6: Daemonic Complications$", "#### Daemonic Complications"),
    (HA, 111, r"^For what purpose were those years.*$", ""), (JR, 54, r"^d5 Complication 1 Altered.*$", ""), (JR, 55, r"^d5 Complication 1 Blinking.*$", ""), (BC, 268, r"^echanically", "Mechanically"), (D2, 373, r"teeming st masses of humanity in the 41 M", "teeming masses of humanity in the 41st M"),
    (GB, 30, r"^selection of", "A selection of"), (GB, 30, r" The Inevitable Order, Heretek Cabal$", r"\n#### The Inevitable Order, Heretek Cabal"), (BK, 32, r"^In the Black crusade core ruleBook", "In the Black Crusade Core Rulebook"),
    (BK, 32, r"^The Black crusade core ruleBook", "The Black Crusade Core Rulebook"), *((EB, 139, rf" In the presence of a Daemon of {g}:$", rf"\nIn the presence of a Daemon of {g}:") for g in ("Khorne", "Tzeentch", "Nurgle", "Slaanesh")),
    (EI, 85, r"^### ACt ii: the$", "#### Act II: The Clouds Darken"), (EI, 85, r"^#### Clouds dArken$", ""), (EI, 85, r"within the st Hrax 61 regiment", "within the Hrax 61st regiment"),
    (EO, 123, r"^### Act I: The$", "#### Act I: The Remnants of Hell"), (EO, 123, r"^#### Remnants of Hell$", ""), (EO, 105, r"^Act II: Life in the Jungle$", "#### Act II: Life in the Jungle"),
    (EI, 122, r"^ACt ii: AftermAth, ACCusAtion, And shAdow plAyers ", r"#### Act II: Aftermath, Accusation, and Shadow Players\n"), (EI, 122, r"^ACt iii: two birds with one stone$", "#### Act III: Two Birds with One Stone"),
    *((b, p, r"(?i)^possible complications:$", "#### Possible Complications") for b, ps in ((EI, (85, 90, 104, 115, 122)), (EO, (81, 92, 123)), (EB, (95,))) for p in ps),
]
gen.MOVE = [(HA, 112, "GM Centred Method some", 111, "Creating a Nemesis"), (HA, 114, "working his way down", 112, "interseCtiOn methOD"), (HA, 125, "kindred. His vision", 124, "the pOlitiCO"), (HA, 125, "Governor on the planet", 124, "the pOlitiCO"), (TD, 78, "count as a Cabal", 78, "Cabals"), (D2, 384, "• Difficult Terrain", 384, "Combat CirCumstanCes")]


GAMES = re.compile(r"(?i)\b(dark heresy|rogue trader|deathwatch|black crusade|only war|warhammer 40,000)\b")
RUN_IN = re.compile(r"(?:^|(?<=[.!?…”] ))((?:[A-Z“‘][\w’”\-]*[,!?…]*|of|the|and|to|in|on|a|an|for|from|with|his|its|at|or|by|into)(?: (?:[A-Z“‘][\w’”\-]*[,!?…]*|of|the|and|to|in|on|a|an|for|from|with|his|its|at|or|by|into)){0,8}): (?=[A-Z])")


def finished(lines, tag, down, outlines):
    """headings: one level down under the heading of a line, with the line behind them; names of the games without small capitals; in outlines the names of objectives and complications in bold"""
    out = []
    for x in lines:
        x = GAMES.sub(lambda m: m[0].title() if re.search(r"[A-Z]{2}|[a-z][A-Z]", m[0]) else m[0], x)
        if m := re.match(r"(#+) (.+)$", x):
            head = re.sub(r"(?<=: )(the|a|an|at|to|into|from|in|on|of)\b", lambda n: n[1].capitalize(), re.sub(r"\bAct (I{1,3})\b", lambda n: n[0].upper().replace("ACT", "Act"), m[2], flags=re.I))
            if n := re.match(r"Investigation Template: (.+)$", head):
                x = f"## {n[1]}"
            else:
                x = f"{'#' * (len(m[1]) + down)} {head}{f' ({tag})' if tag else ''}"
        elif outlines and not x.startswith(("|", "•", "_", "**")):
            cuts = sorted({0, *(m.start() for m in RUN_IN.finditer(x))})
            for a, b in zip(cuts, [*cuts[1:], len(x)]):
                out += [RUN_IN.sub(r"**\1:** ", x[a:b].strip(), count=1), ""]
            continue
        out.append(x)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", type=Path)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    tables = json.loads((args.manifest.parent / "campaign_tables.json").read_text())
    names = [re.escape(r[1]) for k in ("hadex-4", "hadex-5", "hadex-6") for r in tables[k]["rows"]]
    gen.LABEL = re.compile(gen.LABEL.pattern.replace("[.!?†)]", "[.!?†)…]", 1).replace("((?:Skills|", "((?:" + "|".join(names) + "|The Enemy Within|The Enemy Without|The Enemy Beyond|Special Ability|Trademark|Skills|", 1))
    raw = {b: gen.clean(paragraphs(args.raw_dir, meta[b]), b) for b in {s[0] for p in PAGES.values() for _, _, ss in p[2] for s in ss}}
    today, used, left, pages, every = datetime.date.today().isoformat(), set(), [], {}, []

    def front(title, slug, kind, lines, src):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [rules, campaigns, gm, {', '.join(f'line-{x}' for x in lines)}]",
                "sources:", *dict.fromkeys(src), "---", "", f"# {title}", ""]
    for slug, (title, _, sections) in PAGES.items():
        body, src, lines = [], [], []
        outlines = slug.startswith(("investigation-", "deathwatch-"))
        for head, tag, stretches in sections:
            part, s = gen.page_body(stretches, raw, tables, meta, used, left)
            body += [*([f"## {head}", ""] if head else []), *gen.table_links("\n".join(finished(part, tag, bool(head), outlines))).split("\n")]
            src += s
            lines += [x for x in (st[0].split("-")[0] for st in stretches) if x not in lines]
        every += [x for x in lines if x not in every]
        text = "\n".join([*front(title, slug, "rules", lines, src), f"**See also:** {SEE[slug]}", "", *([SPOILER, ""] if outlines else []), *body])
        if outlines:
            text = text.replace("Table 3–2: Warp Phenomena on page 137", "[Table 3–2: Warp Phenomena](warp-breaches.md#the-thin-veil)")
        pages[slug] = text
    if gone := set(tables) - used:
        raise SystemExit(f"tables without a place: {sorted(gone)}")
    every = [x for x in ("dh1", "rt", "dw", "bc", "ow", "dh2") if x in every]
    books = [st[0] for p in PAGES.values() for _, _, ss in p[2] for st in ss]
    pages["campaigns"] = "\n".join([*front("Campaigns", "campaigns", "index", every, [f'  - "{b.split("-")[0]}/{b}"' for b in books]), "Rules and outlines for the Game Master. Random tables: [Generators](../generators/generators.md).", "",
                                    *md(["Page", "Contents"], [[f"[{t}]({s}.md)", c] for s, (t, c, _) in PAGES.items()])])
    out = args.check or args.out / "campaigns"
    out.mkdir(parents=True, exist_ok=True)
    for slug, t in pages.items():
        t = re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n"
        if not args.check:
            write_page(out / f"{slug}.md", t)
            continue
        (out / f"{slug}.md").write_text(t)
        for x in t.split("---\n", 2)[2].strip().split("\n\n"):
            if not x.startswith(("#", "|", "_", "- ", "•", "[")) and (x[0].islower() or not re.search(r"[.!?:”’)…*]$", x)):
                print(f"CUT {slug}: {x[:80]} … {x[-60:]}")
    if args.check:
        (out / "left_out.txt").write_text("".join(f"{b} {p} {x}\n" for b, p, x in left))
    else:
        for page, slug in BACK.items():
            see_also(args.out / f"{page}.md", [f"[{PAGES[slug][0]}](../campaigns/{slug}.md)"])
    print(f"{len(PAGES)} pages on campaigns and an index, {len(used)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
