"""Guide pages the user saved from their own browser (Ctrl+S), for sites that refuse programs.

The app shows a "Saved pages" folder; a page saved there is picked up by itself: it continues the build that was
waiting for it, or starts a new one. What the page holds as data is used as it is (a Path of Building code, or a
Mobalytics planner); everything else is handed to Claude as text, to rebuild the build from it."""
from __future__ import annotations

import email
import json
import re
import threading
import time
import urllib.error
import urllib.request
from email import policy
from html import unescape
from pathlib import Path
from urllib.parse import unquote, urlsplit

import mobalytics
import settings

DIR = settings.HOME / "Saved pages"
TYPES = (".html", ".htm", ".mhtml", ".mht")
UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
ALWAYS_REFUSE = ("mobalytics.gg",)      # known to answer every program with 403: not even asked
CHECK = re.compile(r"<title>\s*(Just a moment|Attention Required|Access denied|Verifying you are human)", re.I)
MAX_BYTES = 60_000_000


def _host(url: str) -> str:
    return re.sub(r"^www\.", "", urlsplit(url).netloc.lower())


def _same(a: str, b: str) -> bool:
    return bool(a and b) and _host(a) == _host(b) and urlsplit(a).path.rstrip("/") == urlsplit(b).path.rstrip("/")


def refused(url: str) -> bool:
    """True when the site does not let programs read this page. Asked once, openly, and never worked around."""
    if any(_host(url) == h or _host(url).endswith("." + h) for h in ALWAYS_REFUSE):
        return True
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
            return bool(CHECK.search(r.read(200_000).decode("utf-8", "replace")))
    except urllib.error.HTTPError as e:
        return e.code in (401, 403, 429, 451, 503)
    except Exception:
        return False        # no answer at all says nothing about programs: Claude tries it too


def load(data: bytes, name: str = "") -> str:
    """The page's HTML from a saved .html file or a single-file .mhtml."""
    if name.lower().endswith((".mhtml", ".mht")) or data[:300].lstrip().lower().startswith((b"from:", b"mime-version")):
        for part in email.message_from_bytes(data, policy=policy.default).walk():
            if part.get_content_type() == "text/html":
                url = part.get("Content-Location") or ""
                return f"<!-- saved from url=(0000){url} -->\n" + part.get_content()
        return ""
    return data.decode("utf-8", "replace")


def url_of(page: str) -> str:
    """The address a saved page came from ("" when it does not say)."""
    for rx in (r"saved from url=\(\d+\)(https?://[^\s>]+)", r'<link[^>]*rel="canonical"[^>]*href="(https?://[^"]+)"',
               r'<link[^>]*href="(https?://[^"]+)"[^>]*rel="canonical"', r'<meta[^>]*property="og:url"[^>]*content="(https?://[^"]+)"'):
        m = re.search(rx, page[:400_000])
        if m:
            return unescape(m[1]).split("#")[0]
    return ""


def _picture(m: re.Match) -> str:
    """A picture's name: its alt text, else its file name (guides often name a gem or an item only there)."""
    alt = re.search(r'\balt="([^"]*)"', m[0], re.I)
    name = unescape(alt[1]).strip() if alt else ""
    if not name or name.lower() in ("item", "image", "icon", "presentation", "gem", "skill"):
        src = re.search(r'(?<![\w-])src="([^"]+)"', m[0], re.I)
        name = "" if not src or src[1].startswith("data:") else unquote(unescape(src[1]).split("?")[0]).split("/")[-1]
        name = re.sub(r"(\(\d+\))?\.\w{2,5}$", "", name)[:80]
    return f" [{name}] " if name else " "


def _text(page: str) -> str:
    """Everything readable on the page, with picture names (guides show gems and items as pictures) and links."""
    s = re.sub(r"<!--.*?-->|<(script|style|svg|noscript)\b[^>]*>.*?</\1>", "", page, flags=re.S | re.I)
    s = re.sub(r"<img\b[^>]*>", _picture, s, flags=re.I)
    s = re.sub(r'<a\b[^>]*?\bhref="(https?://(?:www\.)?(?:pobb\.in|maxroll\.gg/poe2/(?:pob|planner)|poe\.ninja|poe2db\.tw/pob|'
               r'pastebin\.com|rentry\.co|youtu)[^"]*)"[^>]*>', r" <\1> ", s, flags=re.I).replace("<http", "\x01http")
    s = re.sub(r"\x01(http[^>\s]+)>", "\x01\\1\x02", s)
    s = re.sub(r"</(p|h\d|li|div|section|button|tr|td|th|dt|dd)>|<br\s*/?>", "\n", s, flags=re.I)
    s = unescape(re.sub(r"<[^>]+>", "", s)).replace("\x01", "<").replace("\x02", ">")
    return re.sub(r"(\s*\n\s*)+", "\n", re.sub(r"[ \t\xa0]+", " ", s)).strip()


def _data(page: str) -> str:
    """Data the page carries for its own planner (gear, gems, tree), for Claude to read. "" when there is none."""
    out = []
    for m in re.finditer(r"<script\b[^>]*>(.*?)</script>", page, re.S | re.I):
        s = m[1]
        if len(s) > 1500 and len(re.findall(r"passive|ascendanc|explicit|gemSlug|\bgems?\b|helmet|amulet", s, re.I)) >= 8:
            i = min((x for x in (s.find("{"), s.find("[")) if x >= 0), default=-1)
            try:
                s = json.dumps(json.JSONDecoder().raw_decode(s[i:])[0], indent=1, ensure_ascii=False)
            except ValueError:
                s = re.sub(r"(.{400}[,;])", r"\1\n", s)
            out.append(s)
    return "\n\n".join(out)[:400_000]


def _from_character(page: str, m: dict) -> dict:
    """The guide page has no whole passive tree: use the author's poe.ninja character when the guide links it."""
    import library
    links = re.findall(r"https://poe\.ninja/poe2/(?:builds|profile)/[^\"'\\\\<>\s]+", mobalytics.text(page) + "\n" + unescape(page))
    for link in list(dict.fromkeys(u.split("#")[0].split("?")[0] for u in links if library.ninja_profile_link(u)))[:3]:
        try:
            r = mobalytics.with_character(m, library.read_build(link)[0])
        except Exception as e:
            print("author's character not usable:", type(e).__name__, e)
            continue
        if r is not m:
            return r
    return m


def read(page: str) -> dict:
    """{"url", "title", "text", "data", "xml", "variants", "active", "notes", "exact"}; "xml" is None when Claude has
    to make the build from the text and data. ValueError when the page holds nothing to read."""
    t = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    res = {"url": url_of(page), "title": unescape(t[1]).strip()[:200] if t else "", "text": _text(page), "data": "",
           "xml": None, "variants": [], "active": "", "notes": [], "exact": False}
    if CHECK.search(page[:200_000]) or len(res["text"]) < 400:
        raise ValueError("The saved page is empty or shows a robot check. Open the guide, wait until it has loaded, "
                         "scroll through it once, then save it again.")
    if mobalytics.is_page(page):
        try:
            m = mobalytics.read(page)
            if mobalytics.tree_missing(m["xml"]):
                m = _from_character(page, m)
            return {**res, **{k: m[k] for k in ("xml", "variants", "active", "notes")}, "title": m["title"] or res["title"],
                    "url": m["url"] or res["url"], "text": mobalytics.text(page) or res["text"]}
        except Exception as e:
            print("saved page, planner data not usable:", type(e).__name__, e)
    for code in sorted(set(re.findall(r"eN[A-Za-z0-9_\-+/]{800,}={0,2}", page)), key=len, reverse=True)[:5]:
        xml = mobalytics._decode(code)
        if xml and "<PathOfBuilding" in xml[:400]:
            return {**res, "xml": xml, "exact": True}
    res["data"] = _data(page)
    return res


# ---------- the folder ----------

_mark = threading.Lock()


def _seen() -> dict:
    return settings._read("pages.json", {})


def _files() -> list[Path]:
    return [f for f in DIR.iterdir() if f.is_file() and f.suffix.lower() in TYPES] if DIR.is_dir() else []


def _mark_seen(name: str, sig: list) -> None:
    with _mark:
        names = {f.name for f in _files()}
        seen = {k: v for k, v in _seen().items() if k in names}
        seen[name] = sig
        settings._write("pages.json", seen)


def _sig(f: Path) -> list:
    return [int(f.stat().st_mtime), f.stat().st_size]


def used(page: str) -> None:
    """The user handed this page over in the app. When the same file is in the folder, do not take it a second time."""
    want = page.lstrip("\ufeff").replace("\r\n", "\n")
    for f in _files():
        try:
            sig = _sig(f)
            if _seen().get(f.name) != sig and sig[1] < MAX_BYTES and \
                    load(f.read_bytes(), f.name).lstrip("\ufeff").replace("\r\n", "\n") == want:
                _mark_seen(f.name, sig)
        except OSError:
            pass


def find(links: list[str]) -> str:
    """"I saved the page": the page in the folder for these links, else the newest one not used yet. ValueError
    when there is none, or when the browser is still writing it."""
    files = sorted((f for f in _files() if 0 < f.stat().st_size < MAX_BYTES), key=lambda f: -f.stat().st_mtime)
    seen, new = _seen(), None
    for f in files:
        html = load(f.read_bytes(), f.name)
        if any(_same(u, url_of(html)) for u in links):
            new = f
            break
        if new is None and seen.get(f.name) != _sig(f):
            new = f
    if new is None:
        raise ValueError("There is no saved page in the folder yet. Save it there as a .html file, or choose the file below.")
    sig = _sig(new)
    time.sleep(0.6)
    if _sig(new) != sig:
        raise ValueError("Your browser is still saving the page. Wait a moment and press the button again.")
    _mark_seen(new.name, sig)
    return load(new.read_bytes(), new.name)


def watch(take, busy) -> None:
    """Runs for as long as the app does. take(html, address) starts or continues a build; busy() is true while one
    is being made. A file is taken once it has stopped growing, and only once (again when it is saved again)."""
    DIR.mkdir(parents=True, exist_ok=True)
    before: dict[str, list] = {}
    while True:
        time.sleep(2)
        try:
            now = {f.name: _sig(f) for f in _files()}
            if busy():
                before = now
                continue
            seen = _seen()
            for name, sig in sorted(now.items(), key=lambda x: x[1][0]):
                if seen.get(name) == sig or before.get(name) != sig or not 0 < sig[1] < MAX_BYTES:
                    continue
                html = load((DIR / name).read_bytes(), name)
                take(html, url_of(html))
                _mark_seen(name, sig)
                break
            before = now
        except Exception as e:      # for example Claude is not connected yet: try again later
            print("saved pages:", type(e).__name__, e)
            time.sleep(20)


def job_for(jobs: list[dict], url: str) -> dict | None:
    """The waiting build this page belongs to: same address, else the only one waiting on the same site
    (or the only one at all, when the browser did not write the address into the file)."""
    for j in jobs:
        if any(_same(u, url) for u in j["links"]):
            return j
    near = [j for j in jobs if not url or any(_host(u) == _host(url) for u in j["links"])]
    return near[0] if len(near) == 1 else None
