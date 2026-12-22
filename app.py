"""The Windows app: the dashboard in its own window.

It starts server.py (the same server the browser version uses) in the background and shows it in a WebView2 window.
Closing the window ends the server a few seconds later, as closing the browser tab does; a calculation or a guide that
Claude is still writing is finished first, and opening the app again meanwhile picks the same server up."""
from __future__ import annotations

import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import settings

TITLE = "PoE2 Build Dashboard"
PORT = int(os.environ.get("PORT") or 8652)   # not the 8642 of a source checkout, so both can run
ICON = settings.ROOT / "static" / "app.ico"
SPLASH = """<!DOCTYPE html><meta charset="utf-8"><style>html,body{height:100%;margin:0;background:#0c0c0e;color:#d8d5cf;
font:15px 'Segoe UI',sans-serif}body{display:grid;place-items:center}p{max-width:60ch;padding:24px;line-height:1.5}
</style><body><p>MESSAGE</p>"""


def ask(port: int, path: str, data: bytes | None = None) -> dict | None:
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data)
        with urllib.request.urlopen(req, timeout=3) as r:
            return json.load(r)
    except Exception:
        return None


def listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_server() -> int:
    """The port of a running server of this same copy, or of the one started here."""
    port = PORT
    while port < PORT + 20 and listening(port):
        i = ask(port, "/api/app") or {}
        if i.get("app") == "poe2-dashboard" and Path(i.get("home", "")) == settings.HOME:
            if i.get("version") == settings.version():
                return port
            ask(port, "/api/app/stop", b"{}")       # left over from before an update
            for _ in range(20):
                if not listening(port):
                    break
                time.sleep(0.5)
            else:
                port += 1
            continue
        port += 1                                   # another program uses this port
    log = open(settings.DATA / "server.log", "a", encoding="utf-8")
    proc = subprocess.Popen([settings.python_exe(windowless=True), str(settings.ROOT / "server.py")], cwd=str(settings.ROOT),
                            env={**os.environ, "PORT": str(port)}, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(120):
        if ask(port, "/api/app"):
            return port
        if proc.poll() is not None:
            break
        time.sleep(0.5)
    raise RuntimeError(f"The dashboard could not start. Details are in {settings.DATA / 'server.log'}")


def has_webview2() -> bool:
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, base in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node" + "\\"), (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\"),
                       (winreg.HKEY_CURRENT_USER, "Software\\")):
        try:
            with winreg.OpenKey(root, base + key) as k:
                if str(winreg.QueryValueEx(k, "pv")[0]) not in ("", "0.0.0.0"):
                    return True
        except OSError:
            pass
    return False


class Api:
    """What the page may ask of the window."""

    def pick_folder(self, start: str = "") -> str:
        import webview
        r = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER,
                                                  directory=start if start and Path(start).is_dir() else "")
        return str(r[0]) if r else ""


def _icon(window) -> None:
    """The dashboard's icon on the title bar and taskbar instead of Python's."""
    try:
        import clr
        clr.AddReference("System.Drawing")
        clr.AddReference("System.Windows.Forms")
        from System import Action
        from System.Drawing import Icon
        form = window.native

        def put() -> None:
            form.Icon = Icon(str(ICON))
        form.Invoke(Action(put)) if form.InvokeRequired else put()
    except Exception as e:
        print("window icon:", e, flush=True)


def main() -> None:
    settings.prepare_home()
    if sys.stdout is None or sys.stderr is None:
        sys.stdout = sys.stderr = open(settings.DATA / "app.log", "w", encoding="utf-8", buffering=1)
    user32, kernel32 = ctypes.windll.user32, ctypes.WinDLL("kernel32", use_last_error=True)
    import hashlib
    kernel32.CreateMutexW(None, False, "PoE2Dashboard-" + hashlib.sha1(str(settings.HOME).lower().encode()).hexdigest()[:12])
    if ctypes.get_last_error() == 183:              # already open: show that window
        user32.FindWindowW.restype = ctypes.c_void_p
        h = user32.FindWindowW(None, TITLE)
        if h:
            user32.ShowWindow(ctypes.c_void_p(h), 9)
            user32.SetForegroundWindow(ctypes.c_void_p(h))
        return
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PoE2Dashboard")
    if not has_webview2():                          # very old Windows 10: use the browser
        webbrowser.open(f"http://127.0.0.1:{start_server()}")
        return
    import webview
    w = webview.create_window(TITLE, html=SPLASH.replace("MESSAGE", "Starting the dashboard..."), js_api=Api(),
                              width=1320, height=880, min_size=(900, 600), background_color="#0c0c0e", text_select=True)

    w.events.shown += lambda: _icon(w)

    def go() -> None:
        try:
            w.load_url(f"http://127.0.0.1:{start_server()}")
        except Exception as e:
            w.load_html(SPLASH.replace("MESSAGE", str(e)))

    webview.start(go, private_mode=False, storage_path=str(settings.HOME / "webview"))


if __name__ == "__main__":
    main()
