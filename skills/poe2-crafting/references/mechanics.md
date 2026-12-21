# PoE 2 crafting mechanics (verified for 1.0.0c, 1.0.0c Hotfix, 16 Dec 2026)

The rules of the system. Recipes live in `playbook.md`; what changed in the current patch lives in
`patch-notes.md`. Confidence tags: **[game]** = in-game text or datamined (poe2db / official notes),
**[wiki]** = community wiki or testing, **[guide]** = third-party guide, not independently confirmed.
When a line carries no tag it is [game].

## Contents
1. Item anatomy and the modifier pool
2. Currency reference (orbs)
3. Omens
4. Essences
5. Desecration (bones, Well of Souls)
6. Fracturing
7. Forgemarks, Upgrading Forgemarks, Bloodvials (new in 1.0)
8. Alloys, Fluxes, Liquid Emotions, Catalysts
9. Quality, sockets, runes
10. Divine Orbs and Sanctification
11. Corruption (Vaal Orb) and post-corruption crafting
12. Hinekora's Lock, Mirror
13. Benches, salvage, removed or disabled systems

---

## 1. Item anatomy and the modifier pool

**Rarity and affix limits**
- Normal: no explicit mods. Magic: up to 1 prefix + 1 suffix. Rare: up to 3 prefixes + 3 suffixes.
- Rare jewels: 2 prefixes + 2 suffixes. Flasks, charms and relics are Magic at most (no Alchemy).
- Unique: fixed mods; only Divine, quality, sockets and corruption apply.
- Some bases shift the split (e.g. a ring implicit "+2 Prefix Modifiers allowed, -2 Suffix"). Read implicits.

**Prefix vs suffix** is fixed per modifier and is the single most important fact when planning: every
side-targeting omen (Sinistral = prefix, Dextral = suffix) and every "fill one side so the other is safe"
trick depends on it. Look it up, never guess: hold Alt in game, or `scripts/poe2db_mods.py`.

**Families (mod groups).** An item cannot hold two mods of the same family. The game refuses with
"already has a mod of this type". Hybrid mods (e.g. "% increased Physical Damage + Accuracy") are a
separate family from the pure version, so both can coexist.

**Tiers and item level.** Tier 1 is the best tier. Each tier has a required modifier level; a tier can
only roll if the item's level is at least that. Top tiers usually need ilvl 75-82 (examples at 1.0.0:
bow flat phys T1 75, % phys T1 82, elemental resistance T1 82, chaos resistance T1 81, Dex T1 74, body
armour % armour T1 75). The base's item level is therefore chosen first and can never be raised.

**Base type decides the pool.** Armour pools depend on the attribute type of the base (str = armour,
dex = evasion, int = energy shield, hybrids draw both). Pure-ES mods cannot roll on a pure armour base.

**Weights.** Each mod tier has a spawn weight; chance = weight / total weight of everything that can
still roll in the allowed slot(s). PoE 2 does not ship weights in the client. The numbers on poe2db and
Craft of Exile are community estimates (reverse-engineered with the Recombinator before it was disabled,
and from trade-site sampling for jewels/charms/waystones). They are good for ranking and rough odds, not
exact. Mods added in 1.0 and all desecrated / bloodmark mods show placeholder weights (1): their odds
are unknown. Say so instead of inventing a number.

**Minimum Modifier Level** (Greater / Perfect currency, Ancient bones, Greater / Perfect Forgemarks):
"Added random Modifiers are at least this level or higher, except if a specific Modifier type would be
excluded entirely from being able to roll. Currency with a Minimum Modifier Level cannot be used on
items with an item level below the Minimum Modifier Level." It cuts the low tiers out of the pool; it
does not change which families can roll, and it does not guarantee T1.

**Special mod states**
- *Crafted*: the guaranteed mod from an Essence, Alloy or (on jewels) Liquid Emotion. **An item can hold
  only one crafted modifier** [wiki; rule since 0.5]. The socket-bound rune Astrid's Creativity allows
  one more. Any old recipe that stacks two or three essence mods on one item is outdated - verify in the
  Craft of Exile emulator before recommending such a chain.
- *Fractured*: permanently locked. Cannot be rerolled, removed, or have its values changed (Divine
  does not touch it).
- *Desecrated*: from bones; see section 5. Never fracturable. One per item.
- *Corrupted / Sanctified / Mirrored*: no further crafting (corrupted items still accept socketables and
  the Atziri's Temple tools in section 11).

**Local vs global.** On martial weapons "Adds # to # damage", "% increased Physical Damage", attack
speed and crit are local (change the weapon's own stats); quality multiplies local physical damage.

---

## 2. Currency reference

| Currency | Works on | Effect | Min mod level |
|---|---|---|---|
| Orb of Transmutation / Greater / Perfect | Normal | -> Magic with 1 mod | - / 44 / 70 |
| Orb of Augmentation / Greater / Perfect | Magic | adds 1 mod (up to 2) | - / 44 / 70 |
| Regal Orb / Greater / Perfect | Magic | -> Rare, keeps mods, adds 1 | - / 35 / 50 |
| Orb of Alchemy | Normal or Magic | -> Rare with 4 random mods (existing mods NOT kept) | - |
| Exalted Orb / Greater / Perfect | Rare | adds 1 random mod (up to 6) | - / 35 / 50 |
| Chaos Orb / Greater / Perfect | Rare | removes 1 random mod, then adds 1 random mod | - / 35 / 50 |
| Orb of Annulment | Magic or Rare | removes 1 random mod | - |
| Divine Orb | Magic, Rare, Unique | rerolls numeric values inside each mod's current tier | - |
| Fracturing Orb | Rare, not already fractured | fractures 1 random mod; needs >= 4 **fracturable** mods | - |
| Vaal Orb | most things | unpredictable outcome + corrupts (section 11) | - |
| Orb of Chance | Normal | becomes a Unique or is destroyed | - |
| Hinekora's Lock | uncorrupted, unsanctified item | preview the next currency result (section 12) | - |
| Mirror of Kalandra | - | creates a mirrored copy | - |
| Artificer's Orb | martial weapon, wand, staff, armour | adds an augment socket | - |
| Lesser / Greater / Perfect Jeweller's Orb | skill gem | sets support sockets to 3 / 4 / 5 | - |
| Gemcutter's Prism, Blacksmith's Whetstone, Arcanist's Etcher, Armourer's Scrap, Glassblower's Bauble | gem / martial weapon / wand-staff-sceptre / armour / flask | quality | - |

Details that matter:
- Chaos in PoE 2 is a one-mod swap, not a full reroll. The removed mod is random across both sides
  unless an omen restricts it; the added mod can land on either side that has room after the removal.
- An Exalted Orb with both sides open picks from the combined pool. Force the side with an omen, or
  fill the other side first.
- Greater/Perfect currency cannot be used on an item whose ilvl is below the floor.
- Repeat-applying (shift-click) now drains one stack fully before the next, newest stack first (1.0).
- No Orb of Scouring, Alteration, Chromatic or Regret in PoE 2. A bricked rare is not resettable;
  "start again" means a new base. This is why isolation (removing bad mods early, while the item is
  cheap) is the core discipline.

---

## 3. Omens

An omen is activated in the inventory (right click) and modifies the **next** use of its currency, then
is consumed. One omen per trigger; different triggers can be combined on one click where they make sense
(e.g. Greater Exaltation + Dextral Exaltation on one Exalted Orb). Check which omens are active before
every click - a forgotten active omen fires on the next matching currency.

**Exalted Orb**
- Sinistral / Dextral Exaltation: adds only a prefix / only a suffix.
- Greater Exaltation: adds two random mods (needs two free slots to get both).
- Homogenising Exaltation: adds a mod of the same *type* (shares a tag such as Fire, Life, Attack) as an
  existing mod. Shrinks the pool to tag-mates of what is already on the item, so strip the item down to
  mods with the right tags before using it.
- Catalysing Exaltation: consumes all catalyst quality (rings / amulets) to raise the chance of the
  matching mod type. [guide] roughly 5x weighting at 20% quality; treat as approximate.

**Regal Orb**: Sinistral / Dextral Coronation (prefix / suffix only), Homogenising Coronation (same type).
[wiki] lists the Alchemy and Coronation side omens as drop-disabled; they may still exist in Standard.

**Chaos Orb**
- Whittling: removes the mod with the **lowest modifier level** (required level), not the lowest tier
  and not "the worst". Hover the item with a Chaos Orb while the omen is active: the mod that will be
  removed is highlighted. A low-level but valuable mod (e.g. a T1 that only needs level 33, such as
  all-attributes on rings) can be the target. Always check the highlight.
- Sinistral / Dextral Erasure: removes only a prefix / only a suffix.
- Chaotic Rarity / Quantity / Monsters / Effectiveness (waystones): no longer obtainable in 1.0.

**Orb of Annulment**
- Sinistral / Dextral Annulment: removes only a prefix / only a suffix.
- Greater Annulment: removes two mods.
- Light: removes only desecrated mods (the clean retry for a bad desecration).

**Perfect Essence / Corrupted Essence / Alloy**: Sinistral / Dextral Crystallisation - the mod it removes
comes only from prefixes / suffixes. (1.0 only clarified the text to mention Alloys.)

**Desecration (Abyssal omens)**
- Sinistral / Dextral Necromancy: the desecrated mod is a prefix / suffix.
- of the Sovereign (Ulaman), of the Liege (Amanamu), of the Blackblooded (Kurgal): next **weapon or
  jewellery** desecration guarantees a mod from that lich's family. Not valid on armour or jewels.
- Abyssal Echoes: when revealing, lets you reroll the three options once.
- Putrefaction: replaces all mods with up to 6 unrevealed desecrated mods and corrupts the item.
- 1.0: Amanamu's Void omens are no longer a guaranteed drop; all Abyssal omens have a lower base drop
  chance that scales with quantity. Expect them to cost more than older guides say.

**Divine Orb**: Sanctification (section 10); of the Blessed (rerolls only implicit mods).

**Vaal Orb**: Omen of Corruption - "will always result in change" (removes the no-change outcome).
[wiki] lists it as drop-disabled.

**Orb of Chance**: Omen of Chance (item is not destroyed on failure), of the Ancients (always a random
Unique of the same class).

Omen of Recombination was removed with the Recombinator (0.5.0).

---

## 4. Essences

- Lesser / normal / Greater: used on a **Magic** item -> Rare with one guaranteed (crafted) mod, keeping
  the magic item's mods.
- Perfect and Corrupted (Hysteria, Delirium, Horror, Insanity) and Essence of the Abyss: used on a
  **Rare** -> remove 1 random mod, add the guaranteed mod. Which mod is removed can be side-restricted
  with Crystallisation omens.
- Essence of the Breach (jewellery): the guaranteed "+20% to Maximum Quality" is now a **fractured**
  crafted mod (1.0). It can no longer be whittled off later, it occupies a slot forever, and it makes
  the item un-Forgemarkable and un-Fracturable.
- The guaranteed mod depends on essence type and item class. If the family is already on the item the
  essence is refused. Remember the one-crafted-mod rule (section 1).
- Corrupting an essence monster (Vaal) can upgrade essences a tier; Perfect -> a random Corrupted
  essence. Atlas option "Doryani's Archaic Corruption" adds a 13% chance to corrupt essences a second time.

Guaranteed mods (Lesser / normal / Greater, then Perfect). 1H = one-hand melee or bow, 2H = two-hand
melee, crossbow or trap (1.0.0c fixed essences that say "Martial Weapons" being refused on Traps).
Values from poe2db; re-check a specific essence with
`scripts/poe2db_mods.py <Class> --section essence` or `--section perfect_essence`.

| Essence | L / N / G mod | Perfect mod |
|---|---|---|
| Body | max Life: armour/belt +30-39 / +100-119 / +120-139 (body, helmet, shield, belt); jewellery and small slots lower | Body armour 8-10% increased max Life |
| Mind | max Mana +25-34 / +65-89 / +80-104 | Ring 4-6% increased max Mana |
| Enhancement | armour pieces 27-42 / 56-67 / 68-79% increased Armour/Evasion/ES | Amulet 20-30% increased global defences |
| Abrasion | flat Physical on weapons (1H G: 16-24 to 28-42) | 15-20% (1H) / 25-33% (2H) of damage as extra Physical |
| Flames / Ice / Electricity | flat Fire / Cold / Lightning on weapons | 15-20% / 25-33% of damage as extra of that element |
| Ruin | Chaos res +4-7 / +8-11 / +16-19% | Body armour 10-15% of Physical taken as Chaos |
| Battle | Accuracy +61-84 / +124-167 / +237-346 (G also gloves, quiver) | +2 (1H) / +3 (2H) level of all Attack Skills |
| Sorcery | Spell damage, wand / focus / staff (G: 42-46 / 18-19 / 67-76%) | Wand +2 / Staff +3 level of all Spell Skills |
| Haste | Attack speed melee 11-13 / 17-19 / 23-25%, ranged 8-10 / 11-13 / 14-16% | 20-25% chance for Onslaught on kill |
| Infinite | +9-12 / +17-20 / +25-27 to one attribute | Amulet 7-10% increased attributes |
| Seeking | Crit: martial 17-26 / 27-36 / 37-46%; wand-focus and staff higher | Body armour 40-50% reduced crit damage taken |
| Insulation / Thawing / Grounding | Fire / Cold / Lightning res +11-15 / +21-25 / +31-35% | Belt / Helmet / Gloves 26-30% of that damage recouped as Life |
| Alacrity | Cast speed focus-wand 13-15 / 16-18 / 22-24%, staff higher | Mana cost efficiency 18-20% (staff 28-32%) |
| Opulence | Rarity 6-10 / 11-14 / 15-18% | Gloves 10-15% increased Gold |
| Command | Sceptre: allies in presence 35-44 / 55-64 / 75-89% damage | Sceptre aura magnitudes 15-20% |

Side and family decide what an essence can be combined with, and they are not always what the text
suggests. Always list them before planning (`--section essence` / `--section perfect_essence` print
side and `[Family]` for every guaranteed mod). Examples checked on bows at 1.0.0:
- Perfect Essence of Battle "+2 to Level of all Attack Skills" is a **suffix** in family
  `IncreaseSocketedGemLevel` - the same family as the ordinary "+# to Level of all Projectile Skills"
  suffix, so the two cannot be on one item.
- Perfect damage essences (Abrasion, Flames, Ice, Electricity: "gain % of damage as extra") are
  **prefixes** in family `MartialWeaponGainedDamage`; only one of them fits on a weapon.

Not confirmed by any source read so far - say so if a plan depends on it: whether a second crafted mod
is refused or replaces the first; whether essence-crafted mods count as fracturable for the
Fracturing Orb; whether a Forgemark can mark a crafted or desecrated mod.

Corrupted essences: **Hysteria** (slot-specific: helmet +1 Minion skills, boots 30% movement speed,
gloves 25-29% crit damage bonus, ring 50-59% mana regen, amulet 19-21% damage recouped as Life, belt
+254-304 stun threshold, shield 20-24% block, quiver 36-40% bow damage, focus 20-23% ES recharge),
**Delirium** (body armour allocates a random Notable), **Horror** (gloves/boots 60% increased effect of
socketed augments), **Insanity** (belt: on corruption, gains two enchantments), **Abyss** (Mark of the
Abyssal Lord).

Note: 1.0 moved caster-weapon gem levels to prefixes and changed several values; the Perfect Sorcery and
Battle numbers above are the datamined ones on poe2db at 1.0.0. Third-party tables quoting +3/+5 are old.

---

## 5. Desecration

- A bone "Desecrates" a **Rare** item: adds one *unrevealed* desecrated mod. If the item is full, a
  random mod is removed first - so desecrate when the target side has an open slot, or the side omen
  makes the removal land where you can afford it.
- The unrevealed mod already occupies a prefix or a suffix slot (random unless Sinistral / Dextral
  Necromancy is active).
- Reveal at the **Well of Souls** (Act 2 hub, also on the Atlas): choose 1 of 3 options. With ilvl 65+
  and an exclusive mod existing for that slot, at least one option is an exclusive desecrated mod; the
  others can be ordinary mods (normal weights). Omen of Abyssal Echoes = one reroll of the three.
- **One desecrated mod per item.** A second bone is refused. To retry: Omen of Light + Orb of Annulment
  removes exactly the desecrated mod, then desecrate again.
- Desecrated mods **cannot be fractured** and do not count toward the Fracturing Orb's four.
- No exclusive desecrated prefixes on body armour, helmets, gloves, boots; none at all on sceptres.
  Jewel desecrated mods ("Lightless" / "of the Abyss") are not tied to a lich, so lich omens do nothing.

| Bone | Item | Rule |
|---|---|---|
| Gnawed Jawbone / Rib / Collarbone | weapon or quiver / armour / amulet, ring, belt | only on items of **ilvl 64 or lower** |
| Preserved Jawbone / Rib / Collarbone | same | no restriction |
| Ancient Jawbone / Rib / Collarbone | same | minimum modifier level 40 (better ordinary options) |
| Preserved Cranium | jewel | - |
| Preserved Vertebrae | waystone | - |
| Altered Collarbone (Breach) | amulet, ring, belt | chance for "otherworldly" Breach mods |

Lich families (all level 65): Amanamu, Kurgal, Ulaman. What each lich offers differs completely from
one item class to the next, so never describe a lich by a general "theme": list the pool for the class
with `poe2db_mods.py <Class> --section desecrated` (each line shows `<lich>`, side and family) and pick
the lich omen from that. Unknown: the exact make-up of the three options when a lich omen is active
(how many are that lich's exclusive mods), exclusive-mod weights, and whether an unused Abyssal Echoes
is consumed when you accept the first three - give ranges, not percentages.
1.0.0c fix: the "reduced Movement Speed Penalty" desecrated mods (armour) were granting *increased*
penalty; they now work as written. Items that rolled them before the fix should now show the reduction. 1.0 changes: the Foci "+1-2 Minion skills" *of Amanamu* suffix became an
*Amanamu's* prefix giving +1; bleed-chance, incision and several wand options were removed or replaced.

---

## 6. Fracturing

- Fracturing Orb: Rare item with **at least 4 fracturable modifiers** (1.0; before, any 4 mods).
  Desecrated mods and already-fractured mods are not fracturable. One random fracturable mod is locked.
- Odds of hitting a specific mod = 1 / (number of fracturable mods): 25% with exactly 4, 20% with 5,
  16.7% with 6. Fracture at exactly 4 fracturable mods, with as many of the four acceptable as possible.
- Cannot be used on an item that already has a fractured mod (including Essence of the Breach results,
  reforged Forgemarks, fractured Liquid Contempt jewel mods).
- A fractured mod survives Chaos, Annulment, essences, everything. That is what makes "fracture the
  hard mod, then spam the rest" cheap, and it is also why a fracture on the wrong mod bricks the base.

---

## 7. Forgemarks, Upgrading Forgemarks, Bloodvials (1.0, Conquerors of Wraeclast)

Official description: castle treasury rooms drop "a new type of crafting material that lets you reforge
your gear, replacing unwanted modifiers with random fractured modifiers which are then locked onto the
item even when doing other crafts."

**Forgemarks** [game, poe2db]: "Forgemarks are unfinished modifiers which can be revealed by Reforging
the item in the Reforging Bench, transforming them into new Fractured Modifiers from the pool of
Modifiers that could normally appear on the item. There is no limit to the number of Forgemarks an item
can have, but you cannot Forgemark an item that already has a Fractured Modifier. Greater Forgemarks
transform into Fractured Modifiers with a Minimum Modifier Level of 35. Perfect Forgemarks ... 50."

| Slot | Forgemark | Greater (min mod lvl 35) | Perfect (min mod lvl 50) | Upgrading Forgemark |
|---|---|---|---|---|
| Weapon / quiver | Crimson Iron (drop lvl 30) | Sanguine Iron (65) | Sovereign Iron (75) | Sanguar Resin (9) |
| Armour / belt | Scarlet Hide | Incurable Hide | Undying Hide | Sanguar Thread |
| Amulet / ring | Vermilion Gold | Auric Gold | Eternal Gold | Sanguar Oil |
| Jewel | Raw Bloodstone (65) | - | - | - |

How it works:
1. Apply the material and pick the mod. That mod is replaced by a Forgemark ("in place of a modifier of
   your choice"). Mark every mod you want gone - any number.
2. Reforge at the bench. **All marks convert at once**, each into a random fractured mod from the item's
   normal pool. [guide] the replacement appears to keep the side (a marked prefix returns a prefix).
3. The item now has fractured mods, so it can never be Forgemarked or Fracturing-Orb'd again:
   **one reforge per item**. The unmarked mods stay ordinary and can still be chaos'd, annulled,
   exalted, essenced, desecrated.
- The result is random with normal weights. A Forgemark is a gamble that *locks in whatever it rolls*.
  Mark only mods you would delete anyway; never the mod you are happy with.
- Basic Forgemarks have no modifier-level floor, so on an ilvl 80+ base they can lock in a low tier.
  For endgame bases use Greater / Perfect.

**Upgrading Forgemarks** (Sanguar Resin / Thread / Oil; named Crimson Copper / Leather / Silver until
1.0.0c, so older guides and listings use those names. Same text and behaviour after the rename): "Apply an Upgrading Forgemark to a
modifier of your choice ..., allowing you to upgrade the tier of the modifier at the Reforging Bench."
[guide] the mod goes up one tier and becomes fractured; only usable on low-level items (one guide says
ilvl 35 or lower) and found in Acts 1-2. A levelling tool: use it on the damage prefix of a campaign
weapon.

**Bloodvials**: "Applies a Bloodmark in place of a suffix modifier of your choice." Suffix only, one
Bloodmark per item; reforging turns it into a fractured mod from an exclusive pool (all level 65, so use
ilvl 65+ bases). Drop level 75; [guide] from Sanguar castle bosses.
1.0.0c: the amulet Bloodmark "Opening Blows Leech 30% of Physical Attack Damage as Life" was 1% by
mistake and now gives 30% (poe2db confirms). Craft of Exile data (1.0.0.1) may still show 1%.

| Bloodvial | Item (in-game text) | Pool flavour |
|---|---|---|
| Komaki | Weapon (the click prompt also names quivers) | per weapon type; bows e.g. Always Poison on Hit, repeat chance, Toxic Pustule trigger |
| Eldra | Armour item | per slot / base attribute; e.g. boots cannot be Frozen, gloves Culling Strike on crit |
| Rithva | Amulet or Ring | warcry / storm / reservation themes, granted skills |
| Sevira | Amulet or Belt | belts e.g. +1 Charm Slot, more bonus from a ring, Purity skills |

Exact pool per class: `poe2db_mods.py <Class> --section bloodmark`. Weights are not known.

Open points - verify in game before a large spend, and tell the user they are unverified:
- Whether basic Forgemark materials have an item-level cap. One pre-launch article says ilvl 64 max;
  poe2db shows no such line (unlike Gnawed bones, where it does) and a launch-week guide says any level.
- Which bench does the reforge. poe2db text says "Reforging Bench"; the 1.0 notes rename the Reforging
  Bench to **Forgemaster's Bench**; one guide says a separate Varric bench from the Act 1 quest "Forged
  in Blood". In practice: the bench Varric's quest unlocks / the Forgemaster's Bench in your hideout.
- Whether a marked-but-not-yet-reforged item accepts other currency, and whether Upgrading Forgemarks
  work on essence or desecrated mods.
- League materials are not listed on poe2db's exchange pages yet; get prices from in-game Currency
  Exchange.

---

## 8. Alloys, Fluxes, Liquid Emotions, Catalysts

- **Alloys** (from Remnant encounters / Runes of Aldur content): work like Perfect Essences - on a Rare,
  remove a random mod and add a guaranteed crafted mod (often a two-line hybrid). 1.0: Celestial Alloy on
  martial weapons now gives 5-8% increased Critical Hit Chance (was attack speed); Swift Alloy lost the
  flask-charge line on belts. Crystallisation omens steer the removal. Counts as the crafted mod.
  1.0.0c: Conquerors Commanders can now bring back Verisium Alloys from maps run with Expedition
  Tablets (a new drop source).
- **Fluxes** (Blazing / Chilling / Crackling / Void): transform a resistance mod into the equivalent
  tier of fire / cold / lightning / chaos resistance. 1.0: **one random** eligible mod per flux, and it
  can no longer create two mods of the same type. With several other-element resists on the item you
  cannot choose which one converts.
- **Liquid Emotions** (Delirium): instil amulets with notables; on jewels they add crafted mods.
  1.0: the "+1 Prefix / +1 Suffix Modifier allowed" from Ancient (Potent) Liquid Contempt is now a
  fractured mod.
- **Catalysts** (Breach; rings and amulets, "Refined" versions for jewels): quality that boosts one mod
  type - Flesh (Life), Neural (Mana), Carapace (defences), Uul-Netol's (Physical), Xoph's (Fire), Tul's
  (Cold), Esh's (Lightning), Chayula's (Chaos), Reaver (Attack), Sibilant (Caster), Skittering (Speed),
  Adaptive (Attribute), Necrotic (Minion). A new catalyst type replaces the old quality.

---

## 9. Quality, sockets, runes

- Default maximum quality is 20%. Martial weapons: 1% more physical damage per quality. Armour: 1% more
  armour / evasion / ES. Flasks: recovery. The **hard cap on item quality is 50%** (was 40%) and applies
  to quality on the item itself.
- Above 20%: corruption outcomes, Essence of the Breach (+20% max quality, fractured), Breach rings, etc.
- Quality is deterministic and cheap. Apply it before Divine / corruption, and before judging a weapon's
  DPS.
- Sockets: Artificer's Orb adds an augment socket to martial weapons, wands, staves and armour.
  [wiki/guide] body armour and two-handers hold up to 2, other pieces 1; corruption can add one beyond
  the limit. Jewellery has no sockets.
- Runes / Soul Cores / Idols / Talismans go in sockets; a new one overwrites the old. Tiers Lesser /
  normal (lvl 15) / Greater (30) / Perfect (50). Legacy runes from Aldur are "socket-bound" and limited.
  1.0 values: Desert / Glacial / Storm rune in wand or staff 12/14/16/18% of damage as extra element;
  Iron rune 25/40/50/60% spell damage in wand/staff; Body rune +30/60/75/90 life in armour.
- Socket counts and rune values differ per class and changed in 1.0; only the values listed above
  were verified. For any other class (bows, crossbows, one-handers...) look up the rune on poe2db
  (`https://poe2db.tw/us/<Rune_Name>`) and ask the user how many sockets the base shows before
  counting rune stats in a plan.
- Salvage bench: socketed items -> Artificer's Shards (10 = 1 orb); quality items -> quality currency.

---

## 10. Divine Orbs and Sanctification

- Divine rerolls every non-fractured mod's values within its tier. Never changes tiers. Use last, and
  only on items worth the orb. After a balance patch a Divine also updates legacy values (up or down).
- **Omen of Sanctification** + Divine on a Rare: each mod's values are multiplied independently by a
  random 0.78x-1.22x (0.01 steps; 1.0 fixed the range from 80-120%), rounded. The item becomes
  **Sanctified** and can no longer be crafted. It is a finishing gamble with as much downside as upside:
  Divine the key mod high first, do all crafting, quality and sockets first, and only sanctify when a
  worse roll would not ruin the item's value. Integer mods (+levels) only move when the multiplier
  pushes them across a rounding boundary.

---

## 11. Corruption

Vaal Orb outcomes are [wiki] believed equally likely within each list.

- **Non-unique equipment**: no change / reroll up to three mods into new mods / add a Vaal (corruption)
  enchantment / add an augment socket beyond the limit (on jewellery this slot is another "no change").
  So roughly 1 in 4 destroys part of the item and 2 in 4 improve it or do nothing.
- **Unique equipment**: no change / values multiplied 0.78x-1.22x / enchantment / socket.
- **Gems**: no change / +-1 level / +-1 socket / +-10% quality (to 23%).
- **Non-unique jewels**: no change / reroll up to three mods / enchantment / add or remove one explicit
  mod (can exceed the 2+2 limit).
- **Waystones**: no change / tier +-1 with rerolled mods / reforge to all-prefix or all-suffix / add
  0-4 extra mods (up to 8).
- Corrupted items cannot be crafted further. They still accept socketables, and Atziri's Temple tools:
  Architect's Orb (50%: second corruption enchantment, else the item is destroyed), Vaal Cultivation Orb
  (uniques), Crystallised Corruption (gems), Vaal Siphoner (corrupted rare jewellery), Orbs of Sacrifice
  (trade a random explicit mod for an upgraded corruption enchantment).
- Corruption enchantment pools per class: `poe2db_mods.py <Class> --section corrupted`. 1.0 removed
  poison chance from corruption implicits.
- Rule: everything else first, Vaal last, and only if the item is still fine after a 3-mod reroll or
  you are deliberately gambling.

---

## 12. Hinekora's Lock and Mirror

- Hinekora's Lock puts the item in a "foreseeing" state: hovering the item with a currency shows the
  exact result that currency would give. Using any currency (or modifying the item at all - sockets,
  quality, enchant, reveal) consumes the foresight. Different currency tiers show different results, and
  active omens are respected. It cannot preview Well of Souls reveals or benches. Not usable on
  corrupted, sanctified or mirrored items. The state persists through trade.
- It is priced like a chase item (order of 100 Divines in week one). Only worth it for a single
  all-or-nothing click on a mirror-tier item (final exalt, annul, Vaal, sanctify): look, and if the
  preview is bad, burn the preview on something harmless (e.g. re-instilling an amulet) and lock again.
- Mirror of Kalandra copies an item; the copy is Mirrored and cannot be modified.

---

## 13. Benches, salvage, removed or disabled systems

- Forgemaster's Bench (renamed from Reforging Bench in 1.0): the three-for-one recombination of
  identical-type items (3 rares of a base -> 1 new, 3 jewels / amulets of different types -> another,
  Legacy rune recipes, etc.) and the place where Forgemarks are reforged.
- Salvage bench: shards from socketed / quality items. Disenchant vendors: Transmutation / Regal /
  Chance shards.
- The Hooded One: reshapes a skill or support gem into an uncut gem of the same level for gold.
- **Recombinator: disabled since 0.5.0** (Omen of Recombination removed). Ignore any recipe that uses
  it unless a later patch re-enables it.
- Not in PoE 2: Scouring, Alteration, Chromatic, Fusing, Regret orbs; crafting bench "meta-mods".
