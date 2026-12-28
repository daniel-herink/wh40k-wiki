"""build_starship_pages.py -- Rogue Trader starships. Layout approved by the user 2026-12-27, see docs/STARSHIPS_LAYOUT.md.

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
import starship_hulls as hulls  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_deed_pages import joined  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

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
    today, text = datetime.date.today().isoformat(), {b: paragraphs(args.raw_dir, meta[b]) for b in (*hulls.BOOKS, *hulls.FAN)}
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
                out += [f"- [{r}](starship-hulls.md#{slugify(r)})" for r in h.get("bare", [])] + [""]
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
            out += ["Variants of the Lunar class: " + ", ".join(f"[{n}](lunar-class-cruiser.md#{slugify(n)})" for n, _ in variants) + ".", ""]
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

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    for f, x in pages.items():
        write_page(f, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f))
    fan = sum(hs[0]["fan"] for hs in found.values())
    print(f"{len(found) - fan} official and {fan} fan-made starship hulls, and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
