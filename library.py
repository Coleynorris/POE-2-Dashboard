"""The list of builds the dashboard can show: every Path of Building file in the
user's Builds folder, plus builds added here from a link, a PoB code or the guide
builder (kept in data/imports). Nothing here signs in anywhere."""
from __future__ import annotations

import asyncio
import re
import shutil
import time
from pathlib import Path

import settings
from pob import POB, PobError


def _head(path: Path) -> dict:
    """Class and level from the top of a PoB file, without loading the engine."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read(6000)
    except OSError:
        return {}
    m = re.search(r"<Build\b[^>]*>", text)
    if not m:
        return {}
    at = dict(re.findall(r'(\w+)="([^"]*)"', m.group(0)))
    lvl = at.get("level")
    return {"className": at.get("className"), "ascendClassName": at.get("ascendClassName"),
            "level": int(lvl) if lvl and lvl.isdigit() else None}


def list_builds() -> dict:
    out = []
    bdir = Path(settings.get("builds_dir"))
    by_file = {Path(settings.build_path(p)).resolve(): p for p in settings.profiles()}
    guides = {g.get("build"): g for g in settings._read("guides.json", []) if g.get("build")}
    custom = settings._read("custom.json", {})
    for folder, kind in ((bdir, "file"), (settings.IMPORTS, "imp")):
        if not folder.is_dir():
            continue
        for f in sorted(folder.glob("*.xml"), key=lambda x: x.name.lower()):
            prof = by_file.get(f.resolve())
            pid = prof["id"] if prof else f"{kind}:{f.name}"
            p = prof or settings.profile(pid)
            src = custom.get(pid, {}).get("source") or ""
            out.append({"id": pid, "name": p["name"], "file": f.name, "kind": p.get("kind"),
                        "sourceSite": re.sub(r"^https?://(www\.)?", "", src).split("/")[0] if src else None,
                        "sourceUrl": src or None,
                        "source": "guide" if pid in guides else ("import" if kind == "imp" else "pob"),
                        "modified": f.stat().st_mtime, **_head(f)})
    return {"builds": out, "buildsDir": str(bdir)}


def _slug(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9 _.()+-]+", "", name or "").strip(" .")[:70]
    return s or time.strftime("build %Y-%m-%d %H%M")


def free_name(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    base = _slug(name)
    f, n = folder / f"{base}.xml", 2
    while f.exists():
        f, n = folder / f"{base} ({n}).xml", n + 1
    return f


def ninja_profile_link(url: str) -> str | None:
    """poe.ninja profile page of a character -> the public link poe.ninja offers for Path of Building.
    (poe.ninja/poe2/profile/<account>/<league>/character/<name>; works once the owner set up their profile.)"""
    m = re.match(r"^https://poe\.ninja/poe2/profile/([^/?#]+)/([^/?#]+)/character/([^/?#]+)", url.strip())
    if m:
        return f"https://poe.ninja/poe2/pob/profile/code/{m.group(1)}/{m.group(2)}/{m.group(3)}"
    # the ladder's address of the same character: poe.ninja/poe2/builds/<league or "streamers">/character/<account>/<name>
    m = re.match(r"^https://poe\.ninja/poe2/builds/([^/?#]+)/character/([^/?#]+)/([^/?#]+)", url.strip())
    if not m:
        return None
    league = m.group(1) if m.group(1) != "streamers" else re.sub(r"[^a-z0-9]", "", str(settings.get("league")).lower())
    return f"https://poe.ninja/poe2/pob/profile/code/{m.group(2)}/{league}/{m.group(3)}"


def read_build(source: str, name: str = "") -> tuple[str, dict]:
    """Turn a link (pobb.in, maxroll, poe.ninja/poe2/pob, poe2db, pastebin, rentry), a Path of
    Building export code or PoB XML into (build XML, character info), using the PoB engine."""
    source = (source or "").strip()
    if not source:
        raise ValueError("Paste a link or a Path of Building code first.")
    xml = code = None
    if source.startswith("<"):
        xml = source
    elif re.match(r"^https?://", source):
        from pob_mcp import sites
        source = ninja_profile_link(source) or source
        if "poe.ninja" in source and "/character/" in source:
            raise ValueError("poe.ninja blocks programs from reading character pages. Open the character there, "
                             "press its Path of Building export button, and paste the code here instead.")
        if not sites.is_supported_url(source):
            raise ValueError("That link is not a Path of Building export. Supported: pobb.in, maxroll.gg/poe2/pob, "
                             "poe.ninja/poe2/pob, poe2db.tw/pob, pastebin.com, rentry.co - or paste the PoB code itself.")
        try:
            code = asyncio.run(sites.fetch_code_for_url(source))
        except Exception as e:
            raise ValueError(f"Could not download that build from the site ({type(e).__name__}).")
    else:
        code = source
    with POB.lock:
        try:
            if xml:
                POB.call("load_build_xml", xml=xml, name=name or "import")
            else:
                POB.call("load_build_code", code=code)
            POB.loaded = None
            char = POB.call("get_character")
            out_xml = POB.call("save_build_xml")["xml"]
        except PobError:
            POB.loaded = None
            raise ValueError("Path of Building could not read that. Paste a complete Path of Building export code "
                             "(the long text from Import/Export Build > Generate), a build file's contents, or one "
                             "of the supported links.")
    return out_xml, char


def import_build(source: str, name: str = "") -> dict:
    """Add a build to the dashboard's own list (data/imports)."""
    out_xml, char = read_build(source, name)
    if not name:
        name = f"{char.get('ascendClassName') or char.get('className') or 'Build'} level {char.get('level')}"
    f = free_name(settings.IMPORTS, name)
    f.write_text(out_xml, encoding="utf-8")
    pid = f"imp:{f.name}"
    if re.match(r"^https?://\S+$", source.strip()):   # remember the link so the build can be updated later
        settings.save_profile(pid, {"source": source.strip()})
    return {"id": pid, "file": f.name}


def refresh(pid: str) -> dict:
    """Download a link-based build again and replace the dashboard's copy of it."""
    src = settings._read("custom.json", {}).get(pid, {}).get("source")
    if not pid.startswith("imp:") or not src:
        raise ValueError("This build was not added from a link, so there is nothing to update it from.")
    f = settings.custom_path(pid)
    xml, char = read_build(src)
    f.write_text(xml, encoding="utf-8")
    return {"id": pid, "level": char.get("level")}


def copy_to_pob(pid: str) -> dict:
    """Copy a dashboard build into the user's Path of Building Builds folder (never overwrites)."""
    if not pid.startswith("imp:"):
        raise ValueError("Only builds added in the dashboard can be copied.")
    src = settings.custom_path(pid)
    if not src.is_file():
        raise KeyError(pid)
    dst = free_name(Path(settings.get("builds_dir")), src.stem)
    shutil.copyfile(src, dst)
    return {"file": dst.name, "folder": str(dst.parent)}
