# Changes to pob-mcp

[pob-mcp](https://github.com/juddisjudd/pob-mcp) by Judd (MIT license, see LICENSE.md) drives Path of Building's
real calculation engine. `setup.ps1` downloads it at commit `338354156edd2072fc804c28271557eab18d2e3f` into
`vendor/pob-mcp` and copies these files over it:

- `lua/pob_lua_host.py` (new): runs the bridge inside Path of Building's own `lua51.dll`. Path of Building (PoE2)
  0.26+ uses its own LuaJIT dialect (`+=`, `continue`, `?.`, lambdas) that a stock LuaJIT cannot read.
- `src/pob_mcp/bridge.py`: starts the bridge through that host when the install has `lua51.dll`
  (set `POB_MCP_USE_POB_LUA=0` to use a separate LuaJIT instead).
- `lua/pob_bridge.lua`: build codes use a zlib-wrapped stream (what Path of Building's import box expects, and
  reads both kinds), minion damage is returned (`minion` in get_stats), the 0.26 class constructors
  (`new("PassiveSpec"):PassiveSpec(...)`, `new("Item"):Item(...)`), a `set_stat_set` method for skills with several
  stat sets, `add_gem` switches the gem on (`enableGlobal1/2`, `count`; otherwise heralds, auras and marks do
  nothing) and finds gems by game metadata id (as Maxroll and poe2db write them).
- `lua/pob_extensions.lua` (new): adds mechanics Path of Building has the data for but does not calculate, in memory
  only: Herald of Chayula's chaos damage per Decay consumed, Chaos Incarnate and Frostfire's bonus per Freeze consumed.
  Rules that Path of Building gains itself later are left alone.
- `src/pob_mcp/tools_inspect.py`: the `herald_decay` and `unmodelled_mechanics` tools that use it.
- `src/pob_mcp/server.py`: a separate LuaJIT is only required when Path of Building has no `lua51.dll`.
