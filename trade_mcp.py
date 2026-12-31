"""poe2trade: read-only MCP server for the dashboard chat - real listings from the official PoE 2 trade site.

One tool, trade_search: it builds a search from plain filters, runs it with the trade site's public API (no login,
the same client and pacing as the dashboard's Prices tab, see prices.py) and returns the cheapest online listings
with their modifiers, defences and price, plus the link to open the same search on the trade site.

It only reads. It cannot log in, message a seller, or buy anything.
"""
from __future__ import annotations

import re
import time
import urllib.parse

from mcp.server.mcpserver import MCPServer

import prices
import settings
import trade

MAX_WAIT = 25          # seconds a call may wait for the trade site's pacing before it gives up and says so
CURRENCIES = ("exalted", "divine", "chaos")

mcp = MCPServer(
    name="poe2trade",
    title="Path of Exile 2 trade search (read-only)",
    instructions=(
        "Real listings from the official Path of Exile 2 trade site for the dashboard's league, sorted cheapest "
        "first. Read-only: it never logs in, messages sellers or buys. The trade site allows few searches per "
        "minute, so plan one good search instead of many small ones; each listing shows the item's full text so "
        "you can check it in Path of Building (pob equip_item_raw) before recommending it."
    ),
)

_cats: dict[str, tuple[str, str]] | None = None
_too_many = 99         # filters in one search the site called too complex (it allows fewer without a login)


def _categories() -> dict[str, tuple[str, str]]:
    """{lower-case label: (id, label)} from the trade site's own filter list (cached a week)."""
    global _cats
    if _cats is None:
        data = trade._load(trade.FILTERS_FILE, f"{prices.TRADE}/data/filters")
        _cats = {}
        for g in data.get("result", []):
            for f in g.get("filters", []):
                if f.get("id") == "category":
                    for o in f["option"]["options"]:
                        if o.get("id"):
                            _cats[o["text"].lower()] = (o["id"], o["text"])
    return _cats


def _category(text: str) -> tuple[str, str]:
    cats = _categories()
    t = trade.TYPE_ALIAS.get(text.strip().lower(), text.strip().lower())
    for key in (t, "any " + t, t.rstrip("s"), "any " + t.rstrip("s")):
        if key in cats:
            return cats[key]
    raise ValueError(f"Unknown category '{text}'. Known: " + ", ".join(sorted(v[1] for v in cats.values())))


def _stat(text: str, cat: str | None) -> tuple[list[str], str]:
    """A modifier line (numbers optional: '+40% to Fire Resistance' or '+#% total to Fire Resistance')
    -> (trade stat ids: the line can be ordinary, fractured, crafted or desecrated; the text it matched). Pseudo totals first, then normal modifiers."""
    tpl, _ = trade._template(text.replace("+#", "#"))
    ids = trade._find(tpl, ["pseudo"], []) or trade._find("+" + tpl, ["pseudo"], [])  # pseudo lines keep their '+'
    if not ids:
        r = trade.match_line(text, "explicit", cat)
        ids = r["ids"] if r["matched"] else []
        if r["matched"] and r["value"] is not None and r["value"] < 0:
            raise ValueError(f"'{text}': search 'reduced' lines as the 'increased' line with a negative minimum.")
    if not ids:
        raise ValueError(f"The trade site has no filter for '{text}'. Write it like the item shows it, e.g. "
                         "'+#% to Fire Resistance', or use a pseudo total such as '+#% total Elemental Resistance', "
                         "'+# total maximum Energy Shield', '+# total maximum Life'.")
    return ids, tpl


MARKUP = re.compile(r"\[(?:[^\]|]*\|)?([^\]]*)\]")


def _mod_text(m) -> str:
    """'+40% to [Resistances|Cold Resistance]' with tier S2 -> '+40% to Cold Resistance (S2)'."""
    if isinstance(m, str):
        return MARKUP.sub(r"\1", m)
    text = MARKUP.sub(r"\1", m.get("description") or "")
    tiers = [x.get("tier") for x in m.get("mods") or [] if x.get("tier")]
    return f"{text} ({', '.join(tiers)})" if tiers else text


def _listing(x: dict, rt: dict) -> dict:
    it, ls = x.get("item") or {}, x.get("listing") or {}
    p = ls.get("price") or {}
    ex = prices._to_ex(float(p["amount"]), p.get("currency", ""), rt) if p.get("amount") is not None else None
    props = {}
    for pr in it.get("properties") or []:
        vals = pr.get("values") or []
        if vals and pr.get("name"):
            props[MARKUP.sub(r"\1", pr["name"])] = MARKUP.sub(r"\1", str(vals[0][0]))
    mods = {}
    for k in ("enchantMods", "implicitMods", "runeMods", "fracturedMods", "explicitMods", "desecratedMods",
              "craftedMods"):
        if it.get(k):
            mods[k.replace("Mods", "")] = [_mod_text(m) for m in it[k]]
    return {
        "name": " ".join(s for s in (it.get("name"), it.get("typeLine")) if s).strip(),
        "base": it.get("baseType"), "rarity": it.get("rarity"), "itemLevel": it.get("ilvl"),
        "corrupted": bool(it.get("corrupted")), "properties": props, "mods": mods,
        "price": f"{p.get('amount')} {p.get('currency')}" if p else "no price",
        "priceExalted": round(ex, 1) if ex is not None else None,
        "listed": ls.get("indexed"),
    }


@mcp.tool()
def trade_search(category: str = "", base_type: str = "", unique_name: str = "",
                 stats: list[dict] | None = None, item_level_min: int = 0,
                 energy_shield_min: int = 0, armour_min: int = 0, evasion_min: int = 0, spirit_min: int = 0,
                 max_price: float = 0, price_currency: str = "exalted", limit: int = 8) -> dict:
    """Search the official PoE 2 trade site (this league, online sellers, cheapest first) and return real listings.

    category: item class as the trade site names it, e.g. "Body Armour", "Helmet", "Gloves", "Boots", "Ring",
      "Amulet", "Belt", "Bow", "Quiver", "Shield", "Focus", "Spear", "Jewel".
    base_type: exact base, e.g. "Sacrificial Regalia" (optional).
    unique_name: exact unique name, e.g. "Winter's Bite" (optional).
    stats: modifier filters, each {"text": ..., "min": number?, "max": number?}. Write the line like the item
      shows it ("+#% to Fire Resistance", "#% increased Energy Shield") or use a pseudo total, which sums every
      source on the item: "+#% total to Fire Resistance", "+#% total Elemental Resistance",
      "+# total maximum Life", "+# total maximum Energy Shield", "+# total to Dexterity", "# Empty Suffix Modifiers".
    item_level_min, energy_shield_min, armour_min, evasion_min, spirit_min: item filters (0 = off).
    max_price + price_currency ("exalted", "divine" or "chaos"): only listings at or under this price.
    limit: listings to return, 1-10.
    """
    if not (category or base_type or unique_name):
        raise ValueError("Give at least a category, a base_type or a unique_name.")
    q: dict = {"status": {"option": "online"}, "filters": {}}
    cat_id = None
    if category:
        cat_id, _ = _category(category)
        q["filters"]["type_filters"] = {"filters": {"category": {"option": cat_id}}}
    if item_level_min:
        q["filters"].setdefault("type_filters", {"filters": {}})["filters"]["ilvl"] = {"min": item_level_min}
    eq = {k: {"min": v} for k, v in (("es", energy_shield_min), ("ar", armour_min), ("ev", evasion_min),
                                     ("spirit", spirit_min)) if v}
    if eq:
        q["filters"]["equipment_filters"] = {"filters": eq}
    if max_price:
        if price_currency not in CURRENCIES:
            raise ValueError(f"price_currency must be one of {', '.join(CURRENCIES)}.")
        q["filters"]["trade_filters"] = {"filters": {"price": {"max": max_price, "option": price_currency}}}
    if base_type:
        q["type"] = base_type
    if unique_name:
        q["name"] = unique_name
    global _too_many
    used, plain = [], None
    if stats:
        flt, groups, first = [], [], []
        for s in stats[:8]:
            sids, tpl = _stat(str(s.get("text") or ""), cat_id)
            v = {k: s[k] for k in ("min", "max") if isinstance(s.get(k), (int, float))}
            one = [{"id": i, "value": v} if v else {"id": i} for i in sids]
            first.append(one[0])
            if len(one) == 1:
                flt += one
            else:
                groups.append({"type": "count", "value": {"min": 1}, "filters": one})
            used.append(tpl + (f" ({', '.join(f'{k} {x}' for k, x in v.items())})" if v else ""))
        size = len(flt) + sum(len(g["filters"]) for g in groups)
        plain = [{"type": "and", "filters": first}] if groups else None
        q["stats"] = [{"type": "and", "filters": flt}] + groups if size < _too_many else plain
        simple = size >= _too_many
    league = urllib.parse.quote(settings.get("league"))
    search = lambda: prices._http(f"{prices.TRADE}/search/poe2/{league}",
                                  {"query": q, "sort": {"price": "asc"}}, MAX_WAIT)[0]
    try:
        try:
            s = search()
        except prices.RateLimited:
            raise
        except RuntimeError as e:
            if "too complex" not in str(e) or not plain or simple:
                raise
            _too_many, simple, q["stats"] = size, True, plain
            s = search()
    except prices.RateLimited as e:
        raise RuntimeError(f"{e}. Do not search again in this answer: tell the user, and give them the filters to "
                           "search themselves meanwhile.")
    out = {"league": settings.get("league"), "total": s.get("total", 0),
           "link": f"https://www.pathofexile.com/trade2/search/poe2/{league}/{s['id']}",
           "filters": used, "listings": []}
    ids = s.get("result", [])[:max(1, min(int(limit or 8), 10))]
    if ids:
        try:
            f, _ = prices._http(f"{prices.TRADE}/fetch/{','.join(ids)}?query={s['id']}&realm=poe2", None, MAX_WAIT)
        except prices.RateLimited as e:
            out["note"] = f"{e}, so the items are not listed here. Give the user the link."
            return out
        rt = prices.rates()
        out["listings"] = [_listing(x, rt) for x in f.get("result", []) if x]
    out["note"] = ("Asking prices from online sellers, cheapest first. Give the user the link to buy; you cannot "
                   "contact sellers.")
    if not out["total"]:
        out["note"] = ("Nothing online matches all of this. Loosen it once (fewer lines, lower numbers, higher price); if "
                       "that finds nothing either, stop, tell the user, and give them the link.")
    if plain and simple:
        out["note"] += (" The site allows only short searches, so items that have one of these lines as a fractured, "
                        "crafted or desecrated modifier are not in this result.")
    return out


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
