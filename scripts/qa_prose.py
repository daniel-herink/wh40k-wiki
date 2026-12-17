#!/usr/bin/env python3
"""qa_prose.py — Quality scan of extracted prose (raw/<line>/<slug>/<slug>-full.md).

Per book it reports:
  empty      pages with <50 chars of body text (art pages are expected; long runs are not)
  stutter    runs like "fo fo fo" / "th th th": signal of ghost glyph layers the deduper missed
  fragments  share of 1-2 letter "words" that aren't real words: signal of split words / bad spacing
  lig        leftover ligature artefacts ("f i ", "fri e", "inf il ct")
  ctrl       control / private-use / replacement characters
  pagecount  pages in the .md vs the manifest page count

Exits 1 if any book is flagged. Usage:
  python scripts/qa_prose.py --manifest data/extraction_manifest.json --raw-dir raw [--top 15] [--report out.txt]
"""

import argparse
import json
import re
import sys
from pathlib import Path

REAL_SHORT = set("""a i an as at be by do go he if in is it me my no of oh on or so to up us we ok ah
am ex id ie eg vs mr st nd rd th km kg cm mm ii iv vi xi xv xx ap wp ws bs ag sb tb wt hp pr dc ai
ld tn gm pc dh rt dw bc ow cr ac av ap""".split())
STUTTER_RE = re.compile(r"\b(\w{1,3})( \1){2,}\b")
LIG_RE = re.compile(r"\b(f i|f l|fri e|fri ed|fri ing|inf il ct\w*|f ni al|prof ci\w*|f lee\w*)\b")
CTRL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\ufffd\ue000-\uf8ff]")
PAGE_RE = re.compile(r"^<!-- page (\d+) -->$", re.M)


def scan(md: Path) -> dict:
    text = md.read_text(errors="replace")
    body = text.split("\n---\n", 1)[-1]
    pages = PAGE_RE.split(body)[1:]  # [num, content, num, content...]
    page_texts = {int(pages[i]): pages[i + 1] for i in range(0, len(pages), 2)}
    words = re.findall(r"[A-Za-z]+", body)
    short = [w for w in words if len(w) <= 2 and w.lower() not in REAL_SHORT]
    stutter = STUTTER_RE.findall(body)
    lig = LIG_RE.findall(body)
    ctrl = CTRL_RE.findall(body)
    empty = [n for n, t in page_texts.items() if len(t.strip()) < 50]
    stutter_pages = sorted({n for n, t in page_texts.items() if STUTTER_RE.search(t)})
    return {"pages_md": len(page_texts), "words": len(words), "empty": empty,
            "frag_ratio": round(len(short) / max(1, len(words)), 4), "stutter": len(stutter),
            "stutter_pages": stutter_pages[:20], "stutter_examples": [m[0] for m in STUTTER_RE.finditer(body)][:5],
            "lig": len(lig), "lig_examples": lig[:5], "ctrl": len(ctrl)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args()
    manifest = [r for r in json.loads(args.manifest.read_text()) if r["include"]]
    rows, out = [], []
    for r in manifest:
        md = args.raw_dir / r["line"] / r["slug"] / f"{r['slug']}-full.md"
        if not md.exists():
            rows.append({**r, "missing": True})
            continue
        rows.append({**r, **scan(md)})
    flagged = []
    for x in rows:
        why = []
        if x.get("missing"):
            why.append("MISSING (no text layer?)" if x.get("text_category") != "TEXT" else "MISSING")
        else:
            if x["pages_md"] != x.get("pages"):
                why.append(f"pagecount {x['pages_md']}!={x.get('pages')}")
            if x["stutter"] > 5:
                why.append(f"stutter={x['stutter']} on p{x['stutter_pages'][:8]} e.g. {x['stutter_examples'][:3]}")
            if x["frag_ratio"] > 0.02:
                why.append(f"fragments={x['frag_ratio']:.1%}")
            if x["lig"] > 3:
                why.append(f"lig={x['lig']} e.g. {x['lig_examples'][:3]}")
            if x["ctrl"]:
                why.append(f"ctrl={x['ctrl']}")
            if len(x["empty"]) > max(4, 0.08 * x["pages_md"]):
                why.append(f"empty={len(x['empty'])} p{x['empty'][:10]}")
        if why:
            flagged.append((x, why))
    out.append(f"{len(rows)} books scanned, {len(flagged)} flagged\n")
    for x, why in sorted(flagged, key=lambda t: (t[0].get("priority") or 99, t[0]["slug"])):
        out.append(f"  P{x.get('priority')} {x['slug']:50} " + "; ".join(why))
    ok = [x for x in rows if not x.get("missing")]
    out.append(f"\nWorst fragment ratios (top {args.top}):")
    for x in sorted(ok, key=lambda x: -x["frag_ratio"])[: args.top]:
        out.append(f"  {x['frag_ratio']:.2%}  {x['slug']}")
    out.append(f"\nTotal: {sum(x['words'] for x in ok):,} words; stutter {sum(x['stutter'] for x in ok)}; "
               f"lig {sum(x['lig'] for x in ok)}; ctrl {sum(x['ctrl'] for x in ok)}")
    text = "\n".join(out)
    print(text)
    if args.report:
        args.report.write_text(text + "\n")
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
