"""Trade search for one item of a build: match each modifier line to the trade site's own filters, then
create the search with the public trade API (no login) and hand back the link to open.

Matching is by text: numbers become '#', the leading '+' goes, and the line is looked up in the trade
site's stat list (data/cache/trade_stats.json, refreshed weekly). On weapons and armour the '(Local)'
version wins, as on the trade site. 'reduced' / 'less' lines are searched as negative 'increased' / 'more'.
Each line is searched as its own kind of modifier (normal, fractured, desecrated, crafted ...), one filter
per line: the trade site refuses bigger queries from visitors who are not logged in.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse

import prices
import settings

STATS_FILE = settings.DATA / "cache" / "trade_stats.json"
FILTERS_FILE = settings.DATA / "cache" / "trade_filters.json"
NUM = re.compile(r"[+-]?\d+(?:\.\d+)?")

# which trade-site groups a line of each kind can be found in, best first
GROUPS = {
    "explicit": ["explicit", "fractured", "desecrated", "crafted"],
    "fractured": ["fractured", "explicit"],
    "desecrated": ["desecrated", "explicit"],
    "crafted": ["crafted", "explicit"],
    "implicit": ["implicit"],
    "enchant": ["enchant"],
    "rune": ["rune"],
}
# Path of Building item type -> trade category label (when the words differ)
TYPE_ALIAS = {"one hand mace": "one-handed mace", "one hand sword": "one-handed sword", "one hand axe": "one-handed axe",
              "two hand mace": "two-handed mace", "two hand sword": "two-handed sword", "two hand axe": "two-handed axe",
              "shield": "any shield", "charm": "charm", "jewel": "any jewel"}
WEAPON_ARMOUR = ("weapon.", "armour.")

_index: dict | None = None
_cats: dict | None = None


def _load(path, url: str) -> dict:
    if path.is_file() and time.time() - path.stat().st_mtime < 7 * 86400:
        return json.loads(path.read_text(encoding="utf-8"))
    data, _ = prices._http(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def _stats() -> dict:
    """{group: {lower-case text: [ids]}} and the set of every known id."""
    global _index
    if _index is None:
        data = _load(STATS_FILE, f"{prices.TRADE}/data/stats")
        idx: dict[str, dict[str, list[str]]] = {}
        for g in data.get("result", []):
            for e in g.get("entries", []):
                idx.setdefault(g.get("id"), {}).setdefault(e["text"].lower(), []).append(e["id"])
        _index = {"groups": idx, "ids": {i for g in idx.values() for ids in g.values() for i in ids}}
    return _index


def category(item: dict) -> tuple[str | None, str | None]:
    """(trade category id, label) for a Path of Building item."""
    global _cats
    if _cats is None:
        data = _load(FILTERS_FILE, f"{prices.TRADE}/data/filters")
        _cats = {}
        for g in data.get("result", []):
            for f in g.get("filters", []):
                if f.get("id") == "category":
                    for o in f["option"]["options"]:
                        if o.get("id"):
                            _cats[o["text"].lower()] = (o["id"], o["text"])
    t = (item.get("type") or "").lower()
    if t == "flask":
        t = f"{(item.get('subType') or '').lower()} flask"
    t = TYPE_ALIAS.get(t, t)
    return _cats.get(t) or _cats.get("any " + t) or (None, None)


def _template(text: str) -> tuple[str, list[float]]:
    nums = [float(n) for n in NUM.findall(text)]
    tpl = NUM.sub("#", text).replace("+#", "#")
    return tpl, nums


_was_local = False


# "(Local)" lines change the item's own numbers. Weapons and armour have different ones: attack speed on gloves is the
# ordinary line, and a search for the local one finds nothing.
LOCAL_WEAPON = ("accuracy rating", "attack speed", "culling strike")
LOCAL_ARMOUR = ("armour", "evasion rating", "energy shield", "block chance")


def _suffixes(cat: str | None, tpl: str = "") -> list[str]:
    """The item-only versions of a line the trade site lists for this kind of item, e.g. '(Local)' on
    weapons and armour, '(Charm)' on charms."""
    if not cat:
        return []
    if cat.startswith(WEAPON_ARMOUR) and cat != "armour.quiver":
        words = LOCAL_WEAPON if cat.startswith("weapon.") else LOCAL_ARMOUR
        return [" (local)"] if tpl.lower().endswith(words) else []
    if cat == "flask.charm":
        return [" (charm)"]
    if cat.startswith("flask."):
        return [" (flask)"]
    return []


def _find(tpl: str, groups: list[str], suffixes: list[str]) -> list[str]:
    """Stat ids for the text; the item-only version wins when one exists."""
    global _was_local
    idx = _stats()["groups"]
    for suf in suffixes + [""]:
        want_local = bool(suf)
        key = (tpl + suf).lower()
        out: list[str] = []
        for g in groups:
            for i in idx.get(g, {}).get(key) or []:
                if i not in out:
                    out.append(i)
        if out:
            _was_local = want_local
            return out
    return []


def match_line(text: str, kind: str, cat: str | None) -> dict:
    """One modifier line -> {ids, value, numeric, sign, local, matched}."""
    tpl, nums = _template(text)
    local = _suffixes(cat, tpl)
    groups = GROUPS.get(kind, ["explicit"]) + ["skill"]
    sign = 1
    ids = _find(tpl, groups, local)
    if not ids:  # 'reduced' / 'less' lines are listed as negative 'increased' / 'more'
        for a, b in ((" reduced ", " increased "), (" less ", " more ")):
            if a in f" {tpl} ":
                ids = _find(f" {tpl} ".replace(a, b).strip(), groups, local)
                if ids:
                    sign = -1
                    break
    if not ids and re.search(r"s\b", tpl):  # 'Has 2 Charm Slots' is listed as 'Has # Charm Slot'
        ids = _find(re.sub(r"s$", "", tpl), groups, local)
    value = round(sum(nums) / len(nums), 2) * sign if nums and "#" in tpl else None
    return {"ids": ids, "value": value, "numeric": value is not None, "matched": bool(ids),
            "local": bool(ids) and _was_local, "template": tpl}


def _range(rg, r: dict) -> dict | None:
    """The line's possible values from Path of Building (unique roll range, or the tiers the base can roll at its
    item level), in the trade site's terms: a 'reduced' line searched as 'increased' is negative."""
    if not isinstance(rg, dict) or not r.get("numeric"):
        return None
    try:
        lo, hi = float(rg["lo"]), float(rg["hi"])
    except (KeyError, TypeError, ValueError):
        return None
    if r["value"] < 0 <= lo:
        lo, hi = -hi, -lo
    out = {"lo": round(lo, 2), "hi": round(hi, 2), "src": rg.get("src")}
    for k in ("top", "ilvl"):
        if isinstance(rg.get(k), (int, float)):
            out[k] = int(rg[k])
    return out


def item_mods(item: dict) -> dict:
    """Everything the trade panel shows for one item."""
    cat, label = category(item)
    rows = []
    for m in item.get("mods") or []:
        kind = "fractured" if m.get("fractured") else "desecrated" if m.get("desecrated") else \
               "crafted" if m.get("crafted") and m.get("kind") == "explicit" else m.get("kind", "explicit")
        r = match_line(m["text"], kind, cat)
        # sockets can be refilled by the buyer, implicits come with the base: off unless the user ticks them
        on = r["matched"] and kind not in ("rune", "implicit", "enchant")
        rows.append({"text": m["text"], "kind": kind, **r, "on": on, "range": _range(m.get("range"), r),
                     "note": None if r["matched"] else "The trade site has no filter for this line."})
    unique = (item.get("rarity") or "").upper() == "UNIQUE" and item.get("title") not in (None, "", "Planner Item")
    return {"title": item.get("title"), "baseName": item.get("baseName"), "rarity": item.get("rarity"),
            "unique": unique, "itemLevel": item.get("itemLevel"), "category": cat, "categoryLabel": label, "mods": rows,
            "league": settings.get("league")}
