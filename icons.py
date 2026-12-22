"""Item and gem icons: the picture poe2db shows for an item, base type or gem.

Only the picture's address is stored (data/cache/icons.json); the browser loads the
image itself from poe2db's image host. icons_seed.json holds addresses already known, so a
new install shows most pictures at once. Other names are looked up in the background.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import settings

UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
FILE = settings.DATA / "cache" / "icons.json"
IMG_PREFIX = "https://cdn.poe2db.tw/image/"
RETRY_MISSING_AFTER = 7 * 86400
RETRY_FAILED_AFTER = 600        # the site could not be reached
HOW = 2                         # raise when the way pictures are found changes: older results are looked up again

_lock = threading.Lock()
_queue: list[str] = []
_worker: threading.Thread | None = None
try:
    _cache: dict[str, dict] = json.loads(FILE.read_text(encoding="utf-8-sig"))
except Exception:
    _cache = {}
try:
    _seed: dict[str, str] = json.loads((settings.ROOT / "icons_seed.json").read_text(encoding="utf-8"))
except Exception:
    _seed = {}


def _known(name: str) -> dict | None:
    """The saved answer for this name, if it can still be used."""
    c = _cache.get(name)
    if c and c.get("how") == HOW:
        if c.get("url") or time.time() - c.get("t", 0) < (RETRY_FAILED_AFTER if c.get("failed") else RETRY_MISSING_AFTER):
            return c
    if name in _seed:
        return {"url": _seed[name]}
    # saved by an older version: an item picture is right, a skill picture may be a neighbour's
    return c if c and "/2ditems/" in (c.get("url") or "").lower() else None


def _save() -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_cache, ensure_ascii=False), encoding="utf-8")
    tmp.replace(FILE)


def _candidates(name: str) -> list[str]:
    """Page names to try on poe2db for an item, base or gem name."""
    n = name.strip()
    out = [n]
    m = re.match(r"^(.*?)\s+(I|II|III|IV|V)$", n)   # support gem tiers share one picture
    if m:
        out.append(m.group(1))
    if n.startswith("Companion: "):
        out.append(n.split(": ", 1)[1])
    seen, res = set(), []
    for c in out:
        slug = urllib.parse.quote(re.sub(r"\s+", "_", c.replace("'", "").replace("’", "")))
        if slug and slug not in seen:
            seen.add(slug)
            res.append(slug)
    return res


def picture(html: str) -> str | None:
    """The address of the picture of the page's own item, or its skill icon when it has no item picture."""
    parts = html.split("newItemPopup")
    own = parts[1] if len(parts) > 1 else ""        # the page's first item box; later ones are other items
    m = re.search(r'class="itemboximage".*?<img[^>]*?\ssrc="([^"]+)"', own, re.S)
    if m and m.group(1).startswith(IMG_PREFIX):
        return m.group(1)
    # skills without a gem (ascendancy or item-granted) only show their skill icon
    m = re.search(r'https://cdn\.poe2db\.tw/image/art/2dart/skillicons/4k/[\w\-/]+\.webp', html, re.I)
    return m.group(0) if m else None


def _fetch(name: str) -> str | None:
    """None: poe2db has no picture for it. Raises when the site could not be read."""
    failed = None
    for slug in _candidates(name):
        req = urllib.request.Request(f"https://poe2db.tw/us/{slug}", headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                url = picture(r.read(600_000).decode("utf-8", "replace"))
            if url:
                return url
        except urllib.error.HTTPError as e:
            if e.code != 404:
                failed = e
        except Exception as e:
            failed = e
        finally:
            time.sleep(1.5)
    if failed:
        raise failed
    return None


def _work() -> None:
    while True:
        with _lock:
            if not _queue:
                return
            name = _queue[0]
        got = {"how": HOW}
        try:
            got["url"] = _fetch(name)
        except Exception:
            got.update(url=None, failed=True)
        with _lock:
            _cache[name] = {**got, "t": time.time()}
            _queue.remove(name)
            try:
                _save()
            except OSError:
                pass


def lookup(names: list[str]) -> dict:
    """Known icon addresses for these names; unknown ones are queued for lookup."""
    global _worker
    out, pending = {}, 0
    with _lock:
        for n in dict.fromkeys(x for x in names if isinstance(x, str) and x.strip()):
            c = _known(n)
            if c:
                out[n] = c.get("url")
                continue
            if n not in _queue:
                _queue.append(n)
            pending += 1
        if _queue and (_worker is None or not _worker.is_alive()):
            _worker = threading.Thread(target=_work, daemon=True)
            _worker.start()
    return {"icons": out, "pending": pending}
