"""Item and gem icons: the picture poe2db shows for an item, base type or gem.

Only the picture's address is stored (data/cache/icons.json); the browser loads the
image itself from poe2db's image host. Unknown names are looked up in the background.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
FILE = Path(__file__).parent / "data" / "cache" / "icons.json"
IMG_PREFIX = "https://cdn.poe2db.tw/image/"
RETRY_MISSING_AFTER = 7 * 86400

_lock = threading.Lock()
_queue: list[str] = []
_worker: threading.Thread | None = None
try:
    _cache: dict[str, dict] = json.loads(FILE.read_text(encoding="utf-8-sig"))
except Exception:
    _cache = {}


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


def _fetch(name: str) -> str | None:
    for slug in _candidates(name):
        req = urllib.request.Request(f"https://poe2db.tw/us/{slug}", headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                html = r.read(600_000).decode("utf-8", "replace")
        except Exception:
            time.sleep(1.5)
            continue
        m = re.search(r'property="og:image"\s+content="([^"]+)"', html)
        time.sleep(1.5)
        if m and m.group(1).startswith(IMG_PREFIX) and "/Art/" in m.group(1):
            return m.group(1)
        # skills without a gem (ascendancy or item-granted) only show their skill icon
        m = re.search(r'https://cdn\.poe2db\.tw/image/art/2dart/skillicons/4k/[\w\-/]+\.webp', html, re.I)
        if m:
            return m.group(0)
    return None


def _work() -> None:
    while True:
        with _lock:
            if not _queue:
                return
            name = _queue[0]
        try:
            url = _fetch(name)
        except Exception:
            url = None
        with _lock:
            _cache[name] = {"url": url, "t": time.time()}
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
            c = _cache.get(n)
            if c and (c.get("url") or time.time() - c.get("t", 0) < RETRY_MISSING_AFTER):
                out[n] = c.get("url")
                continue
            if n not in _queue:
                _queue.append(n)
            pending += 1
        if _queue and (_worker is None or not _worker.is_alive()):
            _worker = threading.Thread(target=_work, daemon=True)
            _worker.start()
    return {"icons": out, "pending": pending}
