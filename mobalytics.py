"""Turns a Mobalytics guide page that the user saved from their own browser (Ctrl+S) into one Path of Building file.

Mobalytics refuses programs, so the dashboard never requests the page itself: it only reads the file it is given.
The page holds every variant of the guide as data (gear with its rolls, gems, passive tree), and often the guide's
own Path of Building code for one of them. That code is kept as it is; the other variants are added to the same
file as extra trees, gear sets and skill sets. Whatever the page does not say is left out or listed in "notes"."""
from __future__ import annotations

import base64
import json
import re
import sqlite3
import zlib
from functools import lru_cache
from pathlib import Path
from html import unescape
from urllib.parse import unquote
from xml.sax.saxutils import escape, quoteattr

import settings

SLOTS = {"helmet": "Helmet", "body": "Body Armour", "gloves": "Gloves", "boots": "Boots", "amulet": "Amulet",
         "leftRing": "Ring 1", "rightRing": "Ring 2", "extraRing": "Ring 3", "belt": "Belt",
         "flask1": "Flask 1", "flask2": "Flask 2", "charm1": "Charm 1", "charm2": "Charm 2", "charm3": "Charm 3"}
HANDS = {("mainHand", "set1"): "Weapon 1", ("offHand", "set1"): "Weapon 2",
         ("mainHand", "set2"): "Weapon 1 Swap", ("offHand", "set2"): "Weapon 2 Swap"}
CASTER = ("wand", "staff", "sceptre")
ARMOUR = ("helmet", "gloves", "boots", "body-armour", "shield", "focus", "buckler")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", s.lower())).strip("-")


# ---------- the saved page ----------

def is_page(text: str) -> bool:
    return "window.__PRELOADED_STATE__=" in text and "mobalytics" in text[:200000].lower()


def _state(page: str) -> dict:
    i = page.index("window.__PRELOADED_STATE__=") + len("window.__PRELOADED_STATE__=")
    raw = re.sub(r"(?<=[:,\[])undefined(?=[,}\]])", "null", page[i:page.index("</script>", i)])
    return json.JSONDecoder().raw_decode(raw)[0]


def _find(o, want):
    """First dict (depth first) for which want(dict) is true."""
    stack = [o]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if want(x):
                return x
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    return None


def _decode(code: str) -> str | None:
    try:
        c = code.strip().replace("-", "+").replace("_", "/")
        return zlib.decompress(base64.b64decode(c + "=" * (-len(c) % 4))).decode("utf-8")
    except Exception:
        return None


# ---------- names -> Path of Building's own data ----------

def _data(name: str) -> str:
    return (Path(settings.get("pob_dir")) / "Data" / name).read_text(encoding="utf-8", errors="replace")


@lru_cache(maxsize=1)
def _gems() -> dict:
    out = {}
    for m in re.finditer(r'\n\t\["([^"]+)"\] = \{\n(.*?)\n\t\},', _data("Gems.lua"), re.S):
        f = dict(re.findall(r'\n?\t\t(name|gameId|variantId|grantedEffectId) = "([^"]*)"', m[2]))
        if f.get("name"):
            out.setdefault(slug(f["name"]), {**f, "id": f.get("gameId") or m[1]})
    return out


@lru_cache(maxsize=1)
def _runes() -> dict:
    out = {}
    for m in re.finditer(r'\n\t\["([^"]+)"\] = \{\n(.*?)\n\t\},', _data("ModRunes.lua"), re.S):
        kinds = {}
        for k in re.finditer(r'\t\t\["([^"]+)"\] = \{(.*?)\n\t\t\}', m[2] + "\n", re.S):
            body = re.sub(r"tradeHashes = .*", "", k[2])
            main, _, bonded = body.partition("bonded = {")
            kinds[k[1]] = (re.findall(r'\n\t+"([^"]+)"', main), re.findall(r'\n\t+"([^"]+)"', bonded))
        out[slug(m[1])] = (m[1], kinds)
    return out


@lru_cache(maxsize=1)
def _bases() -> dict:
    out = {}
    for f in (Path(settings.get("pob_dir")) / "Data" / "Bases").glob("*.lua"):
        for b in re.split(r"\nitemBases\[", f.read_text(encoding="utf-8", errors="replace")):
            n = re.search(r'\n\tname = "([^"]+)"', b)
            if n:
                imp = re.search(r'\n\timplicit = "((?:[^"\\]|\\.)*)"', b)
                out[n[1]] = imp[1].split("\\n") if imp else []
    return out


@lru_cache(maxsize=4)
def _notables(version: str) -> dict:
    """Passive names by their internal name (how the page writes an anointment)."""
    f = Path(settings.get("pob_dir")) / "TreeData" / version / "tree.lua"
    t = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
    out = {}
    for b in re.split(r"\n\t\t\[\d+\]=\{", t):
        n, i = re.search(r'\n\t\t\tname="([^"]+)"', b), re.search(r'\n\t\t\tstringId="([^"]+)"', b)
        if n and i:
            out[i[1].lower()] = n[1]
    return out


def _unique(name: str) -> tuple[str, list[str]] | None:
    """(base type, implicit lines) of a unique, from the knowledge base (Path of Building's data plus poe2db)."""
    db = settings.kb_db_dir() / "kb.sqlite"
    if not db.is_file():
        return None
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        row = con.execute("select title, body from docs where id = ?", (f"unique:{name}",)).fetchone()
    finally:
        con.close()
    m = row and re.match(r".*\((.+)\)$", row[0])
    if not m:
        return None
    lines = row[1].splitlines()
    imp = [l[10:] for l in lines if l.startswith("Implicit: ")]
    n = next((i for i, l in enumerate(lines) if re.match(r"Implicits: \d+$", l)), None)
    if n is not None:
        imp = lines[n + 1:n + 1 + int(lines[n].split()[-1])]
    return m[1], imp


# ---------- one variant ----------

def _rune_lines(runes: list, cls: str, unknown: list, item: str) -> tuple[list[str], list[str]]:
    names, lines = [], []
    for r in runes or []:
        got = _runes().get((r or {}).get("slug") or "")
        if not got:
            if r:
                unknown.append(f"{item}: Path of Building does not know the rune \"{r.get('slug')}\"")
            continue
        name, kinds = got
        order = [cls.replace("-", " "), *(["armour"] if cls in ARMOUR else ["caster"] if cls in CASTER else ["weapon"])]
        k = next((kinds[o] for o in order if o in kinds), None)
        names.append(name)
        if not k:
            unknown.append(f"{item}: no known effect for {name} in this item type")
            continue
        lines += ["{enchant}{rune}" + l for l in k[0]] + ["{enchant}{rune}Bonded: " + l for l in k[1]]
    return names, lines


def _item(c: dict, notes: list, known: dict, tree: str) -> str | int | None:
    """Item text in Path of Building's format, from one equipment slot of the page (a number: use that item of
    the guide's own Path of Building code, for a unique the page shows without its modifiers)."""
    it = (c or {}).get("commonItem")
    if not it:
        return None
    name, cls = it["name"], it.get("itemClassSlug") or ""
    st = {s["name"]: s["value"] for s in it.get("stats") or []}
    mods = []
    for d in it.get("explicitDescriptions") or []:
        tags = "".join("{%s}" % t for t in d.get("modifiers") or [] if t in ("fractured", "desecrated", "crafted"))
        mods.append(tags + re.sub(r"\s*\n\s*", " ", d["description"]).strip())
    if it.get("isUnique"):
        if not mods:
            if it.get("slug") in known:
                notes.append(f"{name}: the page does not show its modifiers, the one from the guide's Path of Building code is used")
                return int(known[it["slug"]])
            notes.append(f"{name} was left out: the page does not show its modifiers")
            return None
        got = _unique(name)
        if not got:
            notes.append(f"{name} was left out: its base type is not known here")
            return None
        base, imp = got
        head = ["Rarity: UNIQUE", name, base]
    else:
        base = name
        if base not in _bases():
            notes.append(f"{base} was left out: Path of Building does not know this base type")
            return None
        imp = _bases()[base]
        # flasks and charms are never rare
        head = ["Rarity: MAGIC", base] if cls in ("manaflask", "lifeflask", "utilityflask") else \
               ["Rarity: RARE", "Guide " + base, base]
    if any(re.search(r"\(\d[^)]*-[^)]*\d\)", l) for l in imp):
        notes.append(f"{name}: the page does not show the base's own roll ({'; '.join(imp)}), the middle value is used")
    names, enchants = _rune_lines(c.get("runes"), cls, notes, name)
    a = re.sub(r"^anointment-", "", (c.get("anointment") or {}).get("slug") or "")
    if a:
        by_id = _notables(tree)
        full = {slug(n).replace("-", ""): n for n in by_id.values()}
        got = by_id.get(a.lower()) or full.get(slug(a.split("_", 1)[-1]).replace("-", ""))
        if got:
            enchants.insert(0, "{enchant}Allocates " + got)
        else:
            notes.append(f"{name}: its anointment ({a}) is not known here and was left out")
    lines = list(head)
    if st.get("Item Level"):
        lines.append("Item Level: " + st["Item Level"])
    q = re.sub(r"\D", "", st.get("Quality", ""))
    if q:
        lines.append("Quality: " + q)
    if names:
        lines += ["Sockets: " + " ".join("S" * len(names)), *("Rune: " + n for n in names)]
    lines.append(f"Implicits: {len(enchants) + len(imp)}")
    return "\n".join(lines + enchants + list(imp) + mods)


def _skills(v: dict, sid: int, title: str, notes: list) -> str:
    out = [f'<SkillSet id="{sid}" title={quoteattr(title)}>']
    for g in (v.get("skillGems") or {}).get("gems") or []:
        act = g.get("activeSkill") or {}
        rows = [(act.get("gemSlug"), act.get("level"))] + [(s.get("gemSlug"), None) for s in g.get("subSkills") or []]
        gems = []
        for n, (sl, lvl) in enumerate(rows):
            d = _gems().get(sl or "")
            if not d:
                notes.append(f"Path of Building does not know the gem \"{sl}\"")
                continue
            support = "/SupportGem" in d["id"]
            if not support and not lvl:
                # curses put inside Blasphemy have no level of their own on the page: they get the group's level
                lvl = act.get("level") if n else None
                if not lvl:
                    lvl = 20
                    notes.append(f"{d['name']}: the page gives no level, 20 is used")
            gems.append(f'<Gem enabled="true" count="1" enableGlobal1="true" enableGlobal2="true" quality="0" '
                        f'level="{lvl or 1}" gemId={quoteattr(d["id"])} variantId={quoteattr(d.get("variantId", ""))} '
                        f'skillId={quoteattr(d.get("grantedEffectId", ""))} nameSpec={quoteattr(d["name"])}/>')
        if gems:
            out.append('<Skill enabled="true" label="" mainActiveSkill="1" set1="true" set2="true" set3="true">'
                       + "".join(gems) + "</Skill>")
    return "\n".join(out + ["</SkillSet>"])


def _nodes(t: dict, key: str) -> list[int]:
    return [int(s[5:]) for s in ((t.get(key) or {}).get("selectedSlugs") or []) if re.fullmatch(r"node-\d+", s)]


def _spec(v: dict, title: str, ids: dict, attrs: str, choices: dict, notes: list) -> str:
    t = v.get("passiveTree") or {}
    main, asc = _nodes(t, "mainTree"), _nodes(t, "ascendancyTree")
    s1, s2 = _nodes(t, "set1Tree"), _nodes(t, "set2Tree")
    both = set(main) | set(asc)
    s1, s2 = [n for n in s1 if n not in both], [n for n in s2 if n not in both]
    shared = set(s1) & set(s2)      # in both weapon sets: an ordinary passive
    s1, s2 = [n for n in s1 if n not in shared], [n for n in s2 if n not in shared]
    allv = sorted(both | shared | set(s1) | set(s2))
    att, over = {"str": [], "dex": [], "int": []}, []
    for a in t.get("attributeNodes") or []:
        n = int(a["nodeSlug"][5:])
        if a["attribute"] in att:
            att[a["attribute"]].append(n)
        elif n in allv and str(n) not in choices:
            notes.append(f"Passive {n} has options to choose from and the page does not say which one is taken")
    for n in allv:
        if str(n) in choices:
            over.append(f'<VariantOverride effectId="{choices[str(n)]}" nodeId="{n}"/>')
            notes.append(f"Passive {n}: the page does not name the chosen option, the guide's own Path of Building choice is used")
    join = lambda x: ",".join(map(str, sorted(x)))
    sock = "".join(f'<Socket itemId="{i}" nodeId="{n}"/>' for n, i in ids.items())
    return (f'<Spec title={quoteattr(title)} {attrs} nodes="{join(allv)}">'
            + (f'<WeaponSet1 nodes="{join(s1)}"/>' if s1 else "") + (f'<WeaponSet2 nodes="{join(s2)}"/>' if s2 else "")
            + f"<Sockets>{sock}</Sockets><Overrides>{''.join(over)}"
            + f'<AttributeOverride strNodes="{join(att["str"])}" dexNodes="{join(att["dex"])}" intNodes="{join(att["int"])}"/>'
            + "</Overrides></Spec>")


def _tree_set(v: dict) -> set[int]:
    t = v.get("passiveTree") or {}
    return {n for k in ("mainTree", "ascendancyTree", "set1Tree", "set2Tree") for n in _nodes(t, k)}


def _skeleton(vs: list) -> str:
    """An empty build of the right class, for a page without a Path of Building code. The class follows from the
    ascendancy passives; Path of Building works the level out from the number of passives."""
    trees = Path(settings.get("pob_dir")) / "TreeData"
    vers = sorted((d.name for d in trees.iterdir() if re.fullmatch(r"\d+_\d+", d.name) and (d / "tree.lua").is_file()),
                  key=lambda n: [int(x) for x in n.split("_")])
    t = (trees / vers[-1] / "tree.lua").read_text(encoding="utf-8", errors="replace")
    asc = None
    for v in vs:
        for n in _nodes(v.get("passiveTree") or {}, "ascendancyTree"):
            m = re.search(r"\n\t\t\[%d\]=\{\n\t\t\tascendancyName=\"([^\"]+)\"" % n, t)
            asc = asc or (m and m[1])
    if not asc:
        raise ValueError("the page does not show which ascendancy the build uses")
    from pob import POB
    with POB.lock:
        POB.loaded = None
        POB.call("new_build", name="saved page")
        for c in POB.call("list_classes")["classes"]:
            for a in c.get("ascendancies") or []:
                if a.get("name") == asc:
                    POB.call("select_class", classId=c["id"], ascendClassId=a["id"])
                    xml = POB.call("save_build_xml")["xml"]
                    return re.sub(r'characterLevelAutoMode="[^"]*"', 'characterLevelAutoMode="true"', xml, count=1)
    raise ValueError(f"Path of Building does not know the ascendancy {asc}")


def read(page: str, all_from_data: bool = False) -> dict:
    """{"xml", "variants": [names], "active": name, "notes": [...], "url", "title"}. `all_from_data` converts every
    variant from the page's data even when the page has a code for it (used to test the conversion)."""
    state = _state(page)
    doc = _find(state, lambda d: isinstance(d.get("buildVariants"), dict) and "pobCode" in d)
    vs = ((doc or {}).get("buildVariants") or {}).get("values") or []
    if not vs:
        raise ValueError("That page has no build in it. Save the guide page itself (the one with the gear and the passive tree).")
    code = _decode(doc.get("pobCode") or "")
    base = code or _skeleton(vs)
    names = {}
    for v in vs:
        x = _find(state, lambda d: d.get("id") == v["id"] and isinstance(d.get("title") or d.get("name"), str))
        names[v["id"]] = ((x or {}).get("title") or (x or {}).get("name") or f"Variant {len(names) + 1}").strip()
    m = re.search(r"saved from url=\(\d+\)(\S+)", page[:3000])
    url = m[1] if m else ""
    m = re.search(r"activeVariantId[,=]([0-9a-f-]{36})", unquote(unquote(url)))
    active = m[1] if m and m[1] in names else vs[0]["id"]

    spec = re.search(r"<Spec [^>]*>", base)[0]
    have = {int(n) for n in re.search(r'nodes="([^"]*)"', spec)[1].split(",") if n}
    score = {v["id"]: len(have & _tree_set(v)) / max(1, len(have | _tree_set(v))) for v in vs}
    best = max(score, key=score.get)
    coded = best if score[best] > 0.8 else None      # the variant the guide's own code belongs to
    attrs = " ".join(a for a in re.findall(r'\w+="[^"]*"', spec) if not re.match(r"(nodes|title)=", a))
    choices = {n: e for e, n in re.findall(r'<VariantOverride effectId="(\d+)" nodeId="(\d+)"', base)}
    old = {}
    for t in re.findall(r"<Item id=\"(\d+)\">(.*?)</Item>", base, re.S):
        l = [unescape(x.strip()) for x in t[1].strip().splitlines()]
        if l[0] == "Rarity: UNIQUE":
            old[slug(l[1])] = t[0]
    notes, items, sets, skills, specs = [], [], [], [], []
    tree = (re.search(r'treeVersion="([^"]+)"', spec) or ["", ""])[1]
    nid = max([int(i) for i in re.findall(r'<Item id="(\d+)"', base)] or [0])
    pick = {coded: 1} if coded else {}
    k = 1 if code else 0
    for v in vs:
        if v["id"] == coded and not all_from_data:
            continue
        k += 1
        pick[v["id"]] = k
        title, mine, slots = names[v["id"]], [], {}

        def add(text):
            nonlocal nid
            nid += 1
            items.append(f'<Item id="{nid}">\n{escape(text)}\n</Item>')
            return nid
        eq = v.get("equipment") or {}
        parts = [(SLOTS[s], eq.get(s)) for s in SLOTS] + [(n, (eq.get(h) or {}).get(w)) for (h, w), n in HANDS.items()]
        for slot, c in parts:
            text = _item(c, mine, old, tree) if isinstance(c, dict) else None
            if text:
                slots[slot] = text if isinstance(text, int) else add(text)
        jewels = {}
        for j in (v.get("passiveTree") or {}).get("jewels") or []:
            js, at = j.get("jewelSlug") or "", re.fullmatch(r"node-(\d+)", j.get("nodeSlug") or "")
            if not js and not at:
                continue
            node = int(at[1]) if at else 0
            if not at:
                mine.append(f"Jewel {js.replace('-', ' ').title()} was left out: the page does not say which socket it is in")
            elif js in old:
                jewels[node] = old[js]
                mine.append(f"Jewel {js.replace('-', ' ').title()}: the page does not show its rolls, "
                            "the one from the guide's Path of Building code is used")
            else:
                mine.append(f"Jewel {js.replace('-', ' ').title()} was left out: the page does not show its modifiers")
        sets.append(f'<ItemSet id="{k}" title={quoteattr(title)}>'
                    + "".join(f'<Slot name={quoteattr(s)} itemId="{i}"/>' for s, i in slots.items())
                    + "".join(f'<SocketIdURL name="Jewel {n}" nodeId="{n}"/>' for n in jewels) + "</ItemSet>")
        skills.append(_skills(v, k, title, mine))
        specs.append(_spec(v, title, jewels, attrs, choices, mine))
        notes += [f"{title}: {x}" for x in dict.fromkeys(mine)]
    n = pick[active]
    xml = base
    if coded:
        q = quoteattr(names[coded])
        xml = re.sub(r"<Spec ", lambda _: f"<Spec title={q} ", re.sub(r'(<Spec [^>]*?) title="[^"]*"', r"\1", xml, count=1), count=1)
        xml = re.sub(r'(<ItemSet [^>]*?)title="[^"]*"', lambda m: f"{m[1]}title={q}", xml, count=1)
        xml = re.sub(r"<SkillSet ", lambda _: f"<SkillSet title={q} ", re.sub(r'(<SkillSet [^>]*?) title="[^"]*"', r"\1", xml, count=1), count=1)
    put = lambda s, tag, new: s.replace(tag, "\n".join(new) + "\n" + tag, 1)
    if not code:        # the empty build's own tree and sets make room for the page's
        xml = re.sub(r"<(Spec|ItemSet|SkillSet)\b[^>]*?(?:/>|(?<!/)>.*?</\1>)", "", xml, flags=re.S)
        xml = re.sub(r"<(Items|Skills|Tree)\b([^>]*)/>", r"<\1\2></\1>", xml)
    i = xml.index("<ItemSet ") if "<ItemSet " in xml else xml.index("</Items>")
    xml = xml[:i] + "\n".join(items) + "\n" + xml[i:]
    xml = put(put(put(xml, "</Items>", sets), "</Skills>", skills), "</Tree>", specs)
    xml = re.sub(r'activeItemSet="\d+"', f'activeItemSet="{n}"', xml, count=1)
    xml = re.sub(r'activeSkillSet="\d+"', f'activeSkillSet="{n}"', xml, count=1)
    xml = re.sub(r'activeSpec="\d+"', f'activeSpec="{n}"', xml, count=1)
    if not code:
        notes.append("The page does not give a character level: it is worked out from the number of passives")
    elif n != 1:
        notes.append(f"{names[active]}: the page does not give a character level, the level of the guide's code is used")
    return {"xml": xml, "variants": list(names.values()), "active": names[active], "coded": names.get(coded),
            "notes": notes, "url": url.split("#")[0], "title": doc.get("name") or ""}


FULL_TREE = 60      # an endgame tree has about 100 passives and more; fewer in every variant means the page lost it
CHARACTER = "Author's character now"


def _nspec(xml: str) -> list[int]:
    return [len(n.split(",")) if n else 0 for n in re.findall(r'<Spec [^>]*?\bnodes="([^"]*)"', xml)]


def tree_missing(xml: str) -> bool:
    """No variant has a whole passive tree. Mobalytics cannot show some trees (Split Personality, for example)."""
    return max(_nspec(xml) or [0]) < FULL_TREE


def _active(xml: str, tag: str, attr: str) -> str:
    """The set a file opens with (<Spec> has no id: it goes by position)."""
    found = re.findall(rf"<{tag}\b[^>]*?(?:/>|(?<!/)>.*?</{tag}>)", xml, re.S)
    n = (re.search(rf'{attr}="(\d+)"', xml) or ["", "1"])[1]
    if tag == "Spec":
        return found[min(int(n), len(found)) - 1]
    return next((s for s in found if re.match(rf'<{tag}\b[^>]*?\bid="{n}"', s)), found[0])


def _titled(block: str, tag: str, title: str, sid: int | None = None) -> str:
    head = re.match(r"<[^>]*>", block)[0]
    new = re.sub(r'\s(?:title|id)="[^"]*"', "", head) if sid else re.sub(r'\stitle="[^"]*"', "", head)
    put = (f' id="{sid}"' if sid else "") + f" title={quoteattr(title)}"
    return f"<{tag}{put}" + new[len(tag) + 1:] + block[len(head):]


def with_character(m: dict, other: str) -> dict:
    """Repair a page whose passive tree is missing with the author's own character (`other`, a Path of Building
    file): the variant that is open gets that tree with its jewels, and the character is added as a version of its
    own. Variants without a usable tree are left out. Returns `m` unchanged when the character does not fit."""
    xml = m["xml"]
    asc = lambda x: (re.search(r'ascendClassName="([^"]*)"', x) or ["", ""])[1]
    spec = _active(other, "Spec", "activeSpec")
    if asc(xml) != asc(other) or _nspec(spec)[0] < FULL_TREE:
        return m
    # the character's items under new numbers, so both sets of gear fit in one file
    base = max([int(i) for i in re.findall(r'<Item id="(\d+)"', xml)] or [0])
    move = lambda s: re.sub(r'\bitemId="(\d+)"', lambda k: f'itemId="{int(k[1]) + base if int(k[1]) else 0}"', s)
    items = "\n".join(re.sub(r'<Item id="(\d+)"', lambda k: f'<Item id="{int(k[1]) + base}"', i, count=1)
                      for i in re.findall(r"<Item id=.*?</Item>", other, re.S))
    spec, gear = move(spec), move(_active(other, "ItemSet", "activeItemSet"))
    gems = _active(other, "SkillSet", "activeSkillSet")
    sockets = "".join(re.findall(r"<SocketIdURL [^>]*/>", gear))
    name = m["active"]
    kept, sets, skills = [], [], []
    pages = lambda tag: re.findall(rf"<{tag}\b[^>]*?(?:/>|(?<!/)>.*?</{tag}>)", xml, re.S)
    all_specs, all_sets, all_skills = pages("Spec"), pages("ItemSet"), pages("SkillSet")
    title = lambda s: unescape((re.search(r'\btitle="([^"]*)"', s) or ["", ""])[1])
    dropped = []
    for sp, it, sk in zip(all_specs, all_sets, all_skills):
        if title(it) == name:
            sp = _titled(spec, "Spec", name)
            it = re.sub(r"<SocketIdURL [^>]*/>", "", it).replace("</ItemSet>", sockets + "</ItemSet>")
        elif _nspec(sp)[0] < 20:
            dropped.append(title(it))
            continue
        n = len(kept) + 1
        kept.append(sp)
        sets.append(_titled(it, "ItemSet", title(it), n))
        skills.append(_titled(sk, "SkillSet", title(sk) or title(it), n))
    n = len(kept) + 1
    kept.append(_titled(spec, "Spec", CHARACTER))
    sets.append(_titled(gear, "ItemSet", CHARACTER, n))
    skills.append(_titled(gems, "SkillSet", CHARACTER, n))
    for tag, new in (("Spec", kept), ("ItemSet", sets), ("SkillSet", skills)):
        old = pages(tag)
        xml = xml.replace(old[0], "\0", 1)
        for o in old[1:]:
            xml = xml.replace(o, "", 1)
        xml = xml.replace("\0", "\n".join(new), 1)
    i = xml.index("<ItemSet ")
    xml = xml[:i] + items + "\n" + xml[i:]
    on = next(k for k, s in enumerate(sets, 1) if title(s) == name)
    for a in ("activeSpec", "activeItemSet", "activeSkillSet"):
        xml = re.sub(rf'{a}="\d+"', f'{a}="{on}"', xml, count=1)
    level = (re.search(r'<Build [^>]*?\blevel="(\d+)"', other) or ["", "90"])[1]
    xml = re.sub(r'(<Build [^>]*?)\blevel="\d+"', rf'\g<1>level="{level}"', xml, count=1)
    xml = re.sub(r'characterLevelAutoMode="[^"]*"', 'characterLevelAutoMode="false"', xml, count=1)
    notes = [x for x in m["notes"] if not x.startswith("The page does not give a character level")
             and not any(x.startswith(d + ": ") for d in dropped)]
    notes.insert(0, f"{name}: the page does not hold the passive tree, so the tree, its jewels and the level are those of "
                    f"the author's own character on poe.ninja today. \"{CHARACTER}\" is that character with its own gear and gems")
    if dropped:
        notes.append("Left out because the page has no passive tree for them: " + ", ".join(dropped))
    return {**m, "xml": xml, "notes": notes, "variants": [title(s) for s in sets], "character": True}


def text(page: str) -> str:
    """The guide's own words on the saved page, without the site's menus and the comments."""
    s = re.sub(r"<(script|style|svg)[^>]*>.*?</\1>", "", page, flags=re.S)
    s = re.sub(r"</(p|h\d|li|div|section|button)>", "\n", s)
    s = unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"(\s*\n\s*)+", "\n", re.sub(r"[ \t\xa0]+", " ", s))
    i = s.find("\nBuild Overview\n")
    s = s[i + 1:] if i >= 0 else s
    i = s.find("\nComments\n")
    return (s[:i] if i >= 0 else s).strip()[:40000]
