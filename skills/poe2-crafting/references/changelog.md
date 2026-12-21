# Knowledge changelog

One entry per knowledge refresh: date, game version it was verified against, what changed in the
reference files, and what could not be verified. Newest first.

## 2026-12-13 - initial build, verified against 1.0.0 (Hotfix 8)
- Built from: official 1.0.0 patch notes (pathofexile2.com/community/post/683), poe2db.tw (Crafting,
  Currency, Omen, Essence, Desecrated Modifiers, Catalysts, Runes, Conquerors of Wraeclast, per-class
  modifier pools, item pages), poe2wiki.net (Corrupted, Desecrated modifier, Sanctified, Hinekora's
  Lock, Modifier, Crafting, Recombinator, Forgemark), Fextralife Crafting page, Craft of Exile (classic
  and beta), and nine third-party 1.0 guides listed in `sources.md`.
- Not reachable: reddit.com (blocked for the browser tools), mobalytics.gg, dving.net,
  switchbladegaming.com. Community tips therefore come from wikis, guide sites and search snippets.
- Open questions recorded in `patch-notes.md` ("Unresolved in the sources").

## 2026-12-14 - 1.0.0 Hotfix 9 checked
No crafting-relevant changes (Tornado/Blazing Vortex returning projectiles, Fragmentation Rounds freeze explosions, crash fixes). State marked.

## 2026-12-15 - 1.0.0b, Hotfix, Hotfix 2, Hotfix 3 checked
No crafting-rule changes (read on poe2k, not the official threads). Item-related only: Crimson Amulets
from the Forged in Blood quest now drop above normal rarity; Prism of Belief can roll 1.0 skills;
Mutable Star armour bonus fixed; Atsak's Sight mod to change later. State marked.

## 2026-12-14 - method comparison against budget
- SKILL.md Step 3: new "Compare every method against the budget" table (Exalt, essence, desecration,
  Chaos/Annul, Forgemarks, Upgrading Forgemarks, Bloodvials, trade) with a cost-per-hit rule, so
  desecration and other routes are recommended when they fit, not only Exalts.
- playbook.md section 5: cost-per-hit worked example (Gnawed Rib vs Exalt on ilvl 60 gloves, Gnawed
  Collarbone vs Exalt on an ilvl 28 ring).

## 2026-12-16 - 1.0.0c Patch Notes and 1.0.0c Hotfix
- Read both on the official forum. The poe2k mirror had not listed them yet, so `check_version.py`
  said UP_TO_DATE: it now reads the official forum's JSON feed first and prints a link to each unseen post.
- Renamed Upgrading Forgemarks everywhere (Crimson Copper/Leather/Silver -> Sanguar Resin/Thread/Oil),
  confirmed on poe2db: text and drop level unchanged.
- Recorded: amulet Opening Blows Bloodmark leech 1% -> 30% (poe2db confirms); desecrated reduced
  movement-speed-penalty fix; essences on Traps fix; Verisium Alloy source from Commanders; Grip of
  Kulemak fix; gem reshape warning.
- Not verified: whether the rename hints at a later behaviour change ("difference in behaviours between
  Acts 2 and 3"); Craft of Exile still on 1.0.0.1 data.

## 2026-12-17 - Path of Building through pob-mcp

- Added `references/pob.md`: build numbers now come from Path of Building via the pob-mcp server
  (registered as `pob`), not by controlling the PoB window.
- Local patches to pob-mcp for PoB 0.26 (own-Lua host, constructor style, gem ids, buff flags, minion
  stats, zlib codes) are listed there.
- SKILL.md: file table and description mention PoB / DPS questions.
