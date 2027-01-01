"""rule_links.py -- links from any page to the rules in entities/corruption-and-mutation/, and from those rules to talents and traits.
Used by write_page() in page_io.py.

Linked are the tables a text names ("Table 12-3: Minor Mutations", "Table 8-8: Malignancies") and the words "Minor Mutation" and
"Major Mutation", which only Dark Heresy (1st ed.) uses. The first mention in a paragraph is enough.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "corruption-and-mutation"
TO = f"../{FOLDER}/"
TABLES = [(r"Table 12[–-] ?3:? ?(?:Minor Mutations?)?", "mutations.md#minor-mutations-dh1"), (r"Table 12[–-] ?4:? ?(?:Major Mutations?)?", "mutations.md#major-mutations-dh1"),
          (r"Table 14[–-] ?3: ?Mutations?", "mutations.md#mutations-rt"), (r"Table 8[–-]16: ?Mutations?", "mutations.md#mutations-dh2"),
          (r"Table 8[–-]8: ?Malignancies", "malignancies.md#malignancies-dh1"), (r"Table 10[–-]8: ?Malignancies", "malignancies.md#malignancies-rt"),
          (r"Table 9[–-]9: ?Malignancies", "malignancies.md#malignancies-ow"), (r"Table 8[–-]15: ?Malignancies", "malignancies.md#malignancies-dh2"),
          (r"Table 9[–-]1: ?Gifts of the Gods", "gifts-of-the-gods.md#gifts-of-the-gods-table"),
          (r"Daemonic Gifts", "daemonic-gifts.md"), (r"Archetype of Power", "daemon-princes.md#archetypes-of-power"),
          (r"Table 8[–-]4: ?The Shock Table", "fear-tests.md#the-shock-table-dh1"), (r"Table 10[–-]4: ?The Shock Table", "fear-tests.md#the-shock-table-rt"), (r"Table 9[–-]7: ?The Shock Table", "fear-tests.md#the-shock-table-dw"),
          (r"Table 8[–-]4: ?Shock", "fear-tests.md#the-shock-table-bc"), (r"Table 9[–-]5: ?Shock", "fear-tests.md#the-shock-table-ow"), (r"Table 8[–-]11: ?Shock", "fear-tests.md#the-shock-table-dh2"),
          (r"Table 8[–-]6: ?Mental Traumas", "insanity.md#mental-traumas-dh1"), (r"Table 10[–-]6: ?Mental Traumas", "insanity.md#mental-traumas-rt"),
          (r"Table 9[–-]8: ?Mental Traumas", "insanity.md#mental-traumas-ow"), (r"Table 8[–-]13: ?Mental Traumas", "insanity.md#mental-traumas-dh2")]
WORDS = [(r"Minor or Major Mutations", "mutations.md#dh1"), (r"Minor Mutations?(?! Table)", "mutations.md#minor-mutations-dh1"), (r"Major Mutations?(?! Table)", "mutations.md#major-mutations-dh1"),
         (r"random mutation(?= \(see page 33[45] of)", "mutations.md#dh1"), (r"either of the lists in Dark Heresy", "mutations.md#dh1")]
LINK = re.compile(r"(\[[^\]]*\]\([^)]*\))")
SQ = re.compile(r"[^a-z0-9]")


def once(line, rx, to):
    """Link the first match that does not stand inside a link."""
    parts = LINK.split(line)
    for n in range(0, len(parts), 2):
        parts[n], hit = re.subn(rf"(?<![\w-]){rx}(?!\w)", lambda m: f"[{m[0].rstrip()}]({to})" + m[0][len(m[0].rstrip()):], parts[n], count=1)
        if hit:
            break
    return "".join(parts)


@lru_cache(maxsize=None)
def names(kind):
    """squeezed name -> page, for "talents" or "traits"."""
    out = {}
    for p in (ROOT / "entities" / kind).glob("*.md"):
        t = p.read_text()
        if re.search(r"(?m)^type: (?:talent|trait)\b", t):
            out[SQ.sub("", json.loads(re.search(r"(?m)^title: (.*)$", t)[1]).lower())] = f"../{kind}/{p.name}"
    for a, b in json.loads((ROOT / f"data/{kind[:-1]}_aliases.json").read_text()).items():
        if isinstance(b, str) and SQ.sub("", b.lower()) in out:
            out.setdefault(SQ.sub("", a.lower()), out[SQ.sub("", b.lower())])
    return out


# other forms of a name in these rules
OTHER = {"assassinsstrike": "assassinstrike", "naturalweapon": "naturalweapons", "frightening": "fear", "disturbing": "fear", "hulkingsize": "size", "multiplelimbs": "multiplearms", "darksight": "darksight", "incorporeal": "incorporeal"}
NAME = r"(?!(?:Gain|Gains|These|The|This|It|He|If|Mutations|Trait|Traits|Talent|Talents)\b)[A-Z][\w’-]*!?(?: (?:(?:of|the|by the) )?(?!(?:Trait|Talent)s?\b)[A-Z][\w’-]*!?)*"
LEAD = re.compile(r"(?:following (?:[Tt]alents?|[Tt]raits?)(?: or (?:[Tt]alents?|[Tt]raits?))?:(?:\*\*)? |(?:[Tt]alents|[Tt]raits)\b[^.:]*from the following list: )([^.]*)")
VAL = r"(?: ?\((?:[^()]|\([^)]*\))*\)| \d+(?= |,))"
ITEM = rf"{NAME}{VAL}?"
LIST = re.compile(rf"({ITEM}(?:(?:, (?:and |or )?| and | or | plus the ){ITEM})*,?)(?= (?:[Tt]raits?|[Tt]alents?)\b)")


def talents_and_traits(line, unlinked=None):
    """"gains the Unnatural Agility (x2) trait and the Sprint talent": every name in front of the word links, where a page exists."""
    def group(m):
        word = "talents" if line[m.end():].lstrip().lower().startswith("talent") else "traits"

        def item(n):
            full = n[0]
            name = re.sub(rf"{VAL}$", "", full).strip()
            k = SQ.sub("", name.lower())
            k = OTHER.get(k, k)
            if re.match(r"unnatural(?:weaponskill|ballisticskill|strength|toughness|agility|intelligence|perception|willpower|fellowship|characteristic)", k):
                k = "unnaturalcharacteristic"
            to = names(word).get(k) or names("traits" if word == "talents" else "talents").get(k)
            if not to:
                if unlinked is not None:
                    unlinked.append(name)
                return full
            return f"[{name}]({to}){full[len(name):]}"
        return re.sub(rf"{NAME}{VAL}?", item, m[0])
    def after(m):                                            # "one of the following Traits: Blind, Burrower, ..."
        first, second = ("talents", "traits") if "alent" in m[0][:m.start(1) - m.start()] else ("traits", "talents")

        def item(n):
            for name in (n[0], n[0].removeprefix("The ")):
                k = SQ.sub("", name.lower())
                k = "unnaturalcharacteristic" if k.startswith("unnatural") and k != "unnaturalsenses" else OTHER.get(k, k)
                to = names(first).get(k) or names(second).get(k)
                if to:
                    return n[0][:len(n[0]) - len(name)] + f"[{name}]({to})"
            return n[0]
        return m[0][:m.start(1) - m.start()] + "".join(x if q % 2 else re.sub(NAME.replace("|The|", "|"), item, x) for q, x in enumerate(LINK.split(m[1])))
    line = LEAD.sub(after, line)                             # the lists first: a link inside would cut them
    parts = LINK.split(line)
    return "".join(x if n % 2 else LIST.sub(group, x) for n, x in enumerate(parts))


PSY = "../psychic-rules/"
PSYCHIC = [(r"Perils of the Warp", "psychic-phenomena.md", "perils-of-the-warp-table"), (r"Psychic Phenomen(?:a|on)", "psychic-phenomena.md", "psychic-phenomena-table"),
           (r"Focus Power (?:[Tt]ests?|[Aa]ctions?)", "using-psychic-powers.md", "")]


def psychic(text, folder):
    """Links to the general psychic rules. A page of one game line links to the table of that line; "Focus Power Test" links once per page."""
    if folder == "psychic-rules" or not re.search(r"Perils of the Warp|Psychic Phenomen|Focus Power (?:[Tt]est|[Aa]ction)", text):
        return text
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    head, body = (front[0], text[front.end():]) if front else ("", text)
    m = re.search(r"(?m)^lines: \[(\w+)\]", head)
    out, done = [], PSY + "using-psychic-powers.md" in body
    for line in body.split("\n"):
        if not line.startswith(("#", "_Source")):
            for rx, page, anchor in PSYCHIC:
                to = PSY + page + (f"#{anchor}-{m[1]}" if m and anchor else "")
                if anchor and f"]({to})" in line and m or not anchor and done:
                    continue
                if anchor and not m and re.search(rf"\[{rx}\]\(", line):
                    continue
                new = once(line, rx, to)
                done = done or not anchor and new != line
                line = new
        out.append(line)
    return head + "\n".join(out)


RULES = "../rules/"
# term, page, {game line: heading on the page}; a page of several game lines links to the top of the rules page
GENERAL = [
    (r"Righteous Fury", "attacks.md", {"dh1": "righteous-fury-dh1", "rt": "righteous-fury-rt", "dw": "righteous-fury-dw", "ow": "righteous-fury-ow", "dh2": "righteous-fury-dh2"}),
    (r"Zealous Hatred", "attacks.md", {"bc": "zealous-hatred-bc"}),
    (r"Fate [Pp]oints?", "fate-points.md", {x: f"using-fate-points-{x}" for x in ("dh1", "rt", "dw", "ow", "dh2")}),
    (r"Stunned", "injury-and-healing.md", {"dh1": "becoming-stunned-dh1", **{x: f"stunned-{x}" for x in ("rt", "dw", "bc", "ow", "dh2")}}),
    (r"Fatigue", "injury-and-healing.md", {x: f"fatigue-{x}" for x in ("dh1", "rt", "dw", "bc", "ow", "dh2")}),
    (r"Blood Loss", "injury-and-healing.md", {x: f"blood-loss-{x}" for x in ("dh1", "rt", "dw", "bc", "ow", "dh2")}),
    (r"Critical Damage", "critical-damage.md", {x: "" for x in ("dh1", "rt", "dw", "bc", "ow", "dh2")}),
    (r"(?:Pinning|Pinned)", "combat-circumstances.md", {"dh1": "@attacks.md#pinning-dh1", **{x: f"pinning-{x}" for x in ("rt", "dw", "bc", "ow", "dh2")}}),
    (r"Hordes?", "hordes.md", {"dw": "hordes-dw", "bc": "hordes-bc"}),
    (r"(?:Full Auto Burst|Semi-Auto Burst|Suppressing Fire|Overwatch|All Out Attack|Called Shot|Grapple)", "combat-actions.md", {x: f"combat-actions-table-{x}" for x in ("dh1", "rt", "dw", "bc", "ow", "dh2")}),
    (r"Chapter Trappings?", "=../chapter-trappings/chapter-trappings.md", {"dw": ""}),
    (r"Cohesion", "cohesion-and-modes.md", {"dw": "cohesion-dw"}), (r"Requisition", "requisition.md", {"dw": "requisition-dw"}), (r"Renown", "requisition.md", {"dw": "renown-dw"}),
    (r"Profit Factor", "profit-factor-and-acquisition.md", {"rt": "profit-factor-rt"}), (r"Acquisition Tests?", "profit-factor-and-acquisition.md", {"rt": "acquisition-tests-rt"}), (r"Achievement Points?", "endeavours.md", {"rt": "achievement-points-rt"}),
    (r"Hit and Run(?: [Aa]ctions?| [Aa]ttacks?)?", "=../starship-rules/starship-combat.md#hit-and-run", {"rt": ""}), (r"[Bb]oarding [Aa]ctions?", "=../starship-rules/starship-combat.md#ramming-and-boarding-actions", {"rt": ""}),
    (r"Silent Running", "=../starship-rules/starship-combat.md#silent-running", {"rt": ""}), (r"Emergency Repairs?", "=../starship-rules/starship-combat.md#emergency-repairs", {"rt": ""}),
    (r"Planetary Bombardments?", "=../ground-wars/large-scale-warfare.md#planetary-bombardment", {"rt": ""}),
    (r"Navigator Powers?", "=../navigators/navigator-powers.md", {"rt": ""}), (r"Lidless Stare", "=../navigators/navigator-powers.md#the-lidless-stare", {"rt": ""}),
    (r"Demeanours?", "=../character-creation/demeanours-dw.md", {"dw": ""}),
    (r"Legacy Weapons?", "=../dark-arts/legacy-weapons.md", {"bc": ""}), (r"Compacts?(?! laspistol)", "=../rules/compacts.md", {"bc": ""}), (r"Social Conflicts?", "=../rules/social-conflict.md", {"bc": ""}),
    (r"Glorifying Acts?", "=../dark-arts/glorifying-acts.md", {"bc": ""}), (r"Seduction Tests?", "=../rules/seduction.md", {"bc": ""}), (r"Daemon Engines?", "=../dark-arts/daemon-engines.md", {"bc": ""}),
    (r"Inquests?", "=../inquisition/inquests.md", {"dh2": ""}), (r"Explications?", "=../inquisition/explications.md", {"dh2": ""}),
    (r"Contempt of the Warp", "=../dark-arts/chaos-rituals.md", {"dh1": "", "bc": ""}), (r"Daemonic Mastery(?: [Tt]ests?)?", "=../dark-arts/chaos-rituals.md", {"dh1": "", "bc": "", "dh2": ""}),
    (r"[Dd]aemon [Ww]eapons?", "=../dark-arts/daemon-weapons.md", {"dh1": "", "bc": "", "dh2": ""}), (r"Dark Pacts?", "=../dark-arts/dark-pacts.md", {"dh1": "", "dh2": ""}),
    (r"True Names?", "=../dark-arts/true-names-and-sacred-numbers.md", {"bc": "", "dh2": ""}), (r"[Dd]aemonhosts?", "=../dark-arts/daemonhosts.md", {"dh1": "", "dh2": ""}),
    (r"Boons of Lineage", "=../navigators/navigator-houses.md", {"rt": ""}),
    (r"Navigator Mutations?", "=../navigators/navigator-mutations.md", {"rt": ""}), (r"Warp Travel Encounters", "=../navigators/warp-navigation.md#encounters-in-the-warp", {"rt": ""}),
    (r"Crew Population", "=../starship-rules/crew-population-and-morale.md", {"rt": ""}), (r"Nova Cannons?", "=../starship-rules/torpedoes-attack-craft-and-nova-cannons.md#nova-cannons", {"rt": ""}),
    (r"Infamy", "infamy.md", {"bc": "infamy-bc"}), (r"Logistics Tests?", "logistics.md", {"ow": "the-logistics-test-ow"}), (r"Comrades?", "comrades.md", {"ow": "comrades-in-combat-ow"}),
    (r"Requisition [Tt]ests?", "requisition.md", {"dh2": "the-requisition-test-dh2"}), (r"Influence", "influence-and-subtlety.md", {"dh2": "influence-dh2"}), (r"Subtlety", "influence-and-subtlety.md", {"dh2": "subtlety-dh2"}),
]


def general(text, folder):
    """Links to the general rules: the first mention of each term on a page, in running text."""
    if folder in ("rules", "errata") or not any(re.search(g[0], text) for g in GENERAL):
        return text
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    head, body = (front[0], text[front.end():]) if front else ("", text)
    m = re.search(r"(?m)^lines: \[([^\]]*)\]", head)
    lines = [x.strip() for x in m[1].split(",")] if m else []
    ls = body.split("\n")
    for rx, page, at in GENERAL:
        mine = [x for x in lines if x in at]
        if page.startswith(f"=../{folder}/"):
            continue
        if not mine or len(at) < 5 and len(lines) > 1 or RULES + page in body and len(at) < 5:      # a word of one game line is only sure on a page of that line
            continue
        to = at[mine[0]] if len(lines) == 1 else ""
        to = page[1:] if page[0] == "=" else RULES + (to[1:] if to.startswith("@") else page + (f"#{to}" if to else ""))       # "=": a page in another folder
        if any(f"]({to})" in x and re.search(rf"\[{rx}\]\({re.escape(to)}\)", x) for x in ls):
            continue
        for n, line in enumerate(ls):
            if line.startswith(("#", "_Source", "|", "<!--")) or not re.search(rx, line):
                continue
            new = once(line, rx, to)
            if new != line:
                ls[n] = new
                break
    return head + "\n".join(ls)


HALL = "../qualities/hallucinogenic-quality.md"
RANDOM = PSY + "random-psychic-powers.md#"
NAMED = [(r"(?:(?<=the rules for )|(?<=access to the ))Tyranid Psychic Powers", "../psychic-disciplines/tyranid-powers.md"), (r"Table 5[–-]15: ?Random Psychic Powers", RANDOM + "random-psychic-powers-dh1"), (r"Table 2[–-]7: ?Random Psychic Powers", RANDOM + "random-psychic-powers-bc"),
         (r"Table 6[–-]22: ?Spook Effects", RANDOM + "spook-effects-ow"), (r"Table 5[–-]16: ?Spook Effects", RANDOM + "spook-effects-dh2"),
         (r"Table 3[–-]2: ?Weird Fings", PSY + "perils-of-da-waaagh.md#weird-fings-rt"), (r"Table 3[–-]3: ?[‘’']?Eadbang", PSY + "perils-of-da-waaagh.md#eadbang-rt"),
          (r"Table 4[–-]5: ?Pow(?:a’|er) Burst Effects", "../psychic-powers/powa-burst.md"),
          (r"(?:Table 5[–-]8: ?Hallucinogen Effects|Hallucinogen Effects Table)", HALL + "#hallucinogen-effects-dh1"), (r"Table 5[–-]5: ?Hallucinogen Effects", HALL + "#hallucinogen-effects-rt"),
          (r"Table 5[–-]3: ?Hallucinogen(?:ic)? Effects", HALL + "#dark-heresy-2nd-ed"), (r"(?:Table (?:5[–-]1|6[–-]7): ?Hallucinogen(?:ic)? Effects|Hallucinogenic Effects(?= \(see page 150))", HALL)]


def named(text, folder):
    """Tables that a text calls by name: those of Ork Weirdboyz (Powa' Burst stands on the page of that power) and the hallucinations."""
    out = []
    for line in text.split("\n"):
        if not line.startswith(("#", "**Table", "_Source", "title:")):
            for rx, to in NAMED:
                if not (folder == "psychic-powers" and to.endswith("powa-burst.md") or folder == "qualities" and to.startswith(HALL)):
                    line = once(line, rx, to.replace(PSY, "") if folder == "psychic-rules" else to)
        out.append(line)
    return "\n".join(out)


def add(text, folder):
    if re.search(r"Weird Fings|Eadbang|Burst Effects|Random Psychic Powers|Spook Effects|Tyranid Psychic Powers|Hallucinogen(?:ic)? Effects", text):
        text = named(text, folder)
    text = general(psychic(text, folder), folder)
    if folder == FOLDER:
        return text
    if not re.search(r"(?i)mutation|malignanc|lists in Dark Heresy|Gifts of the Gods|Daemonic Gifts|Archetype of Power|Shock|Mental Trauma", text):
        return text
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    head, body = (front[0], text[front.end():]) if front else ("", text)
    dh1 = re.search(r"(?m)^lines: \[.*\bdh1\b", head)
    out = []
    for line in body.split("\n"):
        if not line.startswith(("#", "_Source")):
            for rx, to in TABLES + (WORDS if dh1 else []):
                if to not in line:
                    line = once(line, rx, TO + to)
        out.append(line)
    return head + "\n".join(out)
