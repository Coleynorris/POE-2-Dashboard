"""Builds the PoE 2 knowledge base (kb.sqlite) that the dashboard chat searches.

Sources, all current for the live game:
  - Official patch notes and hotfixes (pathofexile2.com forum API, full text), version 1.0 and later
  - Path of Building's game data on this PC (updated with PoB itself): every unique (current version),
    every skill and support gem with its description, every keystone, notable and ascendancy node
  - RePoE (datamined from the game files, repoe-fork.github.io/poe2): every item modifier family with its
    tiers and levels, the in-game glossary (keywords), runes / soul cores / idols
  - The poe2-crafting skill's own notes (mechanics, playbook, patch-note summaries)

Each run replaces the data and records what changed (new patch notes, changed uniques, gems, mods ...)
in the `changes` table, so the chat can say what is new.

    python update.py               build now
    python update.py --if-older 6  only if the last build is more than 6 hours old (used on start-up)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
try:   # the dashboard's settings know where Path of Building is (.env POB_DIR or auto-detected)
    sys.path.insert(0, str(HERE.parent))
    import settings as _settings
    POB = Path(_settings.get("pob_dir"))
    OUT = _settings.kb_db_dir()
    OUT.mkdir(parents=True, exist_ok=True)
except Exception:
    OUT = HERE
    POB = Path(os.environ.get("POB_DIR") or os.path.expandvars(r"%APPDATA%\Path of Building Community (PoE2)"))
DB = OUT / "kb.sqlite"
LOCK = OUT / "update.lock"
LOG = OUT / "update.log"
SKILL = Path(os.environ.get("POE2_SKILL_DIR") or HERE.parent / "skills" / "poe2-crafting") / "references"
if not SKILL.is_dir():   # fall back to a copy installed as a Claude Code skill
    SKILL = Path.home() / ".claude" / "skills" / "poe2-crafting" / "references"
REPOE = "https://repoe-fork.github.io/poe2/"
PATCHES = "https://pathofexile2.com/internal-api/community/posts?limit=20&offset={}&sort=new&tags[]=patch-notes"
FORUM_POST = "https://pathofexile2.com/community/post/{}"


def log(msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def fetch(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,*/*"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(4 * (attempt + 1))
    raise RuntimeError("unreachable")


def head_date(url: str) -> str:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.headers.get("Last-Modified", "")
    except Exception:
        return ""


def clean(s: str) -> str:
    """Game markup to plain text: [Key|Shown] -> Shown, [Word] -> Word, PoB {tags:..} prefixes removed."""
    s = re.sub(r"\[([^\]|]*)\|([^\]]*)\]", r"\2", s or "")
    s = re.sub(r"\[([^\]]*)\]", r"\1", s)
    s = re.sub(r"\{(?:tags|range|crafted|fractured|desecrated|enchant|rune|implicit|custom)[^}]*\}", "", s)
    return s.replace("\r", "").strip()


# ---------------------------------------------------------------- Lua literal reader (PoB data files)
_TOK = re.compile(r"""\s+|--\[\[.*?\]\]|--[^\n]*|\[\[(.*?)\]\]|"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'|"""
                  r"""(-?0x[0-9a-fA-F]+|-?\d+\.?\d*(?:[eE][-+]?\d+)?)|([A-Za-z_][A-Za-z0-9_.]*)|(.)""", re.S)


def _tokens(src: str):
    for m in _TOK.finditer(src):
        ls, dq, sq, num, name, sym = m.groups()
        if ls is not None:
            yield ("s", ls)
        elif dq is not None or sq is not None:
            raw = dq if dq is not None else sq
            yield ("s", re.sub(r"\\(.)", lambda x: {"n": "\n", "t": "\t"}.get(x.group(1), x.group(1)), raw))
        elif num is not None:
            yield ("n", int(num, 16) if "x" in num.lower() else (float(num) if any(c in num for c in ".eE") else int(num)))
        elif name is not None:
            yield ("id", name)
        elif sym is not None:
            yield ("p", sym)


def lua_table(src: str):
    """Parse the first table literal in `src` (after `return`). Enough for PoB's generated data files."""
    toks = list(_tokens(src[src.index("{"):]))
    pos = 0

    def val():
        nonlocal pos
        kind, v = toks[pos]
        pos += 1
        if kind == "p" and v == "{":
            return table()
        if kind == "id":
            return {"true": True, "false": False, "nil": None}.get(v, v)
        if kind == "p" and v == "-" and toks[pos][0] == "n":
            pos += 1
            return -toks[pos - 1][1]
        return v

    def table():
        nonlocal pos
        out, arr = {}, []
        while True:
            kind, v = toks[pos]
            if kind == "p" and v == "}":
                pos += 1
                return out if out or not arr else arr if not out else out
            if kind == "p" and v in ",;":
                pos += 1
                continue
            if kind == "p" and v == "[":
                pos += 1
                key = val()
                pos += 2  # ] =
                out[key] = val()
            elif kind == "id" and toks[pos + 1] == ("p", "="):
                pos += 2
                out[v] = val()
            else:
                item = val()
                if out:
                    out[len(out) + 1] = item
                else:
                    arr.append(item)

    pos += 1
    return table()


# ---------------------------------------------------------------- sources
def src_patch_notes() -> tuple[list[dict], str]:
    """Official patch notes for 1.0 and later, one document per section."""
    docs, latest, offset = [], "", 0
    while offset < 200:
        page = json.loads(fetch(PATCHES.format(offset))).get("data") or []
        if not page:
            break
        keep = 0
        for p in page:
            title = p.get("title") or ""
            m = re.search(r"(\d+)\.(\d+)", title)
            if not m or int(m.group(1)) < 1:
                continue
            keep += 1
            latest = latest or f"{title} ({p.get('createTime', '')[:10]})"
            sections = _prose_sections(p.get("content") or {})
            date = (p.get("createTime") or "")[:10]
            url = FORUM_POST.format(p.get("id"))
            for i, (head, text) in enumerate(sections):
                if not text.strip():
                    continue
                docs.append({"id": f"patch:{p.get('id')}:{i}", "kind": "patch",
                             "title": f"{title} ({date})" + (f" - {head}" if head and head != title else ""),
                             "url": url, "body": text, "date": date})
        if keep == 0:
            break
        offset += len(page)
    return docs, latest


def _prose_sections(doc: dict) -> list[tuple[str, str]]:
    """The forum's rich-text JSON to (heading, text) sections; long sections split around 6000 characters."""
    out: list[tuple[str, list[str]]] = [("", [])]

    def text(n) -> str:
        if n.get("type") == "text":
            return n.get("text", "")
        if n.get("type") == "hardBreak":
            return "\n"
        return "".join(text(c) for c in n.get("content") or [])

    def walk(n, depth=0):
        t = n.get("type")
        if t == "heading":
            out.append((text(n).strip(), []))
        elif t in ("paragraph",):
            s = text(n).strip()
            if s:
                out[-1][1].append("  " * depth + s)
        elif t == "listItem":
            parts = [c for c in n.get("content") or []]
            first = True
            for c in parts:
                if c.get("type") == "paragraph" and first:
                    out[-1][1].append("  " * depth + "- " + text(c).strip())
                    first = False
                else:
                    walk(c, depth + 1)
        else:
            for c in n.get("content") or []:
                walk(c, depth)

    walk(doc)
    res = []
    for head, lines in out:
        chunk, size, n = [], 0, 0
        for ln in lines:
            chunk.append(ln)
            size += len(ln)
            if size > 6000:
                res.append((f"{head} (part {n + 1})", "\n".join(chunk)))
                chunk, size, n = [], 0, n + 1
        if chunk:
            res.append((head + (f" (part {n + 1})" if n else ""), "\n".join(chunk)))
    return res


def src_uniques() -> list[dict]:
    docs = []
    for f in sorted((POB / "Data" / "Uniques").glob("*.lua")):
        src = f.read_text(encoding="utf-8", errors="replace")
        for block in re.findall(r"\[\[(.*?)\]\]", src, re.S):
            lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
            if len(lines) < 2:
                continue
            name, base = lines[0], lines[1]
            variants = [l[8:].strip() for l in lines if l.startswith("Variant:")]
            cur = len(variants)  # PoB lists the live version last
            body, meta = [], []
            for l in lines[2:]:
                if l.startswith("Variant:") or l.startswith("Selected Variant") or l.startswith("Has Alt Variant"):
                    continue
                m = re.match(r"\{variant:([\d,]+)\}", l)
                if m:
                    if cur and str(cur) not in m.group(1).split(","):
                        continue
                    l = l[m.end():]
                if re.match(r"(Source|League|Requires|LevelReq|Implicits|Sockets|Radius|Limited to|Charm|Item Level)", l):
                    meta.append(clean(l))
                    continue
                body.append(clean(l))
            text = f"{name}, unique {base} ({f.stem}).\n" + "\n".join(meta + body)
            docs.append({"id": f"unique:{name}", "kind": "unique", "title": f"{name} ({base})",
                         "url": "https://poe2db.tw/us/" + name.replace(" ", "_"), "body": text})
    return docs


EXTRA = OUT / "poe2db_uniques.json"   # cache of uniques read from poe2db (those Path of Building does not have)


def _poe2db_unique(name: str) -> dict | None:
    import html as H
    slug = re.sub(r"[^A-Za-z0-9 _-]", "", name).strip().replace(" ", "_")
    url = "https://poe2db.tw/us/" + slug
    page = fetch(url).decode("utf-8", "replace")
    i = page.find('class="newItemPopup')
    if i < 0:
        return None
    blk = page[i:page.find('class="FlavourText', i) if page.find('class="FlavourText', i) > 0 else i + 20000]
    blk = re.sub(r'<span class="ndash">.*?</span>', "-", blk, flags=re.S)

    def txt(x):
        return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", x))).strip()

    names = [txt(x) for x in re.findall(r'class="itemName[^"]*">(.*?)</div>', blk, re.S)]
    props = [txt(x) for x in re.findall(r'<div class="(?:property|requirements)">(.*?)</div>', blk, re.S)]
    mods = [(k, txt(x)) for k, x in re.findall(r'<div class="(implicitMod|explicitMod|enchantMod|runeMod)">(.*?)</div>', blk, re.S)]
    if not names:
        return None
    return {"name": names[0], "base": names[1] if len(names) > 1 else "", "props": props,
            "implicit": [t for k, t in mods if k == "implicitMod"], "explicit": [t for k, t in mods if k != "implicitMod"],
            "url": url, "fetched": time.time()}


def src_extra_uniques(have: set[str], quick: bool = False) -> list[dict]:
    """Uniques the game has (RePoE's list) that Path of Building's data lacks, read from poe2db.tw.
    Cached; each one is fetched again after a week. At most 15 pages a minute; `quick` uses only what is cached."""
    u = json.loads(fetch(REPOE + "uniques.min.json"))
    wanted = sorted({v["name"] for v in u.values() if not v.get("is_alternate_art")} - have)
    cache = json.loads(EXTRA.read_text(encoding="utf-8")) if EXTRA.exists() else {}
    stale = [n for n in wanted if time.time() - (cache.get(n) or {}).get("fetched", 0) > 7 * 86400]
    for n in [] if quick else stale[:100]:
        try:
            got = _poe2db_unique(n)
            cache[n] = got or {"missing": True, "fetched": time.time() - 6 * 86400}   # retry tomorrow
        except Exception as e:
            log(f"poe2db {n}: {e}")
        EXTRA.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")   # kept when stopped halfway
        time.sleep(4)
    docs = []
    for n in wanted:
        d = cache.get(n)
        if not d or d.get("missing"):
            continue
        lines = [f"{d['name']}, unique {d['base']} (from poe2db.tw; Path of Building does not have this unique yet)."]
        lines += d["props"]
        if d["implicit"]:
            lines += ["Implicit: " + x for x in d["implicit"]]
        lines += [x for x in d["explicit"] if not re.match(r"^[a-z].*\[\d+\]$", x)]   # internal effect tags
        docs.append({"id": f"unique:{d['name']}", "kind": "unique", "title": f"{d['name']} ({d['base']})",
                     "url": d["url"], "body": "\n".join(lines)})
    return docs


def src_gems() -> list[dict]:
    skills = {}
    for f in (POB / "Data" / "Skills").glob("*.lua"):
        src = f.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'^skills\["([^"]+)"\] = \{(.*?)(?=^skills\[|\Z)', src, re.S | re.M):
            b = m.group(2)
            g = lambda k: (re.search(rf'^\t{k} = "((?:[^"\\]|\\.)*)"', b, re.M) or [None, ""])[1]
            req = re.search(r"^\trequireSkillTypes = \{(.*?)\}", b, re.M)
            skills[m.group(1)] = {"name": g("name"), "desc": g("description").replace('\\"', '"'),
                                  "support": bool(re.search(r"^\tsupport = true", b, re.M)),
                                  "req": ", ".join(re.findall(r"SkillType\.(\w+)", req.group(1))) if req else ""}
    gems = lua_table((POB / "Data" / "Gems.lua").read_text(encoding="utf-8", errors="replace"))
    docs = []
    for gid, g in gems.items():
        if not isinstance(g, dict) or not g.get("name"):
            continue
        sk = skills.get(g.get("grantedEffectId") or "", {})
        attrs = "/".join(a for a, k in (("Str", "reqStr"), ("Dex", "reqDex"), ("Int", "reqInt")) if g.get(k))
        kind = "support gem" if sk.get("support") else f"{(g.get('gemType') or 'skill').lower()} gem"
        body = (f"{g['name']}: {kind}, tags {g.get('tagString') or ''}; attributes {attrs or 'none'}; "
                f"tier {g.get('Tier', '?')}, max level {g.get('naturalMaxLevel', '?')}.\n{sk.get('desc', '')}")
        if sk.get("req"):
            body += f"\nSupports skills of type: {sk['req']}."
        docs.append({"id": f"gem:{g['name']}", "kind": "gem", "title": g["name"],
                     "url": "https://poe2db.tw/us/" + g["name"].replace(" ", "_"), "body": body})
    return docs


def src_tree() -> tuple[list[dict], str]:
    versions = sorted((p for p in (POB / "TreeData").iterdir() if re.fullmatch(r"\d+_\d+", p.name)),
                      key=lambda p: [int(x) for x in p.name.split("_")])
    tdir = versions[-1]
    tree = lua_table((tdir / "tree.lua").read_text(encoding="utf-8", errors="replace"))
    nodes = tree.get("nodes") or {}
    docs = []
    for nid, n in nodes.items():
        if not isinstance(n, dict) or not n.get("name") or n.get("isAscendancyStart"):
            continue
        stats = n.get("stats") or {}
        stats = list(stats.values()) if isinstance(stats, dict) else list(stats)
        asc = n.get("ascendancyName")
        if n.get("isKeystone"):
            kind = "keystone"
        elif asc:
            kind = "ascendancy"
        elif n.get("isNotable"):
            kind = "notable"
        else:
            continue
        where = f"{asc} ascendancy node" if asc else kind
        body = f"{n['name']} ({where}{', notable' if asc and n.get('isNotable') else ''}):\n" + "\n".join(clean(str(s)) for s in stats)
        docs.append({"id": f"tree:{nid}", "kind": "passive", "title": f"{n['name']} ({where})",
                     "url": "https://poe2db.tw/us/" + n["name"].replace(" ", "_"), "body": body})
    return docs, tdir.name.replace("_", ".")


def src_repoe() -> tuple[list[dict], str]:
    docs = []
    kw = json.loads(fetch(REPOE + "keywords.min.json"))
    for k, v in kw.items():
        term, d = clean(v.get("term") or k), clean(v.get("definition") or "")
        if d:
            docs.append({"id": f"keyword:{term}", "kind": "glossary", "title": term,
                         "url": "https://poe2db.tw/us/Keywords", "body": f"{term}: {d}"})
    aug = json.loads(fetch(REPOE + "augments.min.json"))
    names = {}
    try:
        bases = json.loads(fetch(REPOE + "base_items.min.json"))
        names = {k: v.get("name") for k, v in bases.items()}
    except Exception:
        bases = {}
    for k, v in aug.items():
        name = names.get(k) or k.rsplit("/", 1)[-1]
        lines = [f"{name}: {clean(v.get('type_name') or '')}, required level {v.get('required_level', '?')}"
                 + (f", limit {clean(v['limit'])}" if v.get("limit") else "")]
        for cat, c in (v.get("categories") or {}).items():
            st = "; ".join(clean(s) for s in c.get("stat_text") or [])
            bonded = "; ".join(clean(s) for s in c.get("bonded_stat_text") or [])
            lines.append(f"- in {cat}: {st}" + (f" (bonded: {bonded})" if bonded else ""))
        docs.append({"id": f"augment:{k}", "kind": "rune", "title": name,
                     "url": "https://poe2db.tw/us/" + name.replace(" ", "_"), "body": "\n".join(lines)})
    mods = json.loads(fetch(REPOE + "mods.min.json"))
    fams: dict[tuple, list] = {}
    for mid, m in mods.items():
        gen = m.get("generation_type")
        if m.get("domain") not in ("item", "crafted", "desecrated", "misc") or gen in ("unique", "enchantment", "tempest"):
            continue
        if not m.get("text"):
            continue
        fams.setdefault((m.get("domain"), gen, m.get("type") or mid), []).append(m)
    for (dom, gen, typ), ms in fams.items():
        ms.sort(key=lambda m: m.get("required_level") or 0)
        tags = sorted({w["tag"] for m in ms for w in m.get("spawn_weights") or [] if w.get("weight")})
        top = clean(ms[-1]["text"]).replace("\n", " / ")
        lines = [f"{top} - {gen} modifier family '{typ}' ({dom}). "
                 + (f"Rolls on items tagged: {', '.join(tags)}." if tags else
                    "No natural spawn weight (comes from essences, omens, desecration, corruption or special sources).")]
        for m in ms:
            lines.append(f"- {m.get('name') or '(no name)'}, item level {m.get('required_level', 0)}: {clean(m['text']).replace(chr(10), ' / ')}")
        docs.append({"id": f"mod:{dom}:{gen}:{typ}", "kind": "mod", "title": f"{top} ({gen})",
                     "url": "https://poe2db.tw/us/Modifiers", "body": "\n".join(lines[:60])})
    return docs, head_date(REPOE + "mods.min.json")


def src_skill_notes() -> list[dict]:
    docs = []
    for f in sorted(SKILL.glob("*.md")):
        if f.name in ("changelog.md",):
            continue
        parts = re.split(r"(?m)^(#{1,3} .+)$", f.read_text(encoding="utf-8", errors="replace"))
        head, n = f.stem, 0
        for p in parts:
            if re.match(r"#{1,3} ", p):
                head = p.strip("# ").strip()
                continue
            if len(p.strip()) < 40:
                continue
            n += 1
            docs.append({"id": f"notes:{f.stem}:{n}", "kind": "crafting", "title": f"Crafting notes ({f.stem}): {head}",
                         "url": "", "body": p.strip()[:12000]})
    return docs


# ---------------------------------------------------------------- database
SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (id TEXT PRIMARY KEY, kind TEXT, title TEXT, url TEXT, body TEXT, date TEXT, hash TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(title, body, kind UNINDEXED, content='docs', content_rowid='rowid',
    tokenize='porter unicode61');
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS changes (at TEXT, kind TEXT, change TEXT, id TEXT, title TEXT);
"""


def build(quick: bool = False, fill: bool = False) -> None:
    """`quick`: without the slow poe2db pages, so a first run is usable in seconds. `fill`: the full build right after
    it; what it adds is not listed as a change of the game."""
    started = time.time()
    results, meta, failed = {}, {}, []
    steps = [("patch notes", src_patch_notes), ("uniques", src_uniques), ("gems", src_gems),
             ("passive tree", src_tree), ("RePoE game data", src_repoe), ("crafting notes", src_skill_notes)]
    for label, fn in steps:
        try:
            out = fn()
            if isinstance(out, tuple):
                out, info = out
                meta[label] = info
            results[label] = out
            log(f"{label}: {len(out)} documents")
            if label == "uniques":
                try:
                    extra = src_extra_uniques({d["id"].split(":", 1)[1] for d in out}, quick)
                    out.extend(extra)
                    log(f"uniques from poe2db: {len(extra)} documents")
                except Exception as e:
                    log(f"uniques from poe2db: FAILED {type(e).__name__}: {e} (older copy kept)")
        except Exception as e:
            failed.append(label)
            log(f"{label}: FAILED {type(e).__name__}: {e}")
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    old = dict(con.execute("SELECT id, hash FROM docs"))
    old_titles = dict(con.execute("SELECT id, title FROM docs"))
    kinds_done = set()
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    first = fill or not old
    with con:
        for label, docs in results.items():
            kinds = {d["kind"] for d in docs}
            kinds_done |= kinds
            seen, ids = set(), {}
            for d in docs:
                n = ids[d["id"]] = ids.get(d["id"], 0) + 1   # same name twice (variants): keep both, stable ids
                if n > 1:
                    d["id"] = f"{d['id']}#{n}"
                h = hashlib.sha1((d["title"] + "\n" + d["body"]).encode()).hexdigest()
                seen.add(d["id"])
                if old.get(d["id"]) == h:
                    continue
                if not first:
                    con.execute("INSERT INTO changes VALUES (?,?,?,?,?)",
                                (now, d["kind"], "changed" if d["id"] in old else "new", d["id"], d["title"]))
                con.execute("INSERT OR REPLACE INTO docs (id, kind, title, url, body, date, hash) VALUES (?,?,?,?,?,?,?)",
                            (d["id"], d["kind"], d["title"], d.get("url", ""), d["body"], d.get("date", ""), h))
            # documents of these kinds that are gone (removed from the game or from a source that worked this time)
            for (oid,) in con.execute(f"SELECT id FROM docs WHERE kind IN ({','.join('?' * len(kinds))})", list(kinds)).fetchall():
                if oid not in seen:
                    if not first:
                        con.execute("INSERT INTO changes VALUES (?,?,?,?,?)", (now, oid.split(":")[0], "removed", oid, old_titles.get(oid, oid)))
                    con.execute("DELETE FROM docs WHERE id = ?", (oid,))
        con.execute("INSERT INTO docs_fts(docs_fts) VALUES ('rebuild')")
        con.execute("DELETE FROM changes WHERE rowid NOT IN (SELECT rowid FROM changes ORDER BY rowid DESC LIMIT 5000)")
        pob_ver = ""
        try:
            pob_ver = re.search(r'<Version [^>]*number="([^"]+)"', (POB / "manifest.xml").read_text(encoding="utf-8")).group(1)
        except Exception:
            pass
        info = {"built": now, "latest_patch_note": meta.get("patch notes", ""), "passive_tree": meta.get("passive tree", ""),
                "repoe_data_date": meta.get("RePoE game data", ""), "pob_version": pob_ver,
                "failed_sources": ", ".join(failed), "seconds": f"{time.time() - started:.0f}", "partial": "1" if quick else ""}
        for k, v in info.items():
            con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (k, v))
    total = con.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    con.execute("VACUUM")
    con.close()
    log(f"done: {total} documents in {time.time() - started:.0f} s; failed: {', '.join(failed) or 'none'}")


def age_hours() -> float:
    if not DB.is_file() or DB.stat().st_size == 0:
        return 1e9
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)   # read-only: never creates an empty file
        meta = dict(con.execute("SELECT key, value FROM meta"))
        built = meta["built"]
        con.close()
        if meta.get("partial"):      # the app was closed before the full first build was done
            return 1e8
        return (dt.datetime.now() - dt.datetime.strptime(built, "%Y-%m-%d %H:%M")).total_seconds() / 3600
    except Exception:
        return 1e9


def _running(pid: str) -> bool:
    """Is that process still there? Unknown counts as yes."""
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = wintypes.HANDLE
        h = k.OpenProcess(0x1000, False, int(pid))      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = wintypes.DWORD()
        k.GetExitCodeProcess(wintypes.HANDLE(h), ctypes.byref(code))
        k.CloseHandle(wintypes.HANDLE(h))
        return code.value == 259                         # STILL_ACTIVE
    except Exception:
        return True


def main() -> None:
    if "--if-older" in sys.argv:
        hours = float(sys.argv[sys.argv.index("--if-older") + 1])
        if age_hours() < hours:
            return
    # one build at a time; a lock older than 30 minutes, or of a process that is gone, is from a run that was stopped
    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 1800 and _running(LOCK.read_text().strip()):
        print("An update is already running.")
        return
    LOCK.write_text(str(os.getpid()))
    try:
        age = age_hours()
        if age > 1e8:        # nothing yet
            build(quick=True)
        build(fill=age >= 1e8)
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
