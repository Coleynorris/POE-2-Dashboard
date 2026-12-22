"""What the setup screen and the app window need: version and update check, choosing Path of Building's folders, and
opening the official installers and Claude's own sign-in in a window the user can see. No login ever passes through here."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import settings

REPO = "Coleynorris/POE-2-Dashboard"
UA = "Mozilla/5.0 (compatible; poe2-dashboard)"
CHECK_EVERY = 24 * 3600
_checking = threading.Lock()


# ----------------------------------------------------------- version, updates --
def _num(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def _check_update() -> None:
    if not _checking.acquire(blocking=False):
        return
    try:
        found = {"at": time.time()}
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                         headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                found["version"] = str(json.load(r).get("tag_name") or "").lstrip("v")
        except Exception:
            pass     # offline, or no release yet: ask again tomorrow
        settings._write("update.json", found)
    finally:
        _checking.release()


def info() -> dict:
    """Version of this copy, and the newer release when there is one (the installed app looks once a day)."""
    now, update = settings.version(), None
    if settings.APP:
        last = settings._read("update.json", {})
        if time.time() - last.get("at", 0) > CHECK_EVERY:
            threading.Thread(target=_check_update, daemon=True).start()
        v = str(last.get("version") or "")
        if re.fullmatch(r"\d+(\.\d+){1,2}", v) and _num(v) > _num(now):
            update = {"version": v, "url": f"https://github.com/{REPO}/releases/tag/v{v}"}
    return {"app": "poe2-dashboard", "installed": bool(settings.APP), "version": now, "home": str(settings.HOME), "update": update}


# -------------------------------------------------------------------- folders --
def set_folder(what: str, path: str) -> dict:
    p = Path(path.strip().strip('"'))
    if not path.strip() or not p.is_dir():
        raise ValueError("That folder was not found.")
    if what == "pob":
        # the folder itself, or the one above it
        hit = next((c for c in (p, *(d for d in p.iterdir() if d.is_dir())) if settings.is_pob(c)), None)
        if not hit:
            raise ValueError("That is not Path of Building for PoE 2: select the folder that has 'Path of Building-PoE2.exe'.")
        settings.put(pob_dir=str(hit), builds_dir=settings._find_builds(str(hit)))
    elif what == "builds":
        settings.put(builds_dir=str(p))
    else:
        raise ValueError("unknown folder")
    return {"pob_dir": settings.get("pob_dir"), "builds_dir": settings.get("builds_dir")}


# ------------------------------------------------------- programs on this PC --
def refresh_path() -> None:
    """Add what installers put on PATH since the dashboard started, so nothing has to be restarted."""
    try:
        import winreg
    except ImportError:
        return
    have = {x.lower().rstrip("\\") for x in os.environ.get("PATH", "").split(os.pathsep)}
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as k:
                parts = os.path.expandvars(str(winreg.QueryValueEx(k, "Path")[0])).split(os.pathsep)
        except OSError:
            continue
        for x in parts:
            if x and x.lower().rstrip("\\") not in have:
                have.add(x.lower().rstrip("\\"))
                os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + x


def git_ok() -> bool:
    return bool(shutil.which("git")) or Path(os.path.expandvars(r"%PROGRAMFILES%\Git\bin\bash.exe")).is_file()


WINGET = "winget install --id {} -e --accept-source-agreements --accept-package-agreements"
COMMANDS = {
    "claude": ("Installing Claude Code (Anthropic's official installer)", "irm https://claude.ai/install.ps1 | iex"),
    "ytdlp": ("Installing yt-dlp", WINGET.format("yt-dlp.yt-dlp")),
    "ffmpeg": ("Installing ffmpeg", WINGET.format("Gyan.FFmpeg")),
    "git": ("Installing Git for Windows", WINGET.format("Git.Git")),
}


def run(what: str) -> dict:
    """Open one of the fixed commands above, or `claude auth login`, in its own console window."""
    import chat
    if what == "login":
        exe = chat._exe()
        if not exe:
            raise ValueError("Install Claude Code first.")
        title, cmd = "Sign in to Claude in the browser page that opens", "& '" + exe.replace("'", "''") + "' auth login"
    elif what in COMMANDS:
        title, cmd = COMMANDS[what]
    else:
        raise ValueError("unknown command")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}
    script = f"Write-Host '{title}' -ForegroundColor Cyan; {cmd}; Write-Host ''; Read-Host 'Finished. Press Enter to close this window'"
    subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                     cwd=str(Path.home()), env=env, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return {"started": what}
