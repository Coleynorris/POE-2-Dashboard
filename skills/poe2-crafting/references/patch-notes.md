# Crafting-relevant patch notes

The current patch's changes to crafting and itemisation, newest first. The update routine in `SKILL.md`
adds a section here for every new patch and folds the consequences into `mechanics.md` / `playbook.md`.

Official notes: https://pathofexile2.com/community/post/683 (Content Update 1.0.0); index of every
patch and hotfix: https://pathofexile2.com/community/patch-notes. Lines below marked
[official] were read directly from that thread on 13 Dec 2026; others come from the sources noted.

---

## 1.0.0c Patch Notes + 1.0.0c Hotfix (16 Dec 2026, read on the official forum the same day)

Crafting and items [official, confirmed on poe2db where noted]:
- Upgrading Forgemarks renamed "to distinguish the difference in behaviours" from the reforge
  materials: **Crimson Copper -> Sanguar Resin** (weapon/quiver), **Crimson Leather -> Sanguar Thread**
  (armour/belt), **Crimson Silver -> Sanguar Oil** (amulet/ring). New art. poe2db: same text, drop
  level 9, no behaviour change. Crimson Iron / Scarlet Hide / Vermilion Gold keep their names.
- Amulet Bloodmark "Opening Blows Leech ...% of Physical Attack Damage as Life": now 30% (was 1%).
  poe2db shows 30%.
- Fixed: "reduced Movement Speed Penalty" desecrated mods granted increased penalty.
- Fixed: essences usable on Martial Weapons could not be used on Traps.
- Fixed: Grip of Kulemak unique ring could still gain a Volatility mod.
- Display fix: Ezomyte / Vaal uniques now say they can be modified by Aldur's Legacy / Vaal Cultivation
  Orbs.
- New drop source: Commanders get Verisium Alloys from maps run with Expedition Tablets.
- Reshaping a skill gem that has added support sockets now warns that it drops to 2 sockets.
- Unique changes: Atsak's Sight now "Ambushing Hits inflict Poison"; Igniferis back to 4 Life per 0.5
  regen (affects existing items).
- 1.0.0c Hotfix: one instance-crash fix only.
Not crafting, but changes item value: halved Gold cost for troops, Veteran/Elite troops, 10 new endgame
maps with Act 5 bosses enabled, Ravenous Swarm stacking fixed, Spirit of the Boar boars no longer
block movement.
Tools: Craft of Exile beta still on data 1.0.0.1 (old names, 1% Bloodmark value) as of 16 Dec.

---

## 1.0.0 - Full Release, Conquerors of Wraeclast league (notes 8 Dec 2026, live 11 Dec 2026)

### New crafting system
- [official] Castle treasury rooms drop "a new type of crafting material that lets you reforge your
  gear, replacing unwanted modifiers with random fractured modifiers which are then locked onto the item
  even when doing other crafts."
- [poe2db] Materials: Forgemarks (Crimson Iron / Scarlet Hide / Vermilion Gold / Raw Bloodstone),
  Greater (Sanguine Iron / Incurable Hide / Auric Gold, min modifier level 35), Perfect (Sovereign Iron /
  Undying Hide / Eternal Gold, min modifier level 50), Upgrading Forgemarks (Crimson Copper / Leather /
  Silver), Bloodvials (Komaki, Eldra, Rithva, Sevira). Full rules: `mechanics.md` section 7.
- [official] "The Reforging Bench has been renamed to the Forgemaster's Bench."
- [official] "Item modifiers which are both Crafted and Fractured are now better visually differentiated."

### Changed rules
- [official] "Fracturing Orbs can now only be used on a Rare item with at least 4 Fracturable Modifiers
  (previously 4 Modifiers)."
- [official] "Desecrated Modifiers now state that they cannot be Fractured."
- [official] "Essence of the Breach now applies +20% to Maximum Quality as a Fractured Modifier."
- [official] "Chilling, Blazing, Crackling and Void Fluxes now transform a single random modifier to
  their corresponding type, and can no longer create multiple modifiers of the same type."
- [official] "The Celestial Alloy now grants 5-8% increased Critical Hit Chance when used on Martial
  Weapons (previously 5-8% increased Attack Speed)." Swift Alloy no longer gives flask charges on belts.
- [official] Omens of Sinistral / Dextral Crystallisation "now state that they also work with Alloys,
  this is purely a descriptive change."
- [official] "The hard cap on item quality is now 50% (previously 40%)" - quality on the item itself only.
- [official] The "+1 Prefix Modifiers Allowed" / "+1 Suffix Modifier Allowed" jewel mods from Ancient
  (Potent) Liquid Contempt "are now considered Fractured Modifiers."
- [official] Sanctification now multiplies values by 78%-122% (bug fix; was 80%-120%).
- [official] "Fixed a bug where corrupting an item could reroll the values of unscalable stats."
- [official] Runeforging an item no longer loses modifications to item-granted skills (added sockets).
- [official] "Doryani's Archaic Corruption" atlas option: 13% chance to corrupt essences an extra time.
- [mirrors] Repeat-applying currency drains one stack fully before moving to the next (in reverse
  order of when the stacks entered the inventory).

### Omen supply
- [official] "Amanamu's Void Omens now only have a chance to drop, rather than being 100% chance. All
  Abyssal Omens now scale with quantity modifiers but have a lower base chance to drop."
- [official] No longer obtainable: Omen of Chaotic Rarity, Chaotic Quantity, Chaotic Monsters, Chaotic
  Effectiveness.

### Modifier pool changes
- Caster weapons: + level of spell skills is now a **prefix** and lower (staff +4 all / +5 one tag,
  wand +3 / +4, focus +1). Spell / elemental damage prefixes on staves, wands and foci now grant *more*
  damage. 13 new wand/staff suffixes, 2 new sceptre suffixes.
- Martial weapons: flat +% crit replaced by local *increased* Critical Hit Chance (T1 57-66%); existing
  items keep the old mod. "of Unmaking" is now 35-40%. Two-handers about 1.3x a one-hander.
- [official] Jewellery increased Cast Speed T1 is 21-24% (was 25-28%).
- Body armour maximum Life T1 +225-250 (was +200-214). Amulet spell damage T1 39-45%. Ring
  elemental/chaos damage 35-40%.
- Gloves: can roll crit chance, no longer crit damage bonus.
- Belts: new flask-charges-per-second prefix; Fine Belt implicit 0.25-0.33/s; charm-slot implicit +1-2.
- Jewels: crit chance, bleed chance, blind, daze, incision, weapon-specific attack speed removed; radius
  jewels 30% smaller; most ranges narrowed; new mods for Duelist / Shadow / Warrior archetypes.
- [official] Poison chance removed from corruption implicits and jewels; bleed-chance mods can no longer
  roll on jewels, mace corruption outcomes or desecration outcomes.
- Desecrated pool: [official] Foci "of Amanamu" +1-2 Minion skills suffix replaced by an "Amanamu's"
  prefix with +1; desecrated wand bleed-magnitude prefix replaced by 74-89% increased Damage Over Time;
  incision-on-hit desecrated mod removed; Unborn Lich prefix now 40-50% Pin buildup.
- Runes: Desert / Glacial / Storm in wand/staff 12/14/16/18% extra; Iron 25/40/50/60% spell damage;
  Body rune armour life +30/60/75/90; Mind rune leech 5-8%; Vision runes no longer drop; Thrud's Might no
  longer boosts speed/crit modifier magnitudes; Aldur's Legacy runes are socket-bound; Soul Core of
  Vizoma added; Soul Core of Quipolatl limited to 1; Rune of Acrobatics renamed Rune of Liberation.
- Charm slots maximum 6 (was 3). Shields split into Tower Shields / Crest Shields / Targes (+ Bucklers).
  120+ new base types; some endgame bases moved to level 61 from 65.
- Many uniques can be updated (up or down) with a Divine Orb; Headhunter and Strugglescream gained
  corruption interactions.

### Hotfixes (latest: 1.0.0 Hotfix 8, 13 Dec 2026)
- Hotfix 7 (13 Dec): fixed higher-tier modifiers on Prospero's Coins not generating.
- Launch-day note (11 Dec): runeforging keeps changes to granted skills.
- Hotfixes 1-6 and 8: crashes, boss and skill fixes; nothing that changes crafting rules.

### Unresolved in the sources (treat as unverified until checked in game)
1. Item-level cap on basic Forgemark materials (one pre-launch article says ilvl 64; datamined text
   shows no cap).
2. Which bench performs the Forgemark reforge (Forgemaster's Bench vs a separate Varric bench).
3. Bloodvial of Eldra coverage of belts (in-game text says "an Armour Item"); Komaki on quivers.
4. Upgrading Forgemark item-level limit and whether the upgraded mod is fractured.
5. Exact weights of all new 1.0 modifiers (placeholders on poe2db until the community derives them).
6. Minimum Modifier Level and low families: `poe2db_mods.py --minlvl` keeps a family whose every tier
   is below the floor (flagged "below floor") on the assumption that the game still lets it roll its
   best tier; this is the Craft of Exile convention and was not confirmed in game for 1.0.
7. Crafted-mod edge cases: second crafted mod refused or replaced; essence mods fracturable or not;
   Forgemarks on crafted / desecrated mods. Desecration reveal make-up under lich omens.
8. Tool tracking: Craft of Exile beta reports data "patch 1.0.0.1" (12 Dec); a third-party DB reported
   client 1.0.0.2.4. Minor build numbers move without patch notes.

---

## Still true from earlier patches (do not rediscover)
- 0.5.0: Recombinator disabled; Omen of Recombination removed. Alloys added (Runes of Aldur). One
  crafted modifier per item.
- 0.4.0: Abyss / desecration added to the core game.
- 0.3.0: Essence rework (Lesser / normal / Greater on Magic; Perfect and Corrupted on Rare); Hinekora's
  Lock; desecration and the Well of Souls introduced; Greater / Perfect orb tiers.
