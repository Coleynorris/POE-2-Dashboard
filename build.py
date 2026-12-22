"""Build numbers: overview, per-skill damage, item what-if previews, the Herald of
Chayula Decay estimate and modifier impact checks. Every number here comes from
Path of Building's engine unless it is explicitly marked as an estimate."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import xml.etree.ElementTree as ET
from pathlib import Path

import buffs
import dps
import settings
from pob import POB, PobError

# Base Decay inflicted per hit by Herald of Chayula gem level 1-40.
# Source: level table on https://poe2db.tw/us/Herald_of_Chayula (read 2026-12-17).
DECAY_PER_HIT = [4, 5, 7, 10, 12, 15, 18, 21, 25, 29, 34, 39, 45, 51, 58, 66, 75, 85, 95, 108,
                 121, 136, 153, 173, 194, 218, 244, 274, 308, 346, 389, 437, 491, 552, 621, 699,
                 787, 887, 1000, 1128]
HERALD_HITS = 50  # hits stacked before the explosion in the Herald estimate

KEY_STATS = ["Life", "EnergyShield", "Mana", "Spirit", "SpiritUnreserved", "Evasion", "Armour", "Ward",
             "FireResist", "ColdResist", "LightningResist", "ChaosResist",
             "FireResistOverCap", "ColdResistOverCap", "LightningResistOverCap",
             "TotalEHP", "EvadeChance", "DeflectChance", "BlockChance", "EffectiveMovementSpeedMod",
             "PhysicalMaximumHitTaken", "FireMaximumHitTaken", "ColdMaximumHitTaken",
             "LightningMaximumHitTaken", "ChaosMaximumHitTaken",
             "LifeRegenRecovery", "EnergyShieldRecharge", "Str", "Dex", "Int"]
SKILL_FIELDS = ["TotalDPS", "FullDPS", "AverageHit", "AverageDamage", "Speed", "CritChance",
                "CritMultiplier", "HitChance", "TotalDotDPS", "WithIgniteDPS"]

_cache: dict[tuple, dict] = {}
_cache_lock = threading.Lock()
_dirty = False  # engine state differs from the file on disk
_rotation: dict | None = None  # Claude's damage rotation for the build loaded in the engine (see dps.py)


def _mtime(path: str) -> float:
    return Path(path).stat().st_mtime


GEN = 0  # goes up every time the engine reloads a build


def _fresh(path: str, spec: int | None = None, itemset: int | None = None, weaponset: int | None = None,
           skillset: int | None = None) -> None:
    """Load the file from disk and select the requested tree / item set / weapon set / skill set."""
    global _dirty, GEN, _rotation
    _rotation = None
    POB.load_file(path, force=True)
    GEN += 1
    _dirty = False
    if spec:
        POB.call("select_spec", index=int(spec))
    if itemset:
        POB.call("select_item_set", id=int(itemset))
    if weaponset:
        POB.call("dash_weaponset", set=int(weaponset))
    if skillset:
        POB.call("dash_skillset", id=int(skillset))
    if spec or itemset or weaponset or skillset:
        _dirty = True


_stage_cache: dict[tuple, tuple] = {}


def _stage(p: dict, path: str) -> tuple[int | None, int | None, int | None]:
    """A configured build can name the tree, the gear set and the skill set to show by default (`tree`,
    `gear` and `skills` in profiles.json, matched by title). Read from the file itself; None when not set
    or not found."""
    want_tree, want_gear, want_skills = p.get("tree"), p.get("gear"), p.get("skills")
    if not want_tree and not want_gear and not want_skills:
        return None, None, None
    key = (path, _mtime(path), want_tree, want_gear, want_skills)
    if key not in _stage_cache:
        spec = itemset = skillset = None
        try:
            root = ET.parse(path).getroot()
            if want_tree:
                titles = [s.attrib.get("title") for s in root.iter("Spec")]
                spec = titles.index(want_tree) + 1 if want_tree in titles else None
            if want_gear:
                itemset = next((int(s.attrib["id"]) for s in root.iter("ItemSet")
                                if s.attrib.get("title") == want_gear and s.attrib.get("id", "").isdigit()), None)
            if want_skills:
                skillset = next((int(s.attrib["id"]) for s in root.iter("SkillSet")
                                 if s.attrib.get("title") == want_skills and s.attrib.get("id", "").isdigit()), None)
        except Exception:
            pass
        _stage_cache.clear() if len(_stage_cache) > 20 else None
        _stage_cache[key] = (spec, itemset, skillset)
    return _stage_cache[key]


def _prepare(p: dict, path: str, spec: int | None = None, itemset: int | None = None,
             weaponset: int | None = None, skillset: int | None = None) -> dict:
    """Load the build and switch on the buffs the dashboard counts (see buffs.py)."""
    global _rotation
    dspec, dset, dskills = _stage(p, path)
    _fresh(path, spec or dspec, itemset or dset, weaponset, skillset or dskills)
    _rotation = dps.load(dps.signature(p, path, spec, itemset, skillset))
    d = buffs.decide(p, path, buffs.variant(p, spec, itemset, skillset))
    buffs.apply(d)
    return d


def _groups() -> list[dict]:
    out = []
    for g in POB.call("get_skills")["socketGroups"]:
        gems = [x for x in g.get("gems") or [] if x.get("nameSpec")]
        if not gems:
            continue
        out.append({"index": g["index"], "enabled": bool(g.get("enabled")), "label": g.get("label") or "",
                    "skill": gems[0]["nameSpec"], "level": gems[0].get("level"),
                    "supports": [x["nameSpec"] for x in gems[1:]], "isMain": bool(g.get("isMainSkill"))})
    return out


def _skill_table(groups: list[dict], only: list[str] | None = None) -> list[dict]:
    global _dirty
    main = next((g["index"] for g in groups if g["isMain"]), None)
    rows = []
    for g in groups:
        if not g["enabled"] or (only is not None and g["skill"] not in only):
            continue
        try:
            POB.call("set_main_skill", index=g["index"])
            st = POB.call("get_stats", fields=SKILL_FIELDS)
        except PobError:
            continue
        s, m = st["stats"], st.get("minion") or {}
        player = max(s.get("TotalDPS") or 0, s.get("WithIgniteDPS") or 0, s.get("TotalDotDPS") or 0)
        minion = m.get("TotalDPS") or 0 if isinstance(m, dict) else 0
        rows.append({**g, "playerDps": round(player), "minionDps": round(minion), "dps": round(max(player, minion)),
                     "speed": s.get("Speed"), "crit": s.get("CritChance"), "isMinion": minion > player})
    if main:
        POB.call("set_main_skill", index=main)
    _dirty = True
    return rows


def _default_dps_groups(p: dict, rows: list[dict]) -> list[str]:
    if p.get("dps_groups"):
        return p["dps_groups"]
    minions = [r["skill"] for r in rows if r["isMinion"] and r["dps"] > 0]
    if p.get("kind") == "minion":
        return minions
    main = [r for r in rows if r["isMain"]]
    if p.get("kind") == "auto":
        # A build nobody configured: follow PoB's main skill; companions add up when it is a minion.
        if main and main[0]["isMinion"] and minions:
            return minions
        if main and main[0]["dps"] > 0:
            return [main[0]["skill"]]
        if minions:
            return minions
        best = max(rows, key=lambda r: r["dps"], default=None)
        return [best["skill"]] if best and best["dps"] > 0 else []
    return [r["skill"] for r in main] or [r["skill"] for r in rows[:1]]


def _measure(p: dict, only: list[str] | None = None) -> dict:
    """The profile's damage figure in the engine's current state. `only` limits
    the recalculation to those skills (used for fast what-if comparisons)."""
    claude = None
    if _rotation:
        try:
            claude = dps.evaluate(_rotation, opener=only is None)
        except (ValueError, PobError) as e:
            print("rotation not calculated:", p["id"], e)
    if claude and only is not None:
        return {"rows": [], "included": only, "total": 0, "claude": claude}
    if p.get("kind") == "herald" and only is not None:
        return {"rows": [], "included": [], "total": 0, "herald": herald_estimate(p)}
    rows = _skill_table(_groups(), only)
    inc = only if only is not None else _default_dps_groups(p, rows)
    total = sum(r["dps"] for r in rows if r["skill"] in inc)
    out = {"rows": rows, "included": inc, "total": total, "claude": claude}
    if p.get("kind") == "herald":
        out["herald"] = herald_estimate(p)
    return out


def herald_estimate(p: dict) -> dict | None:
    """Herald of Chayula: Decay stacked by hits, then exploded. Calculated in Path of Building's engine with the
    rules added by third_party/pob-mcp-changes/lua/pob_extensions.lua (Path of Building itself leaves them out)."""
    cfg = p.get("herald") or {}
    groups = _groups()
    if not any(g["enabled"] and g["skill"] == "Herald of Chayula" for g in groups):
        return None
    hit_name = next((n for n in cfg.get("hit_skills", ["Blade Vortex", "Ethereal Knives", "Whirling Blades"])
                     if any(g["enabled"] and g["skill"] == n for g in groups)), None)
    params = {"hits": HERALD_HITS}
    if hit_name:
        params["hit_skill"] = hit_name
    try:
        r = POB.call("herald_decay", **params)
    except PobError as e:
        print("Herald of Chayula calculation failed:", e)
        return None
    st, ex = r["stacking"], r["explosion"]
    lvl, base, speed = st["heraldLevel"], st["baseDecayPerHit"], st.get("usesPerSecond")
    per_hit = ex["averageHit"] / r["hits"]
    return {
        "heraldLevel": lvl, "baseDecayPerHit": base, "decayIncreasedPct": st["increasedDecayPct"],
        "decayPerHit": round(st["decayPerHit"]), "damagePerDecay": round(ex["averageHit"] / r["decayConsumed"], 2),
        "explosionPerHit": round(per_hit), "ignitePerHit": round(ex["igniteTotal"] / r["hits"]), "hitSkill": hit_name,
        "attacksPerSecond": round(speed, 2) if speed else None,
        "estDps": round(per_hit * speed) if speed else None,
        "critChance": ex["critChance"], "critMultiplier": round(ex["critMultiplier"], 2),
        "nextLevelGainPct": round((DECAY_PER_HIT[lvl] / base - 1) * 100, 1) if lvl < len(DECAY_PER_HIT) else None,
        "caveats": [
            f"Calculated for {HERALD_HITS} hits stacked in weapon set {st['weaponSet']} and exploded in weapon set "
            f"{ex['weaponSet']} on a frozen target. Path of Building leaves this mechanic out; the dashboard adds the "
            "game's own numbers to its engine.",
            "Real hits per second on a boss are higher than the attack rate if impales and "
            "Living Lightning bolts each count as a hit, so real damage can be well above this.",
            "Buffs count as Path of Building assumes them (for example Into the Breach at its full bonus).",
        ],
    }


def equipped_items(path: str, itemset: int | None = None) -> list[dict]:
    """Items of the active (or given) item set, read straight from the build file."""
    root = ET.parse(path).getroot()
    items_el = root.find("Items")
    if items_el is None:
        return []
    raw = {i.attrib.get("id"): (i.text or "") for i in items_el.iter("Item")}
    want = str(itemset or items_el.attrib.get("activeItemSet") or "1")
    sets = list(items_el.iter("ItemSet"))
    iset = next((s for s in sets if s.attrib.get("id") == want), sets[0] if sets else None)
    slots = iset.iter("Slot") if iset is not None else items_el.iter("Slot")
    out = []
    for s in slots:
        iid = s.attrib.get("itemId", "0")
        name = s.attrib.get("name", "")
        if iid == "0" or iid not in raw or "Jewel Socket" in name and False:
            continue
        lines = [l.strip() for l in raw[iid].strip().splitlines() if l.strip()]
        if not lines:
            continue
        rarity = lines[0].replace("Rarity:", "").strip().upper()
        title = lines[1] if len(lines) > 1 else ""
        base = lines[2] if rarity in ("UNIQUE", "RARE") and len(lines) > 2 else title
        runes = [l.split(":", 1)[1].strip() for l in lines if l.startswith("Rune:")]
        mods = [re.sub(r"\{[^}]*\}", "", l) for l in lines
                if not re.match(r"^(Rarity|Unique ID|Item Level|Quality|Sockets|Rune|LevelReq|Implicits|"
                                r"Armour|Evasion|Energy Shield|Spirit|Ward|Crafted|Prefix|Suffix|Has Alt|"
                                r"Selected|Requires|League|Source|Variant|Catalyst|Radius|Limited)\b", l)][2 if rarity in ("UNIQUE", "RARE") else 1:]
        out.append({"slot": name, "rarity": rarity, "name": title, "base": base, "runes": runes,
                    "mods": mods, "raw": raw[iid].strip()})
    return out


# Guide builds (the left column) do not change unless their file does, so their calculation is also kept on disk:
# opening one right after the dashboard starts takes milliseconds instead of 5-15 s of Path of Building.
# The key holds everything the result depends on, plus Path of Building's version (a PoB update recalculates).
# Builds from My character (custom) are recalculated on each start, as the user asked.
_OV_DIR = settings.DATA / "cache" / "overview"
_OV_FORMAT = "3"


def pob_version() -> str:
    try:
        m = Path(settings.get("pob_dir")) / "manifest.xml"
        return re.search(r'<Version [^>]*number="([^"]+)"', m.read_text(encoding="utf-8")).group(1)
    except Exception:
        return "?"


def _ov_file(p: dict, key: tuple) -> Path:
    h = hashlib.sha1(json.dumps([_OV_FORMAT, pob_version(), *key], default=str).encode()).hexdigest()[:20]
    return _OV_DIR / f"{re.sub(r'[^A-Za-z0-9_-]', '_', p['id'])[:40]}-{h}.json"


def _ov_save(p: dict, key: tuple, res: dict) -> None:
    try:
        _OV_DIR.mkdir(parents=True, exist_ok=True)
        f = _ov_file(p, key)
        f.write_text(json.dumps(res), encoding="utf-8")
        mine = sorted(_OV_DIR.glob(f.name.rsplit("-", 1)[0] + "-*.json"), key=lambda x: -x.stat().st_mtime)
        for old in mine[12:]:      # keep the 12 newest views (tree / gear / skill set choices) per build
            old.unlink(missing_ok=True)
    except Exception as e:
        print("could not keep the calculation on disk:", e)


def is_saved(pid: str) -> bool:
    """True when the build's default view is already calculated and kept on disk."""
    p = settings.profile(pid)
    path = settings.build_path(p)
    key = (pid, path, _mtime(path), None, None, None, None, p.get("tree"), p.get("gear"), p.get("skills"),
           tuple(p.get("dps_groups") or []), buffs.signature(p), dps.stamp(dps.signature(p, path)))
    return _ov_file(p, key).is_file()


def overview(pid: str, spec: int | None = None, itemset: int | None = None, force: bool = False,
             weaponset: int | None = None, skillset: int | None = None) -> dict:
    p = settings.profile(pid)
    path = settings.build_path(p)
    key = (pid, path, _mtime(path), spec, itemset, weaponset, skillset, p.get("tree"), p.get("gear"), p.get("skills"),
           tuple(p.get("dps_groups") or []), buffs.signature(p), dps.stamp(dps.signature(p, path, spec, itemset, skillset)))
    keep = not p.get("custom")
    with _cache_lock:
        if not force and key in _cache:
            return _cache[key]
    if keep and not force:
        f = _ov_file(p, key)
        if f.is_file():
            try:
                res = json.loads(f.read_text(encoding="utf-8"))
                with _cache_lock:
                    _cache[key] = res
                return res
            except Exception:
                pass
    with POB.lock:
        bd = _prepare(p, path, spec, itemset, weaponset, skillset)
        char = POB.call("get_character")
        try:
            ssets = POB.call("dash_skillset")
        except Exception:
            ssets = {"skillSets": [], "activeSkillSet": None}
        try:
            wset = POB.call("dash_weaponset")
        except Exception:
            wset = None
        specs = POB.call("list_specs")
        isets = POB.call("list_item_sets")
        stats = POB.call("get_stats", fields=KEY_STATS)["stats"]
        try:
            gear = POB.call("dash_items").get("items") or []
        except Exception:
            gear = []
        m = _measure(p)
        try:
            tree = POB.call("dash_tree")
            tree["state"] = POB.call("dash_treestate")
        except Exception:
            tree = None
        mtypes = {}
        if any(r["isMinion"] for r in m["rows"] if r["skill"] in m["included"]) and p.get("kind") != "herald":
            tot = {}
            main = next((r["index"] for r in m["rows"] if r["isMain"]), None)
            for r in m["rows"]:
                if r["skill"] in m["included"] and r["isMinion"]:
                    POB.call("set_main_skill", index=r["index"])
                    for k, v in (POB.call("dash_minion_types") or {}).items():
                        tot[k] = tot.get(k, 0) + v * (r["dps"] or 0)
            if main:
                POB.call("set_main_skill", index=main)
            s = sum(tot.values())
            mtypes = {k: round(100 * v / s, 1) for k, v in tot.items() if s and v}
    res = {"profile": pid, "name": p["name"], "kind": p.get("kind"), "custom": bool(p.get("custom")),
           "tree": tree, "file": path, "fileModified": _mtime(path), "character": char,
           "specs": specs, "itemSets": isets, "skillSets": ssets, "stats": stats, "skills": m["rows"],
           "included": m["included"], "totalDps": m["total"], "herald": m.get("herald"), "claude": m.get("claude"),
           "damageTypes": mtypes, "items": equipped_items(path, itemset or isets.get("activeItemSet")),
           "gear": gear, "weaponSet": wset, "buffs": buffs.summary(bd), "buffsKey": bd["key"],
           "headline": _headline(p, m)}
    res = json.loads(json.dumps(res))   # the same shape whether it comes from memory or from disk
    with _cache_lock:
        _cache.clear() if len(_cache) > 12 else None
        _cache[key] = res
    if keep:
        _ov_save(p, key, res)
    return res


def _headline(p: dict, m: dict) -> float:
    if m.get("claude"):
        return float(m["claude"]["dps"])
    if p.get("kind") == "herald" and m.get("herald") and m["herald"].get("explosionPerHit"):
        return float(m["herald"]["explosionPerHit"])
    return float(m["total"])


def preview_item(pid: str, text: str, slot: str | None = None) -> dict:
    """Equip a pasted item in a copy of the build and report what changes."""
    p = settings.profile(pid)
    path = settings.build_path(p)
    with POB.lock:
        _prepare(p, path)
        before_s = POB.call("get_stats", fields=KEY_STATS)["stats"]
        before = _measure(p)
        _prepare(p, path)
        params = {"text": text}
        if slot:
            params["slot"] = slot
        eq = POB.call("equip_item_raw", **params)
        after_s = POB.call("get_stats", fields=KEY_STATS)["stats"]
        after = _measure(p)
        _fresh(path)
    if not (before.get("claude") and after.get("claude")):     # compare like with like
        before["claude"] = after["claude"] = None
    diffs = []
    for k in KEY_STATS:
        a, b = before_s.get(k), after_s.get(k)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) > 1e-9:
            diffs.append({"stat": k, "before": a, "after": b})
    skills = []
    bm = {r["skill"]: r["dps"] for r in before["rows"]}
    for r in after["rows"]:
        if r["skill"] in bm and bm[r["skill"]] != r["dps"]:
            skills.append({"skill": r["skill"], "before": bm[r["skill"]], "after": r["dps"]})
    return {"equipped": eq, "totalBefore": before["total"], "totalAfter": after["total"],
            "heraldBefore": before.get("herald"), "heraldAfter": after.get("herald"),
            "claudeBefore": before["claude"], "claudeAfter": after["claude"],
            "headlineBefore": _headline(p, before), "headlineAfter": _headline(p, after),
            "statDiffs": diffs, "skillDiffs": skills}


_IMPACT_FILE = settings.DATA / "cache" / "impacts.json"
try:
    _impact_cache: dict[str, dict] = json.loads(_IMPACT_FILE.read_text(encoding="utf-8"))
except Exception:
    _impact_cache = {}


def enemy_res_impact(pid: str, deltas_all: list[int], deltas_ele: list[int]) -> dict:
    """Damage change when monsters get +X% resistances (PoB enemy config), for the
    profile's damage figure. Results are kept on disk until the build file changes."""
    p = settings.profile(pid)
    path = settings.build_path(p)
    key = json.dumps([_OV_FORMAT, pid, path, _mtime(path), deltas_all, deltas_ele, p.get("dps_groups") or [], buffs.signature(p),
                      p.get("tree"), p.get("gear"), p.get("skills"), dps.stamp(dps.signature(p, path))])
    if key in _impact_cache:
        return _impact_cache[key]
    out = {"all": {}, "ele": {}}
    with POB.lock:
        _prepare(p, path)
        first = _measure(p)
        only = first["included"]
        base = _headline(p, first)
        cur = POB.call("dash_enemy_defaults")  # PoB's configured enemy (input or boss default)
        ele = ("Fire", "Cold", "Lightning")

        def run(delta: int, chaos: bool) -> float | None:
            for t in ele:
                POB.call("set_config", var=f"enemy{t}Resist", value=cur[t] + delta)
            POB.call("set_config", var="enemyChaosResist", value=cur["Chaos"] + (delta if chaos else 0))
            v = _headline(p, _measure(p, only))
            return round((v / base - 1) * 100, 1) if base else None

        for d in deltas_all:
            out["all"][str(d)] = run(d, True)
        for d in deltas_ele:
            out["ele"][str(d)] = run(d, False)
        _fresh(path)
    out["base"] = base
    out["enemy"] = cur
    for k in [k for k in _impact_cache if json.loads(k)[:2] == [pid, path] and json.loads(k)[2] != _mtime(path)]:
        del _impact_cache[k]
    _impact_cache[key] = out
    try:
        _IMPACT_FILE.write_text(json.dumps(_impact_cache), encoding="utf-8")
    except OSError:
        pass
    return out


_TREE_DIR = settings.DATA / "cache"


def tree_graph(pid: str) -> dict:
    """The whole passive tree (positions, names, icons) as Path of Building has it. The same for
    every build on one game version, so it is written to disk once per version."""
    p = settings.profile(pid)
    path = settings.build_path(p)
    ov = overview(pid)
    ver = ((ov.get("tree") or {}).get("state") or {}).get("version")
    if ver and re.fullmatch(r"[0-9_]+", ver):
        f = _TREE_DIR / f"tree-{ver}.json"
        if f.is_file():
            return json.loads(f.read_text(encoding="utf-8"))
    with POB.lock:
        _fresh(path)
        g = POB.call("dash_treegraph")
    if re.fullmatch(r"[0-9_]+", str(g.get("version") or "")):
        _TREE_DIR.mkdir(parents=True, exist_ok=True)
        (_TREE_DIR / f"tree-{g['version']}.json").write_text(json.dumps(g), encoding="utf-8")
    return g
