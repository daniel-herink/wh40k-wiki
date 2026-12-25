# Creatures and NPCs: layout proposal

Please answer the six questions; "all as recommended" is enough if you agree. This file is removed once the layout is settled.

## What is in the books

| Line | Profiles found | How they are printed |
|---|---|---|
| Dark Heresy 1 | 485 | One paragraph of labelled fields under a row of characteristics; many also have a threat rating such as "Malleus Majoris" |
| Rogue Trader | 366 | The same, without a threat rating |
| Deathwatch | 339 | The same, often with a tier (Troops, Elite, Master) and Horde rules |
| Black Crusade | 252 | The same, with a tier; some have Infamy |
| Only War | 167 | The same, with a tier |
| Dark Heresy 2 | about 215 | A drawn box with hit locations, a threat number and weapon cards |

- That is about 1,800 profiles. Reprints and creatures found in several books reduce the number of pages somewhat. These are survey counts: some profiles are still missed, and a few entries are not creatures.
- About 70 names occur in more than one book of the five older lines, about 50 of them in more than one line. The numbers often differ, as sample A shows.
- A first reader already gets all nine characteristics cleanly from 96% of the older profiles. The rest are mostly split or oddly placed digits in a few books. The small bonus numbers still need work: the reader sometimes takes the Wounds on the line below for a Fellowship bonus. The Dark Heresy 2 boxes need their own reader, which is not written yet; the box in sample A was read by hand from letter positions, and its armour totals add up.

## Questions

### 1. One page per creature, with a section for each game line?

As in sample A: a comparison table on top, then each line's full profile and description. **Recommended: yes**, as for weapons and talents. The numbers of different lines are never mixed.

Decision: Yes.

### 2. Named characters in a folder of their own?

Many profiles are individuals from adventures, such as sample C. **Recommended: yes**, `entities/npcs/` for named individuals and `entities/creatures/` for everything else (Ork Boy, Mad Dok, Imperial Guardsman), each with its own index. Otherwise the creature index fills up with people who appear in one adventure.

Decision: Yes.

### 3. How much adventure text should a named character's page have?

**Recommended:** the profile, the special rules and any description printed with the profile, plus a page reference to the adventure, but not the plot. This keeps the pages short and mostly free of spoilers.

Decision: Including everything after the sub-title, which is their given name, is what you mean, right? If so, yes, I want all the details, lore and rules, in their page.

### 4. Weapons as a table?

The books print most weapons inside the paragraph. **Recommended: yes**, as in the samples, with a link where the weapon has its own page. The numbers stay those printed in the profile, because they usually include the creature's Strength bonus already.

Decision: Sure, this is acceptable.

### 5. Same name, but a different creature?

**Recommended:** separate pages, with an addition in the title. Unclear cases, and similar names that may be the same creature, go into a list for you to decide. Nothing is merged on a guess.

Decision: Yes, this is a fine way of handling it.

### 6. How should the indexes be sorted?

**Recommended:** by group (Orks, Tyranids, Daemons of Khorne, Imperial Guard, beasts and so on), with game line, tier and Wounds in the table. The books do not always name a group, so I would assign some of them myself and list those for you to check.

Decision: Yes.

## Also planned, unless you object

- Skills stay plain text until the skill pages exist, then they get links.
- Errata are placed on the page and marked, as elsewhere. GM kits count as reprints only.
- Vehicles and starships are not part of this step.

## Sample A: a creature found in five lines

> # Bloodletter
>
> _Daemon of Khorne_
>
> ## At a glance
>
> | Line | WS | BS | S | T | Ag | Int | Per | WP | Fel | Wounds | Move | Armour |
> |---|---|---|---|---|---|---|---|---|---|---|---|---|
> | DH1 | 55 | 25 | 55 | 40 | 30 | 30 | 45 | 40 | 10 | 15 | 3/6/9/18 | 6 all |
> | DH2 (Elite) | 50 | 12 | 42 (7) | 42 (8) | 40 | 30 | 30 | 34 (5) | 14 | 22 | 5/10/15/30 | 3–6 |
> | DW (Elite) | 55 | 30 | 45 (8) | 45 (8) | 40 | 30 | 30 | 30 | 10 | 25 | 4/8/12/24 | none printed |
> | BC (Elite) | 50 | 12 | 42 (7) | 42 (8) | 40 | 30 | 30 | 34 | 14 | 22 | 4/8/12/24 | none |
> | OW (Elite) | 50 | 12 | 42 (7) | 42 (8) | 40 | 30 | 30 | 34 | 14 | 22 | 5/10/15/30 | none |
>
> A number in brackets is the characteristic bonus, where it is not simply the tens digit.
>
> ## Dark Heresy (1st ed.)
>
> ### Profile
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 55 | 25 | 55 | 40 | 30 | 30 | 45 | 40 | 10 |
>
> **Movement:** 3/6/9/18
>
> **Wounds:** 15
>
> **Skills:** Awareness (Per), Psyniscience (Per), Speak Language (any one) (Int).
>
> **Talents:** [Frenzy](../entities/talents/frenzy.md), [Swift Attack](../entities/talents/swift-attack.md).
>
> **Traits:** [Daemonic](../entities/traits/daemonic.md) (TB 8), [Dark Sight](../entities/traits/dark-sight.md), Daemonic Presence, [Fear](../entities/traits/fear.md) 3, [From Beyond](../entities/traits/from-beyond.md), [Natural Armour](../entities/traits/natural-armour.md) 6, [Natural Weapon](../entities/traits/natural-weapons.md) (Teeth or Claws), [Warp Instability](../entities/traits/warp-instability.md).
>
> **Daemonic Presence:** All creatures within 20 metres take a –10 penalty to Willpower Tests.
>
> **Armour:** Bronze plate (Head 6, Arms 6, Body 6, Legs 6).
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | Great axe | — | — | — | 2d10+5 R | 4 | — | — | Unwieldy |
> | Claws and teeth | — | — | — | 1d10+5 R | — | — | — | Primitive, Tearing, Warp |
>
> **Threat Rating:** Malleus Majoris.
>
> _Source: DH1 Core Rulebook, p. 352_
>
> ### Description
>
> Horned and bloody, these Daemon-warriors serve Khorne, the Chaos power of murder and slaughter. They exist only to kill and often materialise clad in bronze armour and wielding vicious hell-forged blades.
>
> ## Dark Heresy (2nd ed.)
>
> ### Profile (Elite)
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 50 | 12 | 42 (7) | 42 (8) | 40 | 30 | 30 | 34 (5) | 14 |
>
> **Wounds:** 22
>
> **Movement:** 5/10/15/30
>
> **Threat:** 19
>
> | Location | Roll | Armour | Total defence |
> |---|---|---|---|
> | Head | 01–10 | 3 | 11 |
> | Right arm | 11–20 | 3 | 11 |
> | Left arm | 21–30 | 3 | 11 |
> | Body | 31–70 | 6 | 14 |
> | Right leg | 71–85 | 4 | 12 |
> | Left leg | 86–00 | 4 | 12 |
>
> **Skills:** Athletics (S), Awareness (Per), Dodge (Ag), Forbidden Lore (Daemonology) (Int), Intimidate (S) +10, Parry (WS) +20, Survival (Per)
>
> **Talents:** [Battle Rage](../entities/talents/battle-rage.md), [Blademaster](../entities/talents/blademaster.md), [Combat Master](../entities/talents/combat-master.md), [Crushing Blow](../entities/talents/crushing-blow.md), [Devastating Assault](../entities/talents/devastating-assault.md), [Frenzy](../entities/talents/frenzy.md), Survival, [Swift Attack](../entities/talents/swift-attack.md)
>
> **Traits:** [Baneful Presence](../entities/traits/baneful-presence.md) (10), [Berserk Charge](../entities/traits/berserk-charge-trait.md), [Blood for the Blood God](../entities/traits/blood-for-the-blood-god.md), [Daemonic](../entities/traits/daemonic.md) (4), [Dark-sight](../entities/traits/dark-sight.md), [Fear](../entities/traits/fear.md) (2), [From Beyond](../entities/traits/from-beyond.md), [Size](../entities/traits/size.md) (5), [Unnatural Strength](../entities/traits/unnatural-characteristic.md) (3), [Unnatural Willpower](../entities/traits/unnatural-characteristic.md) (2), [Warp Instability](../entities/traits/warp-instability.md)
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | [Hellblade](../entities/weapons/hellblade.md) | Melee | — | — | 1d10+16 R (9+SB) | 10 | — | — | Balanced, Power Field |
>
> **Gear:** Light Brass Armour
>
> **Growing Rage:** Each time a Daemon of Khorne kills an opponent with its Hellblade, the weapons gains +2 to the damage it inflicts in subsequent rounds. This bonus is cumulative with multiple kills, and lasts until the end of the encounter.
>
> _Source: DH2 Enemies Beyond, p. 107_
>
> ### Description
>
> Muscular and possessed of an unmatched rage, Bloodletters make up the bulk of Khorne’s forces. Unlike other daemonic rabble, Bloodletters march to war in distinct ranks under banners dripping with gore and loud horns whose piercing cries can chill a man’s blood in seconds. They are the Warp’s preeminent foot soldiers, and fall upon mortal armies like an unrelenting tide of blood.
>
> Once a Bloodletter enters combat, it transforms into a whirlwind of death, spinning and turning its weapons faster than the eye can follow. Only the best-trained troops could ever hope to match a Bloodletter in close quarters, and the skulls that pile around Khorne’s throne are a testament to all who have failed in the attempt.
>
> Each Bloodletter collects skulls for its master through the use of their mighty Hellblades. These terrible swords glow with runes of slaughter and screech like cooling steel when drenched with the blood of the fallen. These blades each harness a small portion of the Blood God’s ceaseless rage, and with each life a Bloodletter takes, the blades grow in power.
>
> As with all of Khorne’s influence, there are very few instances of Bloodletters appearing upon the worlds of Askellon beyond the seven Crimson Incursions. The Askellian Ordo Malleus notes several cults that have had some success summoning singular or small groups of Bloodletters—always to the detriment of the summoners—but for the most part the people of the sector know nothing of their existence. The only story that persists is the “Red Men of Saint Daphon,” apparently a tale of a long-dead preacher who once won a great victory when she called eight red-clad warriors to her side. Some tell the story as if the powerful warriors were members of the Adeptus Astartes, whereas many more believe that Daphon called upon darker powers to ensure her victory. Elements of both the Ordo Malleus and the Adeptus Ministorum have tried to suppress the story, but it persists among many of the Low Worlds, often as a tale to frighten children lest the terrible Red Men reappear again.
>
> ## Deathwatch
>
> ### Profile
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 55 | 30 | 45 (8) | 45 (8) | 40 | 30 | 30 | 30 | 10 |
>
> **Movement:** 4/8/12/24
>
> **Wounds:** 25
>
> **Skills:** Awareness (Per), Climb (S) +20, Dodge (Ag), Intimidate (S) +20, Psyniscience (Per), Speak Language (any one), Wrangling (Int) +10.
>
> **Talents:** [Battle Rage](../entities/talents/battle-rage.md), [Combat Master](../entities/talents/combat-master.md), [Crushing Blow](../entities/talents/crushing-blow.md), [Fearless](../entities/talents/fearless.md), [Frenzy](../entities/talents/frenzy.md), [Furious Assault](../entities/talents/furious-assault.md), [Swift Attack](../entities/talents/swift-attack.md).
>
> **Traits:** [Brutal Charge](../entities/traits/brutal-charge.md), [Daemonic](../entities/traits/daemonic.md) (TB 8), Daemonic Presence, [Fear](../entities/traits/fear.md) (2), [From Beyond](../entities/traits/from-beyond.md), [Improved Natural Weapons](../entities/traits/improved-natural-weapons.md), [Natural Weapons](../entities/traits/natural-weapons.md) (Claws) [Strange Physiology](../entities/traits/strange-physiology.md), [Unnatural Strength](../entities/traits/unnatural-characteristic.md) (x2), [Warp Instability](../entities/traits/warp-instability.md).
>
> **Daemonic Presence:** All enemies within 10 metres of a Bloodletter suffer a –10 penalty to Willpower Tests in the area.
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | [Hellblade](../entities/weapons/hellblade.md) | — | — | — | 1d10+12 R | not printed | — | — | Balanced, Warp Weapon |
> | Claws | — | — | — | 1d10+10 R | 2 | — | — | — |
>
> **Horde:** When Bloodletters form a Horde, they gain the Disciplined and Blood Soaked Tide Traits.
>
> _Source: DW Mark of the Xenos, p. 110_
>
> ### Description
>
> The Lesser Daemons of Khorne are known as Bloodletters, and it is they who form the core of Khorne’s vast battle forces. Bloodletters are amongst the deadliest warriors in the galaxy, possessing immense strength in their sinewy limbs and savage in the ferocity of their brutal charge into battle. Their skin is the colour of blood, and the coppery scent of gore surrounds them like a shroud. Bloodletters are uncommonly disciplined daemons, able to form complex formations on the battlefield and manoeuvre for the best advantage. Such formations do not last once the Bloodletters engage the foe, however, as the daemons are too focused on competing for Khorne’s glory in the brutal frenzy of combat.
>
> Bloodletters are armed with great two-handed weapons known as hellblades. Legends claim that the souls of angry daemons form the core of the hellblades, and that each razored edge is sharpened by pure hatred. No mortal-forged armour can withstand the assault of a hellblade, and the carnage wrought by these wicked weapons has broken the wills of uncounted mortal foes over the millennia.
>
> ## Black Crusade
>
> ### Profile
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 50 | 12 | 42 (7) | 42 (8) | 40 | 30 | 30 | 34 | 14 |
>
> **Movement:** 4/8/12/24
>
> **Wounds:** 22
>
> **Armour:** None
>
> **Total TB:** 8
>
> **Skills:** Athletics (S), Awareness (Per), Dodge (Ag), Forbidden Lore (Daemonology) (Int), Intimidate (S) +10, Parry (WS) +20, Survival (Per).
>
> **Talents:** [Battle Rage](../entities/talents/battle-rage.md), [Berserk Charge](../entities/talents/berserk-charge.md), [Blademaster](../entities/talents/blademaster.md), [Combat Master](../entities/talents/combat-master.md), [Crippling Strike](../entities/talents/crippling-strike.md), [Crushing Blow](../entities/talents/crushing-blow.md), [Frenzy](../entities/talents/frenzy.md), [Furious Assault](../entities/talents/furious-assault.md), [Swift Attack](../entities/talents/swift-attack.md).
>
> **Traits:** [Daemonic](../entities/traits/daemonic.md) (4), [Fear](../entities/traits/fear.md) (2), [From Beyond](../entities/traits/from-beyond.md), [Size](../entities/traits/size.md) (Hulking), [Unnatural Strength](../entities/traits/unnatural-characteristic.md) (+3), [Warp Instability](../entities/traits/warp-instability.md).
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | [Hellblade](../entities/weapons/hellblade.md) | — | — | — | 1d10+13 R | 10 | — | — | Balanced, Power Field, weapon deals +2 damage for every foe it kills |
>
> **Daemonic Presence:** All enemies within 10 metres of a Bloodletter suffer –10 penalty to Willpower Tests.
>
> **Blood for the Blood God:** Creatures of Khorne suffer no penalties from gore and blood—all critical hit effects involving gore and blood (such as requiring an Agility Test not to fall over) do not apply to creatures of Khorne.
>
> _Source: BC Core Rulebook, p. 353_
>
> ### Description
>
> Bloodletters are the lesser servants of the Blood God, forming the core of his vast Daemonic Legions. Peerless and deadly warriors, they are amongst the most skilled warriors in the galaxy. Armed with dreaded Hellblades, great two-handed weapons said to be as sharp as Khorne’s own hatred, the can hew apart the stroutest adversary in a shower of steaming gore. The body of a Bloodletter is a deep gore-red and their humanoid bodies are topped with bestial snarling faces, burning pupil-less eyes, and horned elongated craniums that seem reminiscent of great war-helms. Their long, sinewy limbs possess an infamous strength, as renowned as the ferocity of their charges and the grim battle lust with which they tear apart anyone who opposes them. Everywhere they go, they are surrounded by the stench of blood. Unlike other Daemons, Bloodletters march to war in regimented formations, for their creator is the Lord of Battle. Lines of the Daemons manoeuvre in ranks with supernatural precision, advancing in disciplined maniples. However, these echelons quickly break up after contact with the enemy, as each Bloodletter competes to slay as many of the foe as possible.
>
> ## Only War
>
> ### Profile
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 50 | 12 | 42 (7) | 42 (8) | 40 | 30 | 30 | 34 | 14 |
>
> **Movement:** 5/10/15/30
>
> **Wounds:** 22
>
> **Armour:** None
>
> **Total TB:** 8
>
> **Skills:** Athletics (S), Awareness (Per), Dodge (Ag), Forbidden Lore (Daemonology) (Int), Intimidate (S) +10, Parry (WS) +20, Survival (Per).
>
> **Talents:** [Battle Rage](../entities/talents/battle-rage.md), [Berserk Charge](../entities/talents/berserk-charge.md), [Blademaster](../entities/talents/blademaster.md), [Combat Master](../entities/talents/combat-master.md), [Crippling Strike](../entities/talents/crippling-strike.md), [Crushing Blow](../entities/talents/crushing-blow.md), [Frenzy](../entities/talents/frenzy.md), [Furious Assault](../entities/talents/furious-assault.md), [Swift Attack](../entities/talents/swift-attack.md).
>
> **Traits:** [Daemonic](../entities/traits/daemonic.md) (4), [Fear](../entities/traits/fear.md) (2), [From Beyond](../entities/traits/from-beyond.md), [Size](../entities/traits/size.md) (Hulking), [Unnatural Strength](../entities/traits/unnatural-characteristic.md) (3), [Warp Instability](../entities/traits/warp-instability.md).
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | [Hellblade](../entities/weapons/hellblade.md) | Melee | — | — | 1d10+15 R | 10 | — | — | Balanced, Power Field, weapon deals +2 Damage for every foe it kills |
>
> **Daemonic Presence:** All enemies within 10 metres of a Bloodletter suffer –10 penalty to Willpower Tests.
>
> **Blood for the Blood God:** Creatures of Khorne suffer no penalties from gore and blood—all critical hit effects involving gore and blood (such as requiring an Agility Test not to fall over) do not apply to creatures of Khorne.
>
> _Source: OW Core Rulebook, p. 355_
>
> ### Description
>
> Same text as Black Crusade, with small changes of wording (OW Core Rulebook, p. 355).
>

## Sample B: a creature found in one book

> # Mad Dok
>
> _Ork. Rogue Trader._
>
> ## Profile
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 40 | 19 | 49 (8) | 50 (10) | 39 | 29 | 34 | 32 | 34 |
>
> **Movement:** 3/6/9/18
>
> **Wounds:** 25
>
> **Armour:** Flak (Body 2).
>
> **Total TB:** 8
>
> **Skills:** Command (Fel) +10, Intimidate (S) +10, Medicae (Int) +10, Tech-Use (Int) +10.
>
> **Talents:** [Air of Authority](../entities/talents/air-of-authority.md), [Bulging Biceps](../entities/talents/bulging-biceps.md), [Crushing Blow](../entities/talents/crushing-blow.md), [Furious Assault](../entities/talents/furious-assault.md), [Hardy](../entities/talents/hardy.md), [Iron Discipline](../entities/talents/iron-discipline.md), [Iron Jaw](../entities/talents/iron-jaw.md), [Lightning Reflexes](../entities/talents/lightning-reflexes.md), [Master Chirurgeon](../entities/talents/master-chirurgeon.md), [True Grit](../entities/talents/true-grit.md).
>
> **Traits:** [Brutal Charge](../entities/traits/brutal-charge.md), [Fear](../entities/traits/fear.md) 1, [Size](../entities/traits/size.md) (Hulking), [Make it Work](../entities/traits/make-it-work.md), [Mob Rule](../entities/traits/mob-rule.md), [Sturdy](../entities/traits/sturdy.md), [Unnatural Strength](../entities/traits/unnatural-characteristic.md) (x2), [Unnatural Toughness](../entities/traits/unnatural-characteristic.md) (x2).
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | [Slugga](../entities/weapons/slugga.md) | — | 20m | S/3/– | 1d10+4 I | 0 | 18 | Full | Inaccurate, Unreliable |
> | or [Shoota](../entities/weapons/shoota.md) | — | 60m | S/3/10 | 1d10+4 I | 0 | 30 | Full | Inaccurate, Unreliable |
> | Dok’s Tools | — | — | — | 1d10+8 I | 2 | — | — | Tearing |
> | Urty Syringe | — | — | — | 1d10+4 R | 3 | — | — | Tearing, Toxic |
>
> **Gear:** 2 Ammo clips, 2d10 Ork teeth (“teef ”), Grot Orderly (adds +5 to any Medicae Skill Tests).
>
> _Source: RT The Koronus Bestiary, p. 76_
>
> ## Enhanced Boyz
>
> When a Mad Dok takes the field of battle, he is almost always accompanied by a group of fanatically loyal Ork Boyz who he has performed a number of procedures on. Dok’s Boyz are standard Ork Boyz with the addition of two Enhancements from the following Table. Roll twice on the table to see what upgrades each Boy gains. If the same result is rolled, the “Job’s a Bad ‘Un” instead! That Boy instead loses 1d5 wounds and 1d10 Toughness, and gains one Poor Quality Bionic Limb.
>
> _(The table of enhancements would follow here.)_
>
> ## Description
>
> To say that Ork physiology is resilient would be something of an understatement; missing limbs, gaping holes, and even smashed heads can all be repaired by the insane science of the Mad Dok. These masters of the saw and stitch have perfected the art of putting an Ork back together again after it returns from the battlefield. A Mad Dok is one of the Odd Boyz—Orks who embrace one of the paths of their society focused on something other than warfare (though even then, almost all Odd Boyz inventions and achievements are used solely for war). From the earliest days of sentience, the Dok spends its time experimenting on other greenskins. He usually begins his tinkering on Snotlings, as they are the easiest to capture, but he then quickly moves on to Grots and other Orks. As the Dok gains more and more notoriety, he soon finds himself with willing volunteers instead of having to seek out and capture subjects. When these “‘eksperimentz” are complete, an Ork considers itself to be vastly improved over its regular brethren. Many of Orks sport shiny metal skulls, cyborg bodies, integrated weapon arms, and other upgrades thanks to the Dok’s tinkering; those who did not fair so well on the operating table are often left mindless and drooling hulks. Most Kaptins tend to keep a personal Dok in their Nobz retinue to tend to their battle wounds. While patching up the Kaptin, this personal “physician” is often overcome with an inexplicable need to enhance his leader in addition to ministering to his wounds. Most Kaptins view their new additions with a sense of pride; if, that is, they survive to become conscious of these modifications.
>

## Sample C: a named character from an adventure

> # Lord General Castus Iacton
>
> _Imperial Guard. Named character from the adventure book The Emperor Protects (Deathwatch)._
>
> ## Profile
>
> | WS | BS | S | T | Ag | Int | Per | WP | Fel |
> |---|---|---|---|---|---|---|---|---|
> | 40 | 48 | 32 | 45 | 40 | 48 | 35 | 42 | 50 |
>
> **Movement:** 4/8/12/24
>
> **Wounds:** 17
>
> **Skills:** Awareness (Per), Carouse (T), Charm (Fel), Ciphers (Imperial Code) (Int), Command (Fel) +20, Common Lore (Imperium, Imperial Guard, War) (Int) +20, Deceive (Fel), Dodge (Ag) +10, Intimidate (S) +10, Literacy (Int), Scholastic Lore (Tactica Imperialis) +20; Scrutiny (Per), Speak Language (Low Gothic, High Gothic, (Int).
>
> **Talents:** [Air of Authority](../entities/talents/air-of-authority.md), [Basic Weapon Training](../entities/talents/basic-weapon-training.md) (Universal), [Good Reputation](../entities/talents/good-reputation.md) (Imperial Guard, Planetary Defence Forces), [Master Orator](../entities/talents/master-orator.md), [Melee Weapon Training](../entities/talents/melee-weapon-training.md) (Universal), [Peer](../entities/talents/peer.md) (Imperial Guard, Imperial Navy, Inquisition), [Pistol Weapon Training](../entities/talents/pistol-weapon-training.md) (Universal), [Swift Attack](../entities/talents/swift-attack.md).
>
> **Armour:** Carapace Armour (AP 6).
>
> | Weapon | Class | Range | RoF | Damage | Pen | Clip | Reload | Special |
> |---|---|---|---|---|---|---|---|---|
> | Lucius-Pattern Hellpistol | — | 35m | S/2/– | 1d10+4 E | 7 | 40 | 2 Full | — |
>
> **Gear:** Data-slate, Micro-bead vox, Numerous medals and honours.
>
> _Source: DW The Emperor Protects, p. 94_
>
> ## Role in the adventure
>
> See The Emperor Protects, p. 57.
>
