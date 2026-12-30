"""build_navigator_pages.py -- Navigators and warp travel (Rogue Trader): entities/navigators/ with an index, and psychic-rules/astropathic-dedications.md.

From the Core Rulebook (chapter VII), Into the Storm and The Navis Primer. LAYOUT names every section of the books in the order of the pages; the build stops
if a section is missing or left over. Tables were read from the page images; on every page their characters have to be the same as those of the text that is
left out for them. --check writes nothing and prints the outline, what is left out, and paragraphs that look cut.
"""
import argparse
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

CR, IS, NP = BOOKS = ["rt-corerulebook", "rt-intothestorm", "rt-the-navis-primer"]
RANGES = {CR: [(175, 187)], IS: [(190, 193)], NP: [(12, 25), (27, 36), (39, 42), (89, 92)]}
# headings the text layer garbles or splits: (book, page, as extracted) -> title; None: the text goes on under the heading before
RENAME = {(CR, 184, "stage oNe: deteRmININg duRatIoN"): "Stage One: Determining Duration of Passage", (CR, 184, "of Passage"): None, (CR, 183, "eXamPle"): None, (CR, 187, "rp the Wa eril in"): "The Peril in the Warp",
          (CR, 180, "Navigator Powers"): "Powers of the Core Rulebook", (CR, 187, "WaRP tRaVel eNcouNteRs"): "Using the Encounter Table", (CR, 175, "Chapter VII: Navigators"): "Navigators",
          (CR, 175, "the PoWeR of NaVIgatoRs IN Rogue tRadeR"): "The Power of Navigators in Rogue Trader", (CR, 186, "foR the gm: dIffIcultY of Passage"): "For the GM: Difficulty of Passage",
          (IS, 190, "New Navigator"): "Powers of Into the Storm", (IS, 190, "Powers"): None, (IS, 191, "RE FRESH AND REVITALISE"): "Refresh and Revitalise", (IS, 192, "SCOURGE OF THE REDTIDE"): "Scourge of the Red Tide",
          (IS, 193, "STUPEFYTHE SOUL"): "Stupefy the Soul", (NP, 28, "GM’S VOYAGE CALCULATION"): "GM’s Voyage Calculation", (NP, 31, "3 STAGE : LOCATING THE ASTRONOMICAN"): "Stage 3: Locating the Astronomican",
          (NP, 31, "4 STAGE : STEERING THE VESSEL"): "Stage 4: Steering the Vessel", (NP, 35, "5 STAGE : LEAVING THE WARP"): "Stage 5: Leaving the Warp", (NP, 27, "Chapter II: Plying the Warp"): "Plying the Warp",
          (NP, 89, "Chapter IV: Mental Arsenal"): "Mental Arsenal", (NP, 89, "New Navigator Powers"): "Powers of The Navis Primer"}
# text a sidebar or a column break has put under another heading: (book, page, opening words, heading it belongs to)
MOVE = [(CR, 175, "genetic makeup", "The Navigator Gene"), (CR, 180, "and he may become victim", "Foreshadowing"), (CR, 185, "“open warp” to 12", "The Passage of Time in Real Space"), (CR, 186, "Two) and the general", "Stage Four: Steering the Vessel"),
        (IS, 192, "Note that the damage dealt", "Scourge of the Red Tide"),
        (NP, 17, "Chorda vessels at", "House Cassini"), (NP, 18, "requisite preparation", "House Cassini"), (NP, 19, "to seek more clues", "House Mercator"), (NP, 20, "What is known of House", "House Malaspina"),
        (NP, 21, "If the beliefs", "House Typhon"), (NP, 21, "them were brought", "House Typhon"), (NP, 22, "in the Navis Nobilite, and", "House Dakkar"), (NP, 24, "Most significantly", "Port Wander"),
        (NP, 24, "separate occasions", "The Pit of Voices"), (NP, 25, "care of aged", "Explorator Choir"), (NP, 36, "duty. Further", "The Desperate and the Damned")]
JOIN = ("It is through them that ships can cross", "Through little-understood methods")          # printed in one paragraph with the sentence before
SPLIT = [" Unless otherwise noted, using a Navigator Power", " Each of these stages and the tests"]      # printed as a new paragraph after a list
FIX = [("ROGUE TRADER", "Rogue Trader"), ("Rogue TRadeR", "Rogue Trader"), ("DARK HERESY", "Dark Heresy"), ("worst- case", "worst-case"), (" ,it", ", it"), (" ,a tangled", ", a tangled"), ("aChallenging", "a Challenging"), ("Combus tion", "Combustion"),
       ("co mrade", "comrade"), ("an other friendly", "another friendly"), ("Everywhere! :", "Everywhere!:"), ("Incursion :", "Incursion:"), ("(+ 0)", "(+0)"), ("(–30 )", "(–30)"), ("1d10+ 2", "1d10+2"), ("1d10 +8", "1d10+8"), ("encounter ,", "encounter,"),
       ("horriifically", "horrifically"), ("galaxyburning", "galaxy-burning"), ("skyblue", "sky-blue"), ("Arsenal..", "Arsenal.")]
PERIL = ["Of all the dangers a starship may face, warp intrusion is the one that curdles even a seasoned voidsman’s blood. For most aboard a starship, the Sea of Souls is a bizarre and terrible place. Nightmares and strange happenings are the low-berths’ lot "
         "when a ship dives beneath its surface. There are tales of monsters and leviathans of the deep that hunt the Immaterium’s currents, told between fearful voidsmen during dogswatch.",
         "The officers and senior bosuns of a ship know more of the truth as do any raised among the void born, but take care to keep it to themselves. They know the Sea of Souls is more than just a haunted region of ‘beyond’. They know that the warp watches them, "
         "knows them, and worse, hungers for them. Above all, they know that anyone aboard a ship could become a conduit for some warp-spawned horror that could destroy them all.",
         "Against the predations of the Immaterium, a star ship’s only defence is its Geller Field. This marvellous relic of the Dark Age of Technology generates a small bubble of reality around a starship the warp’s denizens cannot pierce. By this, a starship may "
         "sail protected through the perilous warp.",
         "Of course, no technology is infallible, and Geller Fields can fail. If the failure is momentary, the starship will find itself in the gravest danger. The smallest curdle of warp-stuff to sneak aboard can spawn a daemonic beast of terrible strength and "
         "ferocity or create nightmarish and ghostly phenomena that can wreck instruments and drive crewmen mad. If a warp entity that breaks through is weak, it may seek out an equally weak-minded soul to possess. If it is stronger, it may manifest unaided as a "
         "daemon and wreak havoc or forcibly twist and mutate victims to its nightmarish whims. In either case, the ship’s compliment must respond quickly lest they lose all. Low-decks crew seal themselves in compartments behind barricaded bulkhead doors whilst "
         "ratings, armsmen, and officers rally at the armoury. Then with shot-cannon, saber, and boarding flamer, teams of armsmen scour the vessel from prow to stern of daemonic taint. If they prove triumphant, the starship may survive to return to real space, if "
         "not it is likely to be lost.",
         "If a Geller Field’s failure is permanent, however, it is very likely that the starship cannot survive."]          # read from the page image; letters out of order in the text layer
R1 = "(including modifications from Table 2–1: Route Stability and Risks)"
R2 = "(including changes from Table 2–1: Route Stability and Risks)"
GM = "GM’s Calculation of Duration"
UNSURE = "The Navigator is unsure of the clarity of the Astronomican for this route."
STEP = "the duration set by the GM in Step 1"
# (book, number) -> (page, title, head, rows, section it stands in). A row with one long cell: its opening words; the text comes from the text layer
TABLES = {
    (CR, "7-1"): (183, "Navigator Mutations", ["Roll 1d100†", "Mutation"], [("01-15", "Strangely Jointed Limbs:"), ("16-30", "Elongated Form:"), ("31-45", "Pale and Hairless Flesh:"), ("46-55", "Eyes as Dark as the Void:"), ("56-60", "Withered Form:"),
                  ("61-65", "Bloated Form:"), ("66-70", "Membranous Growths:"), ("71-75", "Inhuman Visage:"), ("76-80", "Fingers like Talons:"), ("81-85", "Teeth as Sharp as Needles:"), ("86-90", "Disturbing Grace:"), ("91-95", "Strange Vitality:"),
                  ("96-00", "Unnatural Presence:")], "Testing for Resisting Mutation"),
    (CR, "7-2"): (185, "Example Durations of Passage", ["Passage Within the Warp", "Example Voyage"], [("1 day", "Short passage between two close systems by a well-travelled stable warp route."),
                  ("5-10 days", "A journey between systems in the same sub-sector using accurate navigational information."), ("30-60 days", "A journey across the body of a full Imperial sector (such as Calixis) using accurate information and known warp routes."),
                  ("100+ Days", "A perilous journey across a Segmentum at best speed avoiding only the worst known hazards."), ("Several Years", "An odyssey across the galaxy.")], "Stage One: Determining Duration of Passage"),
    (CR, "7-3"): (185, "Navigation Chart", ["Degrees of Success/Failure", "Result"], [("3+ Degrees of Success", f"Destination reached in a quarter of {STEP}"), ("2 Degrees of Success", f"Destination reached in half of {STEP}"),
                  ("1 Degree of Success", f"Destination reached in three quarters of {STEP}"), ("Success", f"Destination reached in {STEP}"), ("Failure", f"Destination reached in twice {STEP}"), ("1 Degrees of Failure", f"Destination reached in three times {STEP}"),
                  ("2+ Degrees of Failure", f"Destination reached in four times {STEP}")], "Stage Four: Steering the Vessel"),
    (CR, "7-4"): (187, "Warp Travel Encounters", ["Roll", "Event"], [("01-03", "Reality Erosion:"), ("04-09", "Plague of Madness:"), ("10-18", "Incursion:"), ("19-26", "Lost Time:"), ("27-33", "Ghost Ships:"), ("34-39", "Shoals and Reefs:"), ("40-48", "Visitations:"),
                  ("49-53", "Gellar Field Fluctuations:"), ("54-67", "Warp Storm:"), ("68-75", "Whispers and Dreams:"), ("76-100", "All’s Well:")], "Encounters in the Warp"),
    (NP, "1-1"): (15, "Debts and Betrayals", ["1d10 Roll", "Effect"], [("1–2", "House Visscher has betrayed"), ("3–9", "House Visscher long ago"), ("10", "House Visscher recently performed")], "Creating a House Visscher Navigator"),
    (NP, "2-1"): (28, "Route Stability and Risks", ["1d10 Roll", "Effect"], [("1–3", "Stable Route: The Navigator gains a +10 bonus on any Tests to chart this route for future use (see page 34)."), ("4–5", f"Indirect Path: Double the {GM}."),
                  ("6", f"Haunted Passage: Double the {GM} and add +10 to any rolls made on Table 2–5: Warp Travel Hallucinations (see page 31)."),
                  ("7", f"Surly Route: Double the {GM} and the Navigator suffers a –10 penalty on his Psyniscience Test in Divining the Auguries (see page 28)."), ("8", f"Untraceable Trail: Double the {GM} and the route cannot be charted (see page 34)."),
                  ("9", f"Lightless Path: Double the {GM} and the Astronomican is obscured for the trip."), ("10", f"Byzantine Route: Triple the {GM}.")], "Stability"),
    (NP, "2-2"): (28, "GM’s Calculation of Duration", ["1d10 Roll", "GM’s Calculation of Journey Duration"], [("1–2", "1d5 days"), ("3–4", "1d5+5 days"), ("5–6", "2d10+10 days"), ("7–8", "3d10+50 days"), ("9", "4d10+150 days"), ("10", "5d10+250 days")],
                  "GM’s Voyage Calculation"),
    (NP, "2-3"): (29, "Navigator’s Estimate of Duration", ["1d5 Roll", "Navigator’s Duration Estimate", "Navigator’s Portent of Astronomican"], [("1", f"1 x {GM} {R1}", UNSURE), ("2", f"1/2 x {GM} {R1}", UNSURE), ("3", f"2 x {GM} {R1}", UNSURE),
                  ("4", f"3 x {GM} {R1}", "The Navigator believes the Astronomican is obscured for this route."), ("5", f"3 x {GM} {R1}", "The Navigator believes that the Astronomican is clear for this route.")], "Stage 1: Divining the Auguries"),
    (NP, "2-4"): (31, "Voyage Duration", ["Result of Test", "Actual Duration of Passage"], [("3+ Degrees of Success", f"1/4 x {GM} {R2}"), ("2 Degrees of Success", f"1/2 x {GM} {R2}"), ("1 Degree of Success", f"3/4 x {GM} {R2}"), ("Success", f"{GM} {R2}"),
                  ("Failure", f"2 x {GM} {R2}"), ("1 Degree of Failure", f"3 x {GM} {R2}"), ("2+ Degree of Failure", f"4 x {GM} {R2}")], "Navigation"),
    (NP, "2-5"): (32, "Warp Travel Hallucinations", ["Roll", "Result"], [("01–40", "Phobia:"), ("41–70", "Malignancy:"), ("71–90", "The Horror! The Horror!:"), ("91–110", "The Flesh is Weak:"), ("111–130", "Mutants, Mutants Everywhere!:"), ("131–150", "Dreams of Corruption:"),
                  ("151–170", "Doom and Despair:"), ("171+", "Infernal Delusion:")], "Effects of Translation"),
    (NP, "2-6"): (32, "Warp Travel Encounters", ["1d100", "Encounter Type"], [("01–20", "All’s Well (No Encounter):"), ("21–30", "Delusion Mirage (Psychic Encounter):"), ("31–40", "Psychic Predators (Psychic Encounter):"), ("41–50", "Stasis (Physical Encounter):"),
                  ("51–60", "Spontaneous Inhuman Combustion:"), ("61–70", "Warp Storm (Physical Encounter):"), ("71–80", "Ætheric Reef (Physical Encounter):"), ("81–90", "Warp Rift (Physical Encounter):"), ("90–100", "Temporal Hole (Physical Encounter):")],
                  "Hazards of Warp Travel"),
    (NP, "2-7"): (33, "Trials of the Soul", ["1d100 Roll", "Trial"], [("01–25", "Temptation"), ("26–50", "Contest of Strength"), ("51–75", "Trial of Endurance"), ("76–100", "Conundrum")], "Avoiding Psychic Encounters"),
    (NP, "2-8"): (34, "Warp Incursions", ["1d100 Roll", "Incursion"], [("01–20", "Swarming Malice:"), ("21–40", "Possession:"), ("41–60", "Plague of Madness:"), ("61–80", "Daemonic Incursion:"), ("81–90", "Warp Sickness:"), ("91–100", "Warp Monster:")],
                  "Warp Travel Encounters"),
    (NP, "2-9"): (35, "Inaccurate Re-Entry", ["Roll", "Final Point of Arrival"], [("01–25", "1d5 days of realspace travel from destination."), ("26–50", "1d10 days of realspace travel from destination."),
                  ("51–75", "Nearest significant location neighbouring the destination."), ("76–100", "Randomly determined location within the same region."), ("101–120", "Randomly determined location in a randomly determined neighbouring region."),
                  ("121–140", "Randomly determined location in a randomly determined region in the same sector and 1d5 years before or after it originally departed."),
                  ("141+", "The vessel is lost to the Warp! The easiest option is for the GM to state that it is never seen again. However, if he is feeling up to the task, he can say that it re-appears in a completely different part of the galaxy, perhaps several "
                           "hundred or even thousand years in the past or future—although this could severely derail his campaign!")], "Accuracy of Re-Entry"),
    (NP, "2-10"): (39, "Winterscale’s Realm Routes", ["Starting Location:", "To Footfall", "To Burnscour", "To The Egarian Dominion", "To Jerazol"], [("Footfall", "–", "3 days", "9 days", "30 days"), ("Burnscour", "6 days", "–", "6 days", "10 days"),
                   ("The Egarian Dominion", "10 days", "8 days", "–", "7 days"), ("Jerazol", "30 days", "1 day", "9 days", "–")], "Navigating Winterscale’s Realm"),
    (NP, "2-11"): (40, "Foundling Worlds Routes", ["Starting Location", "To Footfall", "To Grace", "To Rain", "To Iniquity", "To Damaris"], [("Footfall", "—", "90 days", "60 days", "90 days", "150 days"), ("Grace", "60 days", "—", "8 days", "4 days", "40 days"),
                   ("Rain", "120 days", "5 days", "—", "50 days", "75 days"), ("Iniquity", "90 days", "40 days", "2 days", "—", "60 days"), ("Damaris", "200 days", "25 days", "No Route", "3 days", "—")], "Navigating the Foundling Worlds"),
    (NP, "2-12"): (40, "Accursed Demesne Routes", ["Starting Location", "To Footfall", "To Lathimon’s Death", "To Dolorium", "To Processional of the Damned"], [("Footfall", "–", "10 days", "6 days", "8 days"), ("Lathimon’s Death", "150 days", "–", "9 days", "10 days"),
                   ("Dolorium", "90 days", "60 days", "–", "10 days"), ("Processional of the Damned", "10 days", "7 days", "50 days", "–")], "Navigating the Accursed Demesne"),
    (NP, "2-13"): (41, "Heathen Stars Routes", ["Starting Location", "To Jerazol", "To Agusia", "To Naduesh", "To Zayth", "To Raakta", "To Vaporius"], [("Jerazol", "–", "No Route", "120 days", "120 days", "No Route", "No Route"),
                   ("Agusia", "No Route", "–", "10 days", "5 days", "6 days", "10 days"), ("Naduesh", "90 days", "4 days", "–", "2 days", "2 days", "30 days"), ("Zayth", "60 days", "6 days", "40 days", "–", "50 days", "20 days"),
                   ("Raakta", "No Route", "4 days", "2 days", "3 days", "–", "10 days"), ("Vaporius", "No Route", "8 days", "3 days", "3 days", "20 days", "–")], "Navigating the Heathen Stars"),
    (NP, "2-14"): (41, "Unbeholden Reaches Routes", ["Starting Location", "To Dolorium", "To Concanid", "To Illisk", "To Orn"], [("Dolorium", "–", "50 days", "90 days", "30 days"), ("Concanid", "40 days", "–", "240 days", "10 days"),
                   ("Illisk", "120 days", "60 days", "–", "240 days"), ("Orn", "50 days", "7 days", "18 days", "–")], "Navigating the Unbeholden Reaches"),
}
DAGGER = "† Should a Navigator gain the same mutation twice, re-roll the result."
FLOWING = {(CR, "7-1"), (CR, "7-4"), (NP, "1-1"), (NP, "2-5"), (NP, "2-6"), (NP, "2-8")}                  # the text of these comes from the text layer
HOUSES = ["Visscher", "Ortellius", "Cassini", "Brabazon", "Mercator", "Malaspina", "Typhon", "Dakkar"]
CORE = ["A Cloud in the Warp", "Foreshadowing", "Gaze into the Abyss", "Held in My Gaze", "The Course Untravelled", "The Lidless Stare", "Tides of Time and Space", "Tracks in the Stars", "Void Watcher"]
STORM = ["Corrupting the Flesh", "Disrupting the Empyrean", "Immolate the Soul", "Obliterating the Immaterial Wake", "Refresh and Revitalise", "Scourge of the Red Tide", "Stripping the Husk", "Stacking the Deck", "Stupefy the Soul"]
PRIMER = ["Aether Doldrums", "Baleful Watcher", "Ebb and Flow", "Evil Eye", "Eye of Oblivion", "Inward View", "Pass Unscathed", "Seek the Path", "Vision of Hell", "Warp Vigil"]
BELOW = {"The Lidless Stare": [(4, CR, "Avoiding a Navigator’s Gaze")], "Corrupting the Flesh": [(4, IS, "Chaos and the Common Citizen, Revisited")]}
powers = lambda book, first, names: [(2, book, first), *(y for n in names for y in [(3, book, n), *BELOW.get(n, [])])]      # noqa: E731
# (folder, page) -> (title, contents for the index, [(level, book, section)])
LAYOUT = {
    ("navigators", "navigator-overview"): ("Navigators: Overview", "the gene, the Warp Eye, the Great Houses, gaining and using powers", [
        (2, CR, "Navigators"), (2, CR, "The Navigator Gene"), (2, CR, "The Power of Navigators in Rogue Trader"), (2, CR, "The Warp Eye"), (2, CR, "The Great Houses"), (2, CR, "Gaining Navigator Powers"), (3, CR, "Initial Powers"),
        (3, CR, "Using Navigator Powers"), (3, CR, "Are Navigators Psykers?")]),
    ("navigators", "navigator-powers"): ("Navigator Powers", "28 powers with their Novice, Adept and Master levels", powers(CR, "Powers of the Core Rulebook", CORE) + powers(IS, "Powers of Into the Storm", STORM) + powers(NP, "Powers of The Navis Primer", PRIMER)),
    ("navigators", "navigator-mutations"): ("Navigator Mutations", "when a Navigator tests for mutation, the table of mutations", [(2, CR, "Navigator Mutations"), (2, CR, "Gaining Navigator Mutations"), (2, CR, "Testing for Resisting Mutation")]),
    ("navigators", "navigator-houses"): ("Navigator Houses", "the four lineages; eight Houses of the Koronus Expanse with their character options; trade wars", [
        (2, CR, "Choosing Your Lineage"), *((3, CR, f"{x} Houses") for x in ("Nomadic", "Magisterial", "Shrouded", "Renegade")), (2, NP, "Navigator Houses of the Expanse"), (3, NP, "Resources of the Navis Nobilite"), (3, NP, "Navis Nobilite of the Calixis Sector"),
        (3, NP, "The Curse of House Nostromo"), (3, NP, "Into the Expanse"), *(y for h in HOUSES for y in ((2, NP, f"House {h}"), (3, NP, f"Creating a House {h} Navigator"))), (2, NP, "Trade Wars")]),
    ("navigators", "warp-navigation"): ("Warp Navigation (Core Rulebook)", "the five stages of a voyage, durations, the Astronomican, encounters", [
        (2, CR, "Navigating the Warp"), (2, CR, "The Fundamentals of Warp Navigation"), (3, CR, "Stage One: Determining Duration of Passage"), (4, CR, "The Navigator’s Estimate"), (4, CR, "Going Into the Unknown"), (4, CR, "The Passage of Time in Real Space"),
        (3, CR, "Stage Two: Location of the Astronomican"), (4, CR, "The Astronomican"), (3, CR, "Stage Three: Charting the Course"), (3, CR, "Stage Four: Steering the Vessel"), (4, CR, "For the GM: Difficulty of Passage"), (4, CR, "Off Course"),
        (4, CR, "Encounters in the Warp"), (4, CR, "Using the Encounter Table"), (3, CR, "Stage Five: Leaving the Warp"), (2, CR, "The Peril in the Warp"), (3, CR, "Gellar Field Failures in Game")]),
    ("navigators", "plying-the-warp"): ("Plying the Warp (The Navis Primer)", "the detailed rules for warp travel: charts, route stability, auguries, omens, hallucinations, incursions, re-entry, travel without a Navigator", [
        (2, NP, "Plying the Warp"), (3, NP, "Into the Æther"), (2, NP, "Stages of Warp Travel"), (3, NP, "Navigation Charts"), (2, NP, "GM’s Voyage Calculation"), (3, NP, "Stability"), (3, NP, "Damage"), (2, NP, "Stage 1: Divining the Auguries"),
        (3, NP, "Rite of Appeasement"), (3, NP, "Navigator Clan Rituals"), (2, NP, "Stage 2: Translation"), (3, NP, "Warding Ill-Tidings"), (3, NP, "Omens"), (3, NP, "Translating Into a Warp Storm"), (3, NP, "The Navigator’s Solitude"), (3, NP, "The Navigation Station"),
        (3, NP, "Effects of Translation"), (2, NP, "Stage 3: Locating the Astronomican"), (2, NP, "Stage 4: Steering the Vessel"), (3, NP, "Navigation"), (3, NP, "Hazards of Warp Travel"), (3, NP, "Warp Travel Encounters"), (3, NP, "Detecting Encounters"),
        (3, NP, "Avoiding Physical Encounters"), (3, NP, "Avoiding Psychic Encounters"), (4, NP, "Temptation"), (4, NP, "Contest of Strength"), (4, NP, "Trial of Endurance"), (4, NP, "Conundrum"), (2, NP, "Stage 5: Leaving the Warp"),
        (3, NP, "Accuracy of Re-Entry"), (4, NP, "On Target"), (4, NP, "Slightly Off-Course"), (4, NP, "Severely Off-Course"), (3, NP, "Rituals Upon Re-Entry"), (3, NP, "Charting the Route"), (2, NP, "The Desperate and the Damned"),
        (3, NP, "Plying the Warp Without a Navigator")]),
    ("navigators", "warp-routes"): ("Warp Routes of the Koronus Expanse", "stability, charts and travel times by region", [(2, NP, "Warp Routes Through the Koronus Expanse"), *((2, NP, f"Navigating {x}") for x in (
        "the Koronus Passage", "Winterscale’s Realm", "the Foundling Worlds", "the Accursed Demesne", "the Heathen Stars", "the Unbeholden Reaches", "the Rifts of Hecaton"))]),
    ("navigators", "duels-and-shipboard-actions"): ("Navigator and Astropath Shipboard Actions", "duels between Houses; actions of Navigators and Astropaths in starship combat; Navigators in shifts", [
        (2, NP, "Navigator Duels"), (3, NP, "Playing a Duel"), (2, NP, "New Navigator Shipboard Actions"), (3, NP, "Emergency Jump"), (3, NP, "Scanning the Aether"), (3, NP, "Warp Interference"), (2, IS, "Shipboard Navigators")]),
    ("psychic-rules", "astropathic-dedications"): ("Astropathic Dedications", "", [
        (2, NP, "Choirs of the Astropaths"), (2, NP, "Using Astropathic Dedications"), (2, NP, "Port Wander"), (3, NP, "Port Wander Choir Package"), (2, NP, "The Pit of Voices"), (3, NP, "Pit of Voices Choir Package"), (2, NP, "Explorator Choir"),
        (3, NP, "Explorator Choir Package"), (2, NP, "Colony Choir"), (3, NP, "Colony Choir Package"), (2, NP, "Astropathic Relay"), (3, NP, "Astropathic Relay Package")]),
}
DROP = {(NP, "Mental Arsenal")}                                # one sentence that introduces the chapter
NOTES = {"Vision of Hell": "The Master level names “Table 5–5: Warp Travel Hallucinations”; that table is Table 2–5 of The Navis Primer. Table 5–5 is Hallucinogen Effects in the Core Rulebook.",
         "Plying the Warp": "These rules are a second, more detailed system for a voyage. The shorter one is [Warp Navigation (Core Rulebook)](warp-navigation.md).",
         "Navigating the Warp": "The Navis Primer has a second, more detailed system: [Plying the Warp](plying-the-warp.md)."}
WORD = r"(?:\(Im\))?[A-Za-z(][\w’'-]*"
LABEL = re.compile(rf"(?:^|(?<=[.!?”):]) )(?=(?:\(Im\)pure|[A-Z][\w’'-]*)(?: (?:of|the|and|in|or|to|from|for|a|on|with|by|[A-Z][\w’'-]*)){{0,5}}: ?(?:[A-Z(“]|5 days|visible))")
# a phrase links to its rules at its first mention on a page: phrase -> page, section
PHRASES = {"Lidless Stare": ("navigator-powers", "The Lidless Stare"), "Gaze into the Abyss": ("navigator-powers", "Gaze into the Abyss"), "Tracks in the Stars": ("navigator-powers", "Tracks in the Stars"), "Shrouded Houses": ("navigator-houses", "Shrouded Houses"),
           "Magisterial Houses": ("navigator-houses", "Magisterial Houses"), "Nomadic Houses": ("navigator-houses", "Nomadic Houses"), "Renegade Houses": ("navigator-houses", "Renegade Houses"), "Divining the Auguries": ("plying-the-warp", "Stage 1: Divining the Auguries"),
           "Navigator Mutations": ("navigator-mutations", "")}
MESSAGES = {"2–16", "2–17", "2–19"}                            # tables on psychic-rules/astropathic-messages.md


def fixed(x):
    for a, b in FIX:
        x = x.replace(a, b)
    return re.sub(r"(?<=\w) \.(?= |$)", ".", re.sub(r"(?<=\d) \)", ")", x))


def flowing(rows, layer, key):
    """The rows of a table with long texts: the roll numbers stand anywhere in the text layer and are taken out."""
    for roll, _ in rows:
        n = 0
        if roll == "10":                                     # Debts and Betrayals: "10" also stands in "+10"
            layer, n = re.subn(r"(?:^| )10$", "", layer)
        else:
            layer, n = re.subn(rf"(?<!\S){re.escape(roll)}(?!\S)", "", layer)
        if n != 1:
            raise SystemExit(f"{key}: roll {roll} found {n} times")
    layer = fixed(" ".join(layer.split()))
    at = [layer.find(s) for _, s in rows]
    if -1 in at or at != sorted(at) or layer[:at[0]].strip():
        raise SystemExit(f"{key}: {at} {[s for n, (_, s) in zip(at, rows) if n < 0]} {layer[:80]!r}")
    return [(r, layer[a:b].strip()) for (r, _), a, b in zip(rows, at, at[1:] + [len(layer)])]


def tables(raw):
    """Cells of all tables, and the paragraphs of the text layer that they replace. Page by page the characters have to agree."""
    out, gone = {}, set()
    count = lambda xs: Counter(re.findall(r"\w", " ".join(xs).lower().replace("_", "")))      # noqa: E731
    for book, page in dict.fromkeys((b, t[0]) for (b, _), t in TABLES.items()):
        mine = {k: t for k, t in TABLES.items() if k[0] == book and t[0] == page}
        left = [(i, x) for i, (p, x) in enumerate(raw[book]) if p == page]
        cut = {}
        for k, (_, title, head, rows, _) in mine.items():
            caption = next(i for i, x in left if sq(x) == sq(f"Table {k[1]}: {title}"))
            gone.add((book, caption))
        cap = sorted(i for b, i in gone if b == book and raw[book][i][0] == page)
        for k, (_, title, head, rows, _) in mine.items():
            if k in FLOWING:
                a = next(i for i in cap if sq(raw[book][i][1]) == sq(f"Table {k[1]}: {title}"))
                b = min([i for i in cap if i > a] + [i for i, x in left if i > a and (x.startswith(("#", "The culmination of the encounter")))] + [left[-1][0] + 1])
                body = list(range(a + 1, b))
                h = [i for i in body if sq(raw[book][i][1]) in (sq(" ".join(head)), sq("Roll 1d100 Mutation"))]
                foot = [i for i in body if sq(raw[book][i][1]) == sq(DAGGER)]
                out[k] = flowing(rows, " ".join(raw[book][i][1] for i in body if i not in h + foot), k)
                cut[k] = body
            else:
                out[k] = rows
                words = set(re.findall(r"\w+", " ".join([*head, *(c for r in rows for c in r)]).lower()))
                cut[k] = [i for i, x in left if i > cap[0] and i not in cap and not x.startswith("#") and (w := re.findall(r"\w+", x.lower())) and sum(y in words for y in w) >= 0.97 * len(w)]
        used = {i for xs in cut.values() for i in xs}
        a, b = count(fixed(raw[book][i][1]) for i in used), count([c for k, t in mine.items() for r in [t[2], *out[k]] for c in r] + ([DAGGER] if (CR, "7-1") in mine else []))
        if a != b:
            raise SystemExit(f"{book} p. {page}: tables and text layer differ: only in the text layer {dict(a - b)}, only in the tables {dict(b - a)}\n" + "\n".join(raw[book][i][1][:150] for i in sorted(used)))
        gone |= {(book, i) for i in used}
    return out, gone


def sections(raw, gone):
    """(book, squeezed title) -> [page, title, [(page, paragraph)]]"""
    out, left = {}, []
    for book, spans in RANGES.items():
        for a, z in spans:
            now = None
            for i, (p, x) in enumerate(raw[book]):
                if not a <= p <= z or (book, i) in gone:
                    continue
                if x.startswith("#"):
                    h = x.lstrip("# ")
                    title = RENAME.get((book, p, h), name_of(h))
                    if title:
                        if (book, sq(title)) in out:
                            raise SystemExit(f"{book} p. {p}: second section {title!r}")
                        now = out[book, sq(title)] = [p, title, []]
                elif QUOTE.fullmatch(x) or x.startswith("‘They hide a darkness") or re.match(r"[–—] ?[A-Z]", x) and len(x) < 140 or x == "by the Ordo Calixis in M40.":
                    left.append((book, p, x))
                else:
                    now[2].append((p, x))
    for book, p, start, to in MOVE:
        hits = [(s, y) for (b, _), s in out.items() if b == book for y in s[2] if y[0] == p and y[1].startswith(start)]
        if len(hits) != 1:
            raise SystemExit(f"{book} p. {p}: {start!r} found {len(hits)} times")
        hits[0][0][2].remove(hits[0][1])
        out[book, sq(to)][2].append(hits[0][1])
    layer = out[CR, sq("The Peril in the Warp")]
    count = lambda s: Counter(re.findall(r"[a-z]", s.lower()))                               # noqa: E731
    a, b = count(" ".join(PERIL)), count(" ".join(x for _, x in layer[2]))
    if sum(((a - b) + (b - a)).values()) > 12:
        raise SystemExit(f"The Peril in the Warp: only on the page {a - b}, only in the text layer {b - a}")
    layer[2] = [(187, x) for x in PERIL]
    return out, left


def listed(x):
    a, *bs = re.split(r"\s*•\s*", x)
    if not bs:
        return [x]
    rest = []
    for s in SPLIT:
        if s in bs[-1]:
            bs[-1], tail = bs[-1].split(s, 1)
            rest = [s.strip() + tail]
    return ([a] if a else []) + ["\n".join("- " + re.sub(r"^(Stage \d: [^:.]+)[:.] (?=[A-Z])", r"**\1:** ", y) for y in bs)] + rest


def prose(xs, title):
    joined = []
    for x in xs:
        if joined and x.startswith(JOIN):
            joined[-1] += " " + x
        else:
            joined.append(x)
    out = []
    for x in mended(joined):
        x = fixed(x)
        if x.startswith("Having gained a new power, Astrianna"):
            x = "**Example:** " + x
        for y in listed(x):
            out += [y] if y.startswith("- ") else [re.sub(r"^([^:]{3,60}): ?", r"**\1:** ", z) if LABEL.match(z) else z for z in LABEL.split(y) if z]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    raw = {b: paragraphs(args.raw_dir, meta[b]) for b in BOOKS}
    cells, gone = tables(raw)
    parts, left = sections(raw, gone)
    label = {b: source_label({"slug": b, "line": "rt"}, meta) for b in BOOKS}
    today, pages, used, odd, where, placed = datetime.date.today().isoformat(), {}, set(), [], {}, set()
    span = lambda ps: f"{min(ps)}" if len(set(ps)) == 1 else f"{min(ps)}–{max(ps)}"          # noqa: E731

    def front(title, slug, kind, folder, src):
        return ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [rt]",
                f"tags: [{'rules, ' if folder == 'navigators' else ''}{folder}{', index' if kind == 'index' else ''}, line-rt]", "sources:", *src, "---", "", f"# {title}", ""]

    for (folder, slug), (title, _, layout) in LAYOUT.items():
        body, seen, run = [], [], []
        for n, (level, book, name) in enumerate(layout):
            if (book, sq(name)) not in parts:
                raise SystemExit(f"{slug}: no section {name!r}; there are {[s[1] for (b, k), s in parts.items() if b == book and k[:4] == sq(name)[:4]]}")
            p0, printed, xs = parts[book, sq(name)]
            used.add((book, sq(name)))
            keep = prose([x for _, x in xs], name)
            odd += [(slug, p0, name, x) for x in keep if x[0].islower() or not re.search(r"[.!?:”)]$", x)]
            body += [f"{'#' * level} {name}", ""] + [y for x in keep for y in (x, "")]
            run += [p0, *(p for p, _ in xs)]
            for (b, num), (p, caption, head, _, at) in TABLES.items():
                if b == book and sq(at) == sq(name):
                    placed.add((b, num))
                    where[b, num.replace("-", "–")] = (folder, slug, slugify(name))
                    rows = [[re.sub(r"^([^.]{3,50}?!?):(?= )", r"**\1:**", c) if n else c for n, c in enumerate(r)] for r in cells[b, num]]
                    body += [f"**Table {num.replace('-', '–')}: {caption}**", "", *md(head, rows), ""] + ([DAGGER, ""] if num == "7-1" else [])
                    run.append(p)
            if name in NOTES:
                body += [f"**Note:** {NOTES[name]}", ""]
            after = layout[n + 1] if n + 1 < len(layout) else None
            if not after or after[1] != book or slug == "navigator-powers" and after[0] < 4:
                body += [f"_Source: {label[book]}, p. {span(run)}_", ""]
                seen += [(book, p) for p in run]
                run = []
        if slug == "navigator-powers":
            rows = [[f"[{n}](#{heading_anchor(n)})", label[b], str(parts[b, sq(n)][0])] for b, ns in ((CR, CORE), (IS, STORM), (NP, PRIMER)) for n in ns]
            body = md(["Power", "Source", "Page"], sorted(rows)) + [""] + body
        if slug == "navigator-houses":
            rows = []
            for h in HOUSES:
                text = " ".join(x for _, x in parts[NP, sq(f"Creating a House {h} Navigator")][2])
                kind = re.search(r"using the rules for (\w+) Houses", text)[1]
                rows.append([f"[House {h}](#{heading_anchor('House ' + h)})", f"[{kind}](#{kind.lower()}-houses)"])
            body = ["The character options of a House of the Koronus Expanse come on top of the rules for its lineage:", "", *md(["House", "Lineage"], rows), ""] + body
        if slug == "astropathic-dedications":
            body = ["Options for an [Astropath](../careers/astropath-transcendent-rt.md) at character creation, one at most.", ""] + body
        src = [f'  - "rt/{b} p{p}"' for b, p in sorted(set(seen), key=lambda s: (BOOKS.index(s[0]), s[1]))]
        pages[folder, slug] = [*front(title, slug, "rules" if folder == "navigators" else "psychic-rules", folder, src), *body]
    rest = set(parts) - used - {(b, sq(h)) for b, h in DROP}
    if rest or placed != set(TABLES):
        raise SystemExit(f"not placed: {[parts[k][1] for k in rest]} {set(TABLES) - placed}")

    for (folder, slug), ls in pages.items():
        path = lambda f, s, at: ("" if (f, s) == (folder, slug) else f"{s}.md" if f == folder else f"../{f}/{s}.md") + (f"#{at}" if at else "")        # noqa: B023,E731

        def table(m):
            if m[1] in MESSAGES:
                return f"[Table {m[1]}](../psychic-rules/astropathic-messages.md)" if folder != "psychic-rules" else f"[Table {m[1]}](astropathic-messages.md)"        # noqa: B023
            to = where.get((CR if m[1][0] == "7" else NP, m[1].replace("-", "–")))
            return f"[{m[0]}]({path(*to)})" if to else m[0]                                 # noqa: B023
        done = set()
        for n, x in enumerate(ls):
            if n < ls.index("---", 1) or x.startswith(("#", "**Table", "_Source", "**Note")) or not x:
                continue
            x = re.sub(r"\bTable ([1278][–-]\d+)\b", table, x)
            for phrase, (s, at) in PHRASES.items():
                if phrase not in done and not x.startswith("|") and s != slug and (m := re.search(rf"(?<![\[\w]){phrase}(?![^\[]*\]\()", x)):
                    x = f"{x[:m.start()]}[{phrase}]({path('navigators', s, slugify(at) if at else '')}){x[m.end():]}"
                    done.add(phrase)
            ls[n] = x
    rows = [[f"[{t}]({s}.md)", c] for (f, s), (t, c, _) in LAYOUT.items() if f == "navigators"]
    pages["navigators", "navigators"] = [*front("Navigators and Warp Travel", "navigators", "index", "navigators", [f'  - "rt/{b}"' for b in BOOKS]), *md(["Page", "Contents"], rows), "",
                                         "See also: the career [Navigator (RT)](../careers/navigator-rt.md), the talents [Navigator](../talents/navigator.md) and [Navigator Power](../talents/navigator-power.md)."]
    if args.check:
        for (_, s), ls in pages.items():
            print(f"\n## {s} {len(chr(10).join(ls))} | " + " | ".join(x for x in ls if x.startswith("#")))
        print("\nLOOKS CUT", *(f"{s[:14]} p{q} [{h[:26]}] {x[:80]} … {x[-70:]}" for s, q, h, x in odd), sep="\n")
        print("\nLEFT OUT", *(f"{b} p{q} {x[:130]}" for b, q, x in left), sep="\n")
    else:
        for (f, s), ls in pages.items():
            write_page(args.out / f / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
    print(f"{len(pages) - 2} pages on Navigators and warp travel, an index, and the Astropathic Dedications")
    return 0


if __name__ == "__main__":
    sys.exit(main())
