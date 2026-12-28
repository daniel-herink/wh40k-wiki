# Starships: proposed layout

For review. Nothing is built yet. Counts come from a scan of headings and profiles, so they may shift a little during the build.

## What the books have

| Material | Amount | Where |
|---|---|---|
| Hulls to buy, official | about 35 | RT Core Rulebook p. 195-197, Into the Storm p. 152-154, Battlefleet Koronus p. 21-31 |
| Components and upgrades, official | about 210, plus Ork, Stryxis and Rak'Gol ones | RT Core Rulebook p. 200-209, Into the Storm p. 157-165, Battlefleet Koronus p. 32-43 and 75-99, Hostile Acquisitions p. 70-79, a few in Faith and Coin and Lure of the Expanse |
| Ready-made ships and stations | about 95 profiles | 13 official books, most in Battlefleet Koronus p. 64-111. Some ships are in two books (Aegis, Ordained Destiny, Optimus Nemesis) |
| Rules | about 45 pages | RT Core Rulebook p. 189-229, Battlefleet Koronus p. 7-20 and 113-119, Into the Storm p. 149-156 |
| Fan material | Eldar, Tau and Necron hulls; some components; a system for custom ships | Eldar Character Guide p. 69-79, Fear and Loathing p. 105-121, The Fringe Is Yours p. 155-160 |

Attack craft (Fury, Starhawk, Shark) already have vehicle pages. The starship rules would link to them.

## Proposed folders

| Folder | Pages | Contents |
|---|---|---|
| `entities/starship-hulls/` | one per hull, plus an index | Profile, description, special rules, and links to ready-made ships of that class |
| `entities/starship-components/` | one per type (plasma drives, warp engines, macrobatteries, lances, ...), plus an index | A comparison table, then a section per component, as on the gear pages |
| `entities/starships/` | one per ready-made ship, xenos and Chaos classes included, plus an index | Profile, components, special rules, background; two books' versions of one ship share a page |
| `entities/starship-rules/` | about 8 | Building a ship; complications and past histories; ship combat; critical hits; torpedoes, attack craft and nova cannons; crew and morale; travel and repairs; NPC ships and squadrons |

## Sample: a hull page

**Sword-class Frigate**

| Source | Page | Hull type | Speed | Man. | Det. | Hull Int. | Armour | Turrets | Space | SP | Weapon capacity |
|---|---|---|---|---|---|---|---|---|---|---|---|
| RT Core Rulebook | 196 | Frigate | 8 | +20 | +15 | 35 | 18 | 2 | 40 | 40 | Dorsal 2 |

- **Dimensions:** 1.6 km long, 0.3 km abeam at fins approx.
- **Mass:** 6 megatonnes approx.
- **Crew:** 26,000 crew, approx.
- **Acceleration:** 4.5 gravities max sustainable acceleration

Description: "The Sword frigates have been a mainstay escort vessel for Battlefleet Calixis ever since its founding. ..."

Ships of this class: Sword Frigates of Triumph Squadron

## Sample: one entry on the Lances page

**Las-burners**

| Source | Page | Hull types | Power | Space | SP | Strength | Damage | Crit | Range |
|---|---|---|---|---|---|---|---|---|---|
| RT Battlefleet Koronus | 36 | All Ships | 7 | 3 | 2 | 2 | 1d5+1 | 3 | 3 |

"Las-burners are a scaled down version of true lances, utilising focused, high power las beams to cut through a ship's armoured plating. ..."

## Sample: a ready-made ship

**Nameless Saint** (RT Hostile Acquisitions, p. 94). Class: Firestorm-class Frigate (link to the hull)

1. Profile table, with the same columns as the hull page plus crew rating, morale and void shields where printed
2. Essential components: Jovian Pattern Class 2 Drive, Strelov 1 Warp Engine, Gellar Field, ... (each linked)
3. Supplemental components: Dorsal Sunsear Mark 1.5 Laser Battery (Strength 3, Damage 1d10+2, Crit Rating 4, Range 6), ...
4. Complications and special rules: Imperial Navy Crew, Crack (40)
5. Background

## Questions

1. **Components: one page per type, or one page each?** I recommend one per type. Most entries are one to three sentences, and players compare them side by side when they build a ship.
Me: yes, one per type is acceptable
2. **Fan material: include it?** I recommend yes, marked as fan-made, as on the vehicle pages. The fan versions of Hemlock and the other Eldar ships would be separate, marked sections and never mixed with the official numbers.
Me: Yes
3. **Ground wars (Battlefleet Koronus p. 119-140) and colonies (Stars of Inequity): with starships or later?** I recommend later, each as its own small step. About 9 errata entries wait for the colonies.
Me: Yes, those can come next

## Risks

- Most component tables have run-together columns in the text layer. They will be read by position, like the general rules tables, and checked against the page images.
- Some hull profiles in Battlefleet Koronus are missing from the text next to their heading (Dictator, for example). Those will be read from the page images too.
