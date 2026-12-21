# PoE 2 knowledge base

A local, searchable copy of current Path of Exile 2 game knowledge, used by the dashboard's chat and its
build-setup agent through an MCP server. It rebuilds itself (about 10 seconds) when it is more than 6 hours old:
the dashboard checks every hour, and the MCP server checks when it starts.

| Source | What | Freshness |
|---|---|---|
| pathofexile2.com forum API | full text of every official patch note and hotfix since 1.0 | each refresh |
| Path of Building data on this PC (`%APPDATA%\Path of Building Community (PoE2)`) | uniques (current version, roll ranges), skill and support gems with descriptions, keystones / notables / ascendancy nodes (newest tree) | whenever PoB updates itself |
| RePoE (repoe-fork.github.io/poe2, datamined game files) | item modifier families with every tier and item level, in-game glossary, runes / soul cores / idols | each refresh (their data date is in kb_status) |
| `skills/poe2-crafting/references` (this project) | crafting rules, playbook, patch-note summaries | each refresh |

Files: `update.py` (builds `kb.sqlite`; `--if-older 6` skips when fresh), `server.py` (MCP: kb_status, kb_search,
kb_read, kb_changes, kb_update), `mcp_probe.py` (call any MCP server's tools from a terminal, for testing),
`update.log`. Each rebuild records what changed (new patch notes, changed uniques, gems, mods ...) in the
`changes` table.

Not included on purpose: poe2wiki.net pages (bot check; the poe2 MCP server reads the wiki through its API on
demand), prices (poe.ninja through the poe2 MCP server and the dashboard), trade-site data.

The other server, `vendor/poe2-mcp-server` (sergeyklay/poe2-mcp-server, MIT, archived upstream; setup.ps1 builds it
with `npm ci --ignore-scripts && npm run build`), gives poe.ninja prices and ladder stats, poe2db pages, the
wiki, item tier parsing. Its game-log tool is not allowed in the chat.

Uniques Path of Building does not have yet (81 on 20 Dec 2026, Winter's Bite and Benevolence among them) are read
from their poe2db.tw pages: the game's unique list comes from RePoE, the text from poe2db, cached in
`poe2db_uniques.json`, at most 15 pages a minute, each page fetched again after a week.
