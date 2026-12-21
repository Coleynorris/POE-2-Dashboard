"""Run a Lua script with Path of Building's own lua51.dll.

PoB (PoE2) 0.26+ ships a customised LuaJIT that understands syntax stock LuaJIT
does not (`x += 1`, `continue`, `a?.b`, `|x| -> expr` lambdas). This host loads
that DLL with ctypes and runs a script in it, like `luajit script.lua args...`.

Usage: python pob_lua_host.py <pob-install-dir> <script.lua> [args...]
The working directory must be the PoB install (Launch.lua resolves paths from it).
"""
import ctypes
import os
import sys


def main() -> int:
    pob_dir, script, *rest = sys.argv[1:]
    os.add_dll_directory(pob_dir)
    lua = ctypes.CDLL(os.path.join(pob_dir, "lua51.dll"))
    lua.luaL_newstate.restype = ctypes.c_void_p
    L = ctypes.c_void_p(lua.luaL_newstate())
    lua.luaL_openlibs.argtypes = [ctypes.c_void_p]
    lua.luaL_openlibs(L)

    lua.lua_createtable.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lua.lua_pushstring.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lua.lua_rawseti.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lua.lua_setfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
    lua.luaL_loadfile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lua.lua_pcall.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lua.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    lua.lua_tolstring.restype = ctypes.c_char_p

    LUA_GLOBALSINDEX = -10002
    enc = sys.getfilesystemencoding()
    lua.lua_createtable(L, len(rest) + 1, 1)
    lua.lua_pushstring(L, script.encode(enc))
    lua.lua_rawseti(L, -2, 0)
    for i, a in enumerate(rest, start=1):
        lua.lua_pushstring(L, a.encode(enc))
        lua.lua_rawseti(L, -2, i)
    lua.lua_setfield(L, LUA_GLOBALSINDEX, b"arg")

    if lua.luaL_loadfile(L, script.encode(enc)) != 0 or lua.lua_pcall(L, 0, 0, 0) != 0:
        msg = lua.lua_tolstring(L, -1, None)
        sys.stderr.write("lua error: %s\n" % (msg.decode(enc, "replace") if msg else "?"))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
