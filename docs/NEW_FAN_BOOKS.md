# Six new fan documents: survey and proposed layout

Status: for review. Nothing is imported yet. Decided so far: aerial combat gets a page in `variant-rules/`. The open questions are at the end; examples 1 and 2 show what questions 1 and 2 would look like on the page.

## Summary

| Document | Line | Pages | Nearly empty pages (images) | New material | Copied material | Recommendation |
|---|---|---|---|---|---|---|
| Aces and Eagles | OW | 46 | none | nearly everything | very little | import whole |
| The Traitor Legions (2-9-18) | DW | 70 | 1 | 9 Legions with advances, curses and modes | p. 3–31 (background), most powers and weapons | import p. 32–69 |
| The Emperor's Angels (8-10-2018) | DW | 106 | 8 | house rules, training packages, advanced specialties, equipment, 5 hulls | most of p. 35–102 (Rogue Trader starship and warp rules) | import the new parts and the changes |
| Legends of the Expanse (2-9-18) | RT | 132 | 50 | 3 careers, ranks 9–11 for existing careers, many of its 95 or so talents | 24 vehicles, most of the armoury | import the new parts |
| Necron Character Guide (6-22-17) | RT | 75 | 7 | career, 5 alternate ranks, 3 elite advances, 5 hulls | background, vehicles, most weapons | import the new parts |
| Gamemaster Screen Additional Tables (5-16-17) | RT | 4 | all | none found | reprinted Rogue Trader tables | leave out |

## Example 1: gear and vehicles copied from other lines

### Gear with the same stats: one more row

Legends reprints the Triplex Pattern Lasgun of Only War. On [Lasgun](../entities/weapons/lasgun.md), under "Triplex Pattern Lasgun", only the last row is new:

| Source | Page | Authority | Class | Range | RoF | Dam | Pen | Clip | Rld | Special | Wt | Availability |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OW Core Rulebook | 175 | official | Basic | 100m | S/3/– | 1d10+3 E | 0 | 30 | Full | — | 4.5 kg | Rare |
| **RT Legends of the Expanse** | **98** | **fan** | **Basic** | **100m** | **S/3/–** | **1d10+3 E** | **0** | **30** | **Full** | **—** | **4.5 kg** | **Rare** |

The description is copied too, except for one number, so the page gets this instead of a second full description:

> **Rogue Trader – Legends of the Expanse (fan)**
>
> As Only War, except: burst mode gives Felling (1), not Felling (4).
>
> _Source: RT Legends of the Expanse, p. 80 (fan)_

### Gear with other stats: the row shows them

The Multi-Laser in Legends has its own profile, which the row makes visible next to the official one:

| Source | Page | Authority | Class | Range | RoF | Dam | Pen | Clip | Rld | Special | Wt | Availability |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OW Core Rulebook | 175 | official | Heavy | 150m | –/–/5 | 2d10+10 E | 2 | 100 | 2 Full | Reliable | 35 kg | Very Rare |
| **RT Legends of the Expanse** | **98** | **fan** | **Heavy** | **250m** | **–/–/10** | **3d10+3 E** | **4** | **100** | **3 Full** | **—** | **35 kg** | **Very Rare** |

### Vehicles: a short section, no second stat block

I compared 20 of the 24 vehicles automatically on speed, Manoeuvrability, Structural Integrity, size and armour. 19 are identical. The exception is the [Basilisk](../entities/vehicles/basilisk.md), which would get:

> **Rogue Trader – Legends of the Expanse (fan)**
>
> The Only War profile, for use in Rogue Trader, except:
>
> - Manoeuvrability: –15, not –5
> - Availability: Extremely Rare
>
> _Source: RT Legends of the Expanse, p. 105 (fan)_

For one of the other 19, such as the Baneblade, only the availability line would remain. Differences in weapons, crew or special rules would be listed the same way; I have not compared those yet.

## Example 2: Deathwatch starship rules, changes only

The page would be `variant-rules/astartes-starships.md`. It would open with "Use the Rogue Trader starship rules, with these changes" and links to those rules, then list the changes. A sample, with real values:

### Buying a ship

Ships cost Requisition. Either multiply the Ship Points of the whole ship by 3, or multiply those of the hull by 3 and buy the Components one by one:

| Component | Availability | Requisition |
|---|---|---|
| Supplemental, 1 SP; Essential, no extra SP | Scarce | 9–14 |
| Supplemental, 2 SP; Essential, +1 SP | Rare | 15–20 |
| Supplemental, 3 SP; Essential, +2 SP | Very Rare | 21–30 |
| Archeotech | Extremely Rare | 31–50 |
| Xenotech | Near Unique | 51–70 |

_Source: DW The Emperor's Angels, p. 38 (fan)_

### Components

Power, Space and SP are not repeated. Only the changed effect is listed:

| Component | Rogue Trader | The Emperor's Angels | Page |
|---|---|---|---|
| [Observation Dome](../entities/starship-components/additional-facilities.md#observation-dome) | +50 Achievement Points for an Exploration objective | +1 Renown on completing an Exploration objective | 53 |
| [Munitorium](../entities/starship-components/additional-facilities.md#munitorium) | +25 Achievement Points for a Military objective | +25 Requisition per mission | 53 |
| [Trophy Room](../entities/starship-components/additional-facilities.md#trophy-room) | +50 Achievement Points for an Exploration, Trade or Criminal objective | the crew's Renown counts as 5 higher for notoriety | 53 |

### Running the ship

| Rule | Rogue Trader | The Emperor's Angels | Page |
|---|---|---|---|
| [Restoring Morale](../entities/starship-rules/crew-population-and-morale.md) | lose 50 Achievement Points | lose 1 Renown | 72 |
| [Repairs, for every 5 Hull Integrity](../entities/starship-rules/space-travel-and-repairs.md) | Acquisition Test at –10 | Very Hard or Extremely Hard Requisition purchase | 76 |

### Warp travel without a Navigator

| [Stage](../entities/navigators/warp-navigation.md) | Rogue Trader | The Emperor's Angels (p. 103) |
|---|---|---|
| Two: locating the Astronomican | Ordinary (+10) Awareness | Challenging (+0) Scrutiny + Detection, ±10 for each degree of success or failure in Stage One |
| Three: charting the course | Ordinary (+10) Navigation (Warp), as corrected by the errata | Challenging (+0) Navigation (Warp) |

### What stays a full stat block

The five Space Marine hulls (Strike Cruiser, Battle Barge, Gladius, Hunter, Nova) are new, not changes. They get normal pages in `starship-hulls/`.

## What goes where

### Aces and Eagles (OW)

| Content | Pages | Place |
|---|---|---|
| Fighter-Wing regiment type and training doctrines | 4–6 | `regiment-creation/` |
| Flight Leader, Hotshot Ace, Support Pilot | 6–9 | `specialities/`, one page each |
| Aerial combat | 10–18 | `variant-rules/aerial-combat.md` (decided), linked both ways with [Driving and Vehicle Combat](../entities/vehicle-rules/driving-and-vehicle-combat.md) |
| 27 talents | 18–26 | `talents/` |
| 7 flyers | 26–30 | `vehicles/` |
| Weapons, missiles, bombs | 31–39 | `weapons/`, `gear/` |
| Flight gear and customisations | 39–46 | `gear/` |

The text layer is damaged: "!" stands for spaces and "=5" can mean "–5". It needs a repair step, and signed numbers get checked against the page images.

### The Traitor Legions (DW)

| Content | Pages | Place |
|---|---|---|
| Creating a Traitor Marine, general changes | 32, 60–62 | `character-creation/traitor-marines-dw.md` (new) |
| Nine Legions: advances, Primarch's Curse | 33–59, 66–69 | `chapters/`, one page each |
| Solo and Squad Mode abilities | 35–59 | `mode-abilities/` |
| Psychic powers and weapons | 63–65 | existing pages, as in example 1 |

### The Emperor's Angels (DW)

| Content | Pages | Place |
|---|---|---|
| House rules; play beyond Rank 8 | 3, 104–105 | `variant-rules/deathwatch-house-rules.md` (new) |
| Company and fleet training packages | 4–6 | `deeds/` |
| Advanced specialties and their talents | 7–27 | `alternate-ranks/`, `talents/` |
| Armour, weapons, vehicle modifications | 28–33 | `armour/`, `weapons/`, `gear/` |
| Hulls | 39–41 | `starship-hulls/` |
| Starship and warp rules | 35–38, 42–103 | as in example 2 |

### Legends of the Expanse (RT)

| Content | Pages | Place |
|---|---|---|
| Adepta Sororitas, Arbitrator, Assassin careers | 4–28 | `careers/`, one page each |
| Ranks 9–11 for existing careers | 29–59 | a marked fan section on each career page |
| Talents | 60–75 | `talents/` |
| Armoury and vehicles | 76–130 | new items as pages; copied ones as in example 1 |

### Necron Character Guide (RT)

| Content | Pages | Place |
|---|---|---|
| Reawakened Necron career, with ranks 9–11 | 23–29, 68–70 | `careers/reawakened-necron-rt.md` (new) |
| Cryptek, Deathmark, Harvestmaster, Lychguard, Necrontyr Merchant | 53–65 | `alternate-ranks/`, one page each |
| Restored Protocols, Flayed One, Destroyer Lord | 66–67 | `elite-advances/`, one page each |
| Skills, talents, traits | 30–31, 71–74 | existing or new pages; 82% of the talent text is also in Legends, and shared talents get one text citing both |
| Weapons, gear, vehicles | 32–46 | as in example 1 |
| Ship rules and 5 hulls | 47–52 | `starship-rules/`, `starship-hulls/` |

[Scythe](../entities/starship-hulls/scythe-hull.md) and [Jackal](../entities/starship-hulls/jackal.md) exist already from another fan book. The new profiles become a second row.

## Open questions

1. **Copied gear and vehicles as in example 1?** *Default: yes.*
2. **Deathwatch starship rules as in example 2?** *Default: yes.*
3. **Leave out the GM screen?** I did not compare every number with the official tables. *Default: leave out.*
4. **The nine Traitor Legions in `chapters/`,** as a group of their own on the index page? *Default: yes.*

Everything is tagged fan-made. The import rules only recognise folders called "Fan-made", so the three files in "Fan Content" would count as official; that gets fixed first.

## Order of work

1. Aces and Eagles
2. The Traitor Legions
3. The Emperor's Angels
4. Legends of the Expanse, then the Necron guide; both need OCR of their advance tables
