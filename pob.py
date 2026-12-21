"""Path of Building link for the dashboard.

Runs the same Lua bridge that pob-mcp uses (PoB's real calculation engine), in
its own process. The bridge file is copied from the pob-mcp install at start
and gets three small read-only helper methods injected, so pob-mcp itself is
never modified.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import settings

ROOT = Path(__file__).parent
RUNTIME = ROOT / "runtime"

INJECT = r'''
-- ---- poe2-dashboard helpers (injected copy; read-only) ----
methods.dash_active_skills = function()
	ensureBuildLoaded()
	local out = { }
	for _, s in ipairs(build.calcsTab.mainEnv.player.activeSkillList) do
		local ae = s.activeEffect
		table.insert(out, {
			name = ae.grantedEffect and ae.grantedEffect.name or "?",
			level = ae.level or 0,
			gemLevel = ae.srcInstance and ae.srcInstance.level or 0,
		})
	end
	return { skills = out }
end
methods.dash_decay = function()
	ensureBuildLoaded()
	local s = build.calcsTab.mainEnv.player.mainSkill
	return {
		name = s.activeEffect.grantedEffect.name,
		level = s.activeEffect.level,
		decayInc = s.skillModList:Sum("INC", s.skillCfg, "DecayInflicted"),
		decayMore = s.skillModList:More(s.skillCfg, "DecayInflicted"),
	}
end
methods.dash_minion_types = function()
	ensureBuildLoaded()
	local o = build.calcsTab.mainOutput.Minion
	local out = { }
	if type(o) == "table" and type(o.MainHand) == "table" then
		for _, t in ipairs({ "Physical", "Fire", "Cold", "Lightning", "Chaos" }) do
			out[t] = (o.MainHand[t .. "HitAverage"] or 0) + 0
		end
	end
	return out
end
methods.dash_enemy_defaults = function()
	ensureBuildLoaded()
	local ct = build.configTab
	local cs = ct.configSets[ct.activeConfigSetId]
	local out = { }
	for _, t in ipairs({ "Fire", "Cold", "Lightning", "Chaos" }) do
		local v = "enemy" .. t .. "Resist"
		local val = cs.input[v]
		if val == nil and cs.placeholder then val = cs.placeholder[v] end
		out[t] = tonumber(val) or 0
	end
	out.boss = tostring(cs.input.enemyIsBoss or "")
	return out
end
methods.dash_config = function()
	ensureBuildLoaded()
	local ct = build.configTab
	local cs = ct.configSets[ct.activeConfigSetId]
	local varList = LoadModule("Modules/ConfigOptions")
	local out = json.array({ })
	local section = ""
	for _, v in ipairs(varList) do
		if v.section then
			section = v.section
		elseif v.var and ct.varControls and ct.varControls[v.var] then
			local c = ct.varControls[v.var]
			local ok, shown = pcall(function() return c:IsShown() end)
			if ok and shown then
				local e = { var = v.var, label = StripEscapes(v.label or v.var), type = v.type, section = section }
				local cur = cs.input[v.var]
				if type(cur) == "boolean" or type(cur) == "number" or type(cur) == "string" then e.value = cur end
				local ph = cs.placeholder and cs.placeholder[v.var]
				if type(ph) == "number" or type(ph) == "string" then e.placeholder = ph end
				if type(v.tooltip) == "string" then e.tooltip = StripEscapes(v.tooltip) end
				if v.defaultState ~= nil then e.defaultState = v.defaultState end
				if v.defaultIndex ~= nil then e.defaultIndex = v.defaultIndex end
				if v.list then
					local l = json.array({ })
					for _, it in ipairs(v.list) do l[#l + 1] = { val = it.val, label = StripEscapes(tostring(it.label)) } end
					e.list = l
				end
				out[#out + 1] = e
			end
		end
	end
	return { options = out }
end
methods.dash_set_configs = function(params)
	ensureBuildLoaded()
	local ct = build.configTab
	local input = ct.configSets[ct.activeConfigSetId].input
	for var, value in pairs(params.values or { }) do
		if value == json.null then input[var] = nil else input[var] = value end
	end
	for _, var in ipairs(params.clear or { }) do input[var] = nil end
	ct:BuildModList()
	refreshBuild()
	return { ok = true }
end
methods.dash_buildtext = function()
	ensureBuildLoaded()
	local out = json.array({ })
	local function add(src, line)
		if type(line) == "string" and line ~= "" then out[#out + 1] = { src, (StripEscapes(line)) } end
	end
	for _, slot in ipairs(build.itemsTab.orderedSlots or { }) do
		local item = slot.selItemId and slot.selItemId ~= 0 and build.itemsTab.items[slot.selItemId]
		if item and (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) then
			local src = (item.title or item.name or "item") .. " (" .. (slot.slotName or "?") .. ")"
			for _, key in ipairs({ "enchantModLines", "runeModLines", "implicitModLines", "explicitModLines" }) do
				for _, ml in ipairs(item[key] or { }) do add(src, ml.line) end
			end
		end
	end
	for _, node in pairs(build.spec.allocNodes or { }) do
		for _, line in ipairs(node.sd or { }) do add("passive: " .. (node.dn or "?"), line) end
	end
	for _, group in ipairs(build.skillsTab.socketGroupList or { }) do
		if group.enabled then
			for _, gem in ipairs(group.gemList or { }) do
				if gem.enabled and gem.nameSpec and gem.nameSpec ~= "" then add("gem", gem.nameSpec) end
			end
		end
	end
	return { lines = out }
end
methods.dash_tree = function()
	ensureBuildLoaded()
	local out = { notables = json.array({ }), keystones = json.array({ }), ascendancy = json.array({ }), points = 0, ascPoints = 0 }
	for _, node in pairs(build.spec.allocNodes or { }) do
		local name = node.dn or node.name
		if node.type ~= "ClassStart" and node.type ~= "AscendClassStart" then
			if node.ascendancyName then
				out.ascPoints = out.ascPoints + 1
				if name and (node.type == "Notable" or node.type == "Keystone") then table.insert(out.ascendancy, name) end
			else
				out.points = out.points + 1
				if name and node.type == "Notable" then table.insert(out.notables, name)
				elseif name and node.type == "Keystone" then table.insert(out.keystones, name) end
			end
		end
	end
	table.sort(out.notables) table.sort(out.keystones) table.sort(out.ascendancy)
	return out
end
methods.dash_treegraph = function()
	ensureBuildLoaded()
	local tree = build.spec.tree
	local nodes = json.array({ })
	for id, node in pairs(tree.nodes) do
		if node.x and node.y and node.type ~= "OnlyImage" and type(id) == "number" then
			local e = { id = id, x = math.floor(node.x + 0.5), y = math.floor(node.y + 0.5), t = node.type, n = node.dn, ic = node.icon,
				a = node.ascendancyName, g = node.g, o = node.o, ang = node.angle }
			local sd = json.array({ })
			for _, line in ipairs(node.sd or { }) do sd[#sd + 1] = line end
			e.s = sd
			if node.nodeOverlay then e.ov = { node.nodeOverlay.alloc, node.nodeOverlay.unalloc } end
			if node.targetSize then
				e.w = node.targetSize.width
				e.ow = node.targetSize.overlay and node.targetSize.overlay.width
			end
			if node.variantRequirement then e.vr = true end
			if node.containJewelSocket then e.js = true end
			local c = json.array({ })
			for _, con in pairs(node.connections or { }) do
				local other = tree.nodes[con.id]
				if other and other.x and other.type ~= "OnlyImage" and con.id ~= id and node.ascendancyName == other.ascendancyName
					and not node.classesStart and not other.classesStart then
					c[#c + 1] = { con.id, con.orbit or 0 }
				end
			end
			e.c = c
			nodes[#nodes + 1] = e
		end
	end
	local radii = json.array({ })
	for i, r in ipairs(tree.orbitRadii) do radii[i] = r end
	local classes = { }
	for _, class in pairs(tree.classes) do
		if type(class) == "table" and class.name then
			local asc = { }
			for _, a in pairs(class.classes or class.ascendancies or { }) do
				if type(a) == "table" and (a.id or a.name) then asc[a.id or a.name] = { bg = a.background, name = a.name } end
			end
			classes[class.name] = { bg = class.background, asc = asc }
		end
	end
	local sprites = { }
	for file, info in pairs(tree.spriteCoords or { }) do
		if file ~= "mastery-effect-active.webp" and file ~= "group-background.webp" then
			local f = { }
			for name, c in pairs(info) do f[name] = { c.x, c.y, c.w, c.h } end
			sprites[file] = f
		end
	end
	return { version = tree.treeVersion, nodes = nodes, orbitRadii = radii, classes = classes, sprites = sprites, overlays = tree.nodeOverlay }
end
methods.dash_treestate = function()
	ensureBuildLoaded()
	local spec = build.spec
	local alloc, hidden = { }, json.array({ })
	for id, node in pairs(spec.nodes) do
		if node.variantRequirement and not spec:IsNodeVariantVisible(node) then
			hidden[#hidden + 1] = id
		elseif node.alloc and type(id) == "number" then
			local sd = json.array({ })
			for _, line in ipairs(node.sd or { }) do sd[#sd + 1] = line end
			alloc[tostring(id)] = { n = node.dn, s = sd, m = node.allocMode or 0, ic = node.icon }
		end
	end
	local jewels = { }
	for id, node in pairs(spec.nodes) do
		if node.alloc and (node.type == "Socket" or node.containJewelSocket) then
			local ok, socket, jewel = pcall(function() return build.itemsTab:GetSocketAndJewelForNodeID(id) end)
			if ok and jewel then jewels[tostring(id)] = { name = jewel.title or jewel.name, base = jewel.baseName, rarity = jewel.rarity } end
		end
	end
	return { version = spec.tree.treeVersion, alloc = alloc, hidden = hidden, jewels = jewels, class = spec.curClassName,
		ascendancy = spec.curAscendClassBaseName, ascendancyName = spec.curAscendClassName,
		secondary = spec.curSecondaryAscendClass and spec.curSecondaryAscendClass.id or nil }
end
-- Possible range of one item line, for the trade panel's sliders.
-- A line written with a range, "(60-100)% increased Physical Damage" (uniques), gives its own range.
-- Other lines are looked up in the item's mod pool: every tier of that line the base can roll at its item level.
-- A value is the mean of the line's numbers, as on the trade site ("Adds 5 to 10" counts as 7.5).
local function dashSplit(line)
	local los, his = { }, { }
	local tpl = line:gsub("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)", function(a, b)
		los[#los + 1] = tonumber(a) or 0; his[#his + 1] = tonumber(b) or 0; return "#"
	end)
	tpl = tpl:gsub("%-?%d+%.?%d*", function(n)
		local v = tonumber(n)
		if v then los[#los + 1] = v; his[#his + 1] = v; return "#" end
	end)
	tpl = tpl:gsub("%+#", "#"):gsub("^%s+", ""):gsub("%s+$", ""):lower()
	if #los == 0 then return tpl end
	local lo, hi = 0, 0
	for i = 1, #los do lo = lo + los[i]; hi = hi + his[i] end
	lo, hi = lo / #los, hi / #los
	if lo > hi then lo, hi = hi, lo end
	return tpl, lo, hi, #los
end
local dashPools = setmetatable({ }, { __mode = "k" })
local function dashPool(tbl)
	-- template -> list of { lo, hi, level, mod } for one mod table, built once
	if not tbl then return { } end
	if dashPools[tbl] then return dashPools[tbl] end
	local pool = { }
	for _, mod in pairs(tbl) do
		if type(mod) == "table" and mod.weightKey then
			for _, t in ipairs(mod) do
				if type(t) == "string" then
					local tpl, lo, hi = dashSplit(t)
					if lo then
						pool[tpl] = pool[tpl] or { }
						table.insert(pool[tpl], { lo = lo, hi = hi, level = mod.level or 1, mod = mod })
					end
				end
			end
		end
	end
	dashPools[tbl] = pool
	return pool
end
local dashUniques
local function dashUnique(name)
	-- template -> { lo, hi } for one unique's current version, from Path of Building's unique list
	if not dashUniques then
		dashUniques = { }
		for _, list in pairs(data.uniques or { }) do
			if type(list) == "table" then
				for _, raw in ipairs(list) do
					if type(raw) == "string" then
						local first = raw:match("^%s*([^\r\n]+)")
						if first then dashUniques[first:gsub("%s+$", "")] = raw end
					end
				end
			end
		end
	end
	local raw = dashUniques[name]
	if type(raw) ~= "string" then return raw end
	local current = 0
	for _ in raw:gmatch("[\r\n]Variant:") do current = current + 1 end
	local map = { }
	for line in raw:gmatch("[^\r\n]+") do
		local tags = line:match("^{([^}]*)}")
		local ok = true
		if tags and current > 0 then
			local vlist = tags:match("variant:([%d,]+)")
			if vlist then
				ok = false
				for v in vlist:gmatch("%d+") do if tonumber(v) == current then ok = true end end
			end
		end
		if ok then
			local tpl, lo, hi = dashSplit((line:gsub("{[^}]*}", "")))
			if lo then map[tpl] = { lo = lo, hi = hi } end
		end
	end
	dashUniques[name] = map
	return map
end
local function dashRange(item, ml, kind)
	local tpl, lo, hi, n = dashSplit(ml.line or "")
	if not lo then return nil end
	if ml.line:find("%(%-?[%d%.]+%-%-?[%d%.]+%)") then
		return { lo = lo, hi = hi, src = "roll" }
	end
	if kind == "rune" or kind == "enchant" then return nil end
	if tostring(item.rarity) == "UNIQUE" and item.title and item.title ~= "Planner Item" then
		-- a unique rolls its own ranges, never the base's tiers; unknown to Path of Building = no range
		local map = dashUnique(item.title)
		local r = map and map[tpl]
		return r and { lo = r.lo, hi = r.hi, src = "roll" } or nil
	end
	if kind ~= "explicit" or not item.base then return nil end
	local ilvl = tonumber(item.itemLevel)
	if ilvl and ilvl <= 0 then ilvl = nil end
	local function look(tbl, needWeight)
		local list = dashPool(tbl)[tpl]
		if not list then return nil end
		local r
		for _, e in ipairs(list) do
			local okLevel = not ilvl or e.level <= ilvl
			local okWeight = true
			if needWeight then
				local s, w = pcall(item.GetModSpawnWeight, item, e.mod)
				okWeight = s and (w or 0) > 0
			end
			if okLevel and okWeight then
				r = r or { lo = e.lo, hi = e.hi, top = e.level }
				if e.lo < r.lo then r.lo = e.lo end
				if e.hi > r.hi then r.hi = e.hi; r.top = e.level end
			end
		end
		return r
	end
	local r = (ml.desecrated and look(data.itemMods.Desecrated, true))
		or look(item.affixes, true)
		or look(data.itemMods.Desecrated, true)
		or look(item.affixes, false)
	if not r then return nil end
	r.src = "tiers"; r.ilvl = ilvl
	return r
end
methods.dash_items = function()
	ensureBuildLoaded()
	local function num(v) v = tonumber(v); if v and v == v and v ~= math.huge and v ~= -math.huge then return v end return nil end
	local function lines(item, list, kind, out)
		for _, ml in ipairs(list or { }) do
			local ok = true
			if item.CheckModLineVariant then
				local s, r = pcall(item.CheckModLineVariant, item, ml)
				if s then ok = r end
			end
			if ok and ml.line and ml.line ~= "" then
				local text = ml.line
				local s, r = pcall(itemLib.applyRange, ml.line, ml.range or 1, ml.valueScalar, ml.corruptedRange)
				if s and type(r) == "string" then text = r end
				local okr, range = pcall(dashRange, item, ml, kind)
				out[#out + 1] = { text = text, kind = kind, crafted = ml.crafted and true or false,
					fractured = ml.fractured and true or false, desecrated = ml.desecrated and true or false,
					range = okr and range or nil }
			end
		end
	end
	local items = json.array({ })
	for _, slot in ipairs(build.itemsTab.orderedSlots) do
		local item = slot.selItemId and slot.selItemId ~= 0 and build.itemsTab.items[slot.selItemId]
		if item then
			local mods = json.array({ })
			lines(item, item.enchantModLines, "enchant", mods)
			lines(item, item.runeModLines, "rune", mods)
			lines(item, item.implicitModLines, "implicit", mods)
			lines(item, item.explicitModLines, "explicit", mods)
			local runes = json.array({ })
			for _, r in ipairs(item.runes or { }) do if type(r) == "string" and r ~= "None" then runes[#runes + 1] = r end end
			local e = {
				slot = slot.slotName, itemId = slot.selItemId, rarity = tostring(item.rarity or ""),
				title = item.title, baseName = item.baseName, name = item.name, type = item.type,
				subType = item.base and item.base.subType, quality = num(item.quality), itemLevel = num(item.itemLevel),
				reqLevel = item.requirements and num(item.requirements.level),
				reqStr = item.requirements and num(item.requirements.strMod or item.requirements.str),
				reqDex = item.requirements and num(item.requirements.dexMod or item.requirements.dex),
				reqInt = item.requirements and num(item.requirements.intMod or item.requirements.int),
				corrupted = item.corrupted and true or false, sockets = item.sockets and #item.sockets or 0,
				mods = mods, runes = runes,
			}
			local ad = item.armourData
			if ad then
				e.armour = num(ad.Armour); e.evasion = num(ad.Evasion); e.energyShield = num(ad.EnergyShield)
				e.spirit = num(ad.Spirit); e.blockChance = num(ad.BlockChance)
			end
			if not e.spirit then e.spirit = num(item.spiritValue) end
			local wd = item.weaponData and item.weaponData[1]
			if wd then
				e.weapon = { physMin = num(wd.PhysicalMin), physMax = num(wd.PhysicalMax), fireMin = num(wd.FireMin), fireMax = num(wd.FireMax),
					coldMin = num(wd.ColdMin), coldMax = num(wd.ColdMax), lightningMin = num(wd.LightningMin), lightningMax = num(wd.LightningMax),
					chaosMin = num(wd.ChaosMin), chaosMax = num(wd.ChaosMax), aps = num(wd.AttackRate), crit = num(wd.CritChance),
					dps = num(wd.TotalDPS), physDps = num(wd.PhysicalDPS), eleDps = num(wd.ElementalDPS) }
			end
			items[#items + 1] = e
		end
	end
	return { items = items }
end
-- Weapon set shown as active (the I / II buttons above the gear in Path of Building).
-- A skill is calculated with the active set when it may be used in it, otherwise with its own set.
methods.dash_weaponset = function(params)
	ensureBuildLoaded()
	local it = build.itemsTab
	local want = params and tonumber(params.set)
	if want and want >= 1 and want <= it:GetWeaponSetCount() and it.activeItemSet.weaponSet ~= want then
		it.activeItemSet.weaponSet = want
		refreshBuild()
	end
	return { active = it.activeItemSet.weaponSet or 1, count = it:GetWeaponSetCount() }
end
-- Skill (gem) sets of the build, in the order Path of Building lists them; `id` selects one.
-- Independent of the passive tree and of the gear set.
methods.dash_skillset = function(params)
	ensureBuildLoaded()
	local st = build.skillsTab
	local want = params and tonumber(params.id)
	if want and st.skillSets[want] and st.activeSkillSetId ~= want then
		st:SetActiveSkillSet(want)
		refreshBuild()
	end
	local sets = {}
	for _, id in ipairs(st.skillSetOrderList) do
		local set = st.skillSets[id]
		if set then
			sets[#sets + 1] = { id = id, title = set.title or "Default", active = (id == st.activeSkillSetId) }
		end
	end
	return { skillSets = sets, activeSkillSet = st.activeSkillSetId }
end
'''


class PobError(RuntimeError):
    pass


def _prepare_runtime() -> tuple[Path, Path]:
    src = Path(settings.get("pob_mcp_dir")) / "lua"
    bridge_src = src / "pob_bridge.lua"
    if not bridge_src.is_file():
        raise PobError(f"pob-mcp bridge not found at {bridge_src}")
    RUNTIME.mkdir(exist_ok=True)
    for name in ("json.lua", "pob_lua_host.py"):
        shutil.copyfile(src / name, RUNTIME / name)
    text = bridge_src.read_text(encoding="utf-8")
    marker = "local methods = { }"
    if marker not in text:
        raise PobError("pob-mcp bridge layout changed: cannot find the methods table")
    text = text.replace(marker, marker + "\n" + INJECT, 1)
    out = RUNTIME / "pob_bridge_dash.lua"
    out.write_text(text, encoding="utf-8")
    return RUNTIME / "pob_lua_host.py", out


class Pob:
    """One PoB engine process. All calls are serialized with a lock."""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.proc: subprocess.Popen | None = None
        self.i = 0
        self.loaded: tuple[str, float] | None = None  # (path, mtime)

    def _start(self) -> None:
        host, bridge = _prepare_runtime()
        pob = settings.get("pob_dir")
        if not Path(pob, "lua51.dll").is_file():
            raise PobError(f"Path of Building (PoE2) not found at {pob}")
        rt = pob.replace("\\", "/")
        env = {k: v for k, v in os.environ.items()}
        env["LUA_PATH"] = f"{rt}/lua/?.lua;{rt}/lua/?/init.lua;;"
        env["LUA_CPATH"] = f"{rt}/?.dll;;"
        env["POB_MCP_ZLIB_PATH"] = f"{rt}/zlib1.dll"
        py = settings.python_exe()
        self.proc = subprocess.Popen(
            [py, str(host), pob, str(bridge)], cwd=pob,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=env, text=True, encoding="utf-8", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.loaded = None

    def call(self, method: str, **params):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            self.i += 1
            try:
                self.proc.stdin.write(json.dumps({"id": self.i, "method": method, "params": params}) + "\n")
                self.proc.stdin.flush()
            except OSError as e:
                self.proc = None
                raise PobError(f"PoB engine stopped: {e}")
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    self.proc = None
                    raise PobError("PoB engine stopped unexpectedly")
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("id") == self.i:
                    if "error" in r:
                        raise PobError(str(r["error"]))
                    return r["result"]

    def load_file(self, path: str, force: bool = False) -> None:
        with self.lock:
            p = Path(path)
            if not p.is_file():
                raise PobError(f"build file not found: {path}")
            key = (str(p), p.stat().st_mtime)
            if force or self.loaded != key or self.proc is None or self.proc.poll() is not None:
                self.call("load_build_xml", xml=p.read_text(encoding="utf-8"), name=p.stem)
                self.loaded = key

    def stop(self) -> None:
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
            self.proc = None


POB = Pob()
