#!/usr/bin/env python3
"""Live modifier pools for a Path of Exile 2 item class, straight from poe2db.tw (datamined game data).

Answers the questions every craft plan starts with:
  * which mods can roll on this base, on which side (prefix / suffix)
  * what item level each tier needs
  * how likely one random added mod is to be the one you want

Usage:
    python poe2db_mods.py --list-classes
    python poe2db_mods.py Bows --ilvl 82
    python poe2db_mods.py Bows --ilvl 82 --tiers --side prefix
    python poe2db_mods.py Bows --ilvl 82 --minlvl 50 --side prefix --want "increased Physical Damage:2"
    python poe2db_mods.py Body_Armours_str --ilvl 81 --have "maximum Life" --want "Armour:3"
    python poe2db_mods.py Rings --section desecrated
    python poe2db_mods.py Bows --section bloodmark
    python poe2db_mods.py Bows --section perfect_essence     # guaranteed mods: side + family, no odds
    python poe2db_mods.py Bows --bases                       # base types: stats, level, implicit

Arguments:
    CLASS            poe2db page slug: Bows, Wands, Staves, Rings, Amulets, Belts, Quivers, Foci,
                     Body_Armours_str, Helmets_dex_int, Gloves_int, Boots_dex ... (see --list-classes)
    --ilvl N         item level of the base (default 82). Tiers above it cannot roll.
    --minlvl N       minimum modifier level of the currency: Greater Exalt/Regal/Chaos 35, Perfect 50,
                     Greater Transmute/Augment 44, Perfect 70, Greater Forgemark 35, Perfect Forgemark 50.
    --side S         prefix | suffix | any  (use prefix/suffix when the other side is full or an
                     omen such as Sinistral/Dextral Exaltation forces the side)
    --have TEXT      mod already on the item (substring of its text or family). Repeatable. Its whole
                     family is removed from the pool, because one family can only appear once.
    --want TEXT[:T]  mod you are fishing for (substring), optionally "tier T or better". Repeatable.
                     Prints the chance that ONE random added mod is a hit, and the average number of
                     attempts. Multiple --want are treated as "any of these".
    --section NAME   normal (default) | desecrated | bloodmark | essence | perfect_essence | corrupted
    --tiers          print every tier instead of one line per mod family
    --bases          list the base types of the class (damage/defences, level requirement, implicit)
    --json           machine-readable output

How the odds are computed: chance = weight of matching eligible mods / weight of all eligible mods
on the allowed side(s). That is the standard weighted-pool model (same as Craft of Exile).

Caveats to pass on to the user:
  * PoE 2 does not ship weights in the client. poe2db/Craft of Exile weights are community-derived
    estimates; mods flagged "weight?" have placeholder weights (new or special mods) - odds involving
    them are unknown, say so instead of quoting a number.
  * --minlvl keeps a family's best available tier if the floor would remove the family entirely
    (the in-game rule says the floor does not exclude a modifier type outright). That reading is an
    interpretation, not tested in game: families printed with "below floor" are the uncertain ones.
  * --have / --want match substrings of the mod text or the family name (shown in [brackets]).
    A short word such as "Accuracy" can match several families - use the family name to be exact.
  * Sections with guaranteed mods (essence, perfect_essence) have no weights: they are listed with
    side and family only. The family tells you what the essence mod conflicts with.
"""
import argparse
import html
import json
import re
import sys
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UA = {"User-Agent": "Mozilla/5.0 (compatible; poe2-crafting-skill)"}
BASE = "https://poe2db.tw/us/"
SIDE = {"1": "prefix", "2": "suffix"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")


def clean(s):
    s = re.sub(r"<br\s*/?>", " / ", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"\s+", " ", s.replace("—", "-")).strip()


def bases(slug):
    """Base types listed on the class page: name, properties, requirement, implicit."""
    h = fetch(BASE + slug)
    out, seen = [], set()
    pat = re.compile(r'<a class="whiteitem[^"]*"[^>]*href="([^"]+)">([^<]+)</a><div>(.*?)</div></div></div></div>', re.S)
    for href, name, body in pat.findall(h):
        if name in seen:
            continue
        seen.add(name)
        body += "</div>"
        props = [clean(x) for x in re.findall(r'<div class="property">(.*?)</div>', body, re.S)]
        req = [clean(x) for x in re.findall(r'<div class="requirements">(.*?)</div>', body, re.S)]
        imp = [clean(x) for x in re.findall(r'<div class="implicitMod">(.*?)</div>', body, re.S)]
        out.append((name, props, req, imp))
    if not out:
        raise SystemExit(f"No base types found on {BASE}{slug} - open the page in a browser instead.")
    print(f"{slug}: {len(out)} base types (source {BASE}{slug})")
    print("Higher level requirement = later base with better stats. Runeforged/Runemastered variants are upgrades of a base.\n")
    for name, props, req, imp in out:
        line = f"{name:34} " + " | ".join(props)
        if req:
            line += " | " + req[0]
        print(line)
        for x in imp:
            print(f"{'':34} implicit: {x}")


def load(slug):
    h = fetch(BASE + slug)
    i = h.find("new ModsView(")
    if i < 0:
        raise SystemExit(
            f"No modifier data on {BASE}{slug}. Check the slug with --list-classes "
            "(armour pages need an attribute suffix, e.g. Body_Armours_str_dex)."
        )
    data, _ = json.JSONDecoder().raw_decode(h, i + len("new ModsView("))
    return data


def list_classes():
    h = fetch(BASE + "Modifiers")
    seen = set()
    for href, label in re.findall(r'href="(?:/us/)?([A-Za-z_\-]+)#ModifiersCalc"[^>]*>([^<]{2,40})<', h):
        if href in seen:
            continue
        seen.add(href)
        print(f"{href:32} {label.strip()}")
    for extra in ("Waystones_low_tier", "Waystones_mid_tier", "Waystones_top_tier"):
        print(f"{extra:32} (waystone modifiers)")
    if not seen:
        print("Could not read the class list; open https://poe2db.tw/us/Modifiers in a browser instead.")


def rows_for(data, section):
    rows = []
    for m in data.get(section) or []:
        try:
            w = int(float(m.get("DropChance") or 0))
        except (TypeError, ValueError):
            w = 0
        rows.append({
            "side": SIDE.get(str(m.get("ModGenerationTypeID")), "other"),
            "families": tuple(m.get("ModFamilyList") or []),
            "level": int(m.get("Level") or 0),
            "weight": w,
            "text": clean(m.get("str")),
            "name": clean(m.get("Name")),
            "code": m.get("Code") or "",
            "tags": [clean(t) for t in m.get("mod_no") or []],
        })
    return rows


def add_tiers(rows):
    """Tier 1 = highest required level within a (side, family) group."""
    groups = {}
    for r in rows:
        groups.setdefault((r["side"], r["families"]), []).append(r)
    for g in groups.values():
        g.sort(key=lambda r: -r["level"])
        for n, r in enumerate(g, 1):
            r["tier"] = n
            r["tiers_total"] = len(g)
            r["placeholder"] = all(x["weight"] <= 1 for x in g)
    return groups


def matches(r, text):
    t = text.lower()
    return t in r["text"].lower() or any(t in f.lower() for f in r["families"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cls", nargs="?")
    ap.add_argument("--list-classes", action="store_true")
    ap.add_argument("--ilvl", type=int, default=82)
    ap.add_argument("--minlvl", type=int, default=0)
    ap.add_argument("--side", choices=["prefix", "suffix", "any"], default="any")
    ap.add_argument("--have", action="append", default=[])
    ap.add_argument("--want", action="append", default=[])
    ap.add_argument("--section", default="normal")
    ap.add_argument("--tiers", action="store_true")
    ap.add_argument("--bases", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.list_classes:
        list_classes()
        return 0
    if not a.cls:
        ap.error("CLASS is required (or use --list-classes)")
    if a.bases:
        bases(a.cls)
        return 0

    data = load(a.cls)
    rows = rows_for(data, a.section)
    if not rows:
        avail = [k for k, v in data.items() if isinstance(v, list) and v]
        raise SystemExit(f"Section '{a.section}' is empty for {a.cls}. Non-empty sections: {', '.join(avail)}")
    groups = add_tiers(rows)

    def fam_label(r):
        return "[" + "+".join(r["families"]) + "]"

    # Guaranteed-mod sections (essences): no weights, so list side / level / family and stop.
    if all(r["weight"] <= 0 for r in rows):
        print(f"{a.cls} | section={a.section} | guaranteed modifiers (no weights, no odds)")
        print(f"source: {BASE}{a.cls}#ModifiersCalc")
        print("The [family] is what the mod conflicts with: an item cannot hold two mods of one family.\n")
        shown = [r for r in rows if a.side == "any" or r["side"] == a.side]
        if a.json:
            print(json.dumps(shown, indent=1))
            return 0
        for r in sorted(shown, key=lambda r: (r["side"], r["name"], r["level"])):
            print(f"{r['side']:6} lvl {r['level']:>2}  {r['name']:34} {r['text']}  {fam_label(r)}")
        return 0

    # families already on the item cannot roll again
    blocked = set()
    for h in a.have:
        hit = [r for r in rows if matches(r, h)]
        if not hit:
            print(f"warning: --have '{h}' matched nothing", file=sys.stderr)
        fams_hit = {r["families"] for r in hit}
        if len(fams_hit) > 1:
            print(f"note: --have '{h}' matched {len(fams_hit)} families: "
                  + ", ".join(sorted("+".join(f) for f in fams_hit))
                  + " (use the exact family name to narrow it)", file=sys.stderr)
        for r in hit:
            blocked.update(r["families"])

    def eligible(r):
        if r["level"] > a.ilvl or r["weight"] <= 0:
            return False
        if a.side != "any" and r["side"] != a.side:
            return False
        if blocked.intersection(r["families"]):
            return False
        return True

    pool = [r for r in rows if eligible(r)]
    for r in pool:
        r["below_floor"] = False
    if a.minlvl:
        kept = []
        for key in {(r["side"], r["families"]) for r in pool}:
            fam = [r for r in pool if (r["side"], r["families"]) == key]
            above = [r for r in fam if r["level"] >= a.minlvl]
            if above:
                kept.extend(above)
            else:
                best = max(fam, key=lambda r: r["level"])
                best["below_floor"] = True
                kept.append(best)
        pool = kept
    total = sum(r["weight"] for r in pool) or 1
    side_total = {}
    for r in pool:
        side_total[r["side"]] = side_total.get(r["side"], 0) + r["weight"]
    has_placeholder = any(r["placeholder"] for r in pool)

    wants = []
    for w in a.want:
        text, _, tier = w.partition(":")
        tier = int(tier) if tier.strip().isdigit() else None
        hits = [r for r in pool if matches(r, text) and (tier is None or r["tier"] <= tier)]
        wants.append({"want": w, "hits": hits})

    if a.json:
        print(json.dumps({
            "class": a.cls, "section": a.section, "ilvl": a.ilvl, "minlvl": a.minlvl, "side": a.side,
            "pool_weight": total, "pool": pool,
            "wants": [{"want": w["want"], "weight": sum(r["weight"] for r in w["hits"]),
                       "chance": (None if any(r["placeholder"] for r in w["hits"])
                                  else sum(r["weight"] for r in w["hits"]) / total)} for w in wants],
        }, indent=1))
        return 0

    print(f"{a.cls} | section={a.section} | ilvl {a.ilvl}"
          + (f" | min modifier level {a.minlvl}" if a.minlvl else "")
          + (f" | side={a.side}" if a.side != "any" else "")
          + (f" | already on item: {', '.join(a.have)}" if a.have else ""))
    print(f"source: {BASE}{a.cls}#ModifiersCalc")
    print("columns: tier shown / tiers in family, item level the family's T1 needs, weight, share of that side's pool")
    if has_placeholder:
        print("'weight?' = placeholder weight (new or special mod): its real odds are unknown, and shares of"
              " other mods in the same pool are slightly overstated.")
    print()

    special = a.section in ("desecrated", "bloodmark")
    for side in ("prefix", "suffix", "other"):
        side_rows = [r for r in pool if r["side"] == side]
        if not side_rows:
            continue
        st = side_total[side]
        print(f"== {side.upper()} pool: weight {st} ({100 * st / total:.1f}% of an unrestricted add) ==")
        if a.tiers:
            print(f"{'T':>3} {'lvl':>4} {'weight':>7} {'side%':>6}  mod")
            for r in sorted(side_rows, key=lambda r: (r["families"], r["tier"])):
                flag = " weight?" if r["placeholder"] else ""
                flag += " (below floor)" if r["below_floor"] else ""
                src = f" <{r['name']}>" if special and r["name"] else ""
                print(f"T{r['tier']:<2} {r['level']:>4} {r['weight']:>7} {100 * r['weight'] / st:>5.1f}%  "
                      f"{r['text']}  {fam_label(r)}{src}{flag}")
        else:
            print(f"{'tier':>6} {'T1 lvl':>6} {'weight':>7} {'side%':>6}  best tier available at this ilvl  [family]")
            fams = {}
            for r in side_rows:
                fams.setdefault(r["families"], []).append(r)
            for fam, rs in sorted(fams.items(), key=lambda kv: -sum(r["weight"] for r in kv[1])):
                best = min(rs, key=lambda r: r["tier"])
                t1 = max(x["level"] for x in groups[(side, fam)])
                w = sum(r["weight"] for r in rs)
                flag = " weight?" if best["placeholder"] else ""
                flag += " (below floor)" if best["below_floor"] else ""
                src = f" <{best['name']}>" if special and best["name"] else ""
                tier = f"T{best['tier']}/{best['tiers_total']}"
                print(f"{tier:>6} {t1:>6} {w:>7} {100 * w / st:>5.1f}%  {best['text']}  {fam_label(best)}{src}{flag}")
        print()

    for w in wants:
        hw = sum(r["weight"] for r in w["hits"])
        if not w["hits"]:
            print(f"WANT '{w['want']}': no eligible mod matches (wrong side, tier needs a higher ilvl, or family already on item)")
            continue
        fams_hit = sorted({"+".join(r["families"]) for r in w["hits"]})
        if any(r["placeholder"] for r in w["hits"]):
            print(f"WANT '{w['want']}': odds UNKNOWN - this mod has a placeholder weight. Do not quote a percentage.")
        else:
            p = hw / total
            print(f"WANT '{w['want']}': {100 * p:.2f}% per added mod  (~1 in {1 / p:.1f})")
        if len(fams_hit) > 1:
            print(f"      matched {len(fams_hit)} families: {', '.join(fams_hit)} - narrow the text or use the family name if that is not intended")
        for r in sorted(w["hits"], key=lambda r: (r["families"], r["tier"])):
            print(f"      T{r['tier']} lvl {r['level']} weight {r['weight']}: {r['text']}  {fam_label(r)}")
    if len(wants) > 1:
        seen, hw, unknown = set(), 0, False
        for w in wants:
            for r in w["hits"]:
                if id(r) not in seen:
                    seen.add(id(r))
                    hw += r["weight"]
                    unknown = unknown or r["placeholder"]
        if hw and not unknown:
            print(f"ANY of the wanted mods: {100 * hw / total:.2f}% per added mod (~1 in {total / hw:.1f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
