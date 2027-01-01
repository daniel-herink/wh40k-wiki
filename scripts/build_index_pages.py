"""build_index_pages.py -- an index page for every folder whose own builder writes none.

Runs after all builders of entries and before build_front_page.py, which links the index of a folder by its name (weapons/weapons.md).
Everything is read from the finished pages: groups from their tags and tables, values as printed there. An entry that fits no group stands
in the last one, and every page of a folder has to be on its index, or the build stops.
"""
import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_io import page_title, write_page  # noqa: E402

ORDER = ["dh1", "rt", "dw", "bc", "ow", "dh2"]
REPO = Path(__file__).resolve().parent.parent
# words that state an effect; the second list is only asked if no sentence has one of the first
CUES = [re.compile(r"\bre-?roll|(?<!\w)[+–-]\d|\bTests?\b|\bbonus(?:es)?\b|\bpenalt|\bimmune|\bignor|\bno longer|\bcounts? as\b|\b(?:Half|Full|Free) Action|\bReaction\b|\bdoubl|\bhalv|\bFate Point|\bDamage\b|\bTraits?\b|\bTalents?\b|\bPenetration\b"
                   r"|\bProfit Factor\b|\bRounds?\b|\bmetres\b|\bWounds?\b|\bPsy Rating\b|\bQualit(?:y|ies)\b"),
        re.compile(r"\bgains?\b|\bmay\b|\badds?\b|\breduc|\bincreas|\bcannot\b|\bmust\b|\btreat|\bcan\b", re.I)]
NONE = {"", "-", "–", "—", "†", "††", "†††", "n/a", "special"}


def unlink(s):
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)


class Page:
    def __init__(self, path):
        self.slug, self.text = path.stem, path.read_text()
        self.head, self.body = self.text.split("\n---\n", 1)
        self.title = page_title(self.text)
        self.type = re.search(r"(?m)^type: (.*)$", self.head)[1]
        self.tags = self.listed("tags")
        self.lines = [x for x in ORDER if x in self.listed("lines")]
        self.fan = bool(re.search(r"(?m)^authority: fan$", self.head))
        self.books = {m for m in re.findall(r'(?m)^  - "(\w+/[\w-]+)', self.head)}
        self.link = f"[{self.title}]({self.slug}.md)"
        self.line = ", ".join(x.upper() for x in self.lines) + (" (fan)" if self.fan else "")
        self.rows = []
        head = None
        for x in self.body.split("\n"):
            if not x.startswith("|"):
                head = None
                continue
            c = [unlink(y).replace("*", "").strip() for y in re.split(r"(?<!\\)\|", x.strip()[1:-1])]
            if head is None:
                head = c
            elif not set("".join(c)) <= set("-: "):
                self.rows.append(dict(zip(head, c)))

    def listed(self, key):
        """A list of the front matter, written as [a, b] or as one item per line."""
        m = re.search(rf"(?m)^{key}:(?: \[(.*)\]|((?:\n *- .*)+))$", self.head)
        return [x.strip(" \"") for x in (m[1].split(",") if m[1] is not None else re.findall(r"- (.*)", m[2]))] if m else []

    def values(self, *names):
        """The different printed values of a column, in the order of the page."""
        out = [re.sub(r"[†※]", "", r[n]).strip() for r in self.rows if "Source" in r for n in names if n in r]      # the footnotes stand on the page
        seen = {}
        for x in out:                                        # "1d10+4I" = "1d10+4 I", "Half" = "Half Action"
            if x.lower() not in NONE:
                seen.setdefault(re.sub(r"[\s.]|action", "", x.lower()).replace("−", "-").replace("–", "-"), x)
        return list(seen.values())

    def shown(self, *names):
        v = self.values(*names)
        return "—" if not v else "; ".join(v) if len(v) <= 3 else "several values"

    def label(self, name):
        m = re.search(rf"(?m)^\*\*{name}:\*\* (.+)$", self.body)
        return unlink(m[1]).replace("|", "\\|") if m else ""

    def summary(self):
        """The first sentence that states an effect, in the words of the book."""
        b = self.body.split("## Rules text\n")[-1]
        b = re.sub(r"<!-- errata -->.*", "", b, flags=re.S)
        said = [s.strip() for p in b.split("\n\n") if p.strip() and p.strip()[0] not in "#|_*->!<" for s in re.split(r"(?<=[.!?”]) (?=[A-Z“])", unlink(" ".join(p.split())))]
        s = next((s for cue in CUES for s in said if cue.search(s)), said[0] if said else "—").replace("|", "\\|")
        return s if len(s) <= 220 else s[:220].rsplit(" ", 1)[0].rstrip(",;:") + " …"


def alpha(p):
    return re.sub(r"[^a-z0-9 ]", "", p.title.lower())


def table(head, rows):
    if len(head) == 1:
        return [*(f"- {r[0]}" for r in rows), ""]
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows), ""]


def grouped(pages, groups, head, row, rest="Other"):
    """groups = [(heading, test)]; a page stands under every heading whose test it passes, or under rest."""
    out, seen = [], set()
    for name, test in [*groups, (rest, lambda p: p.slug not in seen)]:
        ps = sorted((p for p in pages if test(p)), key=alpha)
        if ps:
            out += [f"## {name}", "", *table(head, [row(p) for p in ps])]
            seen |= {p.slug for p in ps}
    return out


def letters(pages, head, row):
    first = {}
    for p in sorted(pages, key=alpha):
        first.setdefault(alpha(p)[:1].upper() if alpha(p)[:1].isalpha() else "0–9", []).append(p)
    out = [" · ".join(f"[{x}](#{x.lower()})" for x in first), ""]
    for x, ps in first.items():
        out += [f"## {x}", "", *table(head, [row(p) for p in ps])]
    return out


# ---- one function per folder: pages -> (introduction, body)
def weapons(ps, out):
    def cls(*names):
        return lambda p: any(re.search(rf"\b(?:{'|'.join(names)})\b", v) for v in p.classes)
    for p in ps:
        p.classes = p.values("Class") + ([p.label("Class")] if p.label("Class") else [])
    groups = [("Pistol weapons", cls("Pistol")), ("Basic weapons", cls("Basic")), ("Heavy weapons", cls("Heavy")), ("Thrown weapons", cls("Thrown")), ("Melee weapons", cls("Melee")), ("Exotic weapons", cls("Exotic")),
              ("Mounted weapons", cls("Mounted")), ("Vehicle and flyer weapons", cls("Vehicle", "Primary", "Missile")), ("Knight weapons", cls("Knight", "Armiger", "Moirax")), ("Battlesuit weapons", cls("Crisis", "Riptide", "Hazard"))]
    return ("Weapons by the class printed in their profile. A weapon with profiles of several classes stands under each of them.",
            grouped(ps, groups, ["Weapon", "Game line", "Damage", "Pen"], lambda p: [p.link, p.line, p.shown("Dam", "Damage"), p.shown("Pen")], "No class printed"))


XENOS = re.compile(r"eldar|kabalite|corsair|aspect|wych|ghosthelm|kroot|\bxv-?\d|['‘’](?:ard|eavy)|\bork|squighide|boss pole|iron gob|mecronid", re.I)


def armour(ps, out):
    def kind(p):
        n = p.title
        if "battlesuit" in p.tags or re.search("battlesuit", n, re.I):
            return "Battlesuits"
        if XENOS.search(n):
            return "Xenos armour"
        for rx, g in ((r"powere?d? armour|terminator|artificer|centurion", "Power, artificer and Terminator armour"), (r"carapace", "Carapace armour"), (r"flak", "Flak armour"), (r"mesh", "Mesh armour")):
            if re.search(rx, n, re.I):
                return g
        m = re.search(r"(?m)^\*\*(Primitive|Carapace|Flak|Mesh|Power) Armour[^*]*\*\* \(", p.body)
        return {"Primitive": "Primitive armour", "Carapace": "Carapace armour", "Flak": "Flak armour", "Mesh": "Mesh armour", "Power": "Power, artificer and Terminator armour"}[m[1]] if m else None
    names = ["Power, artificer and Terminator armour", "Carapace armour", "Flak armour", "Mesh armour", "Primitive armour", "Xenos armour", "Battlesuits"]
    return ("Armour by type.", grouped(ps, [(n, lambda p, n=n: kind(p) == n) for n in names], ["Armour", "Game line", "Locations", "AP"], lambda p: [p.link, p.line, p.shown("Locations"), p.shown("AP")], "Other armour and single pieces"))


def force_fields(ps, out):
    return "All force fields.", table(["Force field", "Game line", "Protection"], [[p.link, p.line, p.shown("Protection")] for p in sorted(ps, key=alpha)])


EFFECT = "The last column quotes the first sentence of the rules text that states an effect; the full rules are on the page."


def talents(ps, out):
    return f"All Talents in alphabetical order. {EFFECT}", letters(ps, ["Talent", "Game line", "Effect"], lambda p: [p.link, p.line, p.summary()])


KINDS = {"creature-trait": "creature", "ascended-trait": "ascended character", "daemon-engine-trait": "daemon engine", "vehicle-trait": "vehicle", "horde-trait": "Horde", "mount-trait": "mount", "minion-trait": "minion"}


def traits(ps, out):
    return f"All Traits in alphabetical order, with what they belong to. {EFFECT}", letters(ps, ["Trait", "Of", "Game line", "Effect"], lambda p: [p.link, ", ".join(KINDS[t] for t in p.tags if t in KINDS) or "—", p.line, p.summary()])


def psychic_powers(ps, out):
    names = {f.stem: page_title(f.read_text()) for f in (out / "psychic-disciplines").glob("*.md") if f.stem != "psychic-disciplines"}
    for p in ps:
        line = next((x for x in p.body.split("\n") if x.startswith("Discipline")), "")
        p.of = set(re.findall(r"psychic-disciplines/([\w-]+)\.md", line))
    groups = [(f"[{n}](../psychic-disciplines/{s}.md)", lambda p, s=s: s in p.of) for s, n in sorted(names.items(), key=lambda x: x[1])]
    return "Powers by discipline. A power of several disciplines stands under each of them.", grouped(ps, groups, ["Power", "Game line", "Action", "Range"], lambda p: [p.link, p.line, p.shown("Action"), p.shown("Range")])


def psychic_disciplines(ps, out):
    chapters = {page_title(f.read_text()).lower() for f in (out / "chapters").glob("*.md")}
    groups = [("Disciplines of several game lines", lambda p: len(p.lines) > 2), ("Space Marine Chapters", lambda p: p.title.removesuffix(" Powers").lower() in chapters),
              ("Xenos", lambda p: re.match(r"Eldar|Rak|Tyranid|Weirdboy", p.title)), ("Chaos", lambda p: re.search(r"Chaos|Nurgle|Slaanesh|Tzeentch|Daemon |Exalted|Unaligned|Malefic", p.title))]
    return "Each discipline page lists its powers.", grouped(ps, groups, ["Discipline", "Game line", "Powers"], lambda p: [p.link, p.line, str(len(set(re.findall(r"psychic-powers/([\w-]+)\.md", p.body))))], "Other disciplines")


NAMES = {"dh1": "Dark Heresy (1st ed.)", "rt": "Rogue Trader", "dw": "Deathwatch", "bc": "Black Crusade", "ow": "Only War", "dh2": "Dark Heresy (2nd ed.)"}


LINE_HEAD = re.compile("(?:" + "|".join(map(re.escape, [*NAMES.values(), *(x.upper() for x in ORDER)])) + r")(?:\\b|$|,)")


def careers(ps, out):
    groups = [("Dark Heresy (1st ed.)", lambda p: "dh1" in p.lines and "ascended-career" not in p.tags), ("Dark Heresy (1st ed.): ascended careers", lambda p: "ascended-career" in p.tags),
              ("Rogue Trader", lambda p: "rt" in p.lines and not p.fan), ("Rogue Trader: fan-made", lambda p: "rt" in p.lines and p.fan), ("Deathwatch", lambda p: "dw" in p.lines)]
    return ("Careers by game line. The characters of the other lines: [Archetypes](../archetypes/archetypes.md) (BC), [Specialities](../specialities/specialities.md) (OW), [Roles](../roles/roles.md) (DH2).",
            grouped(ps, groups, ["Career"], lambda p: [p.link]))


def alternate_ranks(ps, out):
    def need(p):
        s = p.label("Required Careers?") or p.label("Requirements") or p.label("Prerequisites") or p.label("Restrictions") or "—"
        return s if len(s) <= 160 else s[:160].rsplit(" ", 1)[0].rstrip(",;") + " …"
    kinds = [("alternate-rank", "alternate ranks"), ("elite-advance", "elite advances"), ("advanced-speciality", "advanced specialities"), ("chapter-advances", "Chapter advances"), ("cell-directive", "Cell Directives")]
    groups = [(f"{NAMES[x]}: {n}{', fan-made' if fan else ''}", lambda p, x=x, t=t, fan=fan: x in p.lines and t in p.tags and p.fan == fan) for x in ORDER for t, n in kinds for fan in (False, True)]
    return "Alternate ranks and the like by game line. The elite advances of DH2 have [their own list](../elite-advances/elite-advances.md).", grouped(ps, groups, ["Name", "Career or requirements"], lambda p: [p.link, need(p)])


def mode_abilities(ps, out):
    groups = [("General", lambda p: "codex" in p.tags), ("Chapters", lambda p: "chapter" in p.tags), ("Salients and vigils", lambda p: {"salient", "vigil"} & set(p.tags)), ("Traitor Legions", lambda p: "traitor-legion" in p.tags)]
    return "Solo and Squad Mode abilities by who has them.", grouped(ps, groups, ["Page", "Game line", "Abilities"], lambda p: [p.link, p.line, ", ".join(dict.fromkeys(r["Ability"] for r in p.rows if "Ability" in r))])


def home_worlds(ps, out):
    return ("Home worlds by game line; a world of several lines stands under each.",
            grouped(ps, [(NAMES[x], lambda p, x=x: x in p.lines) for x in ORDER], ["Home world", "Game line"], lambda p: [p.link, p.line]))


def origin_path(ps, out):
    stages = ["birthright", "lure-of-the-void", "trials-and-travails", "motivation", "lineage"]
    title = {p.slug: p.title for p in ps}
    return ("The stages of the Rogue Trader Origin Path and their choices.",
            grouped(ps, [(f"[{title[s]}]({s}.md)", lambda p, s=s: s in p.tags and p.slug not in stages) for s in stages], ["Choice"], lambda p: [p.link]))


def creature_categories(ps, out):
    covers = {p.slug: set(re.findall(r"\]\(([\w-]+)\.md\)", p.body)) for p in ps}
    groups = [("Xenos", lambda p: p.slug == "xenos" or p.slug in covers["xenos"]), ("Chaos", lambda p: p.slug == "chaos" or p.slug in covers["chaos"])]
    return "Kinds of creatures. All creatures in one list: [Creatures](../creatures/creatures.md).", grouped(ps, groups, ["Category", "Game line"], lambda p: [p.link, p.line], "Others")


def plain(what, text):
    def f(ps, out):
        def topics(p):
            said = [unlink(x) for x in re.findall(r"(?m)^##+ (.+)$", p.body)]
            top = [unlink(x) for x in re.findall(r"(?m)^## (.+)$", p.body) if x != "Errata and FAQ" and not LINE_HEAD.match(unlink(x))]
            h = top or list(dict.fromkeys(re.sub(r" \([A-Z0-9, ]+\)$", "", x) for x in said if not LINE_HEAD.match(x) and x != "Errata and FAQ"))
            return f"{len(h)} entries" if p.type == "gear" and len(h) > 12 else ", ".join(h[:8]) + " and more" if len(h) > 9 else ", ".join(h) or "—"
        return text, table([what, "Game line", "Contents"], [[p.link, p.line, topics(p)] for p in sorted(ps, key=alpha)])
    return f


FOLDERS = {"weapons": ("Weapons", weapons), "armour": ("Armour", armour), "force-fields": ("Force Fields", force_fields), "gear": ("Gear", plain("Page", "Equipment other than weapons, armour and force fields.")), "talents": ("Talents", talents),
           "traits": ("Traits", traits), "psychic-disciplines": ("Psychic Disciplines", psychic_disciplines), "psychic-powers": ("Psychic Powers", psychic_powers), "careers": ("Careers", careers), "alternate-ranks": ("Alternate Ranks", alternate_ranks),
           "mode-abilities": ("Mode Abilities", mode_abilities), "home-worlds": ("Home Worlds", home_worlds), "origin-path": ("Origin Path", origin_path), "creature-categories": ("Creature Categories", creature_categories),
           "corruption-and-mutation": ("Corruption and Mutation", plain("Page", "Corruption, Insanity, fear and mutation.")), "vehicle-rules": ("Vehicle Rules", plain("Page", "The rules of vehicles and mounts.")),
           "campaign-packages": ("Campaign Packages", plain("Package", "Packages for a campaign."))}
LISTED = {"gear", "corruption-and-mutation", "vehicle-rules"}             # here the pages of general rules are entries like the others


def committed(path):
    """The page in the last commit: its folder was emptied earlier in the rebuild, and the dates would be lost."""
    try:
        return subprocess.run(["git", "show", f"HEAD:entities/{path}"], cwd=REPO, capture_output=True, text=True).stdout or None
    except OSError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    missing = [d.name for d in sorted(out.iterdir()) if d.is_dir() and d.name not in FOLDERS and not any((d / f"{d.name}{x}.md").exists() for x in ("", "-rules"))]
    if missing:
        raise SystemExit(f"no index and not in FOLDERS: {missing}")
    today, total = datetime.date.today().isoformat(), 0
    for folder, (title, make) in FOLDERS.items():
        ps = [Page(f) for f in sorted((out / folder).glob("*.md")) if f.stem != folder]
        rules = [] if folder in LISTED else [p for p in ps if p.type in ("rules", "index", "talent-category") or {"rules", "talent-category"} & set(p.tags)]
        if folder == "origin-path":
            rules = []
        entries = [p for p in ps if p not in rules]
        intro, body = make(entries, out)
        lines = [x for x in ORDER if any(x in p.lines for p in ps)]
        head = ["---", f'title: "{title}"', f"slug: {folder}", "type: index", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [index, {', '.join('line-' + x for x in lines)}]", "sources:",
                *(f'  - "{b}"' for b in sorted(set().union(*(p.books for p in ps)))), "---", "", f"# {title}", "", intro, ""]
        if rules:
            head += ["**General pages:** " + ", ".join(p.link for p in rules), ""]
        text = "\n".join([*head, *body]).rstrip() + "\n"
        lost = [p.slug for p in ps if f"]({p.slug}.md)" not in text]
        if lost:
            raise SystemExit(f"{folder}: not on the index: {lost[:10]}")
        path = out / folder / f"{folder}.md"
        write_page(path, text, path.read_text() if path.exists() else committed(f"{folder}/{folder}.md"))
        total += len(ps)
    print(f"{len(FOLDERS)} index pages for {total} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
