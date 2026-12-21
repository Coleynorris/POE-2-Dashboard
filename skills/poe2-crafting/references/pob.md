# Path of Building (PoE2) through pob-mcp

Use this whenever a question needs real build numbers: "how much DPS does this item add", "what are my
resists after these swaps", "compare my build with guide X", "is this upgrade worth it". Do **not** drive
the Path of Building window with computer use or screenshots: pob-mcp runs PoB's own calculation engine
headlessly and returns exact numbers, faster and without touching the user's screen.

## Setup (done by the dashboard's setup.ps1)

| Piece | Where |
|---|---|
| pob-mcp (juddisjudd/pob-mcp, MIT, patched - see below) | `vendor/pob-mcp` in the dashboard project |
| Its Python (3.12+) | the dashboard project's `.venv` |
| PoB install it reads | `%APPDATA%\Path of Building Community (PoE2)` (v0.26.x), or `POB_DIR` in the dashboard's `.env` |
| User's saved builds | `<Documents>\Path of Building (PoE2)\Builds`, or PoB's own build folder setting |
| Registration | the dashboard passes it to its chat with `--mcp-config` as server `pob`; in your own Claude Code use `claude mcp add` (see the dashboard README) |

The MCP tools show up as `mcp__pob__<tool>`. If they are not in the tool list (or the deferred list -
search "pob"), say so and fall back to the direct bridge below; never fall back to clicking the PoB window.

### Local patches (the dashboard's third_party/pob-mcp-changes; keep them if pob-mcp is updated)

PoB 0.26 broke upstream pob-mcp; these edits make it work. Re-check them after any update of either side:

1. `lua/pob_lua_host.py` (new) + `src/pob_mcp/bridge.py`: PoB 0.26 ships a customised LuaJIT
   (`x += 1`, `continue`, `a?.b`, `|x| -> expr` lambdas) that stock LuaJIT cannot parse. The bridge
   now runs inside PoB's own `lua51.dll` through a ctypes host. `POB_MCP_USE_POB_LUA=0` turns it off.
2. `lua/pob_bridge.lua`:
   - `new("Class"):Class(args)` constructor style (PoB 0.26 forbids `new("Class", args)`).
   - `add_gem` sets `enableGlobal1/2` and `count` (otherwise heralds, auras, marks do nothing) and
     accepts game metadata ids (Maxroll / poe2db style, `Metadata/Items/Gem/SupportGemPrimalArmamentTwo`),
     mapping them through each PoB gem's `gameId`.
   - New `set_stat_set` method (bridge only, call it through the direct bridge until an MCP tool wraps
     it): lists a skill's stat sets and selects one (`groupIndex`, optional `gemIndex`, `index`).
     PoB only calculates the selected set, and the default is often the weakest part (Explosive Spear
     defaults to the throw, not the Explosion; Storm Lance to the Projectile, not the Detonation).
     Always check every stat set before quoting a skill's DPS.
   - `get_stats` also returns `minion` = the scalar stats of `output.Minion` (minion DPS lives there;
     player DPS keys read 0 for a minion skill).
   - `Inflate` auto-detects zlib headers (PoB build codes are zlib-wrapped; upstream used raw deflate).

Test after changes: in `vendor/pob-mcp`, with `POB_MCP_INSTALL_DIR` set, run its tests (`pytest -q`).

## How to use it

1. **Load**: `load_build` with the user's export code, a pobb.in / poe.ninja / poe2db link, or
   a `.xml` file in the Builds folder. Ask the user for a fresh export (PoB: Import/Export Build -> Generate -> Copy) if
   their character changed since the file was saved.
2. **Read**: `get_stats` (pass `fields` to keep output small), `get_items`, `get_skills`,
   `get_tree_state`, `get_config`. Useful fields: `TotalDPS`, `CombinedDPS`, `FullDPS`, `CritChance`,
   `CritMultiplier`, `Speed`, `Life`, `EnergyShield`, `Evasion`, `FireResist`/`ColdResist`/
   `LightningResist`/`ChaosResist`, `Spirit`, `SpiritUnreserved`. For minion skills read the `minion` part
   of the result (`TotalDPS`, `CombinedDPS`, `Life`).
3. **Change, then re-read**: every mutating tool returns updated stats.
   - Gear: `equip_item_raw` with the in-game item text (Ctrl+C) and `slot` ("Weapon 1", "Weapon 2",
     "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt"). Strip the
     `{ Prefix Modifier ... }` header lines of Ctrl+Alt+C copies if parsing fails.
   - Tree: `alloc_node` / `dealloc_node` (paths are auto-filled), `search_tree`, `node_info`.
     For a fresh tree: `create_spec` then `select_class` (Huntress = 8; get ascendancy ids from
     `list_classes`).
   - Skills: `add_socket_group`, `add_gem` (PoB key or game metadata id), `remove_gem`,
     `set_main_skill` (the group whose DPS `get_stats` reports).
   - Config: `set_config` with a `var` from `list_config_options` (e.g. `enemyIsBoss` = "None" /
     "Pinnacle", `conditionEnemyShocked`, `useFrenzyCharges`).
4. **Compare**: `compare_builds`, or keep both numbers and present a table. Use the same config for both
   sides and say which enemy it assumes (the user's PoB config targets a Pinnacle boss).
5. **Save for the user**: `export_build` as XML and write it to the Builds folder under a new name
   (never overwrite their files), so they can open it in the PoB window.

### Guide builds from Maxroll

Maxroll has no PoB export for planners. Use the planner API instead:
`https://planners.maxroll.gg/profiles/poe2/<id>` -> JSON whose `data` string holds `profiles` (Campaign /
Maps / Endgame / Aspirational). Each profile has `passives.variants[].history` (node ids in allocation
order - feed them to `alloc_node`; cut the list to the user's point count for a same-level comparison),
`ascendancy`, `skills.steps[].skills[].gems[]` (game metadata ids, accepted by `add_gem`), and
`equipment` (item ids into the top-level `items`). Keep the user's own gear unless they ask for the
guide's.

### Direct bridge (fallback when the MCP tools are not loaded)

Same engine, no MCP client: start `<dashboard>\.venv\Scripts\python.exe
<dashboard>\vendor\pob-mcp\lua\pob_lua_host.py "<PoB dir>" <dashboard>\vendor\pob-mcp\lua\pob_bridge.lua`
with the working directory set to the PoB dir and `LUA_PATH="<PoB>/lua/?.lua;<PoB>/lua/?/init.lua;;"`,
`LUA_CPATH="<PoB>/?.dll;;"`, `POB_MCP_ZLIB_PATH="<PoB>/zlib1.dll"`. Send one JSON-RPC line per request
(`{"id":1,"method":"load_build_xml","params":{"xml":"..."}}`); method names match the bridge's
`methods.*` table in `pob_bridge.lua` (`load_build_code`, `get_stats`, `alloc_node`, `equip_item_raw`, ...).
Ignore non-JSON lines on stdout during start-up.

## Caveats to state in answers

- PoB numbers are for the configuration set in the build (enemy type, charges, conditions); say which.
- Minion builds: PoB's main DPS covers one minion skill. Read each minion group separately and check
  `SpiritUnreserved` - negative means not everything can be summoned at once.
- Multi-part skills: quote each stat set separately, and for burst parts (detonations, charge-consuming
  explosions) give the damage per hit (DPS / `Speed`) too - PoB's DPS assumes you can repeat them every
  attack, which charge or spear limits usually prevent.
- Lightning / crit builds: guide DPS assumes buffs (shock, marks, charges); show "base" and "buffed".
- PoB data can lag a game patch (new gems or reworked uniques); if an item or gem does not parse or
  resolve, say so instead of guessing.
