"""Live prices.

- Currency, runes, soul cores: poe2db Currency Exchange ratios (same reader the
  poe2-crafting skill uses).
- Uniques and saved searches: the official trade site's public search API
  (no login needed). Requests are spaced well inside the site's rate limits and
  results are cached, so a full refresh is slow on purpose.

A price here is the median of the cheapest online listings, converted to
Exalted Orbs with the day's exchange ratios. It is an asking price, not a sale.
"""
from __future__ import annotations

import importlib.util
import json
import statistics
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import settings

UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
CACHE_FILE = settings.DATA / "cache" / "prices.json"
TRADE = "https://www.pathofexile.com/api/trade2"

_lock = threading.RLock()
_net_lock = threading.Lock()
_last_request = 0.0
BLOCK_FILE = CACHE_FILE.with_name("trade_block.json")
try:
    _blocked_until = float(json.loads(BLOCK_FILE.read_text(encoding="utf-8"))["until"])
except Exception:
    _blocked_until = 0.0


class RateLimited(RuntimeError):
    """The trade site told us to wait. The lookup is retried after the wait."""


def _save_block() -> None:
    try:
        BLOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
        BLOCK_FILE.write_text(json.dumps({"until": _blocked_until}), encoding="utf-8")
    except OSError:
        pass
_queue: list[tuple[str, dict]] = []
_queued: set[str] = set()
_worker: threading.Thread | None = None
_status = {"working": False, "pending": 0, "lastError": None}

TRADE_CURRENCY = {  # trade currency id -> exchange item name
    "exalted": "Exalted Orb", "chaos": "Chaos Orb", "divine": "Divine Orb", "alch": "Orb of Alchemy",
    "regal": "Regal Orb", "vaal": "Vaal Orb", "annul": "Orb of Annulment", "aug": "Orb of Augmentation",
    "transmute": "Orb of Transmutation", "chance": "Orb of Chance",
}


def _load() -> dict:
    if CACHE_FILE.is_file():
        try:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


_cache: dict = _load()


def _save() -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_cache, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CACHE_FILE)


def _max_age() -> float:
    return float(settings.get("price_max_age_minutes")) * 60


# ---------------------------------------------------------------- exchange --
_skill_mod = None


def _skill():
    global _skill_mod
    if _skill_mod is None:
        path = Path(settings.get("skill_dir")) / "scripts" / "poe2db_price.py"
        spec = importlib.util.spec_from_file_location("poe2db_price", path)
        _skill_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_skill_mod)
    return _skill_mod


def _exchange_fetch(name: str) -> dict:
    sk = _skill()
    url, rows = sk.rows_for(name)
    if not rows:
        return {"ok": False, "url": url, "error": "not on the Currency Exchange"}
    units = sk.per_unit(rows, name)
    if not units:
        return {"ok": False, "url": url, "error": "no exchange rows for this item"}
    return {"ok": True, "url": url, "units": [{"price": p, "currency": c, "volume": v} for p, c, v in units]}


def rates(force: bool = False) -> dict:
    """Exalted value of 1 Divine and 1 Chaos, from the Divine Orb exchange page."""
    with _lock:
        r = _cache.get("rates")
        if r and not force and time.time() - r["t"] < _max_age():
            return r
    d = _exchange_fetch("Divine Orb")
    out = {"t": time.time(), "divine_ex": None, "chaos_ex": None, "source": d.get("url")}
    if d["ok"]:
        by = {u["currency"].lower(): u for u in d["units"]}
        if "exalted orb" in by:
            out["divine_ex"] = by["exalted orb"]["price"]
        if "chaos orb" in by and out["divine_ex"]:
            out["chaos_ex"] = out["divine_ex"] / by["chaos orb"]["price"]
    with _lock:
        if out["divine_ex"]:
            _cache["rates"] = out
            _save()
        elif r:
            return r
    return out


def _to_ex(amount: float, currency: str, rt: dict) -> float | None:
    c = currency.lower()
    if c in ("exalted", "exalted orb"):
        return amount
    if c in ("divine", "divine orb"):
        return amount * rt["divine_ex"] if rt.get("divine_ex") else None
    if c in ("chaos", "chaos orb"):
        return amount * rt["chaos_ex"] if rt.get("chaos_ex") else None
    name = TRADE_CURRENCY.get(c)
    if name:
        e = exchange(name)
        if e.get("ex") is not None:
            return amount * e["ex"]
    return None


def exchange(name: str, force: bool = False) -> dict:
    key = "x:" + name
    with _lock:
        c = _cache.get(key)
        if c and not force and time.time() - c["t"] < _max_age():
            return c
    try:
        d = _exchange_fetch(name)
    except Exception as e:
        d = {"ok": False, "error": f"lookup failed: {e}", "url": None}
    out = {"t": time.time(), "name": name, "source": d.get("url"), "ex": None, "error": d.get("error")}
    if d["ok"]:
        rt = rates()
        best = max(d["units"], key=lambda u: u["volume"])
        out["raw"] = {"price": best["price"], "currency": best["currency"], "volume": best["volume"]}
        if name.lower() == "exalted orb":
            out["ex"] = 1.0
        else:
            out["ex"] = _to_ex(best["price"], best["currency"], rt)
    with _lock:
        if out["ex"] is not None or not c:
            _cache[key] = out
            _save()
        else:
            return c
    return out


# ------------------------------------------------------------------- trade --
_pace: dict[str, dict] = {}   # per endpoint kind: {"rules": [(max, period, hits)], "next": earliest next call, "last": t}
_DEFAULT_GAP = {"search": 7.0, "fetch": 3.0, "data": 7.0}      # until the site has told us its limits
SHARE = 0.5                   # price updates in the background use about this share of a limit
SHARE_ASKED = 0.7             # a search somebody waits for may use a little more


def _kind(url: str) -> str:
    return "search" if "/search/" in url else "fetch" if "/fetch/" in url else "data"


def _learn_limits(kind: str, headers: dict) -> None:
    """Remember the limits the site announces (X-Rate-Limit-<rule>: max:period:penalty) and how much of each is used
    (-State: hits:period:active; counted for this internet address, so other windows and programs are included)."""
    h = {k.lower(): v for k, v in headers.items()}
    p = _pace.setdefault(kind, {"rules": [], "next": 0.0, "last": 0.0})
    rules = []
    for rule in (h.get("x-rate-limit-rules") or "").split(","):
        rule = rule.strip().lower()
        for lim, st in zip((h.get(f"x-rate-limit-{rule}") or "").split(","),
                           (h.get(f"x-rate-limit-{rule}-state") or "").split(",")):
            try:
                mx, period, _ = (int(x) for x in lim.split(":"))
                hits, _, active = (int(x) for x in st.split(":"))
            except ValueError:
                continue
            rules.append((mx, period, hits))
            if active:
                p["next"] = max(p["next"], time.time() + active)
    if rules:
        p["rules"] = rules


def _gap(kind: str, asked: bool = False) -> float:
    """Seconds to leave after the last call. A limit slows us down only as it fills up: free while less than half of
    our share is used, then ever slower, so a long limit (300 searches in 6 hours) does not delay the first ones."""
    rules = (_pace.get(kind) or {}).get("rules")
    if not rules:
        return _DEFAULT_GAP[kind]
    gap = 2.0
    for mx, period, hits in rules:
        share = mx * (SHARE_ASKED if asked else SHARE)
        used = hits / share
        if hits + 2 >= mx:
            gap = max(gap, period)
        elif used >= 0.5:
            gap = max(gap, period / share * max(used, 0.5) ** 4)
    return gap


def _http(url: str, body: dict | None = None, max_wait: float | None = None) -> tuple[dict, dict]:
    """`max_wait`: somebody is waiting for the answer; raise RateLimited instead of waiting longer than this."""
    global _last_request, _blocked_until
    kind = _kind(url)
    asked = max_wait is not None
    if not _net_lock.acquire(timeout=max_wait if asked else -1):
        raise RateLimited("The trade site is busy with price updates; try again in a minute.")
    try:
        p = _pace.setdefault(kind, {"rules": [], "next": 0.0, "last": 0.0})
        now = time.time()
        if asked:       # the dashboard and its chat are separate programs: the other one may have been told to stop
            try:
                _blocked_until = max(_blocked_until, float(json.loads(BLOCK_FILE.read_text(encoding="utf-8"))["until"]))
            except Exception:
                pass
        wait = max(_blocked_until - now, p["next"] - now, _gap(kind, asked) - (now - p["last"]),
                   2.0 - (now - _last_request), 0)
        if asked and wait > max_wait:
            raise RateLimited(f"The trade site allows only so many searches; the next one is possible in about "
                              f"{int(wait / 60) + 1} min")
        if wait > 0:
            time.sleep(wait)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Content-Type": "application/json",
                                                              "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20 if asked else 40) as r:
                _last_request = p["last"] = time.time()
                headers = dict(r.headers)
                _learn_limits(kind, headers)
                return json.loads(r.read().decode("utf-8")), headers
        except urllib.error.HTTPError as e:
            _last_request = p["last"] = time.time()
            if e.code == 429:
                retry = float(e.headers.get("Retry-After") or 120)
                _blocked_until = time.time() + retry + 5
                _save_block()
                raise RateLimited(f"The trade site asked to slow down; price updates resume in about {int(retry / 60) + 1} min")
            try:
                msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message")
            except Exception:
                msg = None
            raise RuntimeError(msg or f"trade site answered HTTP {e.code}")
    finally:
        _net_lock.release()


def _league_url() -> str:
    return urllib.parse.quote(settings.get("league"))


_stats_index: dict[str, list[dict]] | None = None


def stat_ids(text: str, group: str = "explicit") -> list[str]:
    """Trade stat ids whose text matches exactly (case-insensitive), in the given
    group (explicit / implicit / rune ...). Read from the trade site's own list."""
    global _stats_index
    if _stats_index is None:
        f = CACHE_FILE.parent / "trade_stats.json"
        if f.is_file() and time.time() - f.stat().st_mtime < 7 * 86400:
            data = json.loads(f.read_text(encoding="utf-8"))
        else:
            data, _ = _http(f"{TRADE}/data/stats")
            f.write_text(json.dumps(data), encoding="utf-8")
        idx: dict[str, list[dict]] = {}
        for g in data.get("result", []):
            for e in g.get("entries", []):
                idx.setdefault(e["text"].lower(), []).append({"id": e["id"], "type": e.get("type", "")})
        _stats_index = idx
    return [e["id"] for e in _stats_index.get(text.lower(), []) if e["type"] == group]


def build_query(entry: dict) -> dict:
    """Trade query for a price entry. kinds: unique (by name), type (by base /
    gem / soul core name), search (category + stat texts resolved to ids)."""
    q: dict = {"status": {"option": "online"}}
    kind = entry["kind"]
    if kind == "unique":
        q["name"] = entry["name"]
    elif kind == "type":
        q["type"] = entry["name"]
    elif kind == "search":
        s = entry["search"]
        if s.get("category"):
            q["filters"] = {"type_filters": {"filters": {"category": {"option": s["category"]}}}}
        if s.get("type"):
            q["type"] = s["type"]
        filters = []
        for st in s.get("stats", []):
            ids = stat_ids(st["text"], st.get("group", "explicit"))
            if not ids:
                raise RuntimeError(f"trade site has no stat named: {st['text']}")
            f = {"id": ids[0]}
            if st.get("min") is not None:
                f["value"] = {"min": st["min"]}
            filters.append(f)
        if filters:
            q["stats"] = [{"type": "and", "filters": filters}]
    else:
        raise RuntimeError(f"unknown price entry kind: {kind}")
    return {"query": q, "sort": {"price": "asc"}}


def _trade_fetch(entry: dict) -> dict:
    out = {"t": time.time(), "ex": None, "listings": [], "total": 0, "error": None, "link": None}
    try:
        body = build_query(entry)
        s, _ = _http(f"{TRADE}/search/poe2/{_league_url()}", body)
        out["total"] = s.get("total", 0)
        out["link"] = f"https://www.pathofexile.com/trade2/search/poe2/{_league_url()}/{s['id']}"
        ids = s.get("result", [])[:8]
        if ids:
            f, _ = _http(f"{TRADE}/fetch/{','.join(ids)}?query={s['id']}&realm=poe2")
            rt = rates()
            for x in f.get("result", []):
                p = (x.get("listing") or {}).get("price") or {}
                if p.get("amount") is None:
                    continue
                ex = _to_ex(float(p["amount"]), p.get("currency", ""), rt)
                out["listings"].append({"amount": p["amount"], "currency": p.get("currency"), "ex": ex,
                                        "indexed": (x.get("listing") or {}).get("indexed")})
            vals = sorted(l["ex"] for l in out["listings"] if l["ex"] is not None)[:5]
            if vals:
                out["ex"] = statistics.median(vals)
                out["low"] = vals[0]
        else:
            out["error"] = "no online listings"
    except RateLimited:
        raise
    except Exception as e:
        out["error"] = str(e)
    return out


def _key(entry: dict) -> str:
    if entry["kind"] == "exchange":
        return "x:" + entry["name"]
    if entry["kind"] == "search":
        return "s:" + json.dumps(entry["search"], sort_keys=True)
    return f"{entry['kind'][0]}:{entry['name']}"


def _work() -> None:
    while True:
        with _lock:
            if not _queue:
                _status["working"] = False
                _status["pending"] = 0
                return
            key, entry = _queue.pop(0)
            _status["pending"] = len(_queue)
        requeued = False
        try:
            if entry["kind"] == "exchange":
                exchange(entry["name"], force=True)
            else:
                try:
                    res = _trade_fetch(entry)
                except RateLimited as e:
                    with _lock:  # put it back; the next request waits out the pause
                        _queue.insert(0, (key, entry))
                        _status["pending"] = len(_queue)
                        _status["lastError"] = str(e)
                    requeued = True
                    continue
                with _lock:
                    old = _cache.get(key)
                    if res["ex"] is None and old and old.get("ex") is not None:
                        old["error"] = res["error"]
                        old["stale"] = True
                    else:
                        _cache[key] = res
                    _save()
                _status["lastError"] = res["error"] if res["error"] and res["error"] != "no online listings" else None
        except Exception as e:
            _status["lastError"] = str(e)
        finally:
            if not requeued:
                with _lock:
                    _queued.discard(key)


def ensure(entries: list[dict], force: bool = False) -> None:
    """Queue entries whose cached price is missing or older than the max age."""
    global _worker
    with _lock:
        for e in entries:
            k = _key(e)
            c = _cache.get(k)
            if k in _queued:
                continue
            if force or not c or time.time() - c.get("t", 0) > _max_age():
                _queue.append((k, e))
                _queued.add(k)
        _status["pending"] = len(_queue)
        if _queue and (_worker is None or not _worker.is_alive()):
            _status["working"] = True
            _worker = threading.Thread(target=_work, daemon=True)
            _worker.start()


def lookup(entry: dict) -> dict:
    with _lock:
        c = dict(_cache.get(_key(entry)) or {})
    c["queued"] = _key(entry) in _queued
    return c


def status() -> dict:
    with _lock:
        paused = _blocked_until if _blocked_until > time.time() else None
        return {**_status, "rates": _cache.get("rates"), "pausedUntil": paused}
