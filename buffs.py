"""Which Path of Building "configuration" buffs the dashboard counts in a build's damage.

Rules (nothing is guessed about a build that its own file does not show):
  1. Everything already set in the build file stays as it is.
  2. The build's own stacking mechanics are switched on: PoB only lists these
     options when the build has the mechanic (Minion Rage, Rage, a banner skill).
  3. A generic buff or enemy debuff is switched on only when a line of the build's
     gear, passive tree or gem list provides it, and that line does not depend on
     kills, being hit, flasks and the like.
  4. Everything else stays off and is listed so the user can switch it on.
The user's own choices (saved per build) override all of this.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

import dps
import settings
from pob import POB, PobError

SECTIONS = ("Skill Options", "When In Combat", "For Effective DPS", "General")
SKIP = {"resistancePenalty", "ailmentMode", "cooldownMode", "EHPUnluckyWorstOf", "DisableEHPGainOnBlock", "warcryMode",
        "ignoreJewelLimits", "enemyDistance", "guardAmount", "TotalCompanionLife", "monsterPower",
        "multiplierNearbyEnemies", "multiplierNearbyRareOrUniqueEnemies", "overrideFrenzyCharges",
        "overridePowerCharges", "overrideEnduranceCharges", "conditionEnemyChilledEffect", "decayInflictedPerSecond",
        "windDancerStacks", "bannerValour", "purpleFlameStacks"}

# rule 2: var -> (value, who deals the damage it affects, why)
MECHANICS = {
    "multiplierMinionRage": (999, "minion", "Your minions can gain Rage (Path of Building only lists this when they can); counted at their maximum."),
    "multiplierRage": (999, "player", "Your character can gain Rage (Path of Building only lists this when it can); counted at maximum while fighting."),
    "bannerPlanted": (True, "any", "The build has a banner skill; counted as placed."),
}
# always true while a character that deals its own damage is fighting
FIGHTING = {
    "conditionHitRecently": "You hit constantly while fighting.",
    "conditionUsedSkillRecently": "You use skills constantly while fighting.",
    "conditionCritRecently": "You hit constantly and have a real critical hit chance.",
    "conditionSkillCritRecently": "You hit constantly and have a real critical hit chance.",
}
# rule 3: var -> (word to look for, "player" | "minion" | "enemy")
SOURCED = {
    "buffOnslaught": (r"onslaught", "player"),
    "minionBuffOnslaught": (r"onslaught", "minion"),
    "buffUnholyMight": (r"unholy might", "player"),
    "minionbuffUnholyMight": (r"unholy might", "minion"),
    "buffChaoticMight": (r"chaotic might", "player"),
    "minionbuffChaoticMight": (r"chaotic might", "minion"),
    "buffArcaneSurge": (r"arcane surge", "player"),
    "buffAdrenaline": (r"adrenaline", "player"),
    "conditionEnemyIntimidated": (r"intimidat\w*", "enemy"),
    "conditionEnemyCrushed": (r"crush\w*", "enemy"),
    "conditionEnemyMaimed": (r"maim\w*", "enemy"),
    "conditionEnemyBlinded": (r"blind\w*", "enemy"),
    "conditionEnemyUnnerved": (r"unnerv\w*", "enemy"),
    "conditionEnemyDazed": (r"daze\w*", "enemy"),
    "conditionEnemyCoveredInAsh": (r"cover\w* in ash", "enemy"),
    "conditionEnemyCoveredInFrost": (r"cover\w* in frost", "enemy"),
}
MINION_WORDS = re.compile(r"\b(minions?|companions?|allies|tamed beasts?|spectres?|skeletons?)\b", re.I)
# the line uses the buff instead of giving it
USES = r"\b(against|while|if|per|for each|to|from|of|by|with|versus|cannot be|immune|avoid|remove[sd]?|duration)\b[^,;.]{0,40}?"
SITUATIONAL = re.compile(r"\b(kill\w*|slain|shatter\w*|low life|full life|block\w*|stunned|when hit|are hit|been hit|"
                         r"tak(e|ing) [^,;.]*damage|flasks?|charms?|corpses?|culling|totems?|death|dies|warcr\w+|"
                         r"consum\w+|dodge\w*|parr\w+|heavy stun\w*)\b", re.I)

_decisions: dict[str, dict] = {}
_lock = threading.Lock()
_SCAN_FILE = settings.DATA / "cache" / "buffscan.json"
try:
    _scans: dict[str, dict] = json.loads(_SCAN_FILE.read_text(encoding="utf-8"))
except Exception:
    _scans = {}
_scanning: dict[str, dict] = {}


def enabled(p: dict) -> bool:
    return not (p.get("buffs") or {}).get("_off")


def overrides(p: dict) -> dict:
    return {k: v for k, v in (p.get("buffs") or {}).items() if not k.startswith("_")}


def signature(p: dict) -> str:
    return json.dumps(p.get("buffs") or {}, sort_keys=True)


def variant(p: dict, spec=None, itemset=None, skillset=None) -> list | None:
    """Which tree / gear set / skill set of the build is on screen. The buffs a build can have depend on
    its gems, gear and tree, so each combination gets its own decision. None = the file as saved."""
    v = [spec, itemset, skillset, p.get("tree"), p.get("gear"), p.get("skills")]
    return v if any(x is not None for x in v) else None


def _key(p: dict, path: str, var: list | None = None) -> str:
    return json.dumps([p["id"], path, Path(path).stat().st_mtime, p.get("dps_groups") or [], signature(p), var,
                       _rotation(p, path, var)])


def _rotation(p: dict, path: str, var: list | None) -> str:
    """Changes when Claude's damage rotation for this view does (dps.py): the effects are measured on it."""
    return dps.stamp(dps.signature(p, path, *(var or [None] * 3)[:3]))


def _source(var: str, lines: list) -> tuple[str | None, str | None]:
    """(line that provides the buff all the time, line that provides it only sometimes)"""
    word, who = SOURCED[var]
    kw = re.compile(r"\b" + word + r"\b", re.I)
    uses = re.compile(USES + word, re.I)
    steady = sometimes = None
    for src, line in lines:
        if not kw.search(line):
            continue
        if src == "gem":
            # a gem named after the effect (Maim, Blind, ...) applies it on hit
            if who == "enemy" and re.fullmatch(word + r"( [IVX]+)?", line.strip(), re.I):
                steady = steady or f"support gem {line}"
            continue
        if uses.search(line):
            continue
        about_minions = bool(MINION_WORDS.search(line))
        if who == "minion" and not about_minions or who == "player" and about_minions:
            continue
        text = f"{line} ({src})"
        if SITUATIONAL.search(line):
            sometimes = sometimes or text
        else:
            steady = steady or text
    return steady, sometimes


_facts: dict[str, dict] = {}


def _build_facts(p: dict, path: str, var: list | None = None) -> dict:
    """What the build file itself says (same whatever the user ticks): damage as saved, the
    options PoB offers for the counted skills, and the build's modifier text."""
    import build
    fkey = json.dumps([p["id"], path, Path(path).stat().st_mtime, p.get("dps_groups") or [], var, _rotation(p, path, var)])
    with _lock:
        if fkey in _facts:
            return _facts[fkey]
    m0 = build._measure(p)
    inc = m0["included"]
    rows = [r for r in m0["rows"] if r["skill"] in inc] or m0["rows"]
    if p.get("kind") == "herald":
        rows = m0["rows"] or [g for g in build._groups() if g["enabled"]]
    opts: dict[str, dict] = {}
    main = next((g["index"] for g in build._groups() if g["isMain"]), None)
    for r in rows:
        try:
            POB.call("set_main_skill", index=r["index"])
            for o in POB.call("dash_config")["options"]:
                if o["section"] in SECTIONS and o["var"] not in SKIP and o["type"] in ("check", "count", "countAllowZero"):
                    opts.setdefault(o["var"], o)
        except PobError:
            continue
    if main:
        POB.call("set_main_skill", index=main)
    try:
        lines = [tuple(x) for x in POB.call("dash_buildtext")["lines"]]
    except PobError:
        lines = []
    f = {"included": inc, "fileTotal": m0["total"], "fileHeadline": build._headline(p, m0), "opts": opts, "lines": lines,
         "minion_dmg": any(r.get("isMinion") for r in rows), "player_dmg": any(not r.get("isMinion") for r in rows),
         "crit": max((r.get("crit") or 0 for r in rows if not r.get("isMinion")), default=0)}
    with _lock:
        if len(_facts) > 20:
            _facts.clear()
        _facts[fkey] = f
    return f


def decide(p: dict, path: str, var: list | None = None) -> dict:
    """Work out the settings for this build. Call with the PoB lock held and the build freshly loaded
    (with the tree / gear set / skill set that `var` names already selected)."""
    key = _key(p, path, var)
    with _lock:
        if key in _decisions:
            return _decisions[key]
    f = _build_facts(p, path, var)
    opts, lines, inc = f["opts"], f["lines"], f["included"]
    minion_dmg, player_dmg, crit = f["minion_dmg"], f["player_dmg"], f["crit"]
    user = overrides(p)
    on = enabled(p)
    items, to_set = [], {}
    for var, o in opts.items():
        is_check = o["type"] == "check"
        if not is_check and var not in MECHANICS:
            continue
        file_val = o.get("value")
        if file_val is None and is_check and o.get("defaultState"):
            file_val = True
        it = {"var": var, "label": o["label"].rstrip(":?").strip() + ("?" if o["label"].strip().endswith("?") else ""),
              "section": o["section"], "type": o["type"], "tooltip": o.get("tooltip"),
              "file": file_val, "status": "file" if file_val not in (None, False, 0) else "off",
              "value": file_val, "reason": "Set in the build file." if file_val not in (None, False, 0) else None}
        auto, why = None, None
        if var in MECHANICS:
            val, who, text = MECHANICS[var]
            if who == "any" or who == "minion" and minion_dmg or who == "player" and player_dmg:
                auto, why = val, text
                if var == "multiplierRage":
                    src = next((f"{l} ({s})" if s != "gem" else f"gem {l}" for s, l in lines if re.search(r"\brage\b", l, re.I)), None)
                    why = text + (f" Source seen: {src}." if src else "")
        elif var in FIGHTING and player_dmg and (var not in ("conditionCritRecently", "conditionSkillCritRecently") or crit >= 15):
            auto, why = True, FIGHTING[var]
        elif var in SOURCED:
            steady, sometimes = _source(var, lines)
            if steady:
                auto, why = True, f"Your build provides it: {steady}"
            elif sometimes:
                it["hint"] = f"Only sometimes: {sometimes}"
        if auto is not None and it["status"] == "off":
            it["auto"] = auto
            it["autoReason"] = why
            if on:
                it.update(status="auto", value=auto, reason=why)
        if var in user:
            it.update(status="user", value=user[var], reason="Your choice.")
        if it["value"] != o.get("value") and not (it["value"] in (None, False) and o.get("value") in (None, False)):
            to_set[var] = it["value"]
        it["on"] = it["value"] not in (None, False, 0)
        items.append(it)
    d = {"key": key, "set": to_set, "items": items, "enabled": on, "included": inc,
         "fileTotal": f["fileTotal"], "fileHeadline": f["fileHeadline"]}
    with _lock:
        if len(_decisions) > 40:
            _decisions.clear()
        _decisions[key] = d
    return d


def apply(d: dict) -> None:
    if d["set"]:
        POB.call("dash_set_configs", values={k: (v if v is not None else False) for k, v in d["set"].items()})


def summary(d: dict) -> dict:
    """What the Overview shows next to the damage figure."""
    scan = _scans.get(d["key"]) or {}
    eff = scan.get("effects") or {}
    return {"enabled": d["enabled"], "fileHeadline": d["fileHeadline"], "fileTotal": d["fileTotal"],
            "items": [{**it, "effect": eff.get(it["var"])} for it in d["items"]],
            "scan": "done" if scan.get("done") else ("running" if d["key"] in _scanning else "none"),
            "progress": (_scanning.get(d["key"]) or {}).get("progress")}


def scan(pid: str, spec=None, itemset=None, skillset=None, wait: bool = False) -> None:
    """Measure, one option at a time, how much each buff changes the damage figure. Slow: runs in the background."""
    import build
    p = settings.profile(pid)
    path = settings.build_path(p)
    key = _key(p, path, variant(p, spec, itemset, skillset))
    if key in _scanning or (_scans.get(key) or {}).get("done"):
        return
    state = _scanning[key] = {"progress": 0}

    def work() -> None:
        effects: dict[str, float | None] = {}
        try:
            gen = None
            with POB.lock:
                d = build._prepare(p, path, spec, itemset, None, skillset)
                gen = build.GEN
                base_m = build._measure(p)
                only = base_m["included"]
                base = build._headline(p, base_m)
            todo = [it for it in d["items"] if it["type"] == "check" or it["var"] in MECHANICS]
            for i, it in enumerate(todo):
                with POB.lock:
                    if build.GEN != gen:  # someone else used the engine in between
                        build._prepare(p, path, spec, itemset, None, skillset)
                        gen = build.GEN
                    cur = it["value"]
                    new = (False if it["on"] else True) if it["type"] == "check" else (0 if it["on"] else MECHANICS[it["var"]][0])
                    try:
                        POB.call("dash_set_configs", values={it["var"]: new})
                        h = build._headline(p, build._measure(p, only))
                        POB.call("dash_set_configs", values={it["var"]: cur if cur is not None else False})
                        if base:
                            # effect of having it ON, relative to having it OFF
                            hi, lo = (base, h) if it["on"] else (h, base)
                            effects[it["var"]] = round((hi / lo - 1) * 100, 1) if lo else None
                    except PobError:
                        effects[it["var"]] = None
                state["progress"] = round(100 * (i + 1) / max(1, len(todo)))
                time.sleep(0.05)        # let a click that waits for the engine go first
            with _lock:
                # drop this build's results from before its file, counted skills or buff choices changed
                for k in [k for k in _scans if json.loads(k)[:2] == [pid, path] and json.loads(k)[2:5] != json.loads(key)[2:5]]:
                    del _scans[k]
                if len(_scans) > 400:
                    _scans.clear()
                _scans[key] = {"done": True, "effects": effects}
                try:
                    _SCAN_FILE.parent.mkdir(parents=True, exist_ok=True)
                    _SCAN_FILE.write_text(json.dumps(_scans), encoding="utf-8")
                except OSError:
                    pass
        finally:
            _scanning.pop(key, None)

    if wait:
        return work()
    threading.Thread(target=work, daemon=True).start()


def set_choice(pid: str, var: str | None = None, value=None, off: bool | None = None, reset: bool = False) -> dict:
    p = settings.profile(pid)
    b = dict(p.get("buffs") or {})
    if reset:
        b = {k: v for k, v in b.items() if k.startswith("_")}
    if off is not None:
        b["_off"] = bool(off)
        if not off:
            b.pop("_off")
    if var:
        if not re.fullmatch(r"[A-Za-z0-9 ']{1,80}", var):
            raise KeyError("unknown option")
        if value is None:
            b.pop(var, None)
        else:
            b[var] = value
    return settings.save_profile(pid, {"buffs": b})


def live(key: str, saved: dict | None = None) -> dict | None:
    """The buffs with their measured effects; `saved` is what was kept with the calculation (after a restart)."""
    d = _decisions.get(key)
    if d:
        return summary(d)
    if not saved or not saved.get("items"):
        return saved
    scan = _scans.get(key) or {}
    eff = scan.get("effects") or {}
    run = _scanning.get(key)
    return {**saved, "items": [{**it, "effect": eff.get(it["var"])} for it in saved["items"]],
            "scan": "done" if scan.get("done") else "running" if run else "none", "progress": (run or {}).get("progress")}
