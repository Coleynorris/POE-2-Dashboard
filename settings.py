"""Settings and build profiles.

Settings come from, in order: data/settings.json (written by the dashboard), the .env file next to this one (see
.env.example), environment variables, then the defaults below. Paths are found on their own where possible
(Path of Building's install and its Builds folder); .env only needs to name what is somewhere unusual.
Build profiles are plain JSON files in data/.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent      # the program's own files


def _app() -> dict:
    """app.json exists only in the installed Windows app (tools/build_app.py writes it)."""
    try:
        return json.loads((ROOT / "app.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


APP = _app()
# The user's own files: beside the program in a source checkout, in %LOCALAPPDATA%\PoE2 Dashboard for the installed
# app, so an update or an uninstall never touches them.
HOME = Path(os.environ.get("POE2_DASH_HOME") or (os.path.expandvars(r"%LOCALAPPDATA%\PoE2 Dashboard") if APP else ROOT))
DATA = HOME / "data"
CHAT = HOME / "chat"
RUNTIME = HOME / "runtime"
VENDOR = ROOT / "vendor"
_lock = threading.Lock()


ENV_FILE: dict[str, str] = {}   # everything .env sets, also the login token (which is not put in os.environ)


def _load_env_file() -> None:
    """KEY=value lines from .env into the environment (values already set in the environment win).
    Claude / Anthropic keys stay out of os.environ: chat._env() hands them only to the `claude` it starts."""
    f = HOME / ".env"
    if not f.is_file():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if not k or not v:
            continue
        ENV_FILE[k] = os.path.expandvars(v)
        if k not in os.environ and not k.upper().startswith(("CLAUDE", "ANTHROPIC")):
            os.environ[k] = ENV_FILE[k]


_load_env_file()


def _documents() -> Path:
    """The Windows Documents folder, also when it is moved (for example into OneDrive)."""
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
        docs = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(docs), 0, None, ctypes.byref(out)) == 0:
            p = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            return p
    except Exception:
        pass
    return Path.home() / "Documents"


def is_pob(folder) -> bool:
    """Is this the install folder of Path of Building for PoE 2 (not the PoE 1 one)?"""
    return Path(folder, "lua51.dll").is_file() and Path(folder, "Path of Building-PoE2.exe").is_file()


def _pob_from_registry() -> list[str]:
    """Where Path of Building says it is: its uninstall entry, and the pob2:// link it registers."""
    out = []
    try:
        import winreg
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for key, name in ((r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Path of Building Community (PoE2)", "InstallLocation"),
                              (r"Software\Classes\pob2\shell\open\command", "")):
                try:
                    with winreg.OpenKey(root, key) as k:
                        v = str(winreg.QueryValueEx(k, name)[0])
                except OSError:
                    continue
                v = v.split('"')[1] if v.startswith('"') and v.count('"') > 1 else v
                out.append(str(Path(v).parent) if v.lower().endswith(".exe") else v)
    except ImportError:
        pass
    return out


def _find_pob() -> str:
    """Path of Building Community (PoE2): the installer puts it in %APPDATA%; the portable zip can be anywhere."""
    for c in (os.path.expandvars(r"%APPDATA%\Path of Building Community (PoE2)"),
              os.path.expandvars(r"%LOCALAPPDATA%\Programs\Path of Building Community (PoE2)"),
              os.path.expandvars(r"%PROGRAMFILES%\Path of Building Community (PoE2)"), *_pob_from_registry()):
        if is_pob(c):
            return c
    return os.path.expandvars(r"%APPDATA%\Path of Building Community (PoE2)")


def _find_builds(pob_dir: str) -> str:
    """Where Path of Building saves builds: its own 'buildPath' setting, else <Documents>/Path of Building (PoE2)/Builds."""
    for user in (_documents() / "Path of Building (PoE2)", Path(pob_dir)):
        s = user / "Settings.xml"
        if s.is_file():
            m = re.search(r'buildPath="([^"]+)"', s.read_text(encoding="utf-8", errors="replace"))
            if m and Path(m.group(1)).is_dir():
                return m.group(1)
    return str(_documents() / "Path of Building (PoE2)" / "Builds")


def _env(name: str, default=None):
    v = os.environ.get(name)
    return v if v not in (None, "") else default


_POB = _env("POB_DIR") or _find_pob()

DEFAULTS = {
    "pob_dir": _POB,                                               # Path of Building (PoE2) install folder
    "builds_dir": _env("POB_BUILDS_DIR") or _find_builds(_POB),    # where Path of Building saves builds
    "pob_mcp_dir": _env("POB_MCP_DIR", str(VENDOR / "pob-mcp")),   # setup.ps1 puts pob-mcp here
    "poe2_mcp_dir": _env("POE2_MCP_DIR", str(VENDOR / "poe2-mcp-server")),  # poe.ninja / poe2db / wiki MCP server
    "skill_dir": _env("POE2_SKILL_DIR", str(ROOT / "skills" / "poe2-crafting")),
    "kb_dir": _env("POE2_KB_DIR", str(ROOT / "kb")),               # PoE 2 knowledge base (update.py, server.py)
    "league": _env("POE2_LEAGUE", "Conquerors of Wraeclast"),
    "chat_model": _env("CHAT_MODEL", "opus"),
    "price_max_age_minutes": int(_env("PRICE_MAX_AGE_MINUTES", 60)),
    "port": int(_env("PORT", 8642)),
    "stop_when_closed": _env("STOP_WHEN_CLOSED", "1") != "0",  # stop a few seconds after the last browser tab closes
}


def kb_db_dir() -> Path:
    """Where the knowledge base's database and logs are written (its scripts are in kb_dir)."""
    return Path(get("kb_dir")) if HOME == ROOT or os.environ.get("POE2_KB_DIR") else HOME / "kb"


def node_exe() -> str | None:
    """Node.js: the copy that comes with the app, else the one installed on this PC."""
    own = ROOT / "node" / "node.exe"
    return str(own) if own.is_file() else shutil.which("node")


def version() -> str:
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0"


def prepare_home() -> None:
    """Make the user's folders. Claude runs `python ../youtube.py` from the chat folder, so when the user's files are
    not beside the program, a small youtube.py there runs the real one."""
    for d in (DATA / "cache", CHAT, RUNTIME, kb_db_dir()):
        d.mkdir(parents=True, exist_ok=True)
    if HOME != ROOT:
        text = ("import runpy, sys\n" f"sys.path.insert(0, {str(ROOT)!r})\n"
                f"runpy.run_path({str(ROOT / 'youtube.py')!r}, run_name='__main__')\n")
        f = HOME / "youtube.py"
        if not f.is_file() or f.read_text(encoding="utf-8") != text:
            f.write_text(text, encoding="utf-8")


def python_exe(windowless: bool = False) -> str:
    """The Python running the dashboard (the project's .venv), as python.exe or pythonw.exe."""
    exe = Path(sys.executable)
    want = exe.with_name("pythonw.exe" if windowless else "python.exe")
    return str(want if want.is_file() else exe)


def _read(name: str, default):
    f = DATA / name
    if f.is_file():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def _write(name: str, value) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / (name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATA / name)


def get(key: str):
    return _read("settings.json", {}).get(key, DEFAULTS.get(key))


def put(**changes) -> None:
    """Change settings from the dashboard (data/settings.json wins over .env and the defaults)."""
    with _lock:
        _write("settings.json", {**_read("settings.json", {}), **changes})


def all_settings() -> dict:
    return {**DEFAULTS, **_read("settings.json", {})}


def profiles() -> list[dict]:
    return _read("profiles.json", [])


IMPORTS = DATA / "imports"   # builds added from a link, a PoB code or the guide builder
CUSTOM_KEYS = ("guides", "dps_groups", "kind", "title", "herald", "source", "buffs", "dps_notes")


def _safe_file(folder: Path, name: str) -> Path:
    """A build file directly inside `folder` (no sub-paths, .xml only)."""
    if not name or name != Path(name).name or not name.lower().endswith(".xml"):
        raise KeyError(f"not a build file name: {name}")
    return folder / name


def custom_path(pid: str) -> Path:
    kind, _, name = pid.partition(":")
    if kind == "file":
        return _safe_file(Path(get("builds_dir")), name)
    if kind == "imp":
        return _safe_file(IMPORTS, name)
    raise KeyError(f"unknown build: {pid}")


def profile(pid: str) -> dict:
    for p in profiles():
        if p["id"] == pid:
            return p
    if pid.startswith(("file:", "imp:")):
        path = custom_path(pid)
        extra = _read("custom.json", {}).get(pid, {})
        return {"id": pid, "name": extra.get("title") or path.stem, "kind": extra.get("kind") or "auto",
                "file": str(path), "summary": "", "guides": extra.get("guides", []),
                "dps_groups": extra.get("dps_groups", []), "herald": extra.get("herald", {}),
                "buffs": extra.get("buffs", {}), "dps_notes": extra.get("dps_notes", ""), "custom": True}
    raise KeyError(f"unknown build profile: {pid}")


def save_profile(pid: str, changes: dict) -> dict:
    with _lock:
        if pid.startswith(("file:", "imp:")):
            custom_path(pid)
            allc = _read("custom.json", {})
            cur = allc.setdefault(pid, {})
            for k in CUSTOM_KEYS:
                if k in changes:
                    cur[k] = changes[k]
            _write("custom.json", allc)
            return profile(pid)
        ps = profiles()
        for p in ps:
            if p["id"] == pid:
                for k in ("file", "guides", "dps_groups", "notes", "buffs", "dps_notes"):
                    if k in changes:
                        p[k] = changes[k]
                _write("profiles.json", ps)
                return p
    raise KeyError(pid)


def add_profile(p: dict) -> dict:
    """A build added from the rail's "Add a build" (kept in profiles.json with the guide builds)."""
    with _lock:
        ps = [x for x in profiles() if x["id"] != p["id"]]
        ps.append(p)
        _write("profiles.json", ps)
    return p


def remove_profile(pid: str) -> None:
    """Take a build the user added off the list (its Path of Building file is kept)."""
    with _lock:
        ps = profiles()
        p = next((x for x in ps if x["id"] == pid), None)
        if not p or not p.get("added"):
            raise ValueError("Only builds added with 'Add a build' can be removed here.")
        _write("profiles.json", [x for x in ps if x["id"] != pid])


def build_path(p: dict) -> str:
    f = p["file"]
    return f if os.path.isabs(f) else str(Path(get("builds_dir")) / f)


def _use_pob_mcp_source() -> None:
    """Make `import pob_mcp` work in the dashboard (library.py / guidegen.py read build links with pob_mcp.sites).
    setup.ps1 does not install pob-mcp as a package; its source sits in vendor/pob-mcp/src (or POB_MCP_DIR)."""
    src = Path(get("pob_mcp_dir")) / "src"
    if (src / "pob_mcp").is_dir() and str(src) not in sys.path:
        sys.path.insert(0, str(src))


_use_pob_mcp_source()
