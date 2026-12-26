# Vehicles: layout and questions (2026-12-26)

Delete this file once answered. The books have about 180 vehicle profiles, roughly 150 different vehicles. No vehicle page is built yet.

## 1. Page layout

One page per vehicle in entities/vehicles/, with a section per game line, as for creatures. Two samples with the books' numbers.

---

### Sample A: Rhino (three game lines)

**At a glance**

| Game line | Type | Tactical speed | Cruising speed | Manoeuvrability | Structural integrity | Size | Armour (front / side / rear) |
|---|---|---|---|---|---|---|---|
| RT | Ground Vehicle | 15 m | 70 kph | +0 | 25 | Enormous | 24 / 24 / 20 |
| DW | Ground Vehicle | 15 m | 70 kph | +0 | 25 | Enormous | 31 / 31 / 20 |
| DH2 | Tracked | 15 m | 70 kph | +0 | 30 | Massive | 25 / 22 / 16 |

Below it, each game line has its own section like sample B.

---

### Sample B: Leman Russ Battle Tank (Only War section)

**Type:** Tracked Vehicle

| Tactical speed | Cruising speed | Manoeuvrability | Structural integrity | Size |
|---|---|---|---|---|
| 12 m | 35 kph | –10 | 55 | Massive |

| Facing | Front | Side | Rear |
|---|---|---|---|
| Armour | 40 | 32 | 20 |

**Vehicle traits:** Enclosed, Reinforced Armour, Rugged, Tracked Vehicle (each links to its rule)

**Crew:** 1 Commander (Turret), 1 Driver, 1 Gunner (Turret), 1 Loader/Gunner (Turret/Hull Weapon), 2 additional Gunners (Sponsons; if taken)

**Carrying capacity:** None

| Weapon | Mounting | Facing | Range | RoF | Damage | Pen | Clip | Reload | Special |
|---|---|---|---|---|---|---|---|---|---|
| Battle Cannon | Turret | — | 750m | S/–/– | 3d10+10 X | 8 | 12 | 3 Full | Blast [10], Concussive [3], Reliable |
| Heavy Bolter † | Hull | Front | 150m | –/–/6 | 1d10+8 X | 5 | 60 | Full | Tearing |
| Lascannon † | Hull | Front | 300m | S/–/– | 5d10+10 E | 10 | 30 | 2 Full | Proven [3] |
| Heavy Flamer † | Hull | Front | 30m | S/–/– | 1d10+5 E | 4 | 20 | 2 Full | Flame, Spray |

† Choose one.

**Options:** a second table of the same kind for the sponson and pintle weapons.

_Source: OW Core Rulebook, p. 216–217_

---

- **1a.** Is this layout right?
- **1b.** Deathwatch also prints Renown, and other lines Availability; Dark Heresy 2 adds Threat. My suggestion: one line each under Carrying capacity, only where printed.

## 2. Variants of one hull

The Leman Russ has at least seven named variants (Demolisher, Vanquisher, Exterminator, Executioner and so on), each with its own full profile. My suggestion: a page each, linked to one another. The alternative is one long Leman Russ page.

## 3. Rules for vehicles

The vehicle traits (Tracked Vehicle, Enclosed, Reinforced Armour and so on) need a home so the profiles can link to them. My suggestion: entities/vehicle-rules/, with one page for the traits and one for driving, vehicle combat and critical damage, each split by game line.

## 4. What counts as a vehicle

- Attack craft with a vehicle profile (Fury Interceptor, Starhawk Bomber, Thunderhawk): my suggestion is yes, in a group "Aircraft and attack craft".
- Starships have a different kind of profile: my suggestion is to leave them for a phase of their own.
- Living mounts with a vehicle profile (Glassteed): they stay on their creature page, with the vehicle profile added there, as you decided for daemon engines.
- The fan book The Fringe Is Yours has 16 vehicle profiles, among them Imperial Knights: my suggestion is to include them, marked as fan-made like the other fan material.
