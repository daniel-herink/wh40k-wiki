#!/usr/bin/env python3
"""build_mode_pages.py -- entities/mode-abilities/SLUG.md: Deathwatch Solo Mode and Squad Mode abilities together, one
page per Space Marine Chapter, and one each for the Codex, the three salients and the Dead Stations Vigil.

An ability is a heading followed by its stat line ("Required Rank: ..." or "Action: ... Cost: ... Sustained: ...").
PAGES says whose abilities a page prints. The Codex solo abilities' Type comes from Rites of Battle Table 5-7.

Usage: python scripts/build_mode_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import slugify, source_label  # noqa: E402
from build_talent_pages import key, title as nice  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

CORE = {"BLACK TEMPLARS", "BLOOD ANGELS", "DARK ANGELS", "SPACE WOLVES", "STORM WARDENS", "ULTRAMARINES"}
PAGES = {
    "dw-corerulebook": {p: "Codex" for p in (217, 218, 219, 222, 223, 224, 225, 226)},
    "dw-ritesofbattle": {50: "Imperial Fists"},
    "dw-firstfounding": {13: "Iron Hands", 18: "Raven Guard", 19: "Raven Guard", 25: "Salamanders", 26: "Salamanders",
                         32: "White Scars", 33: "White Scars", 45: "Blood Angels", 53: "Dark Angels", 54: "Dark Angels",
                         56: "Imperial Fists", 57: "Imperial Fists", 65: "Space Wolves", 67: "Space Wolves", 74: "Ultramarines"},
    "dw-honourthechapter": {16: "Black Templars", 17: "Black Templars", 26: "Storm Wardens", 32: "Blood Ravens", 33: "Blood Ravens",
                            40: "Red Scorpions", 41: "Red Scorpions", 48: "Marines Errant", 49: "Marines Errant",
                            56: "Flesh Tearers", 57: "Flesh Tearers", 64: "Crimson Fists", 65: "Crimson Fists",
                            72: "Howling Griffons", 73: "Howling Griffons", 81: "Novamarines", 87: "Raptors",
                            96: "Carcharodons", 103: "Codex"},
    "dw-jerichoreach": {**{p: "Acheros Salient" for p in range(25, 30)}, **{p: "Canis Salient" for p in range(83, 89)},
                        **{p: "Orpheus Salient" for p in range(145, 150)}},
    "dw-outerreach": {32: "Dead Stations Vigil", 33: "Dead Stations Vigil"},
}
STAT = re.compile(r"(?:Chapter: (?P<chapter>[A-Z][\w ]+?) )?(?:Cost: (?P<xp>\d+ XP) )?(?:Type: (?P<type>Active|Passive|Varies[^R]*?) )?"
                  r"(?:Action: (?P<action>[\w ]+?) )?(?:(?:Activation )?Cost: (?P<cost>\d+) Sustained: (?P<sustained>Yes|No)|"
                  r"Required Rank: (?P<rank>\d))\s*(?:Effects?:\s*)?")
JUNK = re.compile(r"hic Powers$|Table \d|<!--|\||\d+( \d+)?$|Advance Cost|Power XP|1?d5 Result")


# where the text goes on, if not in the next paragraph that starts in lower case
NEXT = {"conviction": "effect, all enemy ranged"}


def name_of(heading):
    return key(heading.split(":", 1)[-1])


def abilities(paras, pages, review, slug):
    """[{name, chapter, page, stat fields, text}]"""
    out = []
    for n, (p, x) in enumerate(paras):
        if p not in pages or not x.startswith("#"):
            continue
        body, k = [], n + 1
        while k < len(paras) and not (paras[k][1].startswith("#") and paras[k][1].strip("# ").upper() != "EXAMPLE"):
            q = paras[k][1]
            if re.search(r"Additional Pasts$|Result Past Experience", q):      # a table of Pasts follows: not this ability
                break
            if q.startswith("#"):
                body.append("@EXAMPLE")
            elif not JUNK.match(q):
                body.append(q)
            k += 1
        m = next((m for m in (STAT.search(b) for b in body[:3]) if m), None)
        if not m:
            continue
        first = next(i for i, b in enumerate(body) if STAT.search(b))
        text = [body[first][m.end():]] + body[first + 1:]
        text = [re.sub(r"^Effects?:\s*", "", t) for t in text if t]
        if text and not re.search(r"[.!?)”]$", text[-1]):       # goes on at the top of the next page or column
            want = NEXT.get(name_of(x), r"[a-z]")
            q = next((x for p2, x in paras[k:] if p2 in (p, p + 1) and re.match(want, x) and not JUNK.match(x)), None)
            if q:
                review.append(f"joined: {slug} p{p} {name_of(x)}: ...{text[-1][-60:]} || {q[:60]}")
                text[-1] += " " + q
        joined = []
        for t in text:
            if joined and joined[-1][0] != "@" and t[0] != "@" and (t[0].islower() or not re.search(r"[.!?)”:]$", joined[-1])):
                joined[-1] += " " + t
            else:
                joined.append(t)
        h = x.lstrip("# ")
        who = re.search(r"\(([A-Z ]+)\)$", h)
        stance = "Attack Pattern" if re.search(r"(?i)attack pattern", h) else "Defensive Stance" if re.search(r"(?i)defen[sc]\w+ (stance|pattern)", h) else None
        name = re.sub(r"\s*\([A-Z ]+\)$", "", h)
        name = name.split(":", 1)[1].strip() if ":" in name else name
        f = m.groupdict()
        chapter = f["chapter"] or (who and who[1].title()) or pages[p]
        if f["cost"] and not stance:                             # the section heading above says it (core book, salients)
            stance = next((s for _, y in reversed(paras[:n]) if y.startswith("#") for s, w in
                           (("Attack Pattern", "attackpatterns"), ("Defensive Stance", "defensivestances")) if key(y).endswith(w)), None)
        out.append({**f, "name": nice(name), "chapter": chapter, "page": p, "slug": slug, "stance": stance, "text": joined})
        end = joined[-1] if joined else ""
        if not re.search(r"[.!?)”]$", end):
            review.append(f"cut short: {slug} p{p} {name}: ...{end[-80:]}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review", type=Path, default=Path("logs/mode_review.txt"))
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today, review, found, types = dt.date.today().isoformat(), [], [], {}
    for slug, pages in PAGES.items():
        md = (args.raw_dir / "dw" / slug / f"{slug}-full.md").read_text()
        paras = [(int(p), x.strip()) for p, b in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)
                 for x in b.split("\n\n") if x.strip()]
        if slug == "dw-firstfounding":                       # Space Wolves: the Wolf Priest's gear stands inside Hero's Saga
            paras = [(p, "@SAGA " + x.lstrip("# ") if p in (65, 67) and re.match(r"#+ saga of", x) else x) for p, x in paras
                     if not (p == 65 and re.match(r"#+ rAIment|The armament of a Wolf|Fundamentally identical|These grotesque|Similar in purpose|As much as they", x))
                     and not (p == 66)]
        for p, x in paras:
            if slug == "dw-ritesofbattle" and p == 226:
                for m in re.finditer(r"(?m)^([A-Z][\w’ ]+) (Active|Passive)$", x):
                    types[key(m[1])] = m[2]
        got = abilities(paras, pages, review, slug)
        found += got
    folder = args.out / "mode-abilities"
    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    groups = {}
    for a in found:
        a["type"] = a["type"] or types.get(key(a["name"]))
        groups.setdefault(a["chapter"], []).append(a)
    for who, xs in groups.items():
        cite = lambda a: f"{source_label({'slug': a['slug'], 'line': 'dw'}, meta)}, p. {a['page']}"      # noqa: E731
        title = f"{who} Solo and Squad Mode Abilities (DW)"
        kind = "codex" if who == "Codex" else "salient" if who.endswith("Salient") else "vigil" if who.endswith("Vigil") else "chapter"
        out = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slugify(title)}", "type: mode-abilities", f"created: {today}",
               f"updated: {today}", "lines: [dw]", f"tags: [solo-mode, squad-mode, {kind}, line-dw]", "sources:"]
        out += [f'  - "dw/{s} p{p}"' for s, p in dict.fromkeys((a["slug"], a["page"]) for a in xs)] + ["---", "", f"# {title}", ""]
        out += [{"codex": "Open to every Space Marine who meets the requirements, whatever his Chapter.",
                 "salient": "Bought with xp by Battle-Brothers who serve in this salient of the Jericho Reach.",
                 "vigil": "For Battle-Brothers with the [Dead Station Vigilant](../alternate-ranks/dead-station-vigilant-dw.md) Advanced Speciality, or serving under members of the Dead Cabal.",
                 "chapter": f"Special to Battle-Brothers of the {who}. The abilities open to every Chapter are on [Codex](codex-solo-and-squad-mode-abilities-dw.md)."}[kind], ""]
        adv = args.out / "alternate-ranks" / f"{slugify(who)}-chapter-advances-dw.md"
        if adv.exists():
            out += [f"See also: [{who} Chapter Advances](../alternate-ranks/{adv.name}).", ""]
        solo, squad = [a for a in xs if not a["cost"]], [a for a in xs if a["cost"]]
        if solo:
            cols = ["Ability", "Type"] + (["Cost"] if any(a["xp"] for a in solo) else []) + ["Required Rank"]
            out += ["## Solo Mode", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
            for a in solo:
                out.append("| " + " | ".join([a["name"], (a["type"] or a["action"] or "—").strip("; ")] + ([a["xp"] or "—"] if "Cost" in cols else []) + [a["rank"]]) + " |")
            out.append("")
        order = {"Attack Pattern": 0, "Defensive Stance": 1, None: 2}
        squad.sort(key=lambda a: order[a["stance"]])

        def write_texts(items):
            for a in items:
                out.extend([f"### {a['name']}", ""])
                example = False
                for t in a["text"]:
                    if t.startswith("@SAGA"):
                        out.extend([f"**{nice(t[6:])}**", ""])
                        continue
                    if t == "@EXAMPLE":
                        example = True
                        continue
                    for q in re.split(r"(?<=[.!?)]) (?=Improvements?:)", t):
                        q = re.sub(r"^(Improvements?):", r"**\1:**", q)
                        out.extend([("**Example:** " if example else "") + q, ""])
                        example = False
                out.extend([f"_Source: {cite(a)}_", ""])

        write_texts(solo)
        if squad:
            cols = ["Ability", "Kind", "Action"] + (["XP cost"] if any(a["xp"] for a in squad) else []) + ["Cohesion cost", "Sustained"]
            out += ["## Squad Mode", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
            for a in squad:
                out.append("| " + " | ".join([a["name"], a["stance"] or "—", a["action"]] + ([a["xp"] or "—"] if "XP cost" in cols else []) + [a["cost"], a["sustained"]]) + " |")
            out.append("")
            write_texts(squad)
        path = folder / f"{slugify(title)}.md"
        write_page(path, "\n".join(out).rstrip() + "\n", previous.get(path))
    args.review.write_text("\n".join(review) + "\n")
    print(f"{len(groups)} mode pages, {len(found)} abilities ({sum(not a['cost'] for a in found)} solo, {sum(bool(a['cost']) for a in found)} squad); {len(review)} cut short -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
