"""poe2-kb: MCP server over the local PoE 2 knowledge base (kb.sqlite, built by update.py).

Tools: kb_status, kb_search, kb_read, kb_changes, kb_update.
On start it refreshes the knowledge base in the background when it is more than 6 hours old.
"""
from __future__ import annotations

import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
import settings  # noqa: E402  (the dashboard's settings know where the database is)

DB = settings.kb_db_dir() / "kb.sqlite"
KINDS = ("patch", "unique", "gem", "passive", "mod", "rune", "glossary", "crafting")

mcp = MCPServer(
    name="poe2-kb",
    title="Path of Exile 2 knowledge base",
    instructions=(
        "Local, always-current Path of Exile 2 knowledge base: official patch notes and hotfixes since 1.0 (full "
        "text), every unique (current version, with roll ranges), every skill and support gem with its description, "
        "every keystone / notable / ascendancy node, every item modifier family with its tiers and item levels, "
        "the in-game glossary, runes / soul cores / idols, and the crafting notes. Search it before answering "
        "any game question from memory; kb_status says how current it is."
    ),
)


def _db() -> sqlite3.Connection:
    if not DB.exists() or DB.stat().st_size == 0:
        raise RuntimeError("The knowledge base is being built for the first time (a few minutes). Answer from the "
                           "other tools for now and say that the knowledge base was not available.")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    return con


def _refresh(force: bool = False) -> None:
    """Run update.py in the background (it skips if another run is going, or if fresh and not forced)."""
    py = Path(sys.executable)
    pyw = py.with_name("pythonw.exe")
    exe = str(pyw if pyw.exists() else py)
    args = [exe, str(HERE / "update.py")] + ([] if force else ["--if-older", "6"])
    subprocess.Popen(args, cwd=str(HERE), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                     | getattr(subprocess, "DETACHED_PROCESS", 0))


def _fts_query(q: str, any_word: bool) -> str:
    words = [w for w in re.findall(r"[\w'%+-]+", q.lower()) if len(w) > 1 or w.isdigit()]
    words = [w.replace('"', "") for w in words][:12]
    if not words:
        return ""
    return (" OR " if any_word else " ").join(f'"{w}"' for w in words)


@mcp.tool()
async def kb_status() -> str:
    """How current the knowledge base is: newest patch note, game data date, Path of Building version,
    when it was last rebuilt, what it holds, and how many things changed in the last rebuild."""
    con = _db()
    meta = dict(con.execute("SELECT key, value FROM meta"))
    counts = con.execute("SELECT kind, COUNT(*) FROM docs GROUP BY kind").fetchall()
    last = con.execute("SELECT at, kind, change, COUNT(*) FROM changes WHERE at = (SELECT MAX(at) FROM changes) "
                       "GROUP BY kind, change").fetchall()
    con.close()
    lines = [f"Rebuilt: {meta.get('built')} (refreshes on its own every 6 hours while the dashboard runs)",
             f"Newest official patch note: {meta.get('latest_patch_note')}",
             f"Game data (RePoE, from the game files): {meta.get('repoe_data_date')}",
             f"Path of Building data: version {meta.get('pob_version')}, passive tree {meta.get('passive_tree')}",
             "Holds: " + ", ".join(f"{n} {k}" for k, n in counts)]
    if meta.get("failed_sources"):
        lines.append(f"Could not refresh last time: {meta['failed_sources']} (older copy kept)")
    if last:
        lines.append(f"Changes found on {last[0][0]}: " + ", ".join(f"{n} {c} {k}" for _, k, c, n in last))
    return "\n".join(lines)


@mcp.tool()
async def kb_search(query: str, kind: str = "", limit: int = 8) -> str:
    """Full-text search. kind (optional) narrows it: patch (official patch notes/hotfixes), unique, gem, passive
    (keystones, notables, ascendancy nodes), mod (item modifier families with every tier and item level),
    rune (runes, soul cores, idols), glossary (in-game keyword definitions), crafting (crafting rules and
    methods). Returns ids, titles and the matching passage; open a result with kb_read for the full text."""
    kind = kind.strip().lower()
    if kind and kind not in KINDS:
        return f"Unknown kind '{kind}'. Use one of: {', '.join(KINDS)}."
    limit = max(1, min(int(limit or 8), 25))
    con = _db()
    rows = []
    for any_word in (False, True):
        fq = _fts_query(query, any_word)
        if not fq:
            break
        sql = ("SELECT d.id, d.kind, d.title, snippet(docs_fts, 1, '>>', '<<', ' ... ', 40), d.url "
               "FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid WHERE docs_fts MATCH ?"
               + (" AND d.kind = ?" if kind else "") + " ORDER BY bm25(docs_fts, 8.0, 1.0) LIMIT ?")
        rows = con.execute(sql, [fq] + ([kind] if kind else []) + [limit]).fetchall()
        if rows:
            break
    by_kind = []
    if not kind and rows:
        fq = _fts_query(query, False) or _fts_query(query, True)
        by_kind = con.execute("SELECT d.kind, COUNT(*) FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid "
                              "WHERE docs_fts MATCH ? GROUP BY d.kind", [fq]).fetchall()
    con.close()
    if not rows:
        return f"Nothing found for '{query}'" + (f" in {kind}" if kind else "") + ". Try other words or no kind."
    out = []
    for i, (did, k, title, snip, url) in enumerate(rows, 1):
        out.append(f"{i}. [{did}] ({k}) {title}\n   {snip.strip()}" + (f"\n   {url}" if url else ""))
    if by_kind:
        out.append("Matches per kind: " + ", ".join(f"{k} {n}" for k, n in by_kind) + " (use kind= to see more of one)")
    return "\n".join(out)


@mcp.tool()
async def kb_read(id_or_title: str) -> str:
    """Full text of one entry, by its id from kb_search (for example 'unique:Trenchtimbre', 'gem:Herald of
    Chayula') or by its exact name."""
    con = _db()
    r = con.execute("SELECT id, kind, title, url, body FROM docs WHERE id = ?", (id_or_title,)).fetchone()
    if not r:
        r = con.execute("SELECT id, kind, title, url, body FROM docs WHERE title = ? COLLATE NOCASE OR "
                        "title LIKE ? COLLATE NOCASE ORDER BY length(title) LIMIT 1",
                        (id_or_title, id_or_title + " (%")).fetchone()
    if not r:
        fq = _fts_query(id_or_title, False)
        if fq:
            r = con.execute("SELECT d.id, d.kind, d.title, d.url, d.body FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid "
                            "WHERE docs_fts MATCH ? ORDER BY bm25(docs_fts, 20.0, 1.0) LIMIT 1",
                            ["title : (" + fq + ")"]).fetchone() or con.execute(
                            "SELECT d.id, d.kind, d.title, d.url, d.body FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid "
                            "WHERE docs_fts MATCH ? ORDER BY bm25(docs_fts, 20.0, 1.0) LIMIT 1", [fq]).fetchone()
    con.close()
    if not r:
        return f"No entry '{id_or_title}'. Search with kb_search first."
    did, kind, title, url, body = r
    return f"[{did}] ({kind}) {title}\n" + (f"Source: {url}\n" if url else "") + "\n" + body


@mcp.tool()
async def kb_changes(days: int = 14, kind: str = "") -> str:
    """What changed in the game data and patch notes over the last `days` days, as found by the automatic
    refreshes: new patch notes and hotfixes, changed or new uniques, gems, passives, modifiers, runes."""
    con = _db()
    q = ("SELECT at, kind, change, title FROM changes WHERE at >= datetime('now', 'localtime', ?)"
         + (" AND kind = ?" if kind else "") + " ORDER BY at DESC LIMIT 200")
    rows = con.execute(q, [f"-{int(days)} days"] + ([kind] if kind else [])).fetchall()
    con.close()
    if not rows:
        return (f"No changes recorded in the last {days} days. (Changes are recorded from the second refresh "
                "on; kb_status shows the newest patch note.)")
    return "\n".join(f"{at} {change} {k}: {title}" for at, k, change, title in rows)


@mcp.tool()
async def kb_update() -> str:
    """Start a refresh of the knowledge base now (takes about 10 seconds; runs in the background). Use it when
    the user mentions a patch or hotfix newer than the one kb_status reports."""
    _refresh(force=True)
    return "Refresh started. Call kb_status in about 15 seconds to see the result."


def main() -> None:
    try:
        _refresh(force=not DB.exists())
    except Exception:
        pass
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
