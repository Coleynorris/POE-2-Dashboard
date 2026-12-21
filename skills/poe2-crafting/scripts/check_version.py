#!/usr/bin/env python3
"""Check whether Path of Exile 2 has been patched since this skill's knowledge was last verified.

Usage:
    python check_version.py            # compare live version with state/version.json, print a verdict (read-only)
    python check_version.py --mark     # after refreshing the reference files, record the live version as known

Verdicts (first line of output):
    UP_TO_DATE    nothing new since the knowledge was verified
    NEW_HOTFIX    same game version, newer hotfix/patch entry -> skim it for crafting-relevant lines
    NEW_VERSION   the game version changed -> run the full update routine in SKILL.md
    CHECK_FAILED  neither source could be read -> fall back to a web search for the latest patch notes

Sources (no login), checked in this order:
    official forum JSON feed (pathofexile2.com/internal-api/community/posts?tags[]=patch-notes&sort=new)
                                               the source of truth; the mirrors below lagged by a day for 1.0.0c
    https://poe2db.tw/us/                      home page links to /us/Version_<x.y.z> (current content version)
    https://poe2k.com/db/patch-notes/hotfixes  newest-first list of patches and hotfixes with dates
The newest entry found in any source wins.
"""
import datetime
import html
import json
import os
import re
import sys
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "..", "state", "version.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; poe2-crafting-skill)"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")


def version_key(v):
    """'1.0.0b' -> (1, 0, 0, 'b') so versions sort correctly."""
    m = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?([a-z]?)", v or "")
    if not m:
        return (0, 0, 0, "")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0), m.group(4))


def live_poe2db():
    h = fetch("https://poe2db.tw/us/")
    versions = set(re.findall(r"Version_(\d+\.\d+(?:\.\d+)?[a-z]?)", h))
    return max(versions, key=version_key) if versions else None


def live_poe2k():
    h = fetch("https://poe2k.com/db/patch-notes/hotfixes")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "|", t))
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"(\| ?)+", "|", t)
    # entries look like: |1.0.0 Hotfix 8|Dec 13, 2026|   newest first
    m = re.search(
        r"\|(\d+\.\d+(?:\.\d+)?[a-z]?(?: Hotfix(?: \d+)?)?)\|([A-Z][a-z]{2} \d{1,2}, \d{4})\|", t
    )
    if not m:
        return None, None, []
    recent = re.findall(
        r"\|(\d+\.\d+(?:\.\d+)?[a-z]?(?: Hotfix(?: \d+)?)?)\|([A-Z][a-z]{2} \d{1,2}, \d{4})\|", t
    )[:12]
    return m.group(1), m.group(2), recent


OFFICIAL = ("https://pathofexile2.com/internal-api/community/posts"
            "?limit=40&offset=0&sort=new&tags[]=patch-notes")


def entry_name(title):
    """Official post title -> entry name: '1.0.0c Patch Notes' -> '1.0.0c', '1.0.0c Hotfix 2' stays."""
    m = re.search(r"(\d+\.\d+(?:\.\d+)?[a-z]?)(?:\s+(Hotfix(?:\s+\d+)?))?", title or "")
    if not m:
        return None
    return m.group(1) + (" " + re.sub(r"\s+", " ", m.group(2)) if m.group(2) else "")


def live_official():
    d = json.loads(fetch(OFFICIAL))
    posts = sorted(d.get("data", []), key=lambda p: p.get("createTime", ""), reverse=True)
    recent = []
    for p in posts:
        name = entry_name(p.get("title"))
        if not name:
            continue
        dt = datetime.datetime.fromisoformat(p["createTime"].replace("Z", "+00:00"))
        recent.append((name, dt.strftime("%b %d, %Y").replace(" 0", " "), p.get("id")))
    if not recent:
        return None, None, []
    return recent[0][0], recent[0][1], recent[:12]


def entry_key(name):
    """Sort key for entry names: version first, then hotfix number (plain patch = -1, 'Hotfix' = 1)."""
    if not name:
        return ((0, 0, 0, ""), -2)
    m = re.search(r"Hotfix(?:\s+(\d+))?", name)
    hf = -1 if not m else int(m.group(1) or 1)
    return (version_key(name), hf)


def main():
    mark = "--mark" in sys.argv
    with open(STATE, encoding="utf-8") as f:
        state = json.load(f)

    errors = []
    db_version = entry = entry_date = None
    recent = []
    try:
        db_version = live_poe2db()
    except Exception as e:  # network / layout change
        errors.append(f"poe2db: {e}")
    try:
        entry, entry_date, recent = live_poe2k()
        recent = [(n, dt, None) for n, dt in recent]
    except Exception as e:
        errors.append(f"poe2k: {e}")
    try:
        o_entry, o_date, o_recent = live_official()
        if o_entry and entry_key(o_entry) >= entry_key(entry):
            entry, entry_date, recent = o_entry, o_date, o_recent
    except Exception as e:
        errors.append(f"official forum: {e}")

    today = datetime.date.today().isoformat()
    if db_version is None and entry is None:
        print("CHECK_FAILED")
        print("Could not read either source:", "; ".join(errors))
        print("Fallback: web-search 'Path of Exile 2 patch notes' and compare with", state["game_version"],
              "/", state["latest_patch_entry"])
        return 2

    live_version = db_version or re.match(r"[\d.]+[a-z]?", entry).group(0)
    # poe2k may know a newer letter patch than poe2db's content-version link
    if entry:
        ev = re.match(r"\d+\.\d+(?:\.\d+)?[a-z]?", entry).group(0)
        if version_key(ev) > version_key(live_version):
            live_version = ev

    if mark:
        state["game_version"] = live_version
        if entry:
            state["latest_patch_entry"] = entry
            state["latest_patch_date"] = entry_date
        state["knowledge_verified_on"] = today
        state["last_checked"] = today
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
            f.write("\n")
        print("MARKED")
        print(json.dumps(state, indent=2))
        return 0

    if version_key(live_version) > version_key(state["game_version"]):
        verdict = "NEW_VERSION"
    elif entry and entry != state["latest_patch_entry"]:
        verdict = "NEW_HOTFIX"
    else:
        verdict = "UP_TO_DATE"

    print(verdict)
    print(f"known : {state['game_version']} / {state['latest_patch_entry']} ({state['latest_patch_date']}),"
          f" knowledge verified {state['knowledge_verified_on']}")
    print(f"live  : {live_version} / {entry} ({entry_date})")
    if verdict != "UP_TO_DATE" and recent:
        known = state["latest_patch_entry"]
        newer = []
        for name, date, pid in recent:
            if name == known:
                break
            link = f" https://pathofexile2.com/community/post/{pid}" if pid else ""
            newer.append(f"{name} ({date}){link}")
        if newer:
            print("unseen entries, newest first:", "; ".join(newer))
    if errors:
        print("warnings:", "; ".join(errors))

    return 0


if __name__ == "__main__":
    sys.exit(main())
