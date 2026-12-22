-- Mechanics Path of Building has the data for but does not calculate yet. Loaded by pob_bridge.lua after Path of
-- Building has started; changes only the engine in memory, never the Path of Building install or a build file.
--
--   * Herald of Chayula: "Deals 1 Chaos damage per Decay Consumed" becomes real base damage of the explosion, so
--     increased / more damage, crits, resistances and ignite are Path of Building's own.
--   * Chaos Incarnate (Benevolence): attack damage converted to chaos, chaos from attacks ignites, that ignite is chaos.
--   * Frostfire: more ignite magnitude per Freeze consumed.
--   * unmodelled: lists what else in a build Path of Building ignores.
--
-- If a Path of Building update adds one of these itself, its version is kept (see `added`).
local methods, json, getBuild, refreshBuild, ensureBuildLoaded = ...

local HERALD = "HeraldOfChayulaPlayer"
local DECAY_STAT = "skill_deal_X_chaos_damage_per_decay_consumed"
local FREEZE_STAT = "support_frostfire_ignite_effect_+%_final_per_freeze_consumption"
local added = { }
local state = { decay = 0, freezes = 0 }

local function mk(name, kind, value, source, ...)
	return modLib.createMod(name, kind, value, source, 0, 0, ...)
end

local herald = data.skills[HERALD]
local explosion = herald and herald.statSets[2]
if explosion and not explosion.statMap[DECAY_STAT] then
	local tag = { type = "Multiplier", var = "DecayConsumed" }
	explosion.statMap[DECAY_STAT] = {
		mk("ChaosMin", "BASE", nil, "Skill:" .. HERALD, tag),
		mk("ChaosMax", "BASE", nil, "Skill:" .. HERALD, tag),
	}
	added.heraldDecay = true
end

local frostfire = data.skills.SupportFrostfirePlayer
if frostfire and not frostfire.statSets[1].statMap[FREEZE_STAT] then
	frostfire.statSets[1].statMap[FREEZE_STAT] = {
		modLib.createMod("AilmentMagnitude", "MORE", nil, "Skill:SupportFrostfirePlayer", 0, KeywordFlag.Ignite,
			{ type = "Multiplier", var = "FreezeConsumed" }),
	}
	added.frostfire = true
end

local cachedIncarnate = modLib.parseModCache["Chaos Incarnate"]
if not (cachedIncarnate and cachedIncarnate[1] and cachedIncarnate[1][1]) then
	local attack = { type = "SkillType", skillType = SkillType.Attack }
	local list = {
		mk("ChaosCanIgnite", "FLAG", true, nil, attack),
		mk("IgniteToChaos", "FLAG", true, nil, attack),
		mk("SkillData", "LIST", { key = "IgniteToChaos", value = true }, nil, attack),
	}
	for _, t in ipairs({ "Physical", "Lightning", "Cold", "Fire" }) do
		list[#list + 1] = mk(t .. "DamageConvertToChaos", "BASE", 100, nil, attack)
	end
	modLib.parseModCache["Chaos Incarnate"] = { list }
	added.chaosIncarnate = true
end

local calcs = require("Modules.CalcBase")
local initEnv = calcs.initEnv
calcs.initEnv = function(...)
	local r = { initEnv(...) }
	local db = r[1] and r[1].modDB
	if db then
		for var, value in pairs({ DecayConsumed = state.decay, FreezeConsumed = state.freezes }) do
			if value > 0 and db:Sum("BASE", nil, "Multiplier:" .. var) == 0 then
				db:NewMod("Multiplier:" .. var, "BASE", value, "Extension")
			end
		end
	end
	return unpack(r, 1, 4)
end

local function num(v) return type(v) == "number" and v == v and math.abs(v) ~= math.huge and v or nil end

local function findSkill(id)
	for _, s in ipairs(getBuild().calcsTab.mainEnv.player.activeSkillList) do
		if s.activeEffect.grantedEffect.id == id then return s end
	end
end

local function skillInfo(s)
	return { level = s.activeEffect.level, name = s.activeEffect.grantedEffect.name }
end

-- Decay stacked with one weapon set, then exploded with another. Restores the build afterwards.
methods.herald_decay = function(params)
	ensureBuildLoaded()
	params = params or { }
	local build = getBuild()
	local hits = math.max(tonumber(params.hits) or 50, 1)
	local groups = build.skillsTab.socketGroupList
	local groupIndex, most = nil, 0
	for i, g in ipairs(groups) do
		local gem = g.gemList[1]
		if g.enabled and gem and gem.skillId == HERALD and #g.gemList > most then groupIndex, most = i, #g.gemList end
	end
	if not groupIndex then error("Herald of Chayula is not enabled in this build", 0) end
	local hitIndex
	for i, g in ipairs(groups) do
		local gem = g.gemList[1]
		local ge = gem and gem.gemData and gem.gemData.grantedEffect
		if g.enabled and ge then
			if params.hit_skill then
				if ge.name:lower() == tostring(params.hit_skill):lower() then hitIndex = i break end
			elseif ge.skillTypes[SkillType.Attack] and not ge.skillTypes[SkillType.Herald] and not g.source
				and (not hitIndex or ge.name == "Blade Vortex") then
				hitIndex = i
			end
		end
	end
	if params.hit_skill and not hitIndex then error("no enabled skill called " .. tostring(params.hit_skill), 0) end

	local itemSet, gem = build.itemsTab.activeItemSet, groups[groupIndex].gemList[1]
	local cfg = build.configTab.configSets[build.configTab.activeConfigSetId].input
	local swap = build.itemsTab.slots["Weapon 1 Swap"]
	local hasSwap = swap and swap.selItemId and swap.selItemId ~= 0
	local saved = { set = itemSet.weaponSet, main = build.mainSocketGroup, statSet = gem.statSet, cfg = { } }
	local conditions = { "conditionEnemyFrozen", "conditionEnemyAlwaysDecayed", "conditionEnemyIgnited" }
	for _, k in ipairs(conditions) do saved.cfg[k] = cfg[k] end

	local function run()
		-- 1. stacking
		itemSet.weaponSet = tonumber(params.stack_set) or 1
		build.mainSocketGroup = hitIndex or groupIndex
		refreshBuild()
		local env = build.calcsTab.mainEnv
		local h = findSkill(HERALD)
		if not h then error("Herald of Chayula is not active in the stacking weapon set", 0) end
		local s = env.player.mainSkill
		local inc = s.skillModList:Sum("INC", s.skillCfg, "DecayInflicted")
		local more = s.skillModList:More(s.skillCfg, "DecayInflicted")
		local lvl = h.activeEffect.level
		local row = herald.statSets[1].levels[lvl]
		local base = row and row[1]
		if not base then error("no Decay value for Herald level " .. tostring(lvl), 0) end
		local perHit = base * (1 + inc / 100) * more
		local out = {
			stacking = { weaponSet = itemSet.weaponSet, heraldLevel = lvl, baseDecayPerHit = base, increasedDecayPct = inc,
				moreDecay = more, decayPerHit = perHit, hitSkill = hitIndex and skillInfo(s).name or json.null,
				usesPerSecond = hitIndex and num(build.calcsTab.mainOutput.Speed) or json.null },
			hits = hits, decayConsumed = perHit * hits,
		}
		-- 2. explosion
		itemSet.weaponSet = tonumber(params.explode_set) or (hasSwap and 2 or 1)
		build.mainSocketGroup = groupIndex
		gem.statSet = { [HERALD] = 2 }
		cfg.conditionEnemyFrozen = params.frozen ~= false
		cfg.conditionEnemyAlwaysDecayed = true
		cfg.conditionEnemyIgnited = params.already_ignited and true or nil
		build.configTab:BuildModList()
		state.decay = perHit * hits
		state.freezes = params.frozen ~= false and (tonumber(params.freezes_consumed) or 1) or 0
		refreshBuild()
		local o = build.calcsTab.mainOutput
		local e = build.calcsTab.mainEnv.player.mainSkill
		local src = o.MainHand and o.MainHand.AverageDamage and o.MainHand or o
		local hit = num(o.AverageDamage) or num(src.AverageDamage) or 0
		local igniteDps = num(o.IgniteDPS) or num(src.IgniteDPS) or 0
		local duration = num(o.IgniteDuration) or num(src.IgniteDuration) or 0
		out.explosion = {
			weaponSet = itemSet.weaponSet, heraldLevel = e.activeEffect.level, averageHit = hit,
			critChance = num(o.CritChance) or num(src.CritChance) or 0, critMultiplier = num(o.CritMultiplier) or num(src.CritMultiplier) or 0,
			igniteChance = num(o.IgniteChance) or num(src.IgniteChance) or num(src.IgniteChanceOnHit) or 0,
			igniteDps = igniteDps, igniteDuration = duration, igniteTotal = igniteDps * duration,
			total = hit + igniteDps * duration,
		}
		return out
	end
	local ok, res = pcall(run)
	state.decay, state.freezes = 0, 0
	itemSet.weaponSet, build.mainSocketGroup, gem.statSet = saved.set, saved.main, saved.statSet
	for _, k in ipairs(conditions) do cfg[k] = saved.cfg[k] end
	build.configTab:BuildModList()
	refreshBuild()
	if not ok then error(res, 0) end
	return res
end

-- What Path of Building ignores in this build: item and passive lines it cannot read, skill stats it has no rule for.
methods.unmodelled = function()
	ensureBuildLoaded()
	local build = getBuild()
	local items, passives, skills = json.array({ }), json.array({ }), json.array({ })
	for _, slot in ipairs(build.itemsTab.orderedSlots) do
		local item = slot.selItemId and slot.selItemId ~= 0 and build.itemsTab.items[slot.selItemId]
		if item and (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) then
			for _, key in ipairs({ "enchantModLines", "runeModLines", "implicitModLines", "explicitModLines" }) do
				for _, ml in ipairs(item[key] or { }) do
					local list, extra = modLib.parseMod(ml.line or "")
					if ml.line and (not list or #list == 0 or extra) and not ml.line:find("^Bonded:") and not ml.line:find("^Grants Skill") then
						items[#items + 1] = { slot = slot.slotName, item = item.name, line = StripEscapes(ml.line) .. "" }
					end
				end
			end
		end
	end
	for _, node in pairs(build.spec.allocNodes) do
		for i, line in ipairs(node.sd or { }) do
			local m = node.mods and node.mods[i]
			if m and (m.extra or not m.list) and not line:find("^Grants Skill") then
				passives[#passives + 1] = { passive = node.dn, line = (StripEscapes(line)) }
			end
		end
	end
	local seen = { }
	for _, s in ipairs(build.calcsTab.mainEnv.player.activeSkillList) do
		for _, eff in ipairs(s.effectList or { s.activeEffect }) do
			local ge = eff.grantedEffect
			if ge and not seen[ge.id] then
				seen[ge.id] = true
				local missing, listed = json.array({ }), { }
				for _, set in ipairs(ge.statSets or { }) do
					local names = { }
					for _, st in ipairs(set.constantStats or { }) do names[#names + 1] = st[1] end
					for _, st in ipairs(set.stats or { }) do names[#names + 1] = st end
					for _, st in ipairs(names) do
						if not set.statMap[st] and not listed[st] then listed[st] = true missing[#missing + 1] = st end
					end
				end
				if #missing > 0 then skills[#skills + 1] = { skill = ge.name, stats = missing } end
			end
		end
	end
	return { items = items, passives = passives, skills = skills, addedHere = added }
end
