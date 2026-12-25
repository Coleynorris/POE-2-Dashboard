"""PoE2 build dashboard - local web server (127.0.0.1 only)."""
from __future__ import annotations

import asyncio
import itertools
import json
import os
import re
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import buffs
import build
import chat
import dps
import guidegen
import icons
import library
import pages
import prices
import reference
import settings
import appsetup
import tips
import trade

ROOT = Path(__file__).parent
ADVICE = json.loads((ROOT / "data" / "advice.json").read_text(encoding="utf-8"))
SLOT_CATEGORY = {"Helmet": "armour.helmet", "Body Armour": "armour.chest", "Gloves": "armour.gloves",
                 "Boots": "armour.boots", "Amulet": "accessory.amulet", "Ring 1": "accessory.ring",
                 "Ring 2": "accessory.ring", "Belt": "accessory.belt"}


def ok(data) -> JSONResponse:
    return JSONResponse(data)


def fail(msg: str, code: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=code)


async def safe(fn, *a, **k):
    try:
        return ok(await run_in_threadpool(fn, *a, **k))
    except KeyError as e:
        return fail(str(e), 404)
    except Exception as e:
        return fail(f"{type(e).__name__}: {e}", 500)


def _int(v):
    return int(v) if v not in (None, "", "null") else None


# ------------------------------------------------------------------ builds --
def _profiles() -> dict:
    bdir = Path(settings.get("builds_dir"))
    files = sorted(f.name for f in bdir.glob("*.xml")) if bdir.is_dir() else []
    ps = []
    preparing = {j.get("profileId") for j in guidegen.jobs() if j.get("status") == "running" and j.get("profileId")}
    for p in settings.profiles():
        if p["id"] in preparing:
            continue
        path = Path(settings.build_path(p))
        ps.append({"id": p["id"], "name": p["name"], "kind": p.get("kind"), "summary": p.get("summary"),
                   "file": p["file"], "fileExists": path.is_file(), "guides": p.get("guides", []),
                   "dpsGroups": p.get("dps_groups", []), "character": _linked(p), "added": bool(p.get("added"))})
    setups = [{k: j.get(k) for k in ("id", "name", "status", "error", "steps", "started", "links", "pageLink", "profileId")} | {"stage": guidegen.stage(j)}
              for j in guidegen.jobs() if j.get("profile") and not j.get("dismissed") and j["status"] != "done"]
    return {"profiles": ps, "setups": setups, "pagesDir": str(pages.DIR), "buildFiles": files, "buildsDir": str(bdir), "league": settings.get("league")}


async def api_profiles(request: Request):
    return await safe(_profiles)


def _health() -> dict:
    """What the first-run screen checks: every piece the dashboard needs, and where it looked."""
    pob = Path(settings.get("pob_dir"))
    bdir = Path(settings.get("builds_dir"))
    kb = settings.kb_db_dir() / "kb.sqlite"
    app = bool(settings.APP)
    appsetup.refresh_path()
    p2 = Path(settings.get("poe2_mcp_dir")) / "dist" / "index.js"
    pm = Path(settings.get("pob_mcp_dir")) / "lua" / "pob_bridge.lua"
    try:
        import youtube
        ytdlp = bool(youtube._ytdlp())
    except BaseException:
        ytdlp = False
    try:
        import youtube
        ff = bool(youtube._ffmpeg())
    except BaseException:
        ff = False
    checks = [
        {"name": "Path of Building (PoE2)", "ok": settings.is_pob(pob), "need": True, "where": str(pob),
         "act": "pob", "fix": "It was not found on its own. Install Path of Building Community (PoE2), or select its folder."},
        {"name": "Path of Building builds folder", "ok": bdir.is_dir(), "need": False, "where": str(bdir),
         "act": "builds", "fix": "Save a build in Path of Building once, or select the folder it saves builds in."},
        {"name": "pob-mcp (Path of Building engine bridge)", "ok": pm.is_file(), "need": True, "where": str(pm.parent.parent),
         "fix": "Install the app again." if app else "Run setup.ps1."},
        {"name": "PoE 2 knowledge base", "ok": kb.is_file() and kb.stat().st_size > 0, "need": False, "where": str(kb),
         "fix": "It is built when the dashboard first starts (a few minutes)."},
        {"name": "poe2 MCP server (poe.ninja, poe2db, wiki)", "ok": p2.is_file() and bool(settings.node_exe()), "need": False,
         "where": str(p2), "fix": "Install the app again." if app else "Install Node.js 22+, then run setup.ps1."},
        {"name": "yt-dlp (chat reads YouTube videos)", "ok": ytdlp, "need": False, "where": "",
         "act": "ytdlp", "fix": "Optional: lets the chat read YouTube guides."},
        {"name": "ffmpeg (chat looks at video stills)", "ok": ff, "need": False, "where": "",
         "act": "ffmpeg", "fix": "Optional: lets the chat see what is on screen in a video."},
        {"name": "Git for Windows (Claude's command tool)", "ok": appsetup.git_ok(), "need": False, "where": "",
         "act": "git", "fix": "Claude uses it to run the video reader and the crafting odds scripts."},
    ]
    return {"checks": checks, "chat": chat.status(), "league": settings.get("league")}


async def api_health(request: Request):
    return await safe(_health)


async def api_app(request: Request):
    return await safe(appsetup.info)


async def api_setup(request: Request):
    """The setup buttons: select a folder, open an installer or Claude's own sign-in in a window."""
    body = await request.json()
    if body.get("folder"):
        def change():
            r = appsetup.set_folder(str(body["folder"]), str(body.get("path") or ""))
            with build.POB.lock:
                build.POB.stop()      # the engine starts again from the new folder
            return r
        return await safe(change)
    return await safe(appsetup.run, str(body.get("run") or ""))


async def api_app_stop(request: Request):
    """The app window asks an older version of the server, still running after an update, to stop."""
    threading.Timer(0.3, _stop_everything).start()
    return ok({"stopping": True})


async def api_profile_save(request: Request):
    body = await request.json()
    pid = request.path_params["pid"]
    changes = {}
    if "file" in body:
        changes["file"] = str(body["file"])
    if "guides" in body:
        changes["guides"] = [{"title": str(g.get("title") or g.get("url"))[:200], "url": str(g["url"])[:500]}
                             for g in body["guides"] if str(g.get("url", "")).startswith(("http://", "https://"))]
    if "dpsGroups" in body:
        changes["dps_groups"] = [str(x) for x in body["dpsGroups"]]
    if body.get("kind") in ("auto", "minion", "herald", "skill"):
        changes["kind"] = body["kind"]
    return await safe(settings.save_profile, pid, changes)


async def api_overview(request: Request):
    q = request.query_params

    def run():
        view = _int(q.get("spec")), _int(q.get("itemset")), _int(q.get("skillset"))
        ov = build.overview(q["profile"], view[0], view[1], q.get("refresh") == "1", _int(q.get("ws")), view[2])
        p = settings.profile(q["profile"])
        path = settings.build_path(p)
        # Claude's calculation starts by itself for the build's own versions, not for every mix of sets on the way
        norm = build.normal(p, path, *view)[:3]
        own = p.get("custom") or norm in build.views(p, path) and (not any(norm) or build.full(p, norm))
        return {**ov, "dpsNotes": p.get("dps_notes") or "", "versions": build.versions(p, path),
                "buffs": buffs.live(ov.get("buffsKey") or "", ov.get("buffs")) or {},
                "dpsJob": dps.status(q["profile"], *view, start=bool(own))}
    return await safe(run)


async def api_dps(request: Request):
    """GET: how far Claude's damage calculation for this view is. POST: let Claude do it again."""
    again = request.method == "POST"
    q = await request.json() if again else request.query_params
    if again and isinstance(q.get("notes"), str):
        # how the user plays, in their own words; a changed note means a new calculation
        await run_in_threadpool(settings.save_profile, str(q["profile"]), {"dps_notes": q["notes"].strip()[:1500]})
    return await safe(dps.status, str(q["profile"]), _int(q.get("spec")), _int(q.get("itemset")), _int(q.get("skillset")),
                      False, again)


async def api_preview(request: Request):
    body = await request.json()
    text = (body.get("text") or "").strip()
    if not text:
        return fail("Paste an item first (Ctrl+C on the item in game).")
    return await safe(build.preview_item, body["profile"], text, body.get("slot") or None)


# ------------------------------------------------------------------- trade --
def _trade_item(body: dict) -> dict:
    it = body.get("item")
    if not isinstance(it, dict) or not isinstance(it.get("mods"), list):
        raise ValueError("No item given.")
    keep = ("slot", "rarity", "title", "baseName", "name", "type", "subType", "itemLevel")
    return {**{k: it.get(k) for k in keep},
            "mods": [{k: m.get(k) for k in ("text", "kind", "fractured", "desecrated", "crafted", "range")}
                     for m in it["mods"] if isinstance(m, dict) and isinstance(m.get("text"), str)][:40]}


async def api_trade_mods(request: Request):
    body = await request.json()
    try:
        item = _trade_item(body)
    except ValueError as e:
        return fail(str(e))
    return await safe(trade.item_mods, item)


def _linked(p: dict) -> str | None:
    """The player's own character linked to a configured build (`character` in profiles.json), if its file exists."""
    cid = p.get("character")
    if not cid:
        return None
    try:
        return cid if Path(settings.build_path(settings.profile(cid))).is_file() else None
    except KeyError:
        return None


def _guide(pid: str) -> dict:
    p = settings.profile(pid)
    notes = ""
    path = Path(settings.build_path(p))
    if path.is_file():
        n = ET.parse(path).getroot().find("Notes")
        notes = (n.text or "").strip() if n is not None else ""
        notes = re.sub(r"\^x[0-9A-Fa-f]{6}|\^\d", "", notes)
    # Path of Building files on this PC whose notes name one of this build's guide links
    urls = [g.get("url", "").rstrip("/") for g in p.get("guides", []) if g.get("url")]
    made = []
    if urls:
        for b in library.list_builds()["builds"]:
            if b["id"] == pid:
                continue
            folder = settings.IMPORTS if b["id"].startswith("imp:") else Path(settings.get("builds_dir"))
            try:
                text = (folder / b["file"]).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if any(u in text for u in urls):
                made.append({k: b.get(k) for k in ("id", "name", "file", "className", "ascendClassName", "level")})
    return {"guides": p.get("guides", []), "notes": notes, "file": str(path), "summary": p.get("summary"), "made": made,
            "character": _linked(p)}


async def api_guide(request: Request):
    return await safe(_guide, request.query_params["profile"])


# ----------------------------------------------------- trials / waystones --
def _numbers(text: str) -> list[float]:
    """Unsigned numbers in a modifier line ('(35-40)%' gives 35 and 40)."""
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]


def _calc(kind: str, text: str, ov: dict, impact: dict | None) -> str | None:
    st = ov["stats"]
    nums = _numbers(text)
    if kind == "enemy_res_all" and impact and nums:
        v = impact["all"].get(str(int(abs(nums[0]))))
        return f"Calculated: {v:+.1f}% damage" if v is not None else None
    if kind == "enemy_res_ele" and impact:
        vals = [impact["ele"].get(k) for k in sorted(impact["ele"], key=int)]
        vals = [v for v in vals if v is not None]
        if vals:
            return f"Calculated: {max(vals):+.1f}% to {min(vals):+.1f}% damage across this modifier's tiers"
    if kind == "player_res" and nums:
        drop = abs(nums[0])
        cap_drop = abs(nums[1]) if len(nums) > 1 else 0
        out = []
        for t in ("Fire", "Cold", "Lightning"):
            cur = st.get(f"{t}Resist") or 0
            over = st.get(f"{t}ResistOverCap") or 0
            new = min(cur + over - drop, 75 - cap_drop)
            out.append(f"{t.lower()} {cur:.0f}% to {new:.0f}%")
        return "Your resistances: " + ", ".join(out)
    if kind == "player_maxres" and nums:
        drop = max(abs(n) for n in nums[:2])
        out = [f"{t.lower()} {st.get(t + 'Resist') or 0:.0f}% to {min(st.get(t + 'Resist') or 0, 75 - drop):.0f}%"
               for t in ("Fire", "Cold", "Lightning")]
        return "Your resistances at worst: " + ", ".join(out)
    if kind == "less_defences" and nums:
        f = 1 - abs(nums[0]) / 100
        return (f"Your energy shield {st.get('EnergyShield') or 0:.0f} to {(st.get('EnergyShield') or 0) * f:.0f}, "
                f"evasion {st.get('Evasion') or 0:.0f} to {(st.get('Evasion') or 0) * f:.0f}")
    if kind == "show_ele_res":
        return "Your resistances now: " + ", ".join(f"{t.lower()} {st.get(t + 'Resist') or 0:.0f}%"
                                                    for t in ("Fire", "Cold", "Lightning"))
    if kind == "show_chaos_res":
        return f"Your chaos resistance now: {st.get('ChaosResist') or 0:.0f}%"
    if kind == "show_armour":
        return f"Your armour now: {st.get('Armour') or 0:.0f}"
    return None


def _numbers_from(pid: str, src: str | None) -> tuple[str, dict]:
    """The build the 'your numbers' lines are calculated from: the selected build, or (src == 'mine')
    the player's own character linked to it. Ratings always follow the selected build's kind."""
    # Always the selected build (the guide): its advice and numbers do not depend on the player's character.
    sid = pid
    ov = build.overview(sid)
    notes = []
    alloc = (((ov.get("tree") or {}).get("state") or {}).get("alloc") or {})
    for node in alloc.values():
        if node.get("n") == "Chaos Inoculation":
            notes.append({"name": node["n"], "lines": node.get("s") or []})
    return sid, {"id": sid, "name": ov["name"], "level": (ov.get("character") or {}).get("level"),
                 "mine": False, "canSwitch": False, "keystones": notes}


def _trials(pid: str, src: str | None = None) -> dict:
    p = settings.profile(pid)
    ref = reference.trial_mods()
    sid, numbers = _numbers_from(pid, src)
    ov = build.overview(sid)
    tiers = sorted({int(abs(_numbers(m["text"])[0])) for m in ref["items"] if m["family"] == "Resistant Monsters"})
    impact = build.enemy_res_impact(sid, tiers, []) if tiers else None
    rules = {r["family"]: r for r in ADVICE["trial"]}
    own = (tips.get(pid) or {}).get("trial") or {}
    fams: dict[str, dict] = {}
    for m in ref["items"]:
        f = fams.setdefault(m["family"], {"family": m["family"], "tiers": []})
        rule = rules.get(m["family"])
        calc = _calc(rule["calc"], m["text"], ov, impact) if rule else None
        if not any(t["tier"] == m["tier"] and t["text"] == m["text"] for t in f["tiers"]):
            f["tiers"].append({"name": m["name"], "tier": m["tier"], "text": m["text"], "calc": calc})
    out = []
    for name, f in fams.items():
        rule = rules.get(name)
        if name in own:
            r = own[name]
            f.update({"rating": r[0], "why": r[1], "from": r[2], "wager": bool(rule.get("wager")) if rule else name.startswith("Wager")})
        elif rule and (rule.get(p.get("kind")) or rule.get("all")):
            r = rule.get(p["kind"]) or rule.get("all")
            f.update({"rating": r[0], "why": r[1], "wager": bool(rule.get("wager"))})
        else:
            f.update({"rating": "unrated", "why": "No advice for this modifier yet: use 'Write advice from the guide' "
                                                 "above, or ask the chatbot.", "wager": name.startswith("Wager")})
        out.append(f)
    return {"about": ADVICE["about"], "source": ref["source"], "fetched": ref["fetched"], "error": ref.get("error"),
            "enemy": impact.get("enemy") if impact else None, "families": out, "numbers": numbers,
            "guide": _guide_tips(pid, "trials")}


def _guide_tips(pid: str, part: str) -> dict:
    t = tips.get(pid)
    return {"text": (t or {}).get(part) or "", "made": (t or {}).get("made"), "has": bool(t),
            "making": _tips_running.get(pid)}


def _waystones(pid: str, src: str | None = None) -> dict:
    p = settings.profile(pid)
    ref = reference.waystone_mods()
    sid, numbers = _numbers_from(pid, src)
    ov = build.overview(sid)
    ele = sorted({int(n) for m in ref["items"] if re.search("Monster Elemental Resistances", m["text"])
                  for n in _numbers(m["text"].split("\n")[0])[:2]})
    impact = build.enemy_res_impact(sid, [], ele) if ele else None
    own = (tips.get(pid) or {}).get("waystone") or {}
    groups: dict[str, dict] = {}
    for m in ref["items"]:
        first = m["text"].split("\n")[0]
        rule = next((r for r in ADVICE["waystone"] if re.search(r["match"], m["text"])), None)
        key = rule["label"] if rule else re.sub(r"\(?-?\d+(\.\d+)?(--?\d+(\.\d+)?)?\)?", "#", first)
        g = groups.setdefault(key, {"label": key, "side": m["side"], "section": m["section"], "variants": [],
                                    "rating": "unrated", "why": "No advice for this modifier yet: use 'Write advice "
                                                                "from the guide' above, or ask the chatbot.", "calc": None})
        lines = [l for l in m["text"].split("\n") if not re.search(r"\[\d+\]", l)]
        txt = "\n".join(lines)
        if not txt:
            continue  # entry with only internal data lines on poe2db
        if txt not in g["variants"]:
            g["variants"].append(txt)
        if key in own:
            r = own[key]
            g.update({"rating": r[0], "why": r[1], "from": r[2]})
        elif rule and rule.get(p.get("kind")):
            r = rule[p["kind"]]
            g.update({"rating": r[0], "why": r[1]})
        if rule:
            g["calc"] = _calc(rule["calc"], first, ov, impact)
    return {"about": ADVICE["about"], "source": ref["source"], "fetched": ref["fetched"], "error": ref.get("error"),
            "groups": [g for g in groups.values() if g["variants"]], "numbers": numbers,
            "guide": _guide_tips(pid, "maps")}


# ------------------------------------------------- preparing a guide build --
_tips_running: dict[str, str] = {}


def _save_views(pid: str, say=None) -> None:
    """Calculate every version of a build that is not kept yet, with both weapon sets, so switching is instant."""
    p = settings.profile(pid)
    todo = build.views(p)
    for n, v in enumerate(todo, 1):
        if say and len(todo) > 1:
            say(f"Calculating version {n} of {len(todo)}")
        try:
            if not build.is_saved(pid, *v):
                build.overview(pid, v[0], v[1], skillset=v[2])
            ov = build.overview(pid, v[0], v[1], skillset=v[2])
            if any(str(g.get("slot")).endswith(" Swap") for g in ov.get("gear") or []):
                other = 1 if (ov.get("weaponSet") or {}).get("active") == 2 else 2
                if not build.is_saved(pid, *v, other):
                    build.overview(pid, v[0], v[1], weaponset=other, skillset=v[2])
        except Exception as e:      # one odd set must not stop the others
            print("could not calculate a version:", pid, v, e)


MAX_CLAUDE = 4      # versions of a new build Claude works out by itself; further ones when they are opened


def _claude_views(pid: str) -> None:
    """Let Claude work out the damage of a new build's versions, one after the other, in the background."""
    p = settings.profile(pid)
    first, *rest = build.views(p)
    size = {(x["itemset"], x["skillset"]): x["points"] for x in build.versions(p)}
    shown = build._shown(p, settings.build_path(p))
    points = lambda v: size.get((v[1] or shown[1], v[2] or shown[2]), 0)
    # the version the build opens with, then the most complete ones (the endgame before the levelling stages)
    for v in [first, *sorted((v for v in rest if size and build.full(p, v)), key=lambda v: -points(v))][:MAX_CLAUDE]:
        dps.status(pid, *v)


def _after_claude(pid: str, view: tuple) -> None:
    """Claude's damage of a view is there: also save what is calculated from it, so nothing is left for a click."""
    try:
        _save_views(pid)
        if tuple(view) == (None, None, None):
            _trials(pid), _waystones(pid)
        buffs.scan(pid, *view, wait=True)
    except Exception as e:
        print("could not finish saving:", pid, e)


def prepare_profile(pid: str, step=None, advice: bool = True) -> None:
    """Everything about a guide build that does not change: the Path of Building calculation (kept on disk), the
    enemy-resistance numbers of the Trials and Waystones tabs (kept on disk), the passive tree, and the advice
    written for this guide. Called when a build is added, and on start-up for builds not prepared yet."""
    say = step or (lambda s: None)
    say("Calculating the build in Path of Building")
    ov = build.overview(pid)
    _save_views(pid, say)
    say("Working out the Trial and Waystone numbers")
    tr, ws = _trials(pid), _waystones(pid)
    try:
        build.tree_graph(pid)
    except Exception:
        pass
    if advice and not tips.get(pid):
        say("Writing Trial and Waystone advice from the guide")
        _tips_running[pid] = "Starting"
        try:
            def note(s):
                _tips_running[pid] = s
                say(s)
            tips.make(pid, ov, tr, ws, note)
        finally:
            _tips_running.pop(pid, None)
    if advice:
        _claude_views(pid)


def _make_tips(pid: str) -> dict:
    p = settings.profile(pid)
    if p.get("custom"):
        raise ValueError("Advice is written for guide builds (the left column), not for characters.")
    if pid in _tips_running:
        return {"started": True}
    if tips.get(pid):
        tips.path(pid).unlink(missing_ok=True)      # write it again
    _tips_running[pid] = "Starting"

    def run():
        try:
            prepare_profile(pid)
        except Exception as e:
            print("advice failed:", pid, e)
        finally:
            _tips_running.pop(pid, None)
    threading.Thread(target=run, daemon=True).start()
    return {"started": True}


async def api_tips_make(request: Request):
    body = await request.json()
    return await safe(_make_tips, str(body.get("profile") or ""))


def _warm_guides() -> None:
    """On start-up: calculate the guide builds that are not kept on disk yet (after a Path of Building update or
    a file change), so opening them is instant. Advice is not written here; that happens when a build is added."""
    time.sleep(3)
    for p in settings.profiles():
        try:
            if not build.is_saved(p["id"]):
                prepare_profile(p["id"], advice=False)
            elif not p.get("custom"):
                _save_views(p["id"])
        except Exception as e:
            print("warm-up failed:", p.get("id"), e)


async def api_trials(request: Request):
    return await safe(_trials, request.query_params["profile"], request.query_params.get("src"))


async def api_waystones(request: Request):
    return await safe(_waystones, request.query_params["profile"], request.query_params.get("src"))


# ------------------------------------------------------------------ prices --
def _tip(it: dict) -> dict:
    return {"title": it["name"], "base": it["base"] if it["base"] != it["name"] else "", "rarity": it["rarity"],
            "mods": it["mods"][:14], "runes": it["runes"]}


def _price_entries(pid: str) -> list[dict]:
    p = settings.profile(pid)
    path = settings.build_path(p)
    entries: list[dict] = []
    seen = set()
    root = ET.parse(path).getroot()
    items_el = root.find("Items")
    sets = [(s.attrib.get("id"), s.attrib.get("title") or "Gear") for s in items_el.iter("ItemSet")] or [(None, "Gear")]
    for sid, title in sets:
        for it in build.equipped_items(path, _int(sid)):
            if it["slot"].startswith(("Flask", "Charm")):
                continue
            if it["rarity"] == "UNIQUE":
                k = ("u", it["name"])
                if k not in seen:
                    seen.add(k)
                    entries.append({"group": title, "label": it["name"], "slot": it["slot"], "kind": "unique",
                                    "name": it["name"], "icon": it["base"] if it["name"] == "Planner Item" else it["name"], "tip": _tip(it)})
            elif it["rarity"] in ("RARE", "MAGIC"):
                entries.append({"group": title, "label": it["name"], "slot": it["slot"],
                                "kind": "manual", "mods": it["mods"][:8], "tip": _tip(it),
                                "icon": it["base"] if it["rarity"] == "RARE" else None,
                                "category": SLOT_CATEGORY.get(it["slot"])})
            for r in it["runes"]:
                k = ("r", r, title)
                if r and r != "None" and k not in seen:
                    seen.add(k)
                    entries.append({"group": title, "label": r, "slot": f"socketed in {it['slot']}",
                                    "kind": "exchange", "name": r, "icon": r})
    for e in p.get("prices", []):
        entries.append(dict(e))
    return entries


def _prices(pid: str, force: bool = False) -> dict:
    entries = _price_entries(pid)
    live = [e for e in entries if e["kind"] != "manual"]
    prices.rates()
    prices.ensure(live, force)
    rt = (prices.status().get("rates") or {})
    rows, totals = [], {}
    for e in entries:
        row = {"group": e.get("group", "Other"), "label": e["label"], "kind": e["kind"], "note": e.get("note"),
               "slot": e.get("slot"), "tip": e.get("tip"),
               "icon": e.get("icon") or (e.get("name") if e["kind"] in ("unique", "exchange", "type") else None)}
        if e["kind"] == "manual":
            row.update({"mods": e.get("mods"), "category": e.get("category")})
        else:
            c = prices.lookup(e)
            row.update({"ex": c.get("ex"), "low": c.get("low"), "t": c.get("t"), "error": c.get("error"),
                        "total": c.get("total"), "link": c.get("link") or c.get("source"),
                        "queued": c.get("queued"), "listings": (c.get("listings") or [])[:5], "raw": c.get("raw")})
            if c.get("ex") is not None:
                totals[row["group"]] = totals.get(row["group"], 0) + c["ex"]
        rows.append(row)
    return {"rows": rows, "totals": totals, "rates": rt, "status": prices.status(),
            "maxAgeMinutes": settings.get("price_max_age_minutes"), "league": settings.get("league")}


async def api_prices(request: Request):
    q = request.query_params
    return await safe(_prices, q["profile"], q.get("refresh") == "1")


# ---------------------------------------------------------------- crafting --
def _crafting(pid: str) -> dict:
    p = settings.profile(pid)
    plans = []
    for plan in p.get("crafting", []):
        plan = json.loads(json.dumps(plan))
        total, opt, missing = 0.0, 0.0, []
        for s in plan["steps"]:
            for u in s.get("uses", []):
                e = prices.exchange(u["item"])
                u["ex"] = e.get("ex")
                u["source"] = e.get("source")
                if e.get("ex") is None:
                    missing.append(u["item"])
                elif s.get("optional"):
                    opt += e["ex"] * u["qty"]
                else:
                    total += e["ex"] * u["qty"]
        plan.update({"costEx": total, "optionalEx": opt, "missingPrices": missing})
        plans.append(plan)
    return {"plans": plans, "rates": prices.rates(), "skill": settings.get("skill_dir")}


async def api_crafting(request: Request):
    return await safe(_crafting, request.query_params["profile"])


# ---------------------------------------------------- characters and guides --
async def api_builds(request: Request):
    return await safe(library.list_builds)


async def api_builds_import(request: Request):
    body = await request.json()
    try:
        return ok(await run_in_threadpool(library.import_build, str(body.get("source") or ""), str(body.get("name") or "")))
    except (ValueError, KeyError) as e:
        return fail(str(e))
    except Exception as e:
        return fail(f"Could not add that build: {e}", 500)


async def api_builds_new(request: Request):
    """The rail's "Add a build": a link or Path of Building code, plus the user's extra info and sources.
    The guide builder makes the build file and a written guide, then the build joins the rail."""
    body = await request.json()
    src, saved = str(body.get("source") or "").strip(), str(body.get("page") or "")
    if not src and not saved:
        return fail("Paste a build link or a Path of Building code first.")
    links, code = [], None
    if saved:
        saved = pages.load(saved.encode("utf-8"), str(body.get("pageName") or ""))
        links = [u for u in [src if re.match(r"^https?://\S+$", src) else "", pages.url_of(saved)] if u]
        if len(links) == 2 and pages._same(*links):
            links = links[:1]
    elif re.match(r"^https?://\S+$", src):
        links.append(src)
    elif re.fullmatch(r"[A-Za-z0-9_\-+/=\s]{200,}", src):
        code = re.sub(r"\s+", "", src)
    else:
        return fail("That is neither a link nor a Path of Building code. A code is the long text you get from "
                    "Path of Building's Import/Export tab or from a guide's 'Copy PoB' button.")
    extra = [u for u in re.findall(r"https?://\S+", str(body.get("sources") or "")) if u not in links]
    try:
        job = await run_in_threadpool(guidegen.start, links + extra, str(body.get("notes") or ""),
                                      str(body.get("name") or ""), None, True, code, saved or None)
        if saved:
            await run_in_threadpool(pages.used, saved)
    except ValueError as e:
        return fail(str(e))
    # not the whole job: it can be waiting for its page already, and its "error" would read as a failed request
    return ok({"id": job["id"], "name": job["name"]})


async def api_builds_remove(request: Request):
    body = await request.json()
    try:
        if body.get("job"):
            await run_in_threadpool(guidegen.dismiss, str(body["job"]))
        else:
            await run_in_threadpool(settings.remove_profile, str(body.get("id") or ""))
    except (ValueError, KeyError) as e:
        return fail(str(e))
    return ok({"ok": True})


async def api_builds_page(request: Request):
    """A build that waits for a saved guide page: open the folder, hand the page over, or go on without it."""
    body = await request.json()
    try:
        if body.get("folder"):
            pages.DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(pages.DIR)
            return ok({"ok": True})
        page = str(body.get("page") or "")
        if page:
            page = pages.load(page.encode("utf-8"), str(body.get("pageName") or ""))
        elif body.get("saved"):
            j = guidegen.job(str(body.get("job") or ""))
            if j["status"] == "running":        # the folder watch was faster than the button
                return ok({"id": j["id"]})
            page = await run_in_threadpool(pages.find, j["links"])
        elif not body.get("skip"):
            return fail("Choose the saved page first.")
        j = await run_in_threadpool(guidegen.resume, str(body.get("job") or ""), page or None)
        if page:
            await run_in_threadpool(pages.used, page)
        return ok({"id": j["id"]})
    except (ValueError, KeyError) as e:
        return fail(str(e))


async def api_builds_copy(request: Request):
    body = await request.json()
    try:
        return ok(await run_in_threadpool(library.copy_to_pob, str(body.get("id") or "")))
    except (ValueError, KeyError) as e:
        return fail(str(e))


async def api_builds_refresh(request: Request):
    body = await request.json()
    try:
        return ok(await run_in_threadpool(library.refresh, str(body.get("id") or "")))
    except (ValueError, KeyError) as e:
        return fail(str(e))
    except Exception as e:
        return fail(f"Could not update that build: {e}", 500)


async def api_guidegen(request: Request):
    if request.method == "GET":
        jid = request.query_params.get("id")
        return await safe(guidegen.job, jid) if jid else await safe(lambda: {"jobs": guidegen.jobs()})
    body = await request.json()
    try:
        if body.get("stop"):
            return ok(await run_in_threadpool(guidegen.stop, str(body["stop"])))
        links = [str(x) for x in (body.get("links") or [])]
        return ok(await run_in_threadpool(guidegen.start, links, str(body.get("notes") or ""),
                                          str(body.get("name") or ""), body.get("character") or None))
    except (ValueError, KeyError) as e:
        return fail(str(e))


# -------------------------------------------------------------------- chat --
async def api_chat_status(request: Request):
    return await safe(chat.status)


async def api_chat(request: Request):
    body = await request.json()
    msg = (body.get("message") or "").strip()
    files = body.get("files") or []
    if not msg and not files:
        return fail("Empty message.")
    try:
        p = settings.profile(body["profile"])
    except KeyError as e:
        return fail(str(e), 404)
    try:
        msg = chat.with_files(msg, await run_in_threadpool(chat.save_uploads, files))
    except ValueError as e:
        return fail(str(e))
    try:
        ov = await run_in_threadpool(build.overview, p["id"])
    except Exception:
        ov = None
    mine = None
    link = _linked(p)
    if link:
        mp = settings.profile(link)
        try:
            mine = (mp, await run_in_threadpool(build.overview, link))
        except Exception:
            mine = (mp, None)
    ctx = chat.context(p, ov, mine)

    def gen():
        try:
            for ev in chat.stream(msg, ctx, body.get("session") or None):
                yield "data: " + json.dumps(ev) + "\n\n"
        except Exception as e:
            yield "data: " + json.dumps({"type": "error", "text": str(e)}) + "\n\n"
        yield "data: " + json.dumps({"type": "done"}) + "\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# ------------------------------------------------------------------- buffs --
def _buffs(pid: str, start_scan: bool = True, spec=None, itemset=None, skillset=None, ws=None) -> dict:
    ov = build.overview(pid, spec, itemset, False, ws, skillset)
    out = buffs.live(ov.get("buffsKey") or "", ov.get("buffs")) or {}
    if start_scan and out.get("scan") == "none":
        p = settings.profile(pid)
        buffs.scan(pid, *build.normal(p, settings.build_path(p), spec, itemset, skillset)[:3])
        out = buffs.live(ov.get("buffsKey") or "", ov.get("buffs")) or out
    out["headline"] = ov.get("headline")
    return out


async def api_buffs(request: Request):
    if request.method == "GET":
        q = request.query_params
        return await safe(_buffs, q["profile"], True, _int(q.get("spec")), _int(q.get("itemset")),
                          _int(q.get("skillset")), _int(q.get("ws")))
    body = await request.json()
    pid = str(body["profile"])
    val = body.get("value")
    if val is not None and not isinstance(val, (bool, int, float)):
        return fail("Bad value.")

    def change():
        buffs.set_choice(pid, var=body.get("var"), value=val, reset=bool(body.get("reset")),
                         off=body.get("off") if isinstance(body.get("off"), bool) else None)
        return _buffs(pid, False, _int(body.get("spec")), _int(body.get("itemset")), _int(body.get("skillset")),
                      _int(body.get("ws")))
    return await safe(change)


# --------------------------------------------------------------- open tabs --
# Every open tab of the dashboard holds one connection to /api/alive. A few seconds after the last one is
# gone the dashboard stops itself together with everything it started (the Path of Building engine, a chat
# answer still being written). Closing the tab is how the dashboard is switched off.
TAB_STALE = 15   # a connection that has not ticked for this long is counted as closed
TAB_GRACE = 15   # seconds without any tab before stopping: covers a reload, or closing and reopening
_tabs: dict[int, float] = {}
_tab_ids = itertools.count(1)
_tab_seen = False


async def api_alive(request: Request):
    async def gen():
        global _tab_seen
        tid = next(_tab_ids)
        _tab_seen = True
        try:
            yield "retry: 2000\n\n"
            while not await request.is_disconnected():
                _tabs[tid] = time.time()
                yield "data: ok\n\n"
                await asyncio.sleep(4)
        finally:
            _tabs.pop(tid, None)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def _stop_everything() -> None:
    """End this process and every process it started."""
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "stopping", flush=True)
    try:
        subprocess.Popen(["taskkill", "/PID", str(os.getpid()), "/T", "/F"], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        time.sleep(5)
    finally:
        os._exit(0)


def _watch_tabs() -> None:
    gone_since = None
    while True:
        time.sleep(2)
        if not _tab_seen or not settings.get("stop_when_closed"):
            gone_since = None
            continue
        now = time.time()
        if any(now - t < TAB_STALE for t in list(_tabs.values())):
            gone_since = None
            continue
        gone_since = gone_since or now
        # a guide being built or a damage calculation takes minutes of Claude's work: let it finish first
        if now - gone_since >= TAB_GRACE and not guidegen._running and not dps.busy():
            _stop_everything()


# -------------------------------------------------------------------- tree --
async def api_treegraph(request: Request):
    return await safe(build.tree_graph, request.query_params["profile"])


async def tree_art(request: Request):
    """Passive tree pictures that Path of Building already has on this PC."""
    ver, name = request.path_params["ver"], request.path_params["name"]
    if not re.fullmatch(r"[0-9_]+", ver) or not re.fullmatch(r"[A-Za-z0-9_-]+\.webp", name):
        return fail("not found", 404)
    f = Path(settings.get("pob_dir")) / "TreeData" / ver / name
    if not f.is_file():
        return fail("not found", 404)
    return FileResponse(f, media_type="image/webp", headers={"Cache-Control": "max-age=86400"})


class LocalOnly:
    """Refuse requests that do not come from this dashboard's own page on this PC
    (blocks other websites and DNS-rebinding tricks from driving the local API)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            port = settings.get("port")
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = h.get("origin")
            if h.get("host") not in hosts or (origin and origin not in {f"http://{x}" for x in hosts}):
                await JSONResponse({"error": "This dashboard only answers its own page on this PC."}, status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


async def api_icons(request: Request):
    body = await request.json()
    names = [str(n)[:120] for n in (body.get("names") or [])][:400]
    return JSONResponse(icons.lookup(names))


async def index(request: Request):
    # Stamp the page's files with their last change time so the browser never shows an old look.
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    for f in ("style.css", "tree.js", "app.js"):
        v = int((ROOT / "static" / f).stat().st_mtime)
        html = html.replace(f"/static/{f}", f"/static/{f}?v={v}")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


app = Starlette(routes=[
    Route("/", index),
    Route("/api/profiles", api_profiles),
    Route("/api/health", api_health),
    Route("/api/app", api_app),
    Route("/api/app/stop", api_app_stop, methods=["POST"]),
    Route("/api/setup", api_setup, methods=["POST"]),
    Route("/api/profiles/{pid}", api_profile_save, methods=["POST"]),
    Route("/api/overview", api_overview),
    Route("/api/dps", api_dps, methods=["GET", "POST"]),
    Route("/api/preview", api_preview, methods=["POST"]),
    Route("/api/buffs", api_buffs, methods=["GET", "POST"]),
    Route("/api/treegraph", api_treegraph),
    Route("/tree-art/{ver}/{name}", tree_art),
    Route("/api/guide", api_guide),
    Route("/api/trials", api_trials),
    Route("/api/waystones", api_waystones),
    Route("/api/tips/make", api_tips_make, methods=["POST"]),
    Route("/api/prices", api_prices),
    Route("/api/crafting", api_crafting),
    Route("/api/icons", api_icons, methods=["POST"]),
    Route("/api/builds", api_builds),
    Route("/api/builds/import", api_builds_import, methods=["POST"]),
    Route("/api/builds/copy", api_builds_copy, methods=["POST"]),
    Route("/api/builds/new", api_builds_new, methods=["POST"]),
    Route("/api/builds/page", api_builds_page, methods=["POST"]),
    Route("/api/builds/remove", api_builds_remove, methods=["POST"]),
    Route("/api/builds/refresh", api_builds_refresh, methods=["POST"]),
    Route("/api/guidegen", api_guidegen, methods=["GET", "POST"]),
    Route("/api/chat/status", api_chat_status),
    Route("/api/chat", api_chat, methods=["POST"]),
    Route("/api/alive", api_alive),
    Route("/api/trade/mods", api_trade_mods, methods=["POST"]),
    Mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static"),
])

app = LocalOnly(app)


def _refresh_kb() -> None:
    """Keep the PoE 2 knowledge base current while the dashboard runs: every hour, rebuild it when it is more
    than 6 hours old (update.py checks the age itself and takes about 10 seconds)."""
    import subprocess
    script = Path(settings.get("kb_dir")) / "update.py"
    while script.is_file():
        try:
            subprocess.run([settings.python_exe(windowless=True), str(script), "--if-older", "6"],
                           cwd=str(script.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as e:
            print("knowledge base refresh failed:", e)
        time.sleep(3600)


if __name__ == "__main__":
    import sys
    settings.prepare_home()
    if sys.stderr is None or sys.stdout is None:  # started without a console window (pythonw)
        log = open(settings.DATA / "server.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
    threading.Thread(target=_watch_tabs, daemon=True).start()
    threading.Thread(target=_refresh_kb, daemon=True).start()
    threading.Thread(target=_warm_guides, daemon=True).start()
    guidegen.PREPARE = prepare_profile
    dps.AFTER = _after_claude
    threading.Thread(target=pages.watch, args=(guidegen.take_page, lambda: bool(guidegen._running)), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=int(settings.get("port")), log_level="warning")
