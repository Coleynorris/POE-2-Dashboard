# PoE 2 crafting playbook (1.0.0)

How to turn the rules in `mechanics.md` into a plan. Recipes here are templates: before presenting one,
plug in the user's actual base and target mods, confirm sides / item levels / odds with
`scripts/poe2db_mods.py`, and price the steps with `scripts/poe2db_price.py`.

## Contents
1. The five decisions behind every craft
2. Core techniques
3. Recipes by stage (campaign -> early maps -> mid budget -> endgame)
4. Slot notes
5. Odds and cost: how to estimate
6. Buy or craft, and when to stop
7. Mistakes that brick items
8. Profit crafting

---

## 1. The five decisions behind every craft

1. **Target.** Which 3 prefixes and 3 suffixes, and which of them are must-have vs nice-to-have. Most
   builds need 2-3 specific mods and "anything decent" in the rest. Chasing six perfect mods multiplies
   cost by orders of magnitude; say what each extra requirement costs.
2. **Base and item level.** The best base type for the build, at an ilvl that allows every target tier
   (check each one; 82 covers everything, 81 covers most). A lower ilvl is sometimes *better*: it removes
   high tiers you do not need from other families and raises your odds on a mod whose top tier is low.
3. **The hard mod.** Find the lowest-probability must-have (lowest weight share on its side). The whole
   plan is built around getting that mod cheaply and then protecting it: roll it first on a magic item,
   buy a base that already has it, fracture it, or get it deterministically (essence, alloy,
   desecration with a lich omen, Bloodvial).
4. **Deterministic sources first.** For each target mod ask: is there an essence / alloy / desecrated /
   bloodmark version? One crafted mod per item, one desecrated mod, one Bloodmark, so assign those three
   "guaranteed" slots to the mods that are hardest to roll naturally.
5. **Order of operations.** Cheap and reversible before expensive and permanent:
   isolate on magic -> regal/essence -> remove junk while the item is cheap -> fracture (optional) ->
   fill with side-forced exalts -> desecrate -> crafted mod swap -> quality + sockets -> Divine ->
   (optional) sanctify or Vaal. Never spend an expensive consumable to fix something a cheap one could.

---

## 2. Core techniques

**A. Magic-stage isolation (cheapest way to get the hard mod).**
Normal base -> Transmutation (Perfect on ilvl 70+ for high tiers) -> check. Miss: there is no Alteration
orb, so either Augment for a second chance on the other side or take a fresh white base (white bases are
cheap; buy them in bulk). Hit: Augment only if the second mod helps or is on the side you plan to
overwrite. Then Regal (random 3rd) or a Lesser/normal/Greater Essence (guaranteed 3rd).
A magic item with one great mod and nothing else is also the best input for an essence, because the
essence result then has exactly two mods you chose.

**B. Side locking.** A full side cannot receive mods and omens can restrict removals to one side.
Finish one side completely, then work the other with Sinistral/Dextral versions of Exaltation,
Annulment, Erasure, Crystallisation and Necromancy. Anything that "makes room" can then only hit the
side you are still working on. State the side of every mod in the plan.

**C. Exalt + annul loop on one side.** With the other side finished (or fractured): side-forced Exalted
Orb (Perfect on ilvl 50+ bases to cut low tiers) -> if the result is bad, side-forced Annulment. The
annul removes a random mod *on that side*, so the loop is only safe when every other mod on that side is
fractured or equally disposable. Risk per annul = (good unfractured mods on that side) / (all mods on
that side).

**D. Whittling.** Omen of Whittling + Chaos removes the lowest-*modifier-level* mod and adds a random
one. Use it when the junk mod is also the lowest-level mod (check the highlight). It repeats well: if
the new mod is again low-level junk it is again the next target; once every mod on the item is high
level, Whittling starts eating good mods - stop then. Perfect Chaos (min mod level 50) keeps the
replacement high, which also ends the loop sooner. Combine with Erasure? No - one omen per Chaos trigger.

**E. Desecrate + retry loop.** Open slot on the wanted side -> bone (Ancient for a level 40 floor on
ordinary options) with Necromancy (side) and, on weapons/jewellery, a lich omen (family) -> reveal at the
Well with Abyssal Echoes active (one reroll) -> if nothing fits, Omen of Light + Annulment removes only
the desecrated mod -> repeat. Cost per cycle = bone + omens; nothing else on the item is at risk.
That makes desecration the safest way to fill a 5th/6th mod, so plan to leave it for last.

**F. Targeted swap.** Perfect Essence / Alloy with Sinistral or Dextral Crystallisation: removes a mod
from the chosen side and adds the guaranteed crafted mod. Deterministic when the chosen side has exactly
one removable (non-fractured) mod; otherwise 1/n. Typical use: finish prefixes, put one sacrificial filler
on the suffix side, then swap that filler for the essence mod.

**G. Fracture first.** Get to exactly 4 fracturable mods with the hard mod among them (25%), as many of
the other three acceptable as possible. If it hits: annul / chaos everything else freely forever. If it
misses on a cheap base: sell or discard. Since 1.0 a desecrated mod no longer counts as the 4th; use a
real exalt. Fracturing closes the item to Forgemarks.

**H. Forgemark finish (1.0).** For an item with good mods plus 1-3 dead ones and no fracture yet: mark
all dead mods (Greater/Perfect material on high-ilvl bases, add a Bloodvial on the worst suffix for an
exclusive mod), reforge once. Every marked slot becomes a random *locked* mod. Good outcome: done or
nearly done. Bad outcome: the bad roll is permanent, so the item's ceiling drops. Use it where a random
mod of level 35+/50+ is acceptable in those slots, not where a specific mod is required. After the
reforge the unmarked mods can still be worked with chaos/exalt/annul - and annuls are now safer because
the fractured mods cannot be hit.

**I. Homogenising / Catalysing exalts.** Shrink the pool instead of rolling the whole side:
Homogenising needs the item to currently hold only mods whose tags match what you want next; Catalysing
needs catalyst quality of the wanted type on a ring/amulet. Check the tag list on poe2db (tags print in
`--json` output) and simulate in Craft of Exile; these are where mistakes about "type" are easy.

**J. Hinekora's Lock** on the single riskiest click of a mirror-tier item only (see mechanics 12).

---

## 3. Recipes by stage

### Campaign and levelling (spend almost nothing)
- Weapon every ~10 levels: newest white base -> Transmute -> (junk? new base) -> Augment -> Regal, or a
  Lesser/normal Essence of Abrasion / Flames / Ice / Electricity / Sorcery for a guaranteed damage mod ->
  whetstones/etchers for quality -> Exalt only if spare.
- Sanguar Resin / Thread / Oil (Upgrading Forgemarks, Acts 1-2; called Crimson Copper / Leather / Silver
  before 1.0.0c): put on the damage prefix of the
  campaign weapon and reforge for a guaranteed tier-up. They stop being usable on higher-level items, so
  use them, do not hoard.
- Crimson Iron / Scarlet Hide / Vermilion Gold from castle treasuries: on a levelling rare, mark the 1-3
  worst mods and reforge. A random locked mod beats a dead one at this stage.
- Resist fixing: Lesser/normal Essence of Insulation / Thawing / Grounding on a magic armour/jewellery
  piece. Life: Essence of the Body. Fluxes now convert one random resistance - only use when the item
  has a single off-element resist.
- Do not spend: Divine, Annulment, Fracturing, Vaal, Greater/Perfect orbs, omens. Sell or bank them.
- Salvage socketed/quality gear instead of vendoring.

### Early maps (budget: a few Exalts to ~1 Divine)
"Essence + exalt" rare:
1. ilvl 75+ base of the right type (white or magic).
2. Technique A to get one good mod, or buy a magic base with a T1-T2 mod already on it.
3. Greater Essence for the second key mod (-> Rare, 2 chosen mods + whatever was on the magic item).
4. Exalt to 4-5 mods, using Sinistral/Dextral Exaltation only when one specific side matters (omens cost
   more than exalts here; often it is cheaper to accept either side).
5. Desecrate the last slot (Preserved bone, no omens) and pick the best of three.
6. Quality, sockets, runes. No Divine unless a key roll is at the bottom of its range.
Alternative: buy a rare with 3 good mods and open slots for the price of the crafting materials; early
league this is usually cheaper than crafting from white.

### Mid budget, omens expensive: locked-side, no-removal route
Price the removal tools first (`poe2db_price.py "Omen of Whittling" "Omen of Light" "Fracturing Orb"
"Orb of Annulment"`). When each of them costs a Divine or more - the case in 1.0 launch week, at 2-4
Divine apiece - a loop that removes mods eats a 30 Divine budget in a handful of misses. Use a route
in which nothing is ever removed, so no mod you paid for can be lost:
1. Roll the hard mod on a **magic** base (technique A): Greater / Perfect Transmute on white ilvl 75+
   bases until it shows at the tier you want. A magic item holds one prefix and one suffix, so an
   Augment on a one-mod magic item always adds the other side.
2. Greater Essence -> Rare with a guaranteed mod. Check its side and family first
   (`--section essence`): it must not share a family with a mod you still plan to add.
3. Fill the hard mod's side completely with chosen mods: the essence mod if it is on that side, and a
   desecrated mod forced there with Sinistral / Dextral Necromancy (+ a lich omen if you want one
   lich's pool). Three mods on that side = the side is locked; no exalt can land there any more.
4. Perfect Exalts now land only on the open side. Run `--want` on that side with the families already
   present passed as `--have` to quote the odds per exalt.
5. Open side came out bad? Do not annul. Mark the dud mods with Perfect Forgemarks and reforge once
   (technique H), or sell the item as a "three good suffixes, open prefixes" base and start again.
This route trades peak quality for a bounded cost: expect a finished item with four or five good mods,
not six.

### Mid budget, omens affordable (roughly 5-50 Divine): fracture workflow
Only when the fracture + removal tools together cost clearly less than the gap between the base and
the finished item; otherwise use the route above.
1. Buy or roll a base that already has the hard mod at T1/T2 and exactly 4 fracturable mods (search the
   trade site for the mod + "4 mods"; verify with Alt that none is desecrated).
2. Fracturing Orb: 25% to lock the hard mod. Budget four bases on average.
3. Annul down / Whittle junk. The fractured mod is safe.
4. Get the best mod of the *opposite* side by Chaos spam or side-forced exalt/annul (technique C).
5. Add a filler on the fractured side, then swap it with a Perfect Essence under the matching
   Crystallisation omen (technique F), or keep exalting that side.
6. Fill remaining slots with Perfect Exalts (Greater Exaltation when two slots are open on the side you
   want and the pool is friendly).
7. Last slot: desecrate with the retry loop (technique E).
8. Quality, sockets, Divine if the key rolls are low.

### Forgemark route (1.0, any budget, items that never got fractured)
1. Start from a rare with 2-3 strong mods (bought, dropped or crafted) on an ilvl that suits the
   material: basic marks for campaign/early gear, Greater (floor 35) for ilvl 65+ maps gear, Perfect
   (floor 50) for ilvl 75-82.
2. Decide the marks: every dead mod; plus optionally a Bloodvial on the weakest suffix if the class has
   a Bloodmark you want (list them first).
3. Before marking, do everything that needs an unfractured item (there is no way back).
4. Reforge once. Evaluate. Fill any open slot with exalt / essence / desecration; annulling a missed
   exalt is safe when the rest of that side is fractured.
Worked example from a launch-week guide [guide]: ilvl 82 belt with T1 life + two resists kept, flat
armour prefix marked with Incurable Hide, weak suffix marked with Bloodvial of Sevira (fishing "+1 Charm
Slot", about 1 in 9 by naive equal weighting), one reforge, then exalt the open prefix.

### Endgame / high budget (50+ Divine)
Sequence used by top-end crafts, combining everything:
1. ilvl 81-82 best-in-class base, often bought already fractured with the hard mod (cheaper than
   fracturing yourself when sellers under-price the base).
2. Build the fractured mod's side to three good mods: Perfect Exalt + side omen, annul misses with the
   side annul omen (safe once the only other mods on that side are fractured or wanted-but-replaceable -
   compute the risk each time).
3. Build the other side the same way, or Whittle while the junk is the lowest-level mod.
4. Crafted slot: Perfect Essence / Alloy via Crystallisation onto a sacrificial filler.
5. Desecrated slot last, with Necromancy + lich omen + Abyssal Echoes; Light + Annul to retry.
6. Quality to cap, sockets, best runes/soul cores.
7. Divine until the important rolls are near max (fractured mods do not reroll - check their roll
   before buying the base).
8. Optional gamble, eyes open: Sanctification (0.78-1.22x per mod, locks the item) or Vaal (1/4 chance
   to reroll up to three mods). Hinekora's Lock first if the item is worth far more than the lock.

---

## 4. Slot notes (1.0)

- **Martial weapons**: DPS comes from the three damage prefixes (flat phys, % phys, hybrid, flat
  elemental) plus attack speed and crit suffixes. Crit on weapons is now a local *increased* crit mod
  (T1 57-66%), so high base-crit bases gained value. Two-handers were normalised to about 1.3x a
  one-hander. Quality multiplies physical damage: always cap it.
- **Caster weapons** (wand / staff / focus): + spell skill levels moved to **prefixes** and were cut
  (staff up to +4 all / +5 tagged, wand +3 / +4, focus +1), and the spell/elemental damage prefixes now
  give *more* damage. All the key mods now compete for three prefix slots; suffixes got 13 new wand/staff
  options. Old "gem level suffix" recipes are dead.
- **Body armour**: T1 life is +225-250 (up from +200-214). No exclusive desecrated prefixes on armour
  slots, so desecrate a suffix there.
- **Gloves**: can roll crit chance, no longer crit damage bonus.
- **Amulets / rings**: amulet spell damage T1 39-45%, ring elemental/chaos damage 35-40%, jewellery cast
  speed T1 cut to 21-24%. Catalysts + Catalysing Exaltation apply here. Rithva / Sevira Bloodvials apply.
- **Belts**: new flask-charge prefix (up to ~0.6/s); charm-slot implicit now +1-2; Sevira Bloodmark can
  give +1 Charm Slot.
- **Jewels**: 2+2 affixes; crit chance, bleed chance, blind, daze, incision and weapon-specific attack
  speed removed from the pool; radius jewels 30% smaller. The Liquid Contempt "+1 prefix/suffix" is now
  fractured, and corruption can add a mod beyond the limit. Raw Bloodstone = Forgemark for jewels.
- **Minion gear**: +Minion skill levels on helmets/sceptres/foci are the chase; the Foci Amanamu version
  is now a +1 prefix.

---

## 5. Odds and cost: how to estimate

Per click: `p = weight of acceptable outcomes / weight of everything eligible` (after ilvl cap, min mod
level, side restriction, and removing families already on the item). `scripts/poe2db_mods.py` prints
this with `--want`. Then:
- Expected attempts to hit = 1/p. Chance to have hit within n tries = 1 - (1-p)^n. Quote the median
  (about 0.69/p tries) and a bad-luck figure (about 3/p tries covers 95%) for expensive loops - people
  remember the average and then run out of currency at 2x.
- Loop cost = attempts x (currency + omen per attempt) + cost of undoing a miss.
- Risky removals: chance to lose a good mod = good removable mods / all removable mods in scope.
- Fracture: 1 / fracturable mods. Desecration reveal: three draws with one reroll; exclusive-mod weights
  are unknown, so give ranges or say "unknown, typically a handful of cycles".
- Compare methods by cost per hit = price / p. Example (14 Dec 2026, ilvl 60 gloves, suffixes full,
  two open prefixes): Exalt 1 Ex, any life 30% -> 3.3 Ex per hit; Gnawed Rib 2.6 Ex, best of 3 ->
  1 - 0.7^3 = 66% -> 3.9 Ex per hit, but a miss still lets you pick the least bad option, and the bone
  plus an Exalt on the second prefix gives two chances. On an ilvl 28 ring the same check favoured
  Exalts (Gnawed Collarbone 5.9 Ex, ~36% vs Exalt 1 Ex, ~14%). Always run the numbers; the answer
  differs per item.
- Total = base + sum of step costs, in Exalts and Divines at today's ratios, with the date.
- Bases and finished items have no exchange price. If you cannot read the trade site, give the total
  as "consumables X + N bases at the price you see", say how many bases the plan burns on average,
  and give the user the exact trade filters. Do not invent a base price.

For anything with branching (annul loops, whittling, multi-step routes) do not trust mental math: run
it in the Craft of Exile beta simulator (see `sources.md`) or write a quick Monte Carlo using the pools
from `poe2db_mods.py --json` (about 20,000 runs is enough and finishes within a tool timeout; fetch
each pool once and reuse it). If neither is possible, give the plan with per-step odds and mark the
total as a rough estimate.

---

## 6. Buy or craft, and when to stop

- Price the finished target on the trade site first. If comparable items sell for less than the
  expected crafting cost, say "buy it" - that is a correct crafting answer.
- Price the *intermediate* states too (fractured base, 3-mod base). Buying one step ahead is often the
  best value, and selling a half-finished item is a legitimate exit.
- Define the stop-loss before starting: "if the fracture misses twice / after N Divines, stop and sell".
- Stop when the item is better than what the build needs. Each additional required mod roughly
  multiplies cost; the last 5% of an item costs more than the first 95%.
- Week one of a league: omens and Perfect orbs are scarce and prices move daily (Abyssal omens became
  rarer in 1.0). Cheap routes (essence, plain exalts, desecration without omens, Forgemarks) are
  relatively stronger early; omen-heavy routes get cheaper later.

---

## 7. Mistakes that brick items

- Exalting with both sides open when only one side is acceptable.
- Annulling without a side omen while good mods are exposed; or with a forgotten omen still active.
- Using Whittling without checking which mod is highlighted.
- Fracturing with 5-6 mods, or counting a desecrated mod toward the four (1.0).
- Desecrating a full item (a random mod is removed) or forgetting only one desecration is allowed.
- Forgemarking a mod you wanted to keep, or reforging before finishing steps that need an unfractured
  item; using a basic (no floor) Forgemark on an endgame base.
- Using Essence of the Breach expecting to strip the quality mod later (it is fractured now).
- Planning two essence mods on one item (one crafted mod per item).
- Using a Flux on an item with several convertible resists (it picks one at random).
- Greater/Perfect orbs on a base below the level floor (unusable) or on a low-ilvl base (no benefit).
- Alchemy on a good magic item (it wipes the mods).
- Divine before the item is finished; Vaal or Sanctify before quality and sockets.
- Crafting on an ilvl that cannot roll the tier you want; or on the wrong attribute base.
- Following a pre-1.0 guide: Recombinator steps, gem-level suffixes on caster weapons, crit damage on
  gloves, 40% quality cap, "any 4 mods" fracturing, flux converting all resists.

---

## 8. Profit crafting

Principles: craft what many builds buy (movement-speed boots with resists, life+resist armour, +skill
level weapons/amulets, crit gloves in 1.0), with cheap deterministic steps, and sell at each stage.
- Essence + desecration on ilvl 80+ bases for commonly searched 3-4 mod combinations. [guide] claims
  4-5 Div in for ~20 Div out when tiers line up; verify against live listings before scaling.
- Fracture sniping: buy 4-mod rares that already carry one T1 chase mod, fracture (25%), sell the
  fractured base to finishers. Since 1.0, check that all four mods are fracturable.
- Sell the pieces you will not use: omens (pricier in 1.0), spare essences, Perfect orbs, Bloodvials.
- New-in-1.0 demand: crit chance gloves, caster weapons with level + "more damage" prefixes, belts with
  flask-charge prefix or Sevira "+1 Charm Slot", jewels for Duelist/Shadow archetypes.
- Sanctifying +skill-level items for the rare upward tick is a pure gamble; only on items where the
  base value survives a bad roll.
- Always check sold-comparable prices and the cost of every input the same day; early-league prices
  swing 30-60% in 24h.
