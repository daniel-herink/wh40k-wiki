"""build_front_page.py -- entities/index.md: every folder of the wiki by topic. Stops if a folder is missing here, so a new one cannot be forgotten."""
import argparse
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_io import write_page  # noqa: E402

LINES = ["dh1", "rt", "dw", "bc", "ow", "dh2"]
# topic -> [(folder, title, contents)]
TOPICS = {
    "Rules": [
        ("rules", "General Rules", "tests, combat, injury, social rules, investigation, contacts, acquisition, missions, faith"), ("psychic-rules", "Psychic Rules", "using psychic powers, phenomena, astropaths"),
        ("dark-arts", "Dark Arts", "daemon weapons and engines, rituals, sorcery, possession, pacts"), ("corruption-and-mutation", "Corruption and Mutation", "Corruption, Insanity, fear, mutations, Gifts of the Gods"),
        ("inquisition", "Inquisition Rules", "Inquests, Explications, relics, cults, clues (DH2)"), ("vehicle-rules", "Vehicle Rules", "driving, vehicle combat, mounts, vehicle traits"),
        ("starship-rules", "Starship Rules", "starship combat, crew, building a ship"), ("navigators", "Navigators and Warp Travel", "Navigator powers, warp travel"), ("variant-rules", "Variant Rules", "fan-made rules that replace a part of the official ones: las weapons, bolt weapons, aerial combat, Astartes starships, Deathwatch house rules"), ("errata", "Errata and FAQ", "the official errata, entry by entry")],
    "Characters": [
        ("character-creation", "Character Creation and Advancement", "creation and advancement of all lines, names, Chapters, ascended characters"), ("chapters", "Space Marine Chapters", "the Chapters of the Deathwatch: benefits, Demeanours, Pasts, Curses (DW)"), ("home-worlds", "Home Worlds", "where characters come from"),
        ("backgrounds", "Backgrounds", "backgrounds (DH2)"), ("roles", "Roles", "roles (DH2)"), ("background-packages", "Background Packages", "extra background for a starting character"), ("origin-path", "Origin Path", "the steps of a Rogue Trader character"),
        ("careers", "Careers", "careers and career ranks"), ("alternate-ranks", "Alternate Ranks", "alternate and advanced ranks"), ("archetypes", "Archetypes", "archetypes (BC)"), ("specialities", "Specialities", "specialities (DW, OW)"),
        ("elite-advances", "Elite Advances", "elite advances"), ("campaign-packages", "Campaign Packages", "packages for a campaign"), ("mode-abilities", "Mode Abilities", "Solo and Squad Mode abilities (DW)"),
        ("deeds", "Deeds", "Deeds (DW)"), ("distinctions", "Distinctions", "Distinctions (DW)"), ("chapter-trappings", "Chapter Trappings", "trappings of the Chapters (DW)")],
    "Regiments": [("regiments", "Regiments", "ready-made regiments (OW)"), ("regiment-creation", "Regiment Creation", "building a regiment (OW)")],
    "Skills, Talents, Traits and powers": [
        ("skills", "Skills", "every Skill, with its uses per line; general rules: [Using Skills](skills/using-skills.md)"), ("talents", "Talents", "every Talent; general rules: [Using Talents](talents/using-talents.md)"), ("traits", "Traits", "every Trait; general rules: [Using Traits](traits/using-traits.md)"), ("psychic-disciplines", "Psychic Disciplines", "disciplines and their powers"), ("psychic-powers", "Psychic Powers", "every power")],
    "Equipment": [
        ("weapons", "Weapons", "every weapon; general rules: [Using Weapons](weapons/using-weapons.md)"), ("qualities", "Weapon Qualities", "weapon qualities and craftsmanship"), ("armour", "Armour", "every armour; general rules: [Using Armour](armour/using-armour.md)"), ("force-fields", "Force Fields", "every force field; general rules: [Using Force Fields](force-fields/using-force-fields.md)"),
        ("gear", "Gear", "ammunition, grenades, upgrades, cybernetics, drugs, poisons, consumables, diseases, services, tools and other gear"), ("vehicles", "Vehicles", "every vehicle")],
    "Starships": [
        ("starship-hulls", "Starship Hulls", "hulls"), ("starship-components", "Starship Components", "Components"), ("starships", "Starships", "ready-made ships"), ("ship-and-warrant-path", "Ship and Warrant Path", "origins of a ship and its Warrant of Trade")],
    "Creatures and people": [("creatures", "Creatures", "every creature"), ("creature-categories", "Creature Categories", "creatures by kind"), ("npcs", "Named Characters", "named characters with a profile")],
    "Worlds and campaigns": [
        ("campaigns", "Campaigns", "for the Game Master: nemeses, Black Crusades, experience awards, building encounters, mission complications, investigation templates and missions"),
        ("generators", "Generators", "random tables for the Game Master: daemons, xenos, flora and fauna, space hulks, star systems, starship encounters, sub-plots"),
        ("world-generator", "World Generator", "creating systems and worlds (RT)"), ("colonies", "Colonies", "founding and running colonies (RT)"), ("planetside-adventures", "Planetside Adventures", "adventures on a planet (RT)"), ("ground-wars", "Ground Wars", "large battles (RT)")],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    named = [f for rows in TOPICS.values() for f, _, _ in rows]
    there = sorted(p.name for p in out.iterdir() if p.is_dir())
    if sorted(named) != there:
        raise SystemExit(f"front page: folders only in one of TOPICS and entities/: {sorted(set(named) ^ set(there))}")
    today = datetime.date.today().isoformat()
    body = ["---", 'title: "Warhammer 40,000 Roleplay Wiki"', "slug: index", "type: index", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(LINES)}]", "tags: [index]", "sources:", '  - "all books"', "---", "",
            "# Warhammer 40,000 Roleplay Wiki", "", "Rules and content of Dark Heresy (1st and 2nd ed.), Rogue Trader, Deathwatch, Black Crusade and Only War. Each page names the books and pages it comes from; fan-made material is marked as such.", ""]
    for topic, rows in TOPICS.items():
        body += [f"## {topic}", "", "| Section | Pages | Contents |", "|---|---|---|"]
        for f, title, contents in rows:
            files = sorted((out / f).glob("*.md"))
            index = next((x for x in (f"{f}.md", f"{f}-rules.md") if (out / f / x).exists()), None)
            body.append(f"| [{title}]({f}/{index or ''}) | {len(files) - bool(index) or 1} | {contents} |")
        body.append("")
    write_page(out / "index.md", "\n".join(body).rstrip() + "\n")
    print(f"front page: {len(named)} sections")
    return 0


if __name__ == "__main__":
    sys.exit(main())
