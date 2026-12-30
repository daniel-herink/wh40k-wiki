# GM tools: proposed scope and layout (step 8)

Status: approved by the user, being built. All six defaults accepted, except question 4: the short star system generator gets a page of its own, and the two systems link to each other.

The sizes come from a scan of the books' text against the present wiki. "Missing" means that almost none of the text (0 to about 5%) is in the wiki now.

## 1. What the books have

### Generators (all missing)

| Generator | Source | Size |
|---|---|---|
| Daemons | Daemon Hunter p. 85-98 (DH1) | 14 pages: 8 stages, gifts of the four Ruinous Powers |
| Xenos creatures | Game Master's Kit p. 23-29 (DH1) | 7 pages |
| Flora, fauna, primitive xenos | The Koronus Bestiary p. 127-145 (RT) | 19 pages: 3 generators and one list of species traits |
| Space hulk missions | Ark of Lost Souls p. 93-117 (DW) | 25 pages: 11 steps |
| Star systems, starship encounters | Game Master's Kit p. 28-31 (RT) | 4 pages |
| Xenos remnants | Enemies Without p. 137-141 (DH2) | 5 pages |
| Sub-plots | Enemies Within p. 134-138 (DH2) | 5 pages |
| Stronger adversaries | Creatures Anathema p. 143-144 (DH1) | 2 tables |

### Campaign rules (missing, unless noted)

| Rules | Source |
|---|---|
| The Nemesis Path | Hostile Acquisitions p. 111-125 (RT); the sample profiles on p. 126-129 are mostly in the wiki |
| Crafting a Nemesis | Game Master's Kit p. 26-32 (DH2) |
| Launching and running a Black Crusade, with map and turns | Tome of Decay p. 75-86; Game Master's Kit p. 32 (BC) |
| Infamy goals and endgame | Core Rulebook p. 268-270 (BC) |
| Experience awards | Core Rulebooks: DH1 p. 229-230, RT p. 292-293, BC p. 267, OW p. 294, DH2 p. 372-374; Ascension p. 194 (DH1). Deathwatch is in the wiki |
| Encounter level and threat threshold | Core Rulebook p. 380-384 (DH2) |
| Warp Phenomena, warp breaches, incursions | Enemies Beyond p. 137-139 (DH2) |
| Complications of the three salients and the Outer Reach | The Jericho Reach p. 54-55, 108-109, 166-168; The Outer Reach p. 46-47 (DW) |
| Mission building blocks | Game Master's Kit p. 28-31 (DW) |
| Designing a military campaign | Core Rulebook p. 300-302 (OW) |

### Ready-made outlines (missing)

| Outlines | Source | Size |
|---|---|---|
| 25 investigation templates | Enemies Within (8), Without (8), Beyond (9) (DH2) | about 134,000 characters |
| 13 missions | The Jericho Reach p. 49-53, 101-107, 158-165 (11); The Outer Reach p. 42-46 (2) (DW) | about 126,000 characters |

### General advice (missing)

How to run a game, themes, styles of play, how to play NPCs: 26 sections in all six lines, about 780,000 characters. That is about three times as much as all the ready-made outlines together, and it has hardly any rules.

Correction: I said earlier that Only War has no GM material. It does: campaign design (Core Rulebook p. 300-302) and advice (Core Rulebook p. 290-293, Game Master's Kit p. 26-28).

## 2. New folder: `entities/generators/`

| Page | Contents |
|---|---|
| `generators.md` | index |
| `daemon-generator.md` | DH1 |
| `xenos-creature-generator.md` | DH1 |
| `flora-and-fauna-generator.md` | RT: flora and fauna, with the species traits |
| `primitive-xenos-generator.md` | RT: links to the species traits |
| `space-hulk-generator.md` | DW: steps 1-5 (scale, objectives, sub-plots, calamities, encounters) |
| `space-hulk-interiors.md` | DW: steps 6-11 (life forms, hulls, architecture, environments, warp effects, discoveries) |
| `quick-star-system-generator.md` | RT: the short generator of the Game Master's Kit; links to `world-generator/system-creation.md` and back |
| `starship-encounter-generator.md` | RT |
| `xenos-remnants.md` | DH2 |
| `sub-plots.md` | DH2 |
| `adversary-upgrades.md` | DH1 |

The index also links to generators that are elsewhere already: the World Generator, the Treasure Generator, cults and daemonhosts.

## 3. New folder: `entities/campaigns/`

| Page | Contents |
|---|---|
| `campaigns.md` | index |
| `nemeses.md` | the Nemesis Path (RT), Crafting a Nemesis (DH2) |
| `launching-a-black-crusade.md` | BC: dedication, forces, crusade map, turns, map events, Infamy goals and endgame |
| `experience-awards.md` | all lines; links to the Deathwatch rules on `rules/missions.md` |
| `building-encounters.md` | DH2: encounter level, threat threshold, balance |
| `warp-breaches.md` | DH2: Warp Phenomena, breaches, incursions |
| `military-campaigns.md` | OW: invasion and defence by phases, supply, length |
| `mission-complications.md` | DW: the salients and the Outer Reach, building blocks |
| `investigation-templates-hereticus.md`, `-xenos.md`, `-malleus.md` | DH2: the 25 templates (question 2) |
| `deathwatch-missions.md` | DW: the 13 missions (question 2) |

## 4. Additions to existing pages

| Page | Addition |
|---|---|
| `gear/diseases.md` | rules for infection and 6 sample diseases (Daemon Hunter p. 100) |
| `dark-arts/true-names-and-sacred-numbers.md` | daemonic names and sacred numbers (Enemies Beyond p. 135-136) |
| `corruption-and-mutation/daemon-princes.md` | the mortal past of a Daemon Prince (Enemies Beyond p. 129) |
| `rules/fate-points.md` | daemons with Fate points (DH2 Core Rulebook p. 418) |
| `navigators/warp-routes.md` | durations of warp routes, travel within a system (Enemies Without p. 134-136) |
| `psychic-rules/psychic-phenomena.md` | psykers near the Hadex Anomaly (The Achilus Assault p. 84) |
| `rules/support-assets.md` | using the Eyes of Wrath (The Achilus Assault p. 107) |
| `world-generator/system-creation.md` | a link to `generators/quick-star-system-generator.md` |

## 5. Sample: `campaigns/experience-awards.md`

Part of the page, with values from the books:

> ## Dark Heresy (1st ed.)
>
> **Abstract method:** 200 xp for each player for every four hours of play.
>
> **Table 8–1: Encounter Difficulty**
>
> | Difficulty | XP Award |
> |---|---|
> | Very Easy | 20 |
> | Easy | 30 |
> | Routine | 40 |
> | Average | 50 |
> | Challenging | 80 |
> | Hard | 100 |
> | Very Hard | 130 |
>
> **Roleplaying awards:** generally 20-50 xp.
>
> ## Dark Heresy (2nd ed.)
>
> **Table 11–1: Encounter Difficulty**
>
> | Difficulty | XP Award per PC |
> |---|---|
> | Easy | 50 |
> | Routine | 70 |
> | Ordinary | 100 |
> | Challenging | 130 |
> | Difficult | 170 |
> | Hard | 200 |
> | Very Hard | 250 |
>
> **Roleplaying awards:** generally 100-500 xp.

The sample is shortened. The built page has the books' own text, with a source line for each section. For a finished generator, see `world-generator/system-creation.md`.

## 6. Questions

1. **Leave out the general advice?** Default: yes. It is essay text, not something to look up at the table. Rules inside those sections still go in.
2. **Include the 25 investigation templates and the 13 Deathwatch missions?** Default: yes, on pages of their own and marked as GM material, because they spoil the plot for players. They are short outlines meant to be fitted into any campaign. Full published adventures stay out.
3. **Leave out the adventure seeds?** Default: yes. There are 187 headings for them across the books, mostly a few sentences tied to one creature or place.
4. **Put the short star system generator (RT Game Master's Kit) on the World Generator page, as a quick alternative?** Decided: on a separate page, linked both ways.
5. **Include "Treasures of the Expanse" (Hostile Acquisitions p. 138-145)?** Default: only the treasures that have rules, such as the Quills of Kangak and the Astrarium Koronus, on `gear/other-gear.md`. The rest is background.
6. **Are the two folder names, `generators/` and `campaigns/`, right?** Default: yes. Both are topics, not books or lines.

## 7. Risk

The text layer of several roll tables is scrambled, at least in Daemon Hunter, both Game Master's Kits of DH1 and RT, and the three Enemies books. I will read those from the page image and check them against the text, as for the Only War and DH2 tables.
