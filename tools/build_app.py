"""Builds the Windows app: dist/app (everything the app needs, nothing to install) and, when Inno Setup 6 is on this
PC, the installer dist/PoE2-Dashboard-Setup-<version>.exe.

    .venv\\Scripts\\python tools\\build_app.py

Run setup.ps1 first: the engine bridge and the poe2 MCP server are taken from vendor/. Needs Node.js 22+ and npm.
Path of Building, Claude Code, yt-dlp and ffmpeg are not put in: they stay the user's own installs."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "app"
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pdb")


def python() -> None:
    """The Python this project runs on, with the libraries of requirements.txt."""
    base, dest = Path(sys.base_prefix).resolve(), OUT / "python"
    drop = {"tcl", "include", "libs", "Scripts", "BUILD", "share"}
    lib_drop = {"test", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages", "lib2to3"}

    def ignore(d: str, names: list[str]) -> set[str]:
        out = set(SKIP(d, names))
        if Path(d) == base:
            out |= drop & set(names)
        if Path(d) == base / "Lib":
            out |= (lib_drop | {"EXTERNALLY-MANAGED"}) & set(names)
        return out
    shutil.copytree(base, dest, ignore=ignore)
    site = dest / "Lib" / "site-packages"
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "--no-compile", "--target", str(site),
                    "-r", str(ROOT / "requirements.txt")], check=True)
    shutil.rmtree(site / "bin", ignore_errors=True)       # command wrappers with this PC's paths in them


def program() -> None:
    for f in [*ROOT.glob("*.py"), ROOT / "icons_seed.json"]:
        shutil.copy2(f, OUT)
    for f in ("VERSION", "LICENSE", "README.md", ".env.example"):
        shutil.copy2(ROOT / f, OUT)
    (OUT / "data").mkdir()
    shutil.copy2(ROOT / "data" / "advice.json", OUT / "data")
    (OUT / "kb").mkdir()
    for f in ("server.py", "update.py", "README.md"):
        shutil.copy2(ROOT / "kb" / f, OUT / "kb")
    for d in ("static", "skills", "third_party"):
        shutil.copytree(ROOT / d, OUT / d, ignore=SKIP)
    src, dest = ROOT / "vendor" / "pob-mcp", OUT / "vendor" / "pob-mcp"
    for d in ("lua", "src"):
        shutil.copytree(src / d, dest / d, ignore=SKIP)
    (OUT / "app.json").write_text(json.dumps({"version": VERSION}), encoding="utf-8")


def node() -> None:
    """Node.js and the poe2 MCP server with only the libraries it runs on."""
    exe = Path(shutil.which("node") or "")
    if not exe.is_file():
        raise SystemExit("Node.js 22+ was not found.")
    (OUT / "node").mkdir(parents=True)
    shutil.copy2(exe.resolve(), OUT / "node" / "node.exe")
    (OUT / "node" / "NOTICE.txt").write_text("Node.js, MIT licence: https://github.com/nodejs/node/blob/main/LICENSE\n", encoding="utf-8")
    src, dest = ROOT / "vendor" / "poe2-mcp-server", OUT / "vendor" / "poe2-mcp-server"
    dest.mkdir(parents=True)
    for f in ("package.json", "package-lock.json", "LICENSE"):
        shutil.copy2(src / f, dest)
    shutil.copytree(src / "dist", dest / "dist")
    subprocess.run([shutil.which("npm"), "ci", "--omit=dev", "--ignore-scripts", "--no-audit", "--no-fund", "--loglevel=error"],
                   cwd=dest, check=True)


def private_paths() -> list[str]:
    """Files that mention the folder of the person building it; none may be shipped."""
    me = Path.home().name.lower().encode()
    if len(me) < 4:
        return []
    files = [f for f in OUT.rglob("*") if f.is_file() and f.name != "node.exe"]
    with ThreadPoolExecutor(8) as ex:
        found = list(ex.map(lambda f: me in f.read_bytes().lower(), files))
    return [str(f.relative_to(OUT)) for f, hit in zip(files, found) if hit]


def iscc() -> str | None:
    for c in (shutil.which("iscc"), os.path.expandvars(r"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"),
              os.path.expandvars(r"%PROGRAMFILES(X86)%\Inno Setup 6\ISCC.exe")):
        if c and Path(c).is_file():
            return c
    return None


def timed(step) -> None:
    t = time.time()
    step()
    print(f"  {step.__name__}: {time.time() - t:.0f} s", flush=True)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    with ThreadPoolExecutor() as ex:
        for f in [ex.submit(timed, x) for x in (python, program, node)]:
            f.result()
    print("  checking for private paths", flush=True)
    bad = private_paths()
    if bad:
        raise SystemExit("These files name this PC's user folder: " + ", ".join(bad[:20]))
    files = [f for f in OUT.rglob("*") if f.is_file()]
    print(f"dist/app: {len(files)} files, {sum(f.stat().st_size for f in files) / 1e6:.0f} MB")
    exe = iscc()
    if not exe:
        print("Inno Setup 6 was not found: no installer made (winget install JRSoftware.InnoSetup).")
        return
    subprocess.run([exe, "/Qp", f"/DAppVersion={VERSION}", str(ROOT / "tools" / "installer.iss")], check=True)
    print(f"dist/PoE2-Dashboard-Setup-{VERSION}.exe")


if __name__ == "__main__":
    main()
