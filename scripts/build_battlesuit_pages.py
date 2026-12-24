#!/usr/bin/env python3
"""build_battlesuit_pages.py — Tau battlesuit pages (armour category) and the shared battlesuit-systems page.

Run after build_item_pages.py (which rebuilds entities/armour and entities/weapons from scratch).

Decided with the user (docs/OVERNIGHT.md, 2026-12-18):
  * Every battlesuit profile gets its own page in entities/armour/, with its special rules as subsections.
    Variants (XV8-05 "Enforcer", XV8-02 "Iridium") get their own pages and are listed on the base suit's page.
  * Suits printed in adventures (RT Twilight Crusade's pre-fitted XV8 / XV88 and Commander Skyroar's XV9) are a
    section on the matching suit page, not new pages.
  * Battlesuit weapons have their own pages, "<Weapon> (Tau Battlesuit)" (build_item_pages.py); suit pages link to
    them, and each weapon page gets a "Mounted on" section linking back.

Everything is read from the extracted prose (raw/<line>/<slug>/<slug>-full.md), nothing is typed in:
  * suit sections: "## " headings containing a model number "XV<n>"; a heading continued on the next "#### " line
    ("## XV8–02 “Iridium”" / "#### Crisis Battlesuit") or by a "(CONTINUED)" heading is joined.
  * profile fields: the run-in labels the book defines in its profile key ("Armour Points: How many...",
    "Hard Points: ...", ... in the "Battlesuit Profiles" section), split out of the suit's paragraph.
  * the systems page: the book's battlesuit chapter from its first "## ... Battlesuits" heading up to its
    "## WEAPONS SYSTEMS" heading (weapons are on their own pages).
The book that prints a model's full profile (Armour Points + Hard Points) defines the page; other books add sections.

Usage:
    python scripts/build_battlesuit_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_item_pages import (BATTLESUIT_SUFFIX, LINE_NAMES, LINE_SHORT, book_short, clean_name,  # noqa: E402
                              desc_lines, slugify, word_sim)
from page_io import write_page  # noqa: E402

PAGE_RE = re.compile(r"^<!-- page (\d+) -->$")
MODEL_RE = re.compile(r"\bXV\d+(?:[–-]\d+)?\b")
SYSTEMS_SLUG = "tau-battlesuit-systems"


# ─── reading the prose ──────────────────────────────────────────────────────────────────────────────────────

def paragraphs(md: Path) -> list[dict]:
    """[{text, page, level}] for the body of a -full.md: level 2/4 for '## '/'#### ' headings, 0 for prose,
    -1 for written-back table markdown (kept for weapon names)."""
    body = md.read_text(errors="replace").split("\n---\n", 1)[-1]
    out, page = [], 0
    for chunk in re.split(r"\n\s*\n", body):
        chunk = chunk.strip()
        if not chunk:
            continue
        m = PAGE_RE.match(chunk)
        if m:
            page = int(m.group(1))
            continue
        if chunk.startswith("<!-- table:"):
            out.append({"text": chunk, "page": page, "level": -1})
            continue
        if chunk.startswith("|"):
            if out and out[-1]["level"] == -1:
                out[-1]["text"] += "\n" + chunk
            else:
                out.append({"text": chunk, "page": page, "level": -1})
            continue
        if chunk.startswith("<!--"):
            continue
        h = re.match(r"^(#{1,6}) (.+)$", chunk)
        if h and "\n" not in chunk:
            out.append({"text": h.group(2).strip(), "page": page, "level": len(h.group(1))})
        else:
            out.append({"text": " ".join(chunk.split()), "page": page, "level": 0})
    return out


def title_case(h: str) -> str:
    """'XV8–05 “ENFORCER” CRISIS BATTLESUIT' -> 'XV8–05 “Enforcer” Crisis Battlesuit' (model numbers kept)."""
    if not (h.isupper() or re.search(r"[a-z]", h) is None or sum(c.isupper() for c in h) > len(h) / 2):
        return h
    def cap(w):
        if re.search(r"\d", w):
            return w.upper()
        lw = w.lower()
        if lw in ("and", "of", "the"):
            return lw
        i = next((k for k, ch in enumerate(lw) if ch.isalpha()), 0)
        return lw[:i] + lw[i:i + 1].upper() + lw[i + 1:]
    return " ".join(cap(w) for w in h.split())


def anchor(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", h.lower().replace("'", "").replace("’", "")).strip("-")


def norm_words(s: str) -> list[str]:
    """lower-case words, hyphens as spaces, simple plural stripped: 'Phased Ion Guns' -> ['phased','ion','gun']."""
    ws = re.findall(r"[a-z0-9]+", s.lower().replace("twinlinked", "twin linked"))
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in ws]


# ─── suit sections ──────────────────────────────────────────────────────────────────────────────────────────

def suit_sections(paras: list[dict]) -> list[dict]:
    """Every '## ' section whose heading carries an XV model number, with its paragraphs up to the next '## '.
    A section is a one-page box (Twilight Crusade's suits sit in sidebars beside adventure text), so it also
    ends at the first page break unless the book continues it under a '(CONTINUED)' heading, and at an NPC
    stat line ("Traits: ...", "Movement: ...") that follows it in the same column."""
    def stop(p, page0):
        return p["level"] == 2 or p["page"] != page0 or \
            (p["level"] == 0 and re.match(r"^(Traits|Movement|Skills|Talents|Wounds):", p["text"]))
    out, i = [], 0
    while i < len(paras):
        p = paras[i]
        if p["level"] == 2 and MODEL_RE.search(p["text"]):
            head, j = p["text"], i + 1
            # heading wrapped onto a '#### ' line: '## XV8–02 “Iridium”' / '#### Crisis Battlesuit'
            if j < len(paras) and paras[j]["level"] == 4 and not re.search(r"battlesuit|riptide", head, re.I) \
                    and re.search(r"battlesuit", paras[j]["text"], re.I):
                head += " " + paras[j]["text"]
                j += 1
            body = []
            while j < len(paras) and not stop(paras[j], p["page"]):
                body.append(paras[j])
                j += 1
            # '## XV104 RIPTIDE (CONTINUED)' continues the section on the next page
            while j < len(paras) and paras[j]["level"] == 2 and re.search(r"\(continued\)", paras[j]["text"], re.I):
                page1 = paras[j]["page"]
                j += 1
                while j < len(paras) and not stop(paras[j], page1):
                    body.append(paras[j])
                    j += 1
            # paragraphs broken by a column end ("...Broadsides are also" / "incredibly durable, ..."), and a
            # labelled list continued in the next column ("Environmental Seal: ..." / "Early Warning Override: ...")
            merged = []
            for q in body:
                prev = merged[-1] if merged else None
                if prev and prev["level"] == 0 and q["level"] == 0 and (
                        q["text"][:1].islower() or
                        (re.match(r"^(?:[A-Z][\w'’-]*\s){0,3}[A-Z][\w'’-]*:\s+[A-Z]", q["text"])
                         and len(desc_lines(prev["text"])) > 1)):
                    merged[-1] = {**prev, "text": prev["text"] + " " + q["text"]}
                else:
                    merged.append(q)
            model = MODEL_RE.search(head).group(0).replace("-", "–")
            out.append({"heading": head, "model": model, "page": p["page"], "body": merged})
            i = j
        else:
            i += 1
    return out


def profile_labels(paras: list[dict]) -> list[str]:
    """The profile key the book prints before its suit profiles ('Armour Points: How many Armour Points...')."""
    labels = []
    for k, p in enumerate(paras):
        if p["level"] == 2 and re.search(r"battlesuit profiles", p["text"], re.I):
            for q in paras[k + 1:k + 12]:
                if q["level"]:
                    break
                labels += re.findall(r"(?:^|(?<=[.):]\s))((?:[A-Z][a-z]+ ){0,2}[A-Z][a-z]+):", q["text"])
            break
    return labels


def split_profile(text: str, labels: list[str]) -> tuple[str, dict]:
    """'The lightest... cover. Armour Points: 8 All Hard Points: 2 ...' -> (description, {label: value})."""
    if not labels:
        return text, {}
    rx = re.compile(r"\b(" + "|".join(re.escape(l) for l in labels) + r"):\s*")
    ms = list(rx.finditer(text))
    if not ms:
        return text, {}
    fields = {}
    for m, nxt in zip(ms, ms[1:] + [None]):
        fields[m.group(1)] = text[m.end():nxt.start() if nxt else len(text)].strip()
    return text[:ms[0].start()].strip(), fields


# ─── linking ────────────────────────────────────────────────────────────────────────────────────────────────

class Linker:
    """Turns weapon and system names inside loadout / system lists into links."""

    def __init__(self, weapons: dict[str, str], systems: dict[str, str]):
        self.weapons = weapons            # page title -> relative path from entities/armour
        self.systems = systems            # system heading -> anchor on the systems page

    def weapon(self, name: str) -> tuple[str, str] | None:
        """'twin-linked burst cannons' -> ('Burst Cannon (Tau Battlesuit)', path), preferring a twin-linked page."""
        w = norm_words(name)
        twin = w[:2] == ["twin", "linked"]
        core = w[2:] if twin else w
        best = None
        for title, path in self.weapons.items():
            tw = norm_words(title.replace(BATTLESUIT_SUFFIX, ""))
            t_twin = tw[:2] == ["twin", "linked"]
            t_core = tw[2:] if t_twin else tw
            if t_core == core:
                score = 2 if t_twin == twin else 1
                if not best or score > best[0]:
                    best = (score, title, path)
        return (best[1], best[2]) if best else None

    def system(self, name: str) -> str | None:
        w = norm_words(name)
        for head, anc in self.systems.items():
            hw = norm_words(head)
            if w and hw and w[0] == hw[0]:
                return anc
        return None

    def list_md(self, text: str, systems_path: str) -> str:
        """Link each comma/'or'-separated entry of a loadout or system list; unknown entries stay plain text."""
        out = []
        for part in re.split(r"(,\s*|\s+or\s+)", text.rstrip(".")):
            if re.fullmatch(r",\s*|\s+or\s+", part) or not part.strip():
                out.append(part)
                continue
            m = re.match(r"^(two|three|2|3)\s+(.*)$", part, re.I)
            count, nm = (m.group(1) + " ", m.group(2)) if m else ("", part)
            hit = self.weapon(nm)
            if hit:
                title, path = hit
                twin = norm_words(nm)[:2] == ["twin", "linked"] and not norm_words(title)[:2] == ["twin", "linked"]
                out.append(f"{count}{'twin-linked ' if twin else ''}[{nm}]({path})" if not twin else
                           f"{count}[{nm}]({path}) (with the Twin-linked quality)")
                continue
            anc = self.system(nm)
            out.append(f"{count}[{nm}]({systems_path}#{anc})" if anc else part)
        return "".join(out)


# ─── systems page ───────────────────────────────────────────────────────────────────────────────────────────

def systems_chapter(paras: list[dict]) -> tuple[list[dict], int, int] | None:
    start = next((k for k, p in enumerate(paras) if p["level"] == 2 and re.fullmatch(r"(tau )?battlesuits",
                                                                                     p["text"], re.I)), None)
    if start is None:
        return None
    end = next((k for k in range(start + 1, len(paras)) if paras[k]["level"] == 2
                and re.search(r"weapons? systems", paras[k]["text"], re.I)), None)
    if end is None:
        return None
    return paras[start:end], paras[start]["page"], paras[end - 1]["page"]


def roll_table(paras: list[dict]) -> tuple[list[str], int] | None:
    """Rebuild a d100 result table flattened into paragraphs. The ranges come out either inside the first line
    ('...until 01–30 the battlesuit is repaired.') or as their own paragraph after the result text ('66–80')."""
    rng = r"(\d{2}–\d{2}|100 or higher)"
    rows, k = [], 0
    while k < len(paras) and paras[k]["level"] == 0:
        t = paras[k]["text"]
        if re.fullmatch(rng, t):
            if rows and rows[-1][0] is None:
                rows[-1][0] = t
            k += 1
            continue
        m = re.search(rf"\s{rng}\s", t)
        if m and not t.startswith(m.group(1)):
            rows.append([m.group(1), t[:m.start()] + " " + t[m.end():]])
        elif re.match(r"^(The|A|An) ", t):
            rows.append([None, t])
        else:
            break
        k += 1
    if len(rows) < 3 or any(r[0] is None for r in rows):
        return None
    return ["| Roll (1d100) | Result |", "|---|---|"] + [f"| {r} | {' '.join(t.split())} |" for r, t in rows], k


def render_systems_page(book: dict, chapter: list[dict], p0: int, p1: int, today: str) -> tuple[str, dict]:
    src = f"{book['line']}/{book['slug']}"
    label = f"{LINE_SHORT[book['line']]} {book_short(book['path'].split('/')[-1].rsplit('.pdf', 1)[0])}"
    out = ["---", 'title: "Tau Battlesuit Systems"', f"slug: {SYSTEMS_SLUG}", "type: rules",
           f"created: {today}", f"updated: {today}", f"lines: [{book['line']}]",
           f"tags: [rules, battlesuit, tau, line-{book['line']}]", "sources:", f'  - "{src} p{p0}-{p1}"', "---", "",
           "# Tau Battlesuit Systems", "",
           f"_Source: {label}, pp. {p0}–{p1}. Battlesuit weapons have their own pages; see the suit pages for "
           f"each profile._", ""]
    anchors = {}
    k, cur_h2 = 1, None
    overview, sidebars = [], []
    # the chapter opener: epigraph, then lore; '#### ' sidebars inside it keep only their first paragraph
    while k < len(chapter) and chapter[k]["level"] != 2:
        p = chapter[k]
        if p["level"] == 4:
            nxt = chapter[k + 1] if k + 1 < len(chapter) and chapter[k + 1]["level"] == 0 else None
            sidebars.append((p["text"], nxt["text"] if nxt else ""))
            k += 2 if nxt else 1
            continue
        if p["level"] == 0:
            overview.append(p["text"])
        k += 1
    if overview:
        out += ["## Overview", ""]
        if overview[0].startswith("“") and len(overview) > 1 and overview[1].startswith(("–", "—")):
            out += [f"> {overview[0]}", ">", f"> {overview[1]}", ""]
            overview = overview[2:]
        for t in overview:
            out += [t, ""]
    for h, t in sidebars:
        out += [f"## {title_case(h)}", "", t, ""]
        anchors[title_case(h)] = anchor(title_case(h))
    while k < len(chapter):
        p = chapter[k]
        if p["level"] == 2:
            cur_h2 = title_case(p["text"])
            out += [f"## {cur_h2}", ""]
        elif p["level"] == 4:
            h = title_case(p["text"])
            out += [f"### {h}", ""]
            if cur_h2 and re.search(r"primary|support|signature", cur_h2, re.I):
                anchors[h] = anchor(h)
            # a "Battlesuit Critical Effects" sidebar: its rules text and d100 table were flattened into the
            # Primary Systems paragraphs that follow it on the page; collect them here
            if re.search(r"critical effects", h, re.I):
                k = critical_effects(chapter, k, out)
                continue
        elif p["level"] == 0:
            t = p["text"]
            m = re.search(r"\s*(Table \d+–\d+: [A-Z][\w ]+)$", t)
            if m:
                t = t[:m.start()]
            fc = re.fullmatch(r"(?:Field Craftsmanship )?Overload Roll ((?:(?:Poor|Common|Good|Best) \S+ ?){4})", t)
            if fc:
                out += ["| Field Craftsmanship | Overload Roll |", "|---|---|"]
                out += [f"| {q} | {r} |" for q, r in re.findall(r"(Poor|Common|Good|Best) (\S+)", fc.group(1))]
                out.append("")
            elif t:
                out += [t, ""]
            if m:
                out += [f"_{m.group(1)}_", ""]
        k += 1
    return "\n".join(out).rstrip() + "\n", anchors


def critical_effects(chapter: list[dict], k: int, out: list[str]) -> int:
    """Pull the critical-effects rule paragraphs and d100 table out of the Primary Systems run that follows (the
    sidebar's text was flattened into that column on the page) and render them under the sidebar heading."""
    moved, tbl_lines = [], None
    for j in range(k + 1, len(chapter)):
        p = chapter[j]
        if p["level"] == 2 and not re.search(r"primary", p["text"], re.I):
            break
        if p["level"] != 0:
            continue
        if p["text"] == "Roll 1d100 Result":
            tbl = roll_table(chapter[j + 1:])
            if tbl:
                tbl_lines = tbl[0]
                moved += [j] + list(range(j + 1, j + 1 + tbl[1]))
            break
        if re.search(r"Critical (Damage|Effect)", p["text"]):
            moved.append(j)
    for idx in moved:
        t = chapter[idx]["text"]
        if t == "Roll 1d100 Result":
            break
        m = re.search(r"\s*(Table \d+–\d+: [A-Z][\w ]+)$", t)
        out += [t[:m.start()] if m else t, ""]
        if m:
            out += [f"_{m.group(1)}_", ""]
    if tbl_lines:
        out += tbl_lines + [""]
    for idx in moved:
        chapter[idx] = {"text": "", "page": chapter[idx]["page"], "level": 0}
    return k + 1


# ─── suit pages ─────────────────────────────────────────────────────────────────────────────────────────────

def section_weapons(body: list[dict]) -> list[str]:
    names = []
    for p in body:
        if p["level"] == -1:
            for row in p["text"].split("\n"):
                if not row.startswith("|"):
                    continue
                cells = [c.strip() for c in row.strip("|").split("|")]
                if cells and cells[0] and cells[0] != "Name" and not set(cells[0]) <= set("-"):
                    names.append(clean_name(cells[0].strip("*")))
    return names


def render_rules(body: list[dict], level: str) -> list[str]:
    out = []
    for p in body:
        if p["level"] == 4:
            out += [f"{level} {title_case(p['text'])}", ""]
        elif p["level"] == 0 and p["text"]:
            if p["text"].startswith("• "):     # "• The Riptide gains... • One of the Riptide’s weapons..."
                out += [f"- {b.strip()}" for b in p["text"].split("•") if b.strip()] + [""]
            else:
                out += desc_lines(p["text"]) + [""]
    return out


# suits that a fan book prints too: model -> name in its armour table
FAN_BOOK = "rt-fear-and-loathing-1-5-2"
FAN_SUITS = {"XV8": "XV-8 Crisis Armor", "XV9": "XV-9 Hazard Armor", "XV104": "XV-104 Riptide Armor"}


def fan_section(raw_dir: Path, rec: dict, name: str) -> tuple[list[str], str]:
    """(section, source) for a suit's fan version, from the fan book's armour table and linked description."""
    d = raw_dir / rec["line"] / rec["slug"] / "tables"
    tables = json.loads((d / f"{rec['slug']}-tables.json").read_text())["tables"]
    descs = {(e["table"], e["row"]): e for e in json.loads((d / f"{rec['slug']}-descriptions.json").read_text())["descriptions"]}
    t, r = next((t, r) for t, tb in enumerate(tables) for r, row in enumerate(tb["rows"]) if row["cells"]["Name"] == name)
    c, e, page = tables[t]["rows"][r]["cells"], descs[(t, r)], tables[t]["page"]
    book = f"{LINE_SHORT[rec['line']]} {book_short(rec['path'].split('/')[-1].rsplit('.pdf', 1)[0])}"
    text, *changes = re.split(r"\s+-(?=[A-Z])", e["text"])
    out = [f"## Fan-made version ({book})", "", "| Name | Locations | AP | Availability |", "|---|---|---|---|",
           f"| {name} | {c['Locations']} | {c['AP']} | {c['Availability']} |", "", text, ""]
    out += [f"- {x}" for x in changes] + ["", f"_Source: {book}, pp. {e['page']}, {page} (fan)_", ""]
    return out, f"{rec['line']}/{rec['slug']} p{page}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    today = dt.date.today().isoformat()
    fan_rec = next(r for r in json.loads(args.manifest.read_text()) if r["slug"] == FAN_BOOK)
    manifest = [r for r in json.loads(args.manifest.read_text()) if r["include"] and r["authority"] == "official"]

    # battlesuit weapon pages written by build_item_pages.py
    weapons = {}
    for f in sorted((args.out / "weapons").glob("*.md")):
        m = re.search(r'^title: "(.*)"$', f.read_text(), re.M)
        if m and m.group(1).endswith(BATTLESUIT_SUFFIX):
            weapons[m.group(1)] = f"../weapons/{f.name}"

    suits, systems_page = {}, None
    books = []
    for rec in sorted(manifest, key=lambda r: (r["book_type"] == "adventure", r["priority"])):
        md = args.raw_dir / rec["line"] / rec["slug"] / f"{rec['slug']}-full.md"
        if not md.exists():
            continue
        paras = paragraphs(md)
        secs = suit_sections(paras)
        if secs:
            books.append((rec, paras, secs))
    # the profile key ("Armour Points: How many...") is printed once (RT Tau Character Guide); adventures that
    # reprint a suit (Twilight Crusade) use the same labels without the key
    all_labels = []
    for _, paras, _ in books:
        for lab in profile_labels(paras):
            if lab not in all_labels:
                all_labels.append(lab)
    for rec, paras, secs in books:
        labels = profile_labels(paras) or all_labels
        if systems_page is None:
            ch = systems_chapter(paras)
            if ch:
                systems_page = (rec, *ch)
        for s in secs:
            s["book"] = rec
            # the profile fields can start in the first or a following paragraph (Twilight Crusade p93: lore,
            # then "Commander Skyroar has made... Armour Points: 14 All")
            prose = [p for p in s["body"] if p["level"] == 0]
            s["desc"], s["fields"], used = "", {}, []
            for p in prose[:3]:
                d, f = split_profile(p["text"], labels)
                used.append(p)
                if f:
                    s["desc"] = " ".join([q["text"] for q in used[:-1]] + ([d] if d else []))
                    s["fields"] = f
                    break
            else:
                used = prose[:1]
                s["desc"] = prose[0]["text"] if prose else ""
            s["weapons_in_section"] = section_weapons(s["body"])
            s["rest"] = [p for p in s["body"] if not any(p is u for u in used)]
            full = {"Armour Points", "Hard Points"} <= set(s["fields"])
            key = s["model"]
            if full and key not in suits:
                suits[key] = {"main": s, "extra": [], "name": title_case(s["heading"])}
            else:
                # adventure / NPC printing: a section on the suit page with the same base model
                base = suits.get(key) or suits.get(re.sub(r"[–-]\d+$", "", key))
                if base:
                    base["extra"].append(s)
                else:
                    suits.setdefault(key, {"main": None, "extra": [], "name": title_case(s["heading"])})["extra"].append(s)

    sys_anchors, sys_path = {}, f"{SYSTEMS_SLUG}.md"
    if systems_page:
        rec, chapter, p0, p1 = systems_page
        text, sys_anchors = render_systems_page(rec, chapter, p0, p1, today)
        (args.out / "armour").mkdir(parents=True, exist_ok=True)
        write_page(args.out / "armour" / sys_path, text)
    linker = Linker(weapons, sys_anchors)

    mounted: dict[str, list[tuple[str, str]]] = {}     # weapon page path -> [(suit name, suit path)]
    slugs = {key: slugify(v["name"]) for key, v in suits.items()}
    for key, suit in suits.items():
        s = suit["main"]
        if s is None:
            continue
        name, slug, rec = suit["name"], slugs[key], s["book"]
        base_key = re.sub(r"[–-]\d+$", "", key)
        variant_of = base_key if base_key != key and base_key in suits else None
        variants = [k for k in suits if k != key and re.sub(r"[–-]\d+$", "", k) == key]
        srcs = [f'{rec["line"]}/{rec["slug"]} p{s["page"]}'] + [f'{e["book"]["line"]}/{e["book"]["slug"]} p{e["page"]}'
                                                                for e in suit["extra"]]
        lines = sorted({rec["line"]} | {e["book"]["line"] for e in suit["extra"]})
        label = lambda r: f"{LINE_SHORT[r['line']]} {book_short(r['path'].split('/')[-1].rsplit('.pdf', 1)[0])}"
        out = ["---", f'title: "{name}"', f"slug: {slug}", "type: armour", f"created: {today}", f"updated: {today}",
               f"lines: [{', '.join(lines)}]",
               f"tags: [armour, battlesuit, tau, {', '.join('line-' + l for l in lines)}]", "sources:"]
        fan, fan_src = fan_section(args.raw_dir, fan_rec, FAN_SUITS[key]) if key in FAN_SUITS else ([], None)
        out += [f'  - "{x}"' for x in srcs + ([fan_src] if fan_src else [])]
        if variant_of:
            out.append(f"variant_of: {slugs[variant_of]}")
        out += ["---", "", f"# {name}", ""]
        if variant_of:
            out += [f"_Variant of the [{suits[variant_of]['name']}]({slugs[variant_of]}.md)._", ""]
        f = s["fields"]
        out += ["## Profile", "", "| Field | Value |", "|---|---|"]
        for lab, val in f.items():
            v = val
            if lab in ("Primary Systems", "Recommended Loadout"):
                v = linker.list_md(val, sys_path)
            out.append(f"| {lab} | {v.replace('|', chr(92) + '|')} |")
        out += ["", f"_Source: {label(rec)}, p. {s['page']}. Systems: [Tau Battlesuit Systems]({sys_path})._", ""]
        if variants:
            out += ["## Variants", ""] + [f"- [{suits[v]['name']}]({slugs[v]}.md)" for v in variants] + [""]
        out += ["## Description", "", s["desc"], ""]
        rules = [l for l in render_rules(s["rest"], "###") if l != "### Special Rules"]
        while rules and not rules[0]:
            rules.pop(0)
        if rules:
            out += ["## Special Rules", ""] + rules
        for wname in re.split(r",\s*|\s+or\s+", f.get("Recommended Loadout", "")):
            hit = linker.weapon(re.sub(r"^(two|three)\s+", "", wname.strip(), flags=re.I))
            if hit:
                mounted.setdefault(hit[1], []).append((name, f"../armour/{slug}.md"))
        for e in suit["extra"]:
            erec = e["book"]
            head = title_case(e["heading"])
            out += [f"## {head} ({LINE_NAMES[erec['line']]}: {label(erec).split(' ', 1)[1]})", ""]
            out += [f"_A pre-fitted suit printed in {label(erec)}, p. {e['page']}._", ""]
            desc, ef = e["desc"], e["fields"]
            rest = e["rest"]
            # run-in text after the Armour Points value: an absorbed "Weapon Systems" or "Nanocrystalline Armour"
            # heading and its text ("10 All Weapon Systems One suit is equipped with...")
            ap_val = ef.get("Armour Points", "")
            m = re.match(r"^(\d+ All)\s*(.*)$", ap_val)
            tail = ""
            if m:
                ap_val, tail = m.group(1), m.group(2)
            if desc and word_sim(desc, s["desc"]) >= 0.9:
                out += [f"_Description as above ({label(erec)} reprints it)._", ""]
            elif desc:
                out += [desc, ""]
            if ap_val:
                out += [f"**Armour Points:** {ap_val}", ""]
            if tail.startswith("Weapon Systems"):
                rest = [{"text": "Weapon Systems", "level": 4, "page": e["page"]},
                        {"text": tail[len("Weapon Systems"):].strip(), "level": 0, "page": e["page"]}] + rest
            # the generic nanocrystalline-armour text is on the systems page
            skip = False
            kept = []
            for p in rest:
                if p["level"] == 4:
                    skip = bool(re.search(r"nanocrystalline", p["text"], re.I))
                if not skip:
                    kept.append(p)
            # a wrapped paragraph ("...capable" / "of very high rates of fire...") continues the previous one;
            # a footnote printed twice (once per column) is kept once
            merged = []
            for p in kept:
                if merged and p["level"] == 0 and merged[-1]["level"] == 0 and p["text"][:1].islower():
                    merged[-1] = {**merged[-1], "text": merged[-1]["text"] + " " + p["text"]}
                elif not (merged and p["level"] == 0 and p["text"] == merged[-1]["text"]):
                    merged.append(p)
            wnames = e["weapons_in_section"]
            if wnames:
                links = []
                for wn in wnames:
                    hit = linker.weapon(wn)
                    links.append(f"[{wn}]({hit[1]})" if hit else wn)
                    if hit:
                        mounted.setdefault(hit[1], []).append((f"{name} ({label(erec)})", f"../armour/{slug}.md"))
                out += ["**Weapons:** " + ", ".join(links), ""]
            out += render_rules(merged, "###")
        out += fan
        write_page(args.out / "armour" / f"{slug}.md", "\n".join(out).rstrip() + "\n")

    # weapon pages: "Mounted on" back-links, systems link
    for title, path in weapons.items():
        f = args.out / "weapons" / Path(path).name
        t = f.read_text()
        t = re.sub(r"\n## Mounted on\n.*?(?=\n## )", "\n", t, flags=re.S)
        users = []
        for u in mounted.get(path, []):
            if u not in users:
                users.append(u)
        block = ["## Mounted on", ""]
        block += [f"- [{n}]({p})" for n, p in users] if users else ["_Not in any suit's recommended loadout._"]
        block += ["", f"Battlesuit weapon. Rules for mounting and Hard Points: [Tau Battlesuit Systems]"
                      f"(../armour/{sys_path}).", ""]
        t = t.replace("\n## Description", "\n" + "\n".join(block) + "\n## Description", 1)
        f.write_text(t)
    print(f"{sum(1 for s in suits.values() if s['main'])} battlesuit pages, systems page "
          f"{'yes' if systems_page else 'no'}, {len(weapons)} battlesuit weapon pages linked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
