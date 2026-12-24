# Status

Last updated: 2026-12-23

What is built, what is open and what comes next. Decisions and page layouts are in docs/PLAN.md; the December 17-18 overnight log is docs/OVERNIGHT.md.

## At a glance

- 302 files in the collection, 125 included (104 official, 6 errata, 15 fan).
- 3347 pages in entities/. Lint: 3347 pages checked, 0 problems, 50 possible description bleeds.
- Nothing is waiting for the user's review.

## Pages

| Category | Pages | Script | State |
|---|---|---|---|
| Weapons | 1153 | build_item_pages.py | done, official and fan books |
| Armour | 178 | build_item_pages.py, build_battlesuit_pages.py | done, official and fan books |
| Force fields | 32 | build_item_pages.py | done |
| Gear | 9 category pages | build_item_pages.py | done, official and fan books |
| Talents | 833 | build_talent_pages.py | done |
| Traits | 277 | build_trait_pages.py | done; home world and Ascended traits wait for the origins phase |
| Careers | 61 | build_career_pages.py | done for DH1, RT and DW |
| Alternate ranks and packages | 210 | build_rank_pages.py | done |
| Campaign packages | 1 | build_rank_pages.py | done |
| Solo and Squad Mode abilities | 25 | build_mode_pages.py | done; 2 abilities are flagged as cut short |
| Psychic powers | 517 | build_power_pages.py | in progress, see below |
| Psychic disciplines | 50 | build_power_pages.py | in progress |
| Psychic rules | 1 | build_power_pages.py | Psychic Attacks only |

Build order: items, battlesuits, talents, traits, careers, ranks, modes, ranks again (for the links), powers. scripts/run_pipeline.sh covers only tables, prose, descriptions and item pages.

## Checks

- Item text: item text 3654/4588 (80%); item or category text 3872/4588 (logs/descriptions_report.txt, last full rebuild 2026-12-23).
- Table validator: TOTAL 2819 rows, 142 flagged (5.0%); by column: {'Range': 21, 'Class': 77, 'RoF': 4, 'Dam': 57, 'Pen': 56, 'Clip': 28, 'AP': 3}.
- Internal links on the psychic pages: none broken.

## In progress: psychic powers

Done: the six core rulebooks and the power chapters of the official supplements.

Still to build, official books (creature and villain powers outside the power chapters; some are reprints):

- Dark Heresy 1: Disciples of the Dark Gods p118-120, 128, 131, 157 (sorcery); Daemon Hunter p102 (Sorcery of Tzeentch); Ascension p207.
- Dark Heresy 2: Core p407, 415; Enemies Without p111, 127. GM's Kit p25 repeats Core p407 and is no source.
- Deathwatch: Mark of the Xenos p35-36 (Tyranid) and p128 (Chaos); The Achilus Assault p98; First Founding p86, 89; The Emperor's Chosen p142; Falling Star p18; The Outer Reach p64.
- Rogue Trader: Fallen Suns p64. Only War: Core p370 (Weirdboy). Black Crusade: Broken Chains characters p2.

Still to build, fan books: Exorcism discipline (DH1), converted Dark Heresy powers (RT), Eldar Character Guide p55-62, The Fringe is Yours p32-34 and 63-64.

## Next

1. Origins and home worlds.
2. Roles, backgrounds, archetypes, regiments and specialities of DH2, BC and OW.
3. Creatures and NPCs.
4. Skills, weapon-quality glossary, general psychic rules, starships.
5. Errata overlay.

## Known gaps

- Origin path charts are images: RT Core p17, Into the Storm p17 and p35, Hostile Acquisitions p113.
- Requirement text may be cut short on nascent-psyker-dh1 and imperial-knight-rt; stray letters may remain on cult-stalker-dh1, apothecary-dw and explorator-rt. Not yet checked against the PDFs.
- Secrets of the Expanse has handout pages with scattered text; low value, left as is.
- A small image holding text on a page with plenty of other text could still have been missed.

## Environment

- Python: /proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python (has PyMuPDF, surya, marker).
- LSF: `. /pkg/lsf/azp/conf/profile.lsf` before bsub. If the normal queue is full, `bswitch short JOBID`.
