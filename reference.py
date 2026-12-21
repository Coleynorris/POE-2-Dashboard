"""Fetch and parse reference lists from poe2db so the dashboard never relies on
remembered modifier names: Trial of Chaos modifiers and Waystone modifiers."""
from __future__ import annotations

import html
import json
import re
import time
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
CACHE = Path(__file__).parent / "data" / "cache"
TRIAL_URL = "https://poe2db.tw/us/The_Trial_of_Chaos"
WAYSTONE_URL = "https://poe2db.tw/us/Waystones"
MAX_AGE = 24 * 3600


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", errors="ignore")


def _text(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment)
    t = html.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\u2014", "-")
    return "\n".join(" ".join(x.split()) for x in t.split("\n") if x.strip())


ROMAN = re.compile(r"\s+(I|II|III|IV|V|VI|VII|VIII|IX|X)$")


def family(name: str) -> str:
    return ROMAN.sub("", name.strip())


def parse_trial(page: str) -> list[dict]:
    i = page.find('id="Modifiers"')
    j = page.find('class="tab-pane', i + 20)
    block = page[i: j if j > 0 else None]
    out, seen = [], set()
    for col in block.split('<div class="col">')[1:]:
        m = re.search(r'<div><a class="NormalItem"[^>]*>(.*?)</a></div>', col, re.S)
        if not m:
            continue
        name = _text(m.group(1))
        tier = re.search(r"Tier:\s*<span[^>]*>(\d+)</span>", col)
        mods = [_text(x) for x in re.findall(r'<div class="explicitMod">(.*?)</div>', col, re.S)]
        key = (name, tier.group(1) if tier else "", tuple(mods))
        if key in seen:
            continue
        seen.add(key)
        out.append({"name": name, "family": family(name), "tier": int(tier.group(1)) if tier else None,
                    "text": "\n".join(mods)})
    return out


def parse_waystone(page: str) -> list[dict]:
    out = []
    for sec, label in (("WaystonesMods", "normal"), ("DesecratedWaystoneMods", "desecrated")):
        i = page.find(f'id="{sec}"')
        if i < 0:
            continue
        j = page.find("</tbody>", i)
        for row in re.findall(r"<tr>(.*?)</tr>", page[i:j], re.S):
            tds = re.findall(r"<td>(.*?)</td>", row, re.S)
            if len(tds) < 3:
                continue
            text = _text(tds[2])
            if not text:
                continue
            out.append({"level": _text(tds[0]), "side": _text(tds[1]), "text": text, "section": label})
    return out


def _cached(name: str, url: str, parser, force: bool = False) -> dict:
    f = CACHE / f"{name}.json"
    if f.is_file() and not force:
        d = json.loads(f.read_text(encoding="utf-8"))
        if time.time() - d.get("fetched", 0) < MAX_AGE:
            return d
    try:
        items = parser(_get(url))
        if not items:
            raise RuntimeError("parsed 0 entries (page layout changed?)")
        d = {"fetched": time.time(), "source": url, "items": items}
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return d
    except Exception as e:  # keep serving the last good copy
        if f.is_file():
            d = json.loads(f.read_text(encoding="utf-8"))
            d["error"] = f"refresh failed: {e}"
            return d
        return {"fetched": 0, "source": url, "items": [], "error": str(e)}


def trial_mods(force: bool = False) -> dict:
    return _cached("trial_mods", TRIAL_URL, parse_trial, force)


def waystone_mods(force: bool = False) -> dict:
    return _cached("waystone_mods", WAYSTONE_URL, parse_waystone, force)


if __name__ == "__main__":
    t = trial_mods(True)
    w = waystone_mods(True)
    print("trial", len(t["items"]), t.get("error"))
    print("waystone", len(w["items"]), w.get("error"))
