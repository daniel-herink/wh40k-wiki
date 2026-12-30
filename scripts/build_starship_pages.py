"""build_starship_pages.py -- Rogue Trader starships. Layout approved by the user 2026-12-27, see docs/PLAN.md.

entities/starship-components/: one page per type of Component and an index; read by starship_components.py.
entities/starship-hulls/: one page per hull and an index; read by starship_hulls.py. Fan-made hulls are marked and never share a table with official numbers.
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import starship_components as parts  # noqa: E402
import starship_hulls as hulls  # noqa: E402
import starship_vessel_pages as vp  # noqa: E402
import starship_vessels as ships  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_deed_pages import joined  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from page_io import heading_anchor, snapshot, write_page  # noqa: E402

SHORT = {"Speed": "Speed", "Manoeuvrability": "Man.", "Detection": "Det.", "Hull Integrity": "Hull Int.", "Armour": "Armour", "Turret Rating": "Turrets", "Space": "Space", "SP": "SP", "Weapon Capacity": "Weapon capacity"}
SIZES = ["Dimensions", "Mass", "Crew", "Acceleration"]


def pages_of(ps):
    return f"{min(ps)}" + (f"–{max(ps)}" if max(ps) > min(ps) else "")


def row(xs):
    return "| " + " | ".join(xs) + " |"


def signed(v):
    return re.sub(r"^-(?=\d)", "–", v)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today, text = datetime.date.today().isoformat(), {b: paragraphs(args.raw_dir, meta[b]) for b in {*hulls.BOOKS, *hulls.FAN, *(t[0] for t in parts.TABLES), *ships.SHIPS}}
    label = lambda b: source_label({"slug": b, "line": "rt"}, meta)                      # noqa: E731
    cite = lambda b, ps: f"_Source: {label(b)}, p. {pages_of(ps)}_"                       # noqa: E731

    def front(title, slug, kind, src, tags):
        return ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [rt]", f"tags: [{', '.join([*tags, 'line-rt'])}]",
                "sources:", *(f'  - "rt/{b} p{p}"' for b, p in sorted(set(src))), "---", "", f"# {title}", ""]

    intros, found = {}, {}
    for b in hulls.BOOKS:
        for h in hulls.read(text[b], b, intros):
            found.setdefault(slugify(h["name"]), []).append(dict(h, book=b, fan=False, race="Imperial"))
    for b in hulls.FAN:
        for h in hulls.fan(text[b], b):                      # "Aconite Frigate" and "Aconite-class Frigate" are one ship
            slug = slugify(h["name"]) + ("-hull" if h["name"] == "Scythe" else "")          # there is another page "scythe"
            same = next((s for s in found if found[s][0]["fan"] and s.replace("-class", "").replace("dragonship-cruiser", "dragonship") == slug), slug)
            found.setdefault(same, []).append(dict(h, book=b, fan=True))
    lead, variants = hulls.variants(text["rt-battlefleetkoronus"])
    head = ["Source", "Page", "Hull type", *SHORT.values()]
    pages, folder = {}, args.out / "starship-hulls"
    for slug, hs in found.items():
        h0 = hs[0]
        out = front(h0["name"], slug, "starship-hull", [(h["book"], p) for h in hs for p in h["pages"]], ["starship-hull", slugify(h0["type"]), *([slugify(h0["race"])] if h0["fan"] else []), *(["fan-made"] if h0["fan"] else [])])
        out += [f"**Hull type:** [{h0['type']}](starship-hulls.md)" + (f"<br>**Race:** {h0['race']}" if h0["fan"] else ""), ""]
        for h in hs:
            d = "#" if len(hs) > 1 else ""
            out += ([f"## {label(h['book'])}", ""] if d else []) + (["_Fan-made material._", ""] if h["fan"] else [])
            if h.get("printed") and slugify(h["printed"]).replace("-class", "") != slug.replace("-class", "") and slugify(h["printed"]) != slug:
                out += [f"Printed as “{h['printed']}”.", ""] if not h["printed"].isupper() else []
            out += [f"##{d} Profile", "", row(head), "|" + "---|" * len(head), row([label(h["book"]), pages_of(h["pages"]), h["type"], *(signed(h["stats"][k]) for k in SHORT)]), ""]
            out += [f"- **{k}:** {v}" for k, v in zip(SIZES, h["size"]) if v] + [""]
            if h["rules"] or h.get("bare"):
                out += [f"##{d} Special rules", "", *(y for k, v in h["rules"] for y in (f"**{k}:** {v}", ""))]
                out += [f"- [{r}](starship-hulls.md#{heading_anchor(r)})" for r in h.get("bare", [])] + [""]
            if h["text"]:
                out += [f"##{d} Description", "", h["text"], ""]
            if slug == "lunar-class-cruiser":
                out += [cite(h["book"], h["pages"]), "", "## Variants", "", lead, ""]
                for n, x in variants:
                    out += [f"### {n}", "", x, ""]
                out += [cite("rt-battlefleetkoronus", [26]), ""]
            else:
                out += [cite(h["book"], h["pages"]), ""]
        pages[folder / f"{slug}.md"] = out

    out = front("Starship Hulls", "starship-hulls", "index", [(h["book"], p) for hs in found.values() for h in hs for p in h["pages"]], ["starship-hull", "index"])
    out += ["The hulls Explorers can buy and equip with Components.", ""]
    cols = ["Hull", *SHORT.values(), "Source"]
    line = lambda s, h: row([f"[{h['name']}]({s}.md)", *(signed(re.sub(r" \(of these.*", "", h["stats"][k])) for k in SHORT), f"{label(h['book'])}, p. {pages_of(h['pages'])}"])      # noqa: E731
    for t in hulls.TYPES:
        out += [f"## {t}s", ""]
        for b in hulls.BOOKS:
            xs = joined(intros[b].get(t, []))
            out += [*(y for x in xs for y in (x, "")), cite(b, [min(h["pages"][0] for hs in found.values() for h in hs if h["book"] == b and h["type"] == t)]), ""] if xs else []
        out += [row(cols), "|" + "---|" * len(cols), *(line(s, h) for s, hs in found.items() for h in hs if not h["fan"] and h["type"] == t), ""]
        if t == "Cruiser":
            out += ["Variants of the Lunar class: " + ", ".join(f"[{n}](lunar-class-cruiser.md#{heading_anchor(n)})" for n, _ in variants) + ".", ""]
    out += ["## Fan-made hulls", "", "_Fan-made material._", ""]
    for r in ("Eldar", "Dark Eldar", "Tau", "Necron"):
        out += [f"### {r}", "", row(["Hull", "Hull type", *cols[1:]]), "|" + "---|" * (len(cols) + 1)]
        out += [re.sub(r"^(\| \[[^|]*\|)", rf"\1 {h['type']} |", line(s, h)) for t in hulls.TYPES for s, hs in found.items() for h in hs if h["fan"] and h["race"] == r and h["type"] == t] + [""]
    out += ["### Special rules of fan-made hulls", "", "Printed once for all ships of a race.", ""]
    for r, p, rx in (("Sailing on the Solar Winds", 111, r"Sailing on the Solar Winds: (.+)$"), ("Multiposition", 106, r"Multiposition: (.+)$"), ("Grav Tethered", 106, r"Grav Tethered: (.+)$"),
                     ("Self Repair", 116, r"Self-Repair: (.+)$"), ("Dead Crew", 116, r"Dead Crew: (.+)$")):
        m = [m for q, x in text[hulls.LOATHING] if q == p and (m := re.match(rx, x))]
        if len(m) != 1:
            raise SystemExit(f"{hulls.LOATHING} p. {p}: rule {r!r} found {len(m)} times")
        out += [f"#### {r}", "", m[0][1], "", cite(hulls.LOATHING, [p]), ""]
    pages[folder / "starship-hulls.md"] = out

    # Components
    intros, comps = parts.components(text)
    cfolder, listed = args.out / "starship-components", []
    order = ["Plasma Drives", "Warp Engines", "Gellar Fields", "Void Shields", "Ship’s Bridge", "Life Sustainers", "Crew Quarters", "Auger Arrays", "Macrobatteries", "Lances", "Nova Cannons", "Torpedo Tubes", "Landing Bays",
             "Cargo and Passenger Compartments", "Augments and Enhancements", "Additional Facilities", "Archeotech", "Xenos-tech", "Upgrades"]
    names = {"Archeotech": "Archeotech Components", "Xenos-tech": "Xenos-tech Components", "Upgrades": "Starship Upgrades", "Ship’s Bridge": "Ship’s Bridges"}
    if set(order) != {c["group"] for c in comps}:
        raise SystemExit(f"groups of Components: {set(order) ^ {c['group'] for c in comps}}")
    value = lambda v: {"-": "–", "—": "–"}.get(v, v.replace("Generated", "generated"))                                   # noqa: E731
    guns = ["Strength", "Damage", "Crit Rating", "Range"]
    for g in order:
        mine, title = [c for c in comps if c["group"] == g], names.get(g, g)
        slug, armed = slugify(title), any("stats" in r for c in mine for r in c["rows"])
        out = front(title, slug, "starship-components", [(c["book"], p) for c in mine for p in c["pages"]], ["starship-component", *(["archeotech"] if g == "Archeotech" else ["xenos-tech"] if g == "Xenos-tech" else [])])
        for b, ps, xs in intros.get(g, []):
            out += [*(y for x in xs for y in (x, "")), cite(b, ps), ""]
        out += ["## Comparison", ""]
        if g == "Upgrades":
            out += [row(["Component", "Rarity", "Source"]), "|---|---|---|", *(row([f"[{c['name']}](#{heading_anchor(c['name'])})", c["rarity"], label(c["book"])]) for c in mine), ""]
        else:
            cols = ["Component", "Hull types", "Power", "Space", "SP", *(guns if armed else []), "Source"]
            out += [row(cols), "|" + "---|" * len(cols)]
            for c in mine:
                for r in c["rows"] or [dict(hulls="–", power="–", space="–", sp="–", page=c["pages"][0])]:
                    out.append(row([f"[{c['name']}](#{heading_anchor(c['name'])})", r["hulls"], *(value(r[k]) for k in ("power", "space", "sp")), *(r.get("stats", ["–"] * 4) if armed else []), f"{label(c['book'])}, p. {r['page']}"]))
            out.append("")
        for c in mine:
            out += [f"## {c['name']}", ""]
            if c["rarity"]:
                out += [f"**Rarity:** {c['rarity']}", ""]
            elif c["rows"]:
                gun = any("stats" in r for r in c["rows"])
                cols = ["Source", "Page", "Hull types", "Power", "Space", "SP", *(guns if gun else [])]
                many = len({parts.key(r["name"]) for r in c["rows"]}) > 1 and g not in ("Macrobatteries",)
                cols = cols[:2] + ["Version"] * many + cols[2:]
                out += [row(cols), "|" + "---|" * len(cols)]
                out += [row([label(c["book"]), str(r["page"]), *([r["name"]] if many else []), r["hulls"], *(value(r[k]) for k in ("power", "space", "sp")), *(r.get("stats", []) if gun else [])]) for r in c["rows"]] + [""]
                if len(c["rows"]) > 1 and any(r.get("stats") == ["–"] * 4 for r in c["rows"]):
                    out += ["The two tables of the book do not agree; both are given as printed.", ""]
            else:
                out += ["The book has no table line for this Component.", ""]
            out += ["This Component may not be selected more than once per vessel.", ""] if c["once"] else []
            out += [*(y for x in c["text"] for y in (x, "")), cite(c["book"], c["pages"]), ""]
        pages[cfolder / f"{slug}.md"] = out
        listed.append((g, title, slug, mine))
    out = front("Starship Components", "starship-components", "index", [(c["book"], p) for c in comps for p in c["pages"]], ["starship-component", "index"])
    for head, gs in (("Essential Components", order[:8]), ("Supplemental Components", order[8:16]), ("Archeotech, xenos-tech and upgrades", order[16:])):
        out += [f"## {head}", ""]
        for b, ps, xs in intros.get(head, []):
            out += [*(y for x in xs for y in (x, "")), cite(b, ps), ""]
        out += [row(["Type", "Components"]), "|---|---|", *(row([f"[{t}]({s}.md)", ", ".join(f"[{c['name']}]({s}.md#{heading_anchor(c['name'])})" for c in mine)]) for g, t, s, mine in listed if g in gs), ""]
    pages[cfolder / "starship-components.md"] = out

    # Ready-made ships
    sfolder, fleet = args.out / "starships", {}
    index = [(c["name"], f"../starship-components/{s}.md#{heading_anchor(c['name'])}") for _, _, s, mine in listed for c in mine if c["group"] != "Upgrades"]
    index += [(n, to) for (_, to), c in zip(list(index), [c for _, _, _, mine in listed for c in mine if c["group"] != "Upgrades"]) for n in {r["name"] for r in c["rows"]} - {c["name"]}]      # as the tables call them
    link, official = vp.linker(index), {s: hs[0]["name"] for s, hs in found.items() if not hs[0]["fan"]}
    for v in ships.vessels(text)[0]:
        fleet.setdefault(vp.short(v["name"]), []).append(v)
    of_class = {}
    for name, vs in fleet.items():
        slug, r = vp.slug_of(name), vp.race(vs[0])
        out = front(name, slug, "starship", [(v["book"], p) for v in vs for p in v["pages"]], ["starship", *([slugify(r)] if r != "Imperial" else [])])
        hull = next((h for v in vs if (h := vp.hull_of(v, official))), None)
        if hull:
            of_class.setdefault(hull, []).append((name, slug))
        out += [f"**Origin:** {r}" + (f"<br>**Hull page:** [{official[hull]}](../starship-hulls/{hull}.md)" if hull else ""), ""]
        for v in vs:
            d, st = "#" if len(vs) > 1 else "", v["stats"]
            out += [f"## {label(v['book'])}", ""] if d else []
            if st:
                cols = [c for c in ships.COLUMNS if c in st]
                out += [f"##{d} Profile", "", *(f"- **{k}:** {st[f]}" for k, f in (("Hull", "Hull"), ("Class", "Class"), ("Dimensions", "Dimensions"), ("Mass", "Mass"), ("Crew", "Crew"), ("Acceleration", "Accel"), ("Total cost", "SP Total Cost")) if f in st), ""]
                out += [row(["Source", "Page", *cols]), "|" + "---|" * (len(cols) + 2), row([label(v["book"]), pages_of(v["pages"]), *(st[c] for c in cols)]), ""]
            out += [f"##{d} Description", "", *(y for x in v["text"] for y in (x, ""))] if v["text"] else []
            for h, xs in sorted(v["secs"], key=lambda q: bool(re.match(r"(?i)using |choosing ", q[0]))):      # the advice last, wherever the layout has it
                h, body = vp.heading(h), vp.shaped(vp.relined(xs, v["book"]) if "omponents" in h.lower() else xs)
                out += [f"##{d} {h}", "", *([link(x) for x in body] if re.search("Components|Armament", h) and r in ("Imperial", "Chaos") else body), ""]
            out += [cite(v["book"], v["pages"]), ""]
        pages[sfolder / f"{slug}.md"] = out
    for hull, xs in of_class.items():
        pages[folder / f"{hull}.md"] += ["**Ready-made ships of this class:** " + ", ".join(f"[{n}](../starships/{s}.md)" for n, s in xs), ""]
    out = front("Starships", "starships", "index", [(v["book"], p) for vs in fleet.values() for v in vs for p in v["pages"]], ["starship", "index"])
    out += ["Ready-made ships and stations.", ""]
    cols = ["Ship", "Class", *ships.COLUMNS[:6], "Turret Rating", "Weapon Capacity", "Source"]
    for r in ["Imperial", *(x for x, _ in vp.RACES)]:
        out += [f"## {r}", "", row(cols), "|" + "---|" * len(cols)]
        out += [row([f"[{n}]({vp.slug_of(n)}.md)", *(v["stats"].get(c, "–") for c in cols[1:-1]), f"{label(v['book'])}, p. {pages_of(v['pages'])}"]) for n, vs in fleet.items() if vp.race(vs[0]) == r for v in vs] + [""]
    pages[sfolder / "starships.md"] = out

    previous = snapshot([folder, cfolder, sfolder])
    for f in (folder, cfolder, sfolder):
        shutil.rmtree(f, ignore_errors=True)
    for f, x in pages.items():
        write_page(f, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f))
    fan = sum(hs[0]["fan"] for hs in found.values())
    print(f"{len(found) - fan} official and {fan} fan-made starship hulls, and an index; {len(comps)} official Components on {len(order)} pages, and an index; {len(fleet)} ready-made ships and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
