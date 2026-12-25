"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => n == null ? "-" : Math.round(n).toLocaleString("en-US");
const state = { profiles: [], profile: localStorage.getItem("profile") || "", tab: "overview", loaded: {}, rates: null,
  filter: { trials: "all", waystones: "all" }, search: { trials: "", waystones: "" }, spec: null, itemset: null, priceTimer: null };

async function api(path, opts) {
  const r = await fetch(path, opts);
  const j = await r.json().catch(() => ({ error: "Bad response from the dashboard server." }));
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const prof = () => state.profiles.find(p => p.id === state.profile);
const ago = t => { if (!t) return "never"; const m = (Date.now() / 1000 - t) / 60;
  return m < 1 ? "just now" : m < 60 ? `${Math.round(m)} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`; };
function money(ex) {
  if (ex == null) return "-";
  const d = state.rates && state.rates.divine_ex;
  if (d && ex >= d) return `${(ex / d).toFixed(ex / d < 10 ? 1 : 0)} Div`;
  return `${ex < 10 ? ex.toFixed(1) : Math.round(ex)} Ex`;
}
function loading(el, text) { el.innerHTML = `<div class="loading" role="status"><span class="spin">${esc(text)}</span><div class="sk"></div><div class="sk"></div><div class="sk short"></div></div>`; }
function failed(el, e) { el.innerHTML = `<div class="card err" role="alert">${esc(e.message)}</div>`; }
/** Title row of a page. `sub` and `acts` are HTML. */
const pageHead = (title, sub, acts) => `<header class="pghead"><h1>${esc(title)}</h1>${acts ? `<div class="acts">${acts}</div>` : ""}${sub ? `<div class="pgsub">${sub}</div>` : ""}</header>`;
/** Placeholder in the shape of the build screen while Path of Building calculates. */
function buildSkeleton(el, text) {
  el.innerHTML = `<div class="loading" role="status"><span class="spin">${esc(text)}</span></div>
    <div class="bgrid" aria-hidden="true"><div class="bmain"><div class="sk tall"></div><div class="bcols"><div class="sk mid"></div><div class="sk mid"></div></div></div>
      <div class="bside"><div class="sk mid"></div><div class="sk low"></div></div></div>`;
}

// ------------------------------------------------------------------- icons --
const ICONS = {};
let iconTimer = null;
function ico(name, cls = "") {
  if (!name) return `<span class="ico ${cls}"></span>`;
  const initials = String(name).replace(/^Companion: /, "").split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();
  return `<span class="ico ${cls}" data-icon="${esc(name)}">${esc(initials)}</span>`;
}
async function hydrateIcons() {
  clearTimeout(iconTimer);
  const els = $$("[data-icon]:not(.done)");
  if (!els.length) return;
  const need = [...new Set(els.map(e => e.dataset.icon).filter(n => !(n in ICONS)))];
  let pending = 0;
  if (need.length) {
    try { const r = await post("/api/icons", { names: need }); Object.assign(ICONS, r.icons); pending = r.pending; } catch (e) { return; }
  }
  for (const el of els) {
    const n = el.dataset.icon;
    if (!(n in ICONS)) continue;
    el.classList.add("done");
    if (ICONS[n]) {
      const img = new Image();
      img.referrerPolicy = "no-referrer"; img.alt = "";
      img.onload = () => { el.textContent = ""; el.appendChild(img); el.classList.add("pic"); };
      img.src = ICONS[n];
    }
  }
  if (pending) iconTimer = setTimeout(hydrateIcons, 3500);
}

// ---------------------------------------------------------------- tooltips --
const TIPS = new Map();
let tipN = 0;
function tip(html, plain) { const k = "t" + (++tipN); TIPS.set(k, { html, plain }); return `data-tip="${k}"`; }
const textTip = s => tip(esc(s), true);
function placeTip(target) {
  const box = $("#tip"), r = target.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight, pad = 10;
  let x = r.right + pad, side = true;
  if (x + w > innerWidth - 6) x = r.left - w - pad;
  if (x < 6) { x = Math.max(6, Math.min(innerWidth - w - 6, r.left + r.width / 2 - w / 2)); side = false; }
  let y = side ? r.top + r.height / 2 - h / 2 : (r.bottom + pad + h > innerHeight ? r.top - h - pad : r.bottom + pad);
  y = Math.max(6, Math.min(innerHeight - h - 6, y));
  box.style.left = x + "px"; box.style.top = y + "px";
}
document.addEventListener("mouseover", e => {
  const t = e.target.closest && e.target.closest("[data-tip]");
  const box = $("#tip");
  if (!t) { box.style.display = "none"; return; }
  const d = TIPS.get(t.dataset.tip);
  if (!d) return;
  if (box.dataset.k !== t.dataset.tip) { box.innerHTML = d.html; box.dataset.k = t.dataset.tip; box.className = d.plain ? "txt" : ""; }
  box.style.display = "block";
  placeTip(t);
});
document.addEventListener("scroll", () => { $("#tip").style.display = "none"; }, true);

const rcls = r => "r-" + String(r || "normal").toLowerCase();
const r0 = n => Math.round(n);
function modLine(m) {
  const cls = ["m", m.kind || "explicit", m.crafted ? "crafted" : "", m.fractured ? "fractured" : "", m.desecrated ? "desecrated" : "",
    /^Bonded:/.test(m.text) ? "bonded" : ""].join(" ");
  return `<div class="${cls}">${esc(m.text)}</div>`;
}
/** Item card in the game's style. `g` is Path of Building's own reading of the item. */
function itemCard(g) {
  const title = g.title || g.name || "", base = g.title ? (g.baseName || "") : "";
  const p = [], w = g.weapon;
  if (g.type) p.push(`<div>${esc(g.type)}</div>`);
  if (g.quality) p.push(`<div>Quality: <b class="aug">+${g.quality}%</b></div>`);
  if (w) {
    if (w.physMax) p.push(`<div>Physical Damage: <b class="aug">${r0(w.physMin)}-${r0(w.physMax)}</b></div>`);
    const el = ["fire", "cold", "lightning"].filter(t => w[t + "Max"]).map(t => `<span class="${t}">${r0(w[t + "Min"])}-${r0(w[t + "Max"])}</span>`);
    if (el.length) p.push(`<div>Elemental Damage: ${el.join(", ")}</div>`);
    if (w.chaosMax) p.push(`<div>Chaos Damage: <span class="chaos">${r0(w.chaosMin)}-${r0(w.chaosMax)}</span></div>`);
    if (w.crit) p.push(`<div>Critical Hit Chance: <b>${w.crit.toFixed(2)}%</b></div>`);
    if (w.aps) p.push(`<div>Attacks per Second: <b>${w.aps.toFixed(2)}</b></div>`);
  }
  for (const [k, l] of [["armour", "Armour"], ["evasion", "Evasion Rating"], ["energyShield", "Energy Shield"], ["blockChance", "Block Chance"], ["spirit", "Spirit"]])
    if (g[k]) p.push(`<div>${l}: <b class="aug">${r0(g[k])}${k === "blockChance" ? "%" : ""}</b></div>`);
  const req = [g.reqLevel ? `Level <b>${g.reqLevel}</b>` : "", g.reqStr ? `<b>${g.reqStr}</b> Str` : "", g.reqDex ? `<b>${g.reqDex}</b> Dex` : "", g.reqInt ? `<b>${g.reqInt}</b> Int` : ""].filter(Boolean);
  const groups = [];
  if (p.length) groups.push(`<div class="p">${p.join("")}</div>`);
  if (req.length || g.itemLevel) groups.push(`<div class="p">${req.length ? `<div>Requires: ${req.join(", ")}</div>` : ""}${g.itemLevel ? `<div>Item Level: <b>${g.itemLevel}</b></div>` : ""}</div>`);
  const mods = g.mods || [];
  const by = k => mods.filter(m => k.includes(m.kind)).map(modLine).join("");
  for (const k of [["enchant", "rune"], ["implicit"], ["explicit"]]) { const h = by(k); if (h) groups.push(h); }
  if (g.corrupted) groups.push(`<div class="corr">Corrupted</div>`);
  const ft = [g.slot ? esc(g.slot) : "", (g.runes || []).length ? `Socketed: <b>${esc(g.runes.join(", "))}</b>` : "", w && w.dps ? `DPS <b>${w.dps.toFixed(1)}</b>` : ""].filter(Boolean);
  return `<div class="item ${rcls(g.rarity)}"><div class="hd">${esc(title)}${base ? `<br>${esc(base)}` : ""}</div>
    <div class="bd">${groups.join('<div class="sepl"></div>')}</div>${ft.length ? `<div class="ft">${ft.map(x => `<span>${x}</span>`).join("")}</div>` : ""}</div>`;
}
/** Simpler card for the Prices tab, from the build file's text. */
function fileCard(t, slot) {
  return itemCard({ title: t.base ? t.title : "", name: t.title, baseName: t.base, rarity: t.rarity, slot,
    mods: (t.mods || []).map(x => ({ text: x, kind: "explicit" })), runes: t.runes || [] });
}

// ---------------------------------------------------------------- overview --
const AREAS = { "Weapon 1": "w1", "Weapon 2": "w2", "Helmet": "helm", "Body Armour": "body", "Gloves": "glv", "Boots": "boot", "Amulet": "amu", "Ring 1": "rg1", "Ring 2": "rg2", "Belt": "belt" };
const TYPE_COL = { Physical: "var(--phys)", Chaos: "var(--chaos)", Cold: "var(--cold)", Fire: "var(--fire)", Lightning: "var(--lightning)" };
const TRADE_ITEMS = new Map();   // key -> item, for the scale buttons
let tradeN = 0;
const SCALE_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="M7 21h10"/><path d="M12 3v18"/><path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/></svg>';
function slotTile(g, label, area) {
  const st = area ? ` style="grid-area:${area}"` : "";
  if (!g) return `<div class="slot empty"${st}><span class="lbl">${esc(label)}</span></div>`;
  const icon = g.rarity === "UNIQUE" && g.title !== "Planner Item" ? g.title : (g.baseName || g.title || g.name);
  const k = "i" + (++tradeN); TRADE_ITEMS.set(k, g);
  const nm = g.rarity === "UNIQUE" || g.rarity === "RARE" ? `${g.title}, ${g.baseName}` : (g.baseName || g.title || g.slot);
  return `<div class="slot has ${rcls(g.rarity)}"${st} ${tip(itemCard(g))}><span class="lbl" data-icon="${esc(icon)}">${esc(label)}</span>
    ${(g.runes || []).length ? `<span class="pip">${g.runes.map(() => "<i></i>").join("")}</span>` : ""}
    ${(g.mods || []).length ? `<button type="button" class="tradeBtn" data-trade="${k}" aria-label="Find on trade: ${esc(nm)}" title="Find on trade">${SCALE_SVG}</button>` : ""}</div>`;
}
function gearPanel(gear, ws) {
  const by = Object.fromEntries(gear.map(g => [g.slot, g]));
  // the figure holds the weapon set in use; the other set goes in the small row below
  const two = ws === 2, inHand = slot => two && /^Weapon [12]$/.test(slot) ? by[slot + " Swap"] : by[slot];
  const doll = Object.entries(AREAS).map(([slot, area]) => slotTile(inHand(slot), slot, area)).join("");
  const pick = re => gear.filter(g => re.test(g.slot));
  const row = list => list.map(g => slotTile(g, g.slot.replace(/^Jewel.*/, "Jewel"))).join("");
  const swaps = two ? pick(/^Weapon [12]$/) : pick(/Swap$/), belt = [...pick(/^Charm/), ...pick(/^Flask/)], jewels = pick(/^Jewel/);
  return `<div class="doll">${doll}</div>
    ${belt.length ? `<div class="minilbl">Charms and flasks</div><div class="minis">${row(belt)}</div>` : ""}
    ${swaps.length ? `<div class="minilbl">Weapon set ${two ? "I" : "II"} (not in use)</div><div class="minis">${row(swaps)}</div>` : ""}
    ${jewels.length ? `<div class="minilbl">Jewels</div><div class="minis">${row(jewels)}</div>` : ""}`;
}

const VIEW = {};   // per container: which build it shows and the tree / gear set picked there
async function renderBuild(el, pid, refresh) {
  const v = VIEW[el.id] && VIEW[el.id].pid === pid ? VIEW[el.id] : (VIEW[el.id] = { pid, spec: null, itemset: null, skillset: null, ws: null });
  // a saved view is there at once: keep the page on screen, and only say "calculating" when it takes longer
  const same = el.dataset.pid === pid && $(".bsum", el);
  const slow = setTimeout(() => buildSkeleton(el, "Calculating in Path of Building"), same ? 500 : 0);
  try {
    const q = new URLSearchParams({ profile: pid });
    if (v.spec) q.set("spec", v.spec);
    if (v.itemset) q.set("itemset", v.itemset);
    if (v.skillset) q.set("skillset", v.skillset);
    if (v.ws) q.set("ws", v.ws);
    if (refresh) q.set("refresh", "1");
    const o = await api("/api/overview?" + q);
    clearTimeout(slow);
    if (VIEW[el.id] !== v) return;
    el.dataset.pid = pid;
    const c = o.character, h = o.herald, s = o.stats;
    const sel = (cls, list, cur, key, label) => list.length > 1 ? `<label class="pick">${label}<select class="${cls}">${list.map(x =>
      `<option value="${x[key]}" ${x[key] == cur ? "selected" : ""}>${esc(x.title || "Default")}</option>`).join("")}</select></label>` : "";
    const cl = o.claude, job = o.dpsJob || {};
    const head = cl
      ? `<div class="big">${fmt(cl.dps)}</div><div class="sub">damage per second, worked out by Claude <span class="badge b-est">${esc(cl.confidence)} confidence</span>
         ${cl.low < cl.dps || cl.high > cl.dps ? `<br>likely between <b>${fmt(cl.low)}</b> and <b>${fmt(cl.high)}</b>` : ""}
         ${cl.opener ? `<br>opening burst: <b>${fmt(cl.opener.perCycle)}</b> damage in ${cl.opener.cycle.toFixed(1)} s` : ""}</div>`
      : h
      ? `<div class="big">${fmt(h.explosionPerHit)}</div><div class="sub">explosion damage added per hit <span class="badge b-est">estimate</span>
         ${h.estDps ? `<br>about <b>${fmt(h.estDps)}</b> per second at ${h.attacksPerSecond} ${esc(h.hitSkill)} hits per second` : ""}</div>`
      : `<div class="big">${fmt(o.totalDps)}</div><div class="sub">damage per second from Path of Building, ${o.included.length} skill${o.included.length === 1 ? "" : "s"} counted</div>`;
    const bf = o.buffs || {}, added = bf.fileHeadline && o.headline && Math.abs(o.headline - bf.fileHeadline) / bf.fileHeadline > 0.0005;
    // the "as the file was saved" figure is for the file's own weapon set, so it only shows next to that one
    const wsCur = (o.weaponSet || {}).active || 1; if (!v.ws) v.wsDefault = wsCur;
    const headJob = cl ? "" : `<div class="sub dpsNote">Not the final number: it leaves out how your skills work together.</div>`;
    const headBuff = added && wsCur === (v.wsDefault || wsCur) ? `<div class="sub bsub">with the buffs listed below &middot; <b>${fmt(bf.fileHeadline)}</b> as the file was saved (${pct(o.headline, bf.fileHeadline)})</div>` : "";

    const guides = (state.profiles.find(p => p.id === pid) || {}).guides || [];
    // a guide's version is a tree, a gear set and a skill set that belong together: one choice switches all three
    const sets = sel("specSel", o.specs.specs, o.specs.activeSpec, "index", "Tree") + sel("isetSel", o.itemSets.itemSets, o.itemSets.activeItemSet, "id", "Gear set")
      + sel("sksetSel", (o.skillSets || {}).skillSets || [], (o.skillSets || {}).activeSkillSet, "id", "Skill set");
    const vers = o.versions || [], cur = vers.findIndex(x => x.spec == o.specs.activeSpec && x.itemset == o.itemSets.activeItemSet && (x.skillset == (o.skillSets || {}).activeSkillSet || ((o.skillSets || {}).skillSets || []).length < 2));
    const pickers = vers.length ? `<label class="pick">Version<select class="verSel">${cur < 0 ? '<option value="" selected>Your own mix</option>' : ""}${vers.map((x, i) => `<option value="${i}" ${i === cur ? "selected" : ""}>${esc(x.title)}</option>`).join("")}</select></label>
      <details class="mixSets" ${cur < 0 || v.mix ? "open" : ""}><summary>Mix tree, gear and skills</summary><div class="row">${sets}</div></details>` : sets;
    const html = `<header class="card bsum"><div class="bsId"><h1>${esc(o.name)}</h1>
        <div class="sub"><b>${esc(c.ascendClassName || c.className)}</b> ${esc(c.className)} &middot; level <b>${c.level}</b> &middot; ${esc(o.file.split(/[\\/]/).pop())} &middot; saved ${ago(o.fileModified)}</div>
        ${guides.length ? `<div class="sub">Guide followed: ${guides.map(x => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a>`).join(" &middot; ")}</div>` : ""}</div>
      <div class="bsDmg">${head}${headJob}<div class="sub dpsJob" aria-live="polite"></div>${headBuff}</div>
      <div class="bsCtl row">${pickers}<button class="ovRefresh" ${textTip("Results are saved. Press this only to calculate this view again.")}>Recalculate</button>
        ${el.id === "overview" && (prof() || {}).character ? `<button class="cmpMine">Compare with my character</button>` : ""}</div></header>`;

    // right rail: equipment, item preview, defences
    const gear = o.gear || [];
    const wsNow = (o.weaponSet || {}).active || 1, hasSwap = gear.some(g => / Swap$/.test(g.slot));
    const wsCtl = hasSwap ? `<div class="wsRow"><span id="wsLbl-${el.id}">Weapon set in use</span><div class="seg" role="group" aria-labelledby="wsLbl-${el.id}">${[1, 2].map(n =>
      `<button data-ws="${n}" class="${wsNow === n ? "on" : ""}" aria-pressed="${wsNow === n}">Set ${"I".repeat(n)}</button>`).join("")}</div>
      <span class="small dim">${wsNow === 2 ? "Damage and stats on this page are with set II." : "Swap to see your damage with the other weapons."}</span></div>` : "";
    const eqCard = `<section class="card pEq"><h2>Equipment <span class="side">hover an item</span></h2>${wsCtl}${gear.length ? gearPanel(gear, wsNow) : '<div class="note">No items in this gear set.</div>'}</section>`;

    // main column, under the tree: skills, then the herald estimate, buffs and damage types
    const maxDps = Math.max(1, ...o.skills.map(r => r.dps || 0));
    const skillRow = r => {
      const on = h || cl ? true : o.included.includes(r.skill), isH = r.skill === "Herald of Chayula";
      return `<div class="skill ${on || isH ? "" : "off"}">
        ${h || cl ? "<span></span>" : `<input type="checkbox" class="grp" value="${esc(r.skill)}" ${on ? "checked" : ""} ${textTip("Count this skill in the total")}>`}
        ${ico(r.skill, "gem")}
        <div><div class="nm"><span class="nmt">${esc(r.skill)}</span>${r.isMinion ? '<span class="tag">minion</span>' : ""}</div>
          <div class="sups">${r.supports.map(x => `<span class="ico sup" data-icon="${esc(x)}" ${textTip(x)}>${esc(x[0])}</span>`).join("")}</div>
          ${r.dps ? `<div class="bar"><i style="width:${Math.max(2, 100 * r.dps / maxDps)}%"></i></div>` : ""}</div>
        <div class="dps">${isH && h ? "<small>not modelled by PoB</small>" : r.dps ? `${fmt(r.dps)}<small>per second</small>` : "<small>no damage</small>"}</div></div>`;
    };
    // skills that deal damage or count toward the total come first; the rest fold away
    const shown = o.skills.filter(r => r.dps || r.skill === "Herald of Chayula" || (!h && o.included.includes(r.skill)));
    const quietSkills = o.skills.filter(r => !shown.includes(r));
    const skills = shown.map(skillRow).join("") + (quietSkills.length
      ? `<details class="skq"><summary>${quietSkills.length} other skill${quietSkills.length === 1 ? "" : "s"} with no damage number (auras, buffs, utility)</summary>${quietSkills.map(skillRow).join("")}</details>` : "");
    const claudeCard = cl ? claudeDps(cl, o.dpsNotes) : "";
    let heraldCard = "";
    if (h) heraldCard = `<section class="card"><h2>Herald of Chayula <span class="badge b-est">estimate</span></h2>
      <table class="esttab"><tr><td>Herald level (with bonuses)</td><td>${h.heraldLevel}</td></tr>
      <tr><td>Base Decay per hit at that level</td><td>${h.baseDecayPerHit}</td></tr>
      <tr><td>Increased Decay inflicted</td><td>+${fmt(h.decayIncreasedPct)}%</td></tr>
      <tr><td>Decay per hit</td><td>${fmt(h.decayPerHit)}</td></tr>
      <tr><td>Explosion damage per point of Decay</td><td>${h.damagePerDecay}</td></tr>
      <tr><td>Explosion critical hits</td><td>${(h.critChance || 0).toFixed(1)}% &times; ${h.critMultiplier}</td></tr>
      ${h.nextLevelGainPct != null ? `<tr><td>Gain from +1 Herald level</td><td>+${h.nextLevelGainPct}% Decay</td></tr>` : ""}
      ${h.ignitePerHit ? `<tr><td>Ignite damage added per hit (over its duration)</td><td>${fmt(h.ignitePerHit)}</td></tr>` : ""}
      <tr class="total"><td>Explosion damage added per hit</td><td>${fmt(h.explosionPerHit)}</td></tr></table>
      <ul class="plain small dim">${h.caveats.map(x => `<li>${esc(x)}</li>`).join("")}</ul></section>`;
    else if (o.kind === "herald") heraldCard = `<div class="card note">Herald of Chayula is not active in this tree and gear set, so there is no Decay estimate.</div>`;
    const skillsCard = `<section class="card"><h2>Skills <span class="side">${h || cl ? "Path of Building's number for each skill on its own" : "tick the skills that count toward the total"}</span></h2>${skills || '<div class="note">No skills in this build file.</div>'}</section>`;
    const previewCard = `<section class="card"><h2>Item preview</h2>
      <p class="note">Copy an item in game (Ctrl+C) or from the trade site, paste it here, and see what it changes. Your build file is not modified.</p>
      <label class="fl">Item text<textarea class="pvText" rows="5" placeholder="Paste item text here"></textarea></label>
      <div class="row gap"><label class="pick">Slot<select class="pvSlot"><option value="">Automatic</option>${
        o.items.filter(i => !/Flask|Charm/.test(i.slot)).map(i => `<option>${esc(i.slot)}</option>`).join("")}</select></label>
      <button class="pvGo primary">Preview</button></div><div class="pvOut" aria-live="polite"></div></section>`;

    const pool = (k, label, col, bad) => s[k] == null ? "" : `<div class="stat"><div class="k"><i class="dot" style="background:${col}"></i>${label}</div><div class="v ${bad ? "err" : ""}">${fmt(s[k])}</div></div>`;
    const res = (k, label, col) => { if (s[k] == null) return ""; const low = k !== "ChaosResist" && s[k] < 75;
      return `<div class="stat ${low ? "low" : ""}" ${low ? textTip("Below the 75% cap") : ""}><div class="k">${label}</div><div class="v" style="color:${col}">${fmt(s[k])}%</div>${low ? '<div class="lowtag">under cap</div>' : ""}</div>`; };
    const kv = [["Evasion", "Evasion"], ["EvadeChance", "Evade chance", "%"], ["Armour", "Armour"], ["TotalEHP", "Effective health"],
      ["PhysicalMaximumHitTaken", "Max physical hit"], ["ChaosMaximumHitTaken", "Max chaos hit"]]
      .filter(([k]) => s[k] != null).map(([k, l, u]) => `<dt>${l}</dt><dd>${fmt(s[k])}${u || ""}</dd>`).join("");
    const defCard = `<section class="card"><h2>Defences</h2><div class="statgrid">${pool("Life", "Life", "var(--life)")}${pool("EnergyShield", "Energy shield", "var(--es)")}
      ${pool("Mana", "Mana", "var(--mana)")}${pool("SpiritUnreserved", "Spirit left", "var(--spirit)", s.SpiritUnreserved < 0)}</div>
      <div class="statgrid four">${res("FireResist", "Fire", "var(--fire)")}${res("ColdResist", "Cold", "var(--cold)")}${res("LightningResist", "Lightning", "var(--lightning)")}${res("ChaosResist", "Chaos", "var(--chaos)")}</div>
      <dl class="kv">${kv}</dl>
      ${s.SpiritUnreserved < 0 ? `<p class="note err">Path of Building shows more Spirit reserved than available in this file. If that is wrong in game, set the quest rewards in PoB's Configuration tab and save.</p>` : ""}</section>`;
    const types = Object.entries(o.damageTypes || {}).sort((a, b) => b[1] - a[1]);
    const typesCard = types.length ? `<section class="card"><h2>Damage types</h2><div class="stack">${types.map(([k, v]) => `<i style="width:${v}%;background:${TYPE_COL[k] || "#888"}"></i>`).join("")}</div>
      <div class="legend">${types.map(([k, v]) => `<span><i style="background:${TYPE_COL[k] || "#888"}"></i>${esc(k)} <b>${v}%</b></span>`).join("")}</div></section>` : "";

    const tr = o.tree || {};
    const treeCard = tr.state ? `<section class="card treecard"><h2>Passive tree <span class="side">${tr.points} points${tr.ascPoints ? ` (+${tr.ascPoints} ascendancy)` : ""}${
      arr(tr.keystones).length ? " &middot; keystones: " + esc(arr(tr.keystones).join(", ")) : ""}</span></h2><div class="treeHost"></div></section>` : "";
    // wide screens: tree and skills on the left, gear / item preview / defences in a rail on the right
    el.innerHTML = html + `<div class="bgrid"><div class="bmain">${treeCard}${claudeCard}<div class="bcols">${skillsCard}<div class="bstack">${heraldCard}<section class="card buffs"></section>${typesCard}</div></div></div>
      <aside class="bside" aria-label="Equipment, item preview and defences">${eqCard}${previewCard}${defCard}</aside></div>`;
    if (tr.state) mountTree($(".treeHost", el), pid, tr.state);
    drawBuffs(el, pid, o.buffs, v);
    drawDpsJob(el, pid, job, v, !!cl);
    if ($(".dpsAgain", el)) $(".dpsAgain", el).onclick = () => askDps(el, pid, v);
    $(".ovRefresh", el).onclick = () => renderBuild(el, pid, true);
    if ($(".verSel", el)) $(".verSel", el).onchange = e => { const x = vers[e.target.value]; if (!x) return; Object.assign(v, { spec: x.spec, itemset: x.itemset, skillset: x.skillset, ws: null, mix: false, focus: ".verSel" }); renderBuild(el, pid); };
    if ($(".mixSets", el)) $(".mixSets", el).ontoggle = e => { v.mix = e.target.open; };
    if (v.focus) { const f = $(v.focus, el); v.focus = null; if (f) f.focus({ preventScroll: true }); }
    if ($(".specSel", el)) $(".specSel", el).onchange = e => { v.spec = e.target.value; renderBuild(el, pid); };
    if ($(".isetSel", el)) $(".isetSel", el).onchange = e => { v.itemset = e.target.value; renderBuild(el, pid); };
    if ($(".sksetSel", el)) $(".sksetSel", el).onchange = e => { v.skillset = e.target.value; renderBuild(el, pid); };
    $$("[data-ws]", el).forEach(b => b.onclick = () => { if (+b.dataset.ws === wsNow) return; v.ws = +b.dataset.ws; v.refocus = true; renderBuild(el, pid); });
    if (v.refocus) { v.refocus = false; const b = $(`[data-ws="${wsNow}"]`, el); if (b) b.focus({ preventScroll: true }); }
    if ($(".cmpMine", el)) $(".cmpMine", el).onclick = compareMine;
    $$(".grp", el).forEach(cb => cb.onchange = async () => {
      const groups = $$(".grp:checked", el).map(x => x.value);
      await post("/api/profiles/" + encodeURIComponent(pid), { dpsGroups: groups });
      if (pid === state.profile) state.loaded = { [state.tab]: true };
      renderBuild(el, pid);
    });
    $(".pvGo", el).onclick = () => preview(el, pid);
    hydrateIcons();
  } catch (e) { clearTimeout(slow); failed(el, e); }
}
// Claude's damage calculation (dps.py): the rotation it found, step by step
const SRC = { engine: "from Path of Building", guide: "from the guide", data: "from the game data", assumption: "Claude's estimate" };
function dpsSteps(c) {
  const h = c.herald, max = Math.max(1, ...c.steps.map(s => s.damage));
  return `<div class="cdSteps">${c.steps.map(s => `<div class="cdStep"><div class="nm">${esc(s.label)} <span class="tag ${s.source}">${SRC[s.source] || ""}</span></div>
      <div class="dps">${fmt(s.dps)}<small>${s.share < 0.1 ? "under 0.1" : s.share}%</small></div>
      <div class="bar"><i style="width:${Math.max(1, 100 * s.damage / max)}%"></i></div>
      <div class="small dim">${esc(s.detail)}${s.why ? `. ${esc(s.why)}` : ""}</div></div>`).join("")}</div>
    ${h ? `<h3>Decay stacked and set off</h3><table class="esttab"><tr><td>Hits stacked</td><td>${fmt(h.hits)}</td></tr>
      ${h.from.map(x => `<tr><td class="dim">${esc(x.label)}: ${+x.rate.toFixed(1)} per second for ${x.seconds} s, ${+x.hitsPerUse.toFixed(1)} hit${x.hitsPerUse === 1 ? "" : "s"} each
        <span class="tag ${x.source}">${SRC[x.source] || ""}</span>${x.why ? `<br><span class="small">${esc(x.why)}</span>` : ""}</td><td>${fmt(x.hits)}</td></tr>`).join("")}
      <tr><td>Decay per hit</td><td>${fmt(h.decayPerHit)}</td></tr><tr><td>Decay when it is set off</td><td>${fmt(h.decay)}</td></tr>
      <tr><td>Explosion</td><td>${fmt(h.explosion)}</td></tr>
      <tr><td>Ignite from the explosion</td><td>${fmt(h.igniteDps)} per second for ${h.igniteSeconds} s</td></tr></table>` : ""}`;
}
function claudeDps(c, notes) {
  const b = c.opener;
  const list = (t, a) => a && a.length ? `<h3>${t}</h3><ul class="plain small dim">${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  return `<section class="card cdps"><h2>Where the damage comes from <span class="side">${fmt(c.perCycle)} damage every ${c.cycle.toFixed(1)} s</span></h2>
    <p class="note">${esc(c.summary)}</p>
    ${c.config_why ? `<p class="note"><b>Buffs:</b> ${esc(c.config_why)}</p>` : ""}
    ${dpsSteps(c)}
    ${b ? `<details class="skq cdOpen"><summary>Opening burst: ${fmt(b.perCycle)} damage in ${b.cycle.toFixed(1)} s (${esc(b.label)})</summary>
      <p class="note">${esc(b.why)} Likely between ${fmt(b.low * b.cycle)} and ${fmt(b.high * b.cycle)} damage.</p>${dpsSteps(b)}</details>` : ""}
    <details class="skq"><summary>What Claude assumed and left out</summary>${list("Assumed", c.assumptions)}${list("Not counted", c.not_counted)}</details>
    <label class="fl">How do you really play it on a boss?<textarea class="dpsNotes" rows="2" maxlength="1500" placeholder="For example: I keep about 6 purple flames, I stack for 8 seconds, the boss stays frozen">${esc(notes || "")}</textarea></label>
    <div class="row gap"><button class="small dpsAgain">Ask Claude again</button><span class="small dim">Claude chose the rotation${c.made ? ` on ${esc(c.made)}` : ""}${c.basis ? `, playing it like ${esc(c.basis)}` : ""}; Path of Building's engine calculated every step.</span></div></section>`;
}
const dpsQuery = (pid, v) => { const q = { profile: pid }; ["spec", "itemset", "skillset"].forEach(k => { if (v[k]) q[k] = v[k]; }); return q; };
async function askDps(el, pid, v) {
  const n = $(".dpsNotes", el);
  try { drawDpsJob(el, pid, await post("/api/dps", { ...dpsQuery(pid, v), ...(n ? { notes: n.value } : {}) }), v, !!$(".cdps", el)); }
  catch (e) { const box = $(".dpsJob", el); if (box) box.innerHTML = `<span class="err">${esc(e.message)}</span>`; }
}
function drawDpsJob(el, pid, job, v, have) {
  const box = $(".dpsJob", el), again = $(".dpsAgain", el);
  if (!box) return;
  const going = job.state === "waiting" || job.state === "running";
  if (again) again.disabled = going;
  if (going) {
    const min = Math.floor((job.seconds || 0) / 60);
    box.innerHTML = `<span class="spin">Claude is working out ${have ? "the damage again" : "the real damage"}: ${esc(job.state === "waiting" ? "waiting for its turn" : job.step || "starting")}${min ? ` (${min} min)` : ""}</span>`;
  } else if (job.state === "failed") {
    box.innerHTML = `<span class="err">Claude could not work out the damage: ${esc(job.error || "unknown error")}</span> <button class="small dpsRetry">Try again</button>`;
    $(".dpsRetry", box).onclick = () => askDps(el, pid, v);
  } else box.innerHTML = have ? "" : `<button class="small dpsRetry">Let Claude work out the real damage</button>`;
  if (!going && !have && $(".dpsRetry", box)) $(".dpsRetry", box).onclick = () => askDps(el, pid, v);
  clearTimeout(box._t);
  if (going) box._t = setTimeout(async () => {
    if (!document.body.contains(box) || VIEW[el.id] !== v) return;
    let next = job;
    try { next = await api("/api/dps?" + new URLSearchParams(dpsQuery(pid, v))); } catch (e) { /* ask again shortly */ }
    if (!document.body.contains(box) || VIEW[el.id] !== v) return;
    if (next.state === "ready") renderBuild(el, pid); else drawDpsJob(el, pid, next, v, have);
  }, 4000);
}
const loadOverview = refresh => renderBuild($("#overview"), state.profile, refresh);

// ------------------------------------------------------------------- buffs --
const isOn = it => it.value !== null && it.value !== undefined && it.value !== false && it.value !== 0;
const effTxt = it => it.effect == null ? "" : it.effect === 0 ? "no change" : `${it.effect > 0 ? "+" : ""}${it.effect}%`;
function drawBuffs(el, pid, b, v) {
  const card = $(".buffs", el);
  if (!card || !b || !b.items) { if (card) card.remove(); return; }
  const open = card.dataset.open === "1";
  const scanned = b.scan === "done";
  const matters = it => !scanned || (it.effect != null && it.effect !== 0);
  const on = b.items.filter(isOn), off = b.items.filter(it => !isOn(it));
  const mine = on.filter(it => it.status !== "file"), fromFile = on.filter(it => it.status === "file");
  const pill = it => `<span class="bpill ${it.status}" ${textTip(it.reason || "")}>${esc(it.label.replace(/\?$/, ""))}${
    it.effect ? ` <b>${effTxt(it)}</b>` : ""}</span>`;
  const shownFile = fromFile.filter(matters), quiet = on.length - on.filter(matters).length;
  const row = it => `<label class="brow ${isOn(it) ? "on" : ""}"><input type="checkbox" data-var="${esc(it.var)}" ${isOn(it) ? "checked" : ""}>
      <span class="bl">${esc(it.label)}<small>${esc(it.status === "off" ? (it.hint || (it.autoReason && !b.enabled ? "Would be counted: " + it.autoReason : "")) : (it.reason || ""))}</small></span>
      <span class="be ${it.effect > 0 ? "good" : it.effect < 0 ? "bad" : ""}">${effTxt(it)}</span>
      <span class="st ${it.status === "auto" ? "warn" : it.status === "user" ? "good" : ""}">${{ auto: "added", user: "your choice", file: "in the file", off: "off" }[it.status]}</span></label>`;
  const offShown = off.filter(matters).sort((x, y) => (y.effect || 0) - (x.effect || 0));
  const scanLine = b.scan === "running" ? `<div class="note"><span class="spin">Measuring what each buff is worth${b.progress ? ` (${b.progress}%)` : ""}</span></div>`
    : scanned ? "" : `<div class="note dim">The value of each buff is measured in the background.</div>`;
  card.innerHTML = `<h2>Buffs counted in the damage</h2>
    <p class="note">${b.enabled ? "Kept from the build file, plus what the build clearly sustains." : "Only what the build file sets."}</p>
    <div class="bpills">${mine.filter(matters).map(pill).join("")}${shownFile.map(pill).join("")}${!mine.filter(matters).length && !shownFile.length ? '<span class="dim small">None that change the damage.</span>' : ""}</div>
    ${quiet ? `<div class="dim small" style="margin-top:6px">${quiet} more setting${quiet === 1 ? " that is on does" : "s that are on do"} not change this build's damage.</div>` : ""}
    ${scanLine}
    <details ${open ? "open" : ""}><summary>Change which buffs count (${offShown.length}${scanned ? "" : "+"} more available)</summary>
      <div class="note">Switched on by the dashboard: what the build file already sets, the build's own stacking mechanics, and buffs that a line of your gear, tree or gems gives all the time. Buffs that need kills, flasks, being hit or a source the build does not have stay off. Tick or untick anything; your choice is remembered for this build.</div>
      ${on.length ? `<div class="bhd">Counted</div>${on.map(row).join("")}` : ""}
      ${offShown.length ? `<div class="bhd">Not counted${scanned ? " (only the ones that would change the damage)" : ""}</div>${offShown.map(row).join("")}` : ""}
      <div class="row" style="margin-top:10px"><label class="pick"><input type="checkbox" class="bOff" ${b.enabled ? "" : "checked"}> Use only what the build file sets</label>
        <button class="small ghost bReset">Forget my choices</button></div></details>`;
  $("details", card).ontoggle = e => { card.dataset.open = e.target.open ? "1" : ""; };
  const send = async body => {
    card.classList.add("busy");
    try { await post("/api/buffs", { profile: pid, spec: v && v.spec, itemset: v && v.itemset, skillset: v && v.skillset, ws: v && v.ws, ...body }); } catch (e) { alert(e.message); }
    if (pid === state.profile) state.loaded = { [state.tab]: true };
    VIEW[el.id] && (VIEW[el.id].buffsOpen = true);
    renderBuild(el, pid);
  };
  $$("input[data-var]", card).forEach(cb => cb.onchange = () => {
    const it = b.items.find(x => x.var === cb.dataset.var), fileOn = it.file !== null && it.file !== undefined && it.file !== false && it.file !== 0;
    const defOn = fileOn || (b.enabled && it.auto != null);
    const count = it.type !== "check";
    send({ var: it.var, value: cb.checked === defOn ? null : cb.checked ? (count ? 999 : true) : (count ? 0 : false) });
  });
  $(".bOff", card).onchange = e => send({ off: e.target.checked });
  $(".bReset", card).onclick = () => send({ reset: true });
  if (v && v.buffsOpen) { $("details", card).open = true; card.dataset.open = "1"; v.buffsOpen = false; }
  // the measuring runs in the background: look again until it is done
  clearTimeout(card._t);
  if (b.scan !== "done") card._t = setTimeout(async () => {
    if (!document.body.contains(card) || VIEW[el.id] !== v) return;
    try { const bq = new URLSearchParams({ profile: pid }); ["spec", "itemset", "skillset", "ws"].forEach(k => { if (v && v[k]) bq.set(k, v[k]); });
      const nb = await api("/api/buffs?" + bq); if (document.body.contains(card) && VIEW[el.id] === v) drawBuffs(el, pid, nb, v); } catch (e) { /* try again on the next visit */ }
  }, b.scan === "running" ? 4000 : 600);
}
const delta = (a, b, pct) => { const x = b - a; if (Math.abs(x) < 1e-9) return '<span class="dim">no change</span>';
  return `<span class="${x > 0 ? "up" : "down"}">${x > 0 ? "+" : ""}${fmt(x)}${pct && a ? ` (${x > 0 ? "+" : ""}${(100 * x / a).toFixed(1)}%)` : ""}</span>`; };
function previewTable(r) {
  const est = r.claudeAfter ? " (damage per second with Claude's rotation)" : r.heraldAfter ? " (estimated explosion damage per hit)" : " (PoB damage per second)";
  return `<table><tr><td><b>Damage</b>${est}</td><td class="num">${fmt(r.headlineBefore)} &rarr; ${fmt(r.headlineAfter)}</td><td class="num">${delta(r.headlineBefore, r.headlineAfter, true)}</td></tr>
    ${r.statDiffs.map(s => `<tr><td>${esc(s.stat.replace(/([a-z])([A-Z])/g, "$1 $2"))}</td><td class="num">${fmt(s.before)} &rarr; ${fmt(s.after)}</td><td class="num">${delta(s.before, s.after)}</td></tr>`).join("")}
    ${r.skillDiffs.map(s => `<tr><td class="dim">${esc(s.skill)}</td><td class="num">${fmt(s.before)} &rarr; ${fmt(s.after)}</td><td class="num">${delta(s.before, s.after, true)}</td></tr>`).join("")}</table>`;
}
async function preview(el, pid) {
  const out = $(".pvOut", el), btn = $(".pvGo", el);
  btn.disabled = true; out.innerHTML = `<div class="note"><span class="spin">Calculating</span></div>`;
  try {
    const r = await post("/api/preview", { profile: pid, text: $(".pvText", el).value, slot: $(".pvSlot", el).value });
    out.innerHTML = `<h3>${esc(r.equipped.itemName)} in ${esc(r.equipped.slot)}</h3>` + previewTable(r);
  } catch (e) { out.innerHTML = `<div class="err">${esc(e.message)}</div>`; }
  btn.disabled = false;
}

// ------------------------------------------------------------------- guide --
async function loadGuide() {
  const el = $("#guide"); loading(el, "Loading");
  try {
    const pid = state.profile, g = await api("/api/guide?profile=" + pid);
    if (pid !== state.profile) return;   // the build was switched while this was loading
    const made = g.made || [];
    el.innerHTML = pageHead("Guide", esc(g.summary || ""), `<span class="ctx">${esc(prof().name)}</span>`) + `<div class="two"><div class="bstack">
      <section class="card"><h2>Guide links</h2>
        ${g.guides.length ? `<ul class="links">${g.guides.map((x, i) => `<li><div><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a>
          <div class="small dim">${esc(x.url.replace(/^https?:\/\//, "").split("/")[0])}</div></div>
          <button class="small" data-del="${i}" aria-label="Remove ${esc(x.title)}">Remove</button></li>`).join("")}</ul>`
          : `<p class="note">No guide link saved for this build yet. Add the guide you follow below.</p>`}
        <form class="addLink"><label class="fl">Title<input id="gTitle" placeholder="For example: Maxroll build guide"></label>
          <label class="fl">Link<input id="gUrl" type="url" placeholder="https://..."></label>
          <div class="row gap"><button id="gAdd" class="primary">Add link</button><span class="gErr small err" role="alert"></span></div></form></section>
      ${made.length ? `<section class="card"><h2>The guide as a Path of Building file</h2>
        <p class="note">These files on this PC name the guide link in their notes, so they hold the guide's own trees, gear and gems. Compare your build with one to see what is left to do.</p>
        <ul class="links">${made.map(b => `<li><div>${esc(b.name)}<div class="small dim">${esc(bInfo(b))} &middot; ${esc(b.file)}</div></div>
          <button class="small" data-cmp="${esc(b.id)}">Compare with my character</button></li>`).join("")}</ul></section>` : ""}
      ${g.character ? `<section class="card"><h2>Your character against this guide</h2>
        <p class="note">See stat by stat, gem by gem and passive by passive where your own character is behind this build.</p>
        <button class="cmpMine">Compare my character with this build</button></section>` : ""}</div>
      <section class="card"><h2>Notes saved in the Path of Building file <span class="side">${esc(g.file.split(/[\\/]/).pop())}</span></h2>${g.notes ? `<pre class="notes">${esc(g.notes)}</pre>` : `<p class="note">This build file has no notes.</p>`}</section></div>`;
    const save = async guides => { await post("/api/profiles/" + state.profile, { guides }); await loadProfiles(); loadGuide(); };
    $(".addLink", el).onsubmit = e => { e.preventDefault(); const url = $("#gUrl").value.trim();
      if (!/^https?:\/\//.test(url)) { $(".gErr", el).textContent = "Enter a full link starting with https://"; $("#gUrl").focus(); return; }
      save([...g.guides, { title: $("#gTitle").value.trim() || url, url }]); };
    $$("[data-del]", el).forEach(b => b.onclick = () => save(g.guides.filter((_, i) => i != b.dataset.del)));
    $$("[data-cmp]", el).forEach(b => b.onclick = () => compareMine(b.dataset.cmp));
    if ($(".cmpMine", el)) $(".cmpMine", el).onclick = () => compareMine();
  } catch (e) { failed(el, e); }
}

// ------------------------------------------------------- trials/waystones --
const ORDER = { avoid: 0, risky: 1, ok: 2, free: 3, unrated: 4 };
function toolbar(tab, list) {
  const n = f => f === "all" ? list.length : list.filter(m => m.rating === f).length;
  return `<div class="toolbar"><div class="chips" role="group" aria-label="Show ratings">${["all", "avoid", "risky", "ok", "free"].map(f =>
    `<button data-f="${f}" class="${state.filter[tab] === f ? "on" : ""}" aria-pressed="${state.filter[tab] === f}">${f}<span class="n">${n(f)}</span></button>`).join("")}</div>
    <input class="search" type="search" aria-label="Find a modifier" placeholder="Type a modifier name to find it fast" value="${esc(state.search[tab])}"></div>`;
}
function sourceLine(d) {
  return `${esc(d.about)} Modifier list read from <a href="${esc(d.source)}" target="_blank" rel="noopener">poe2db</a> ${ago(d.fetched)}.
    ${d.error ? `<span class="err">${esc(d.error)}</span>` : ""}`;
}
function wireToolbar(tab, el, draw) {
  $$(".chips button", el).forEach(b => b.onclick = () => { state.filter[tab] = b.dataset.f; draw(); });
  const inp = $(".search", el);
  inp.oninput = () => { state.search[tab] = inp.value; draw(true); };
}
const hit = (tab, text) => !state.search[tab] || text.toLowerCase().includes(state.search[tab].toLowerCase());
/** "Your ..." numbers on these pages come from your own character when one is linked to the build, or from the build itself. */
const numsSrc = () => "build";   // Trials and Waystones are about the guide, never the player's character
/** "From the guide" card: what the guide says about maps / trials, written once when the build was added. */
function tipsCard(d, reload) {
  const g = d.guide || {};
  if (g.making) {
    clearTimeout(state.tipsTimer);
    state.tipsTimer = setTimeout(() => { if (["trials", "waystones"].includes(state.tab)) { state.loaded[state.tab] = false; reload(); } }, 5000);
    return `<section class="card guideTips"><h2>From the guide</h2><p class="note"><span class="spin"></span> Writing advice from this guide: ${esc(g.making)}. This takes a few minutes; the ratings below update when it is done.</p></section>`;
  }
  if (!g.has) return `<section class="card guideTips"><h2>From the guide</h2><p class="note">No advice written from this guide yet. It reads the guide's sources (videos too) and rates every modifier for this build, once; it takes a few minutes.</p><button class="primary tipsMake">Write advice from the guide</button></section>`;
  return `<section class="card guideTips"><h2>From the guide</h2><p>${esc(g.text || "The guide says nothing about this.")}</p>
    <p class="small dim">Written on ${esc(g.made || "?")} from the guide's sources. Ratings marked <span class="tag fromGuide">guide</span> are the author's own advice; the others are judged from the build. <button class="linkBtn tipsMake">Write again</button></p></section>`;
}
function wireGuideCard(el, reload) {
  $$(".tipsMake", el).forEach(b => b.onclick = async () => {
    if (b.classList.contains("linkBtn") && !confirm("Write the advice again from the guide? It takes a few minutes.")) return;
    b.disabled = true;
    try { await post("/api/tips/make", { profile: state.profile }); state.loaded[state.tab] = false; reload(); }
    catch (e) { alert(e.message); b.disabled = false; }
  });
}
function numsBar(d) {
  const n = d.numbers; if (!n) return "";
  const pickSrc = n.canSwitch ? `<div class="seg" role="group" aria-label="Numbers from">${[["mine", "My character"], ["build", "This build"]].map(([v, l]) =>
    `<button data-nums="${v}" class="${(n.mine ? "mine" : "build") === v ? "on" : ""}" aria-pressed="${(n.mine ? "mine" : "build") === v}">${l}</button>`).join("")}</div>` : "";
  const ks = (n.keystones || []).map(k => `<span class="small dim">It has <b>${esc(k.name)}</b> (${esc(k.lines.join("; "))}), so read the reasons with that in mind.</span>`).join("");
  return `<div class="tbar numsBar">${pickSrc}<span class="small">The "your ..." numbers are from <b>${esc(n.name)}</b>${n.level ? `, level ${n.level}` : ""}.</span>${ks}</div>`;
}
function wireNums(el, reload) {
  $$("[data-nums]", el).forEach(b => b.onclick = () => { if (b.classList.contains("on")) return;
    localStorage.setItem("numsFrom", b.dataset.nums); state.loaded.trials = state.loaded.waystones = false; state.loaded[state.tab] = true; reload(); });
}
/** Open My character on "my character compared with a build" (the selected build unless one is given). */
function compareMine(other) {
  const mine = (prof() || {}).character;
  if (mine) { ch.id = mine; localStorage.setItem("myChar", mine); }
  ch.other = typeof other === "string" ? other : state.profile; localStorage.setItem("myCharOther", ch.other);
  ch.view = "compare"; state.loaded.character = false; go("character");
}
async function loadTrials() {
  const el = $("#trials"); loading(el, "Reading the modifier list and calculating");
  try {
    const pid = state.profile, src = numsSrc(), d = await api("/api/trials?profile=" + pid + "&src=" + src);
    if (pid !== state.profile || src !== numsSrc()) return;
    const item = m => `<div class="mrow"><span class="badge b-${m.rating}">${m.rating}</span><div><div class="name">${esc(m.family)}${m.from === "guide" ? ' <span class="tag fromGuide">guide</span>' : ""}</div>
      <div class="why">${esc(m.why)}</div><ul class="tiers">${m.tiers.map(t => `<li><b>Tier ${t.tier}:</b> ${esc(t.text).replace(/\n/g, " / ")}
      ${t.calc ? ` <span class="calc">${esc(t.calc)}</span>` : ""}</li>`).join("")}</ul></div></div>`;
    const normal = d.families.filter(m => !m.wager), wagers = d.families.filter(m => m.wager);
    const draw = keepFocus => {
      const f = state.filter.trials;
      const mods = normal.filter(m => (f === "all" || m.rating === f) && hit("trials", m.family + " " + m.tiers.map(t => t.text).join(" "))).sort((a, b) => ORDER[a.rating] - ORDER[b.rating]);
      const body = `<div class="mods">${mods.map(item).join("") || '<div class="note">Nothing matches.</div>'}</div>`;
      if (keepFocus) { $("#trBody").innerHTML = body; return; }
      el.innerHTML = pageHead("Trial of Chaos modifiers", sourceLine(d)
          + (d.enemy ? ` Damage losses are calculated against Path of Building's configured enemy (${esc(d.enemy.boss || "default")}: ${d.enemy.Fire}% elemental and ${d.enemy.Chaos}% chaos resistance before the modifier).` : ""),
          `<span class="ctx">${esc(prof().name)}</span>`)
        + tipsCard(d, loadTrials) + `<section class="card"><h2 class="vh">Modifiers</h2>${numsBar(d)}${toolbar("trials", normal)}<div id="trBody">${body}</div></section>
        <section class="card"><h2>Wagers</h2><p class="note">Wagers change the rules of the run. Whether one is worth it depends on what you already picked.</p><div class="mods">${wagers.map(item).join("")}</div></section>`;
      wireToolbar("trials", el, draw); wireNums(el, loadTrials); wireGuideCard(el, loadTrials);
    };
    draw();
  } catch (e) { failed(el, e); }
}
async function loadWaystones() {
  const el = $("#waystones"); loading(el, "Reading the modifier list and calculating");
  try {
    const pid = state.profile, src = numsSrc(), d = await api("/api/waystones?profile=" + pid + "&src=" + src);
    if (pid !== state.profile || src !== numsSrc()) return;
    const item = m => `<div class="mrow"><span class="badge b-${m.rating}">${m.rating}</span><div><div class="name">${esc(m.label)}
      <span class="tag">${esc(m.side)}${m.section === "desecrated" ? ", desecrated" : ""}</span>${m.from === "guide" ? ' <span class="tag fromGuide">guide</span>' : ""}</div><div class="why">${esc(m.why)}
      ${m.calc ? ` <span class="calc">${esc(m.calc)}</span>` : ""}</div>
      <details class="small"><summary>Exact text (${m.variants.length} tier${m.variants.length === 1 ? "" : "s"})</summary><ul class="tiers">${m.variants.map(v => `<li>${esc(v).replace(/\n/g, " / ")}</li>`).join("")}</ul></details></div></div>`;
    const draw = keepFocus => {
      const f = state.filter.waystones;
      const mods = d.groups.filter(m => (f === "all" || m.rating === f) && hit("waystones", m.label + " " + m.variants.join(" "))).sort((a, b) => ORDER[a.rating] - ORDER[b.rating]);
      const body = `<div class="mods">${mods.map(item).join("") || '<div class="note">Nothing matches.</div>'}</div>`;
      if (keepFocus) { $("#wsBody").innerHTML = body; return; }
      el.innerHTML = pageHead("Waystone modifiers", sourceLine(d), `<span class="ctx">${esc(prof().name)}</span>`)
        + tipsCard(d, loadWaystones) + `<section class="card"><h2 class="vh">Modifiers</h2>${numsBar(d)}${toolbar("waystones", d.groups)}<div id="wsBody">${body}</div></section>`;
      wireToolbar("waystones", el, draw); wireNums(el, loadWaystones); wireGuideCard(el, loadWaystones);
    };
    draw();
  } catch (e) { failed(el, e); }
}

// ------------------------------------------------------------------ prices --
async function loadPrices(refresh, quiet) {
  const el = $("#prices");
  if (!quiet) loading(el, "Loading prices");
  clearTimeout(state.priceTimer);
  try {
    const d = await api(`/api/prices?profile=${state.profile}${refresh ? "&refresh=1" : ""}`);
    state.rates = d.rates || state.rates;
    const groups = [...new Set(d.rows.map(r => r.group))];
    const name = r => `<div class="itm" ${r.tip ? tip(fileCard(r.tip, r.slot)) : ""}>${ico(r.icon, "")}<div class="t">
      <div class="${r.tip ? "n-" + r.tip.rarity.toLowerCase() : ""}">${esc(r.label)}${r.tip && r.tip.base ? ` <span class="dim small">${esc(r.tip.base)}</span>` : ""}</div>
      ${r.slot || r.note ? `<div class="s">${esc(r.slot || "")}${r.slot && r.note ? " &middot; " : ""}${esc(r.note || "")}</div>` : ""}</div></div>`;
    const row = r => r.kind === "manual"
      ? `<tr><td>${name(r)}</td><td class="num dim">-</td><td class="small dim">Rare and magic items are not priced automatically. Paste the item in the Chat tab to price it against similar listings.</td></tr>`
      : `<tr><td>${name(r)}</td>
         <td class="num">${r.ex != null ? `<span class="price">${money(r.ex)}</span>` : r.queued ? '<span class="spin dim"></span>' : "-"}</td>
         <td class="small dim">${r.ex != null ? `${r.kind === "exchange" ? "Currency Exchange" : `${r.total ?? "?"} listed, cheapest ${money(r.low)}`} &middot; ${ago(r.t)}`
           : r.total ? `${r.total} listed, price not readable` : ""}
         ${r.error ? `<span class="err">${esc(r.error)}</span>` : ""} ${r.link ? `<a href="${esc(r.link)}" target="_blank" rel="noopener">open</a>` : ""}</td></tr>`;
    const rt = d.rates || {}, st = d.status;
    el.innerHTML = pageHead("Prices", `A price is the middle of the 5 cheapest online listings on the official trade site, or the Currency Exchange ratio for currency and runes.
        These are asking prices. Prices refresh by themselves when older than ${d.maxAgeMinutes} minutes; the trade site allows only a few lookups per minute, so a full refresh takes a while.`,
        `<span class="ctx">${esc(prof().name)} &middot; ${esc(d.league)}</span>`)
      + `<div class="tbar"><button id="prRefresh" class="primary">Refresh all now</button>
        ${rt.divine_ex ? `<span class="pill">1 Divine = ${fmt(rt.divine_ex)} Ex</span>` : ""}${rt.chaos_ex ? `<span class="pill">1 Chaos = ${rt.chaos_ex.toFixed(1)} Ex</span>` : ""}
        <span class="small dim" role="status">${st.pausedUntil ? `The trade site asked to slow down. Price updates resume at ${new Date(st.pausedUntil * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}${st.working ? `, ${st.pending + 1} left` : ""}.`
          : st.working ? `<span class="spin">Updating, ${st.pending + 1} left</span>` : "Up to date"}</span>
        ${st.lastError && !st.pausedUntil ? `<span class="small err">${esc(st.lastError)}</span>` : ""}</div>
      <div class="pgrid">${groups.map(g => `<section class="card"><h2>${esc(g)}${d.totals[g] != null ? ` <span class="side">priced items total <b>${money(d.totals[g])}</b></span>` : ""}</h2>
        <table class="hover"><tr><th>Item</th><th class="num">Price</th><th>Details</th></tr>${d.rows.filter(r => r.group === g).map(row).join("")}</table></section>`).join("")}</div>`;
    $("#prRefresh").onclick = () => loadPrices(true);
    hydrateIcons();
    if (st.working && state.tab === "prices") state.priceTimer = setTimeout(() => loadPrices(false, true), st.pausedUntil ? 60000 : 10000);
  } catch (e) { if (!quiet) failed(el, e); }
}

// ---------------------------------------------------------------- crafting --
async function loadCrafting() {
  const el = $("#crafting"); loading(el, "Loading craft plans and prices");
  try {
    const pid = state.profile, d = await api("/api/crafting?profile=" + pid);
    if (pid !== state.profile) return;
    state.rates = d.rates || state.rates;
    const plan = p => {
      const has = p.steps.length > 0;
      return `<section class="card"><h2>${esc(p.title)}</h2>
        <div class="facts"><span>Target</span><div>${esc(p.target)}</div><span>Why</span><div>${esc(p.why)}</div>
          <span>${has ? "Base" : "Why not craft"}</span><div>${esc(p.base)}</div></div>
        ${has ? `<h3>Steps</h3><ol class="steps">${p.steps.map(s => `<li class="${s.optional ? "opt" : ""}">${s.optional ? "<i class='dim'>Optional.</i> " : ""}${esc(s.text)}
          <div class="uses">${(s.uses || []).map(u => `<span class="use">${ico(u.item, "sm")}${u.qty}&times; ${esc(u.item)} ${u.ex != null ? `<b>${money(u.ex)}</b>` : '<span class="err">no price</span>'}</span>`).join("")}
          ${s.odds ? `<span class="use">odds: ${esc(s.odds)}</span>` : ""}</div></li>`).join("")}</ol>
          <p class="costline">Cost today: about <b>${money(p.costEx)}</b> for the required steps${p.optionalEx ? `, plus about ${money(p.optionalEx)} for the optional ones` : ""}, not counting the base item.
          ${p.missingPrices.length ? `<span class="err">No price found for: ${esc(p.missingPrices.join(", "))}.</span>` : ""}</p>` : ""}
        <div class="facts" style="margin-top:12px"><span>${has ? "When to stop" : "What to do"}</span><div>${esc(p.stop)}</div></div>
        <p class="note">Rules checked for ${esc(p.verified)}. Sources: ${p.sources.map(s => `<a href="${esc(s)}" target="_blank" rel="noopener">${esc(s.replace("https://", ""))}</a>`).join(", ")}</p></section>`;
    };
    // list of plans on the left, the chosen plan on the right
    const draw = () => {
      const i = Math.max(0, Math.min(state.plan || 0, d.plans.length - 1));
      el.innerHTML = pageHead("Craft plans", `For any other item, ask in the Chat tab ("how do I craft a ... for this build"). The assistant uses the poe2-crafting skill, which checks the current patch, live modifier pools and prices before it answers.`,
          `<span class="ctx">${esc(prof().name)}</span>`)
        + (d.plans.length ? `<div class="md"><div class="card mdList" role="tablist" aria-label="Craft plans" aria-orientation="vertical">${d.plans.map((p, k) =>
            `<button role="tab" aria-selected="${k === i}" data-k="${k}">${esc(p.title)}<small>${p.steps.length ? "about " + money(p.costEx) + " today" : "no craft steps"}</small></button>`).join("")}</div>
            <div role="tabpanel">${plan(d.plans[i])}</div></div>`
          : `<div class="card note">No craft plan saved for this build yet.</div>`);
      $$(".mdList button", el).forEach(b => b.onclick = () => { state.plan = +b.dataset.k; draw(); $(`.mdList [data-k="${state.plan}"]`, el).focus(); });
      hydrateIcons();
    };
    draw();
  } catch (e) { failed(el, e); }
}

// --------------------------------------------------------------- character --
const ch = { builds: [], id: localStorage.getItem("myChar") || "", other: localStorage.getItem("myCharOther") || "", view: "char", timer: null, dir: "" };
const bInfo = b => [b.ascendClassName || b.className, b.level ? "level " + b.level : ""].filter(Boolean).join(" ");
const bOpt = (b, cur) => `<option value="${esc(b.id)}" ${b.id === cur ? "selected" : ""}>${esc(b.name)}${bInfo(b) ? " \u2014 " + esc(bInfo(b)) : ""}</option>`;
function bOptions(list, cur) {
  const grp = (label, src) => { const l = list.filter(b => src.includes(b.source)); return l.length ? `<optgroup label="${label}">${l.map(b => bOpt(b, cur)).join("")}</optgroup>` : ""; };
  return grp("Saved in Path of Building", ["pob"]) + grp("Guides made here", ["guide"]) + grp("Added here", ["import"]);
}
async function loadCharacter(keepView) {
  const el = $("#character");
  if (!keepView) loading(el, "Looking for your builds");
  try {
    const d = await api("/api/builds"); ch.builds = d.builds; ch.dir = d.buildsDir;
    if (!ch.builds.length) { el.innerHTML = `<div class="card note">No Path of Building files found in ${esc(d.buildsDir)}. Import your character in Path of Building and save it, then press Refresh.</div>`; return; }
    if (!ch.builds.find(b => b.id === ch.id)) ch.id = (ch.builds.find(b => b.id === (prof() || {}).character) || ch.builds.find(b => b.sourceSite === "poe.ninja") || ch.builds[0]).id;
    const cur = () => ch.builds.find(b => b.id === ch.id);
    const live = () => { const b = cur(); return b && b.sourceUrl
      ? `<span class="small dim">from <a href="${esc(b.sourceUrl.replace("/pob/profile/code/", "/profile/").replace(/\/([^/]+)$/, "/character/$1"))}" target="_blank" rel="noopener">${esc(b.sourceSite)}</a>, updated ${ago(b.modified)}</span><button class="chUpd">Update from ${esc(b.sourceSite)}</button>` : ""; };
    const update = async quiet => {
      const btn = $(".chUpd", el); if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spin">Updating</span>'; }
      try { await post("/api/builds/refresh", { id: ch.id }); const d2 = await api("/api/builds"); ch.builds = d2.builds; }
      catch (e) { if (!quiet) alert(e.message); }
      $(".chLive", el).innerHTML = live(); wireLive(); drawCharView();
    };
    const wireLive = () => { const b = $(".chUpd", el); if (b) b.onclick = () => update(false); };
    el.innerHTML = `<div class="tbar chbar">
        <label class="pick">Character<select class="chSel">${bOptions(ch.builds, ch.id)}</select></label>
        <div class="seg sub" role="group" aria-label="View">${[["char", "Character"], ["compare", "Compare"], ["guide", "Build guide"]].map(([v, l]) => `<button data-v="${v}" class="${ch.view === v ? "on" : ""}" aria-pressed="${ch.view === v}">${l}</button>`).join("")}</div>
        <span class="chLive row">${live()}</span><span class="grow1"></span><button class="chReload">Refresh list</button></div>
      <details class="how"><summary>Where this list comes from, and how your character stays up to date</summary>
          <p class="note">The list shows every build saved in Path of Building on this PC (${esc(d.buildsDir)}) and the builds added with "Add a build" in the left column.
          A character added from its <b>poe.ninja profile link</b> (poe.ninja/poe2/profile/.../character/...) is read straight from poe.ninja, which copies it from the game every so often: press Update to fetch the newest copy (it also updates by itself when older than 30 minutes).
          Your account page on pathofexile2.com is private, so the dashboard cannot read that one. The other way in: import the character in Path of Building and save; saved files show up here by themselves.</p></details>
      <div id="chBody"></div>`;
    $(".chSel", el).onchange = e => { ch.id = e.target.value; localStorage.setItem("myChar", ch.id); $(".chLive", el).innerHTML = live(); wireLive(); drawCharView(); };
    wireLive();
    $$(".sub button", el).forEach(b => b.onclick = () => { ch.view = b.dataset.v;
      $$(".sub button", el).forEach(x => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); }); drawCharView(); });
    $(".chReload", el).onclick = () => loadCharacter();
    const c0 = cur();
    if (!keepView && c0 && c0.sourceUrl && Date.now() / 1000 - c0.modified > 1800) update(true); else drawCharView();
  } catch (e) { failed(el, e); }
}
function drawCharView() {
  clearTimeout(ch.timer);
  const body = $("#chBody");
  if (ch.view === "char") renderBuild(body, ch.id);
  else if (ch.view === "compare") renderCompare(body);
  else renderGuideBuilder(body);
}

// ----------------------------------------------------------------- compare --
const CMP_STATS = [["Life", "Life"], ["EnergyShield", "Energy shield"], ["Mana", "Mana"], ["Spirit", "Spirit"], ["TotalEHP", "Effective health"],
  ["Evasion", "Evasion"], ["Armour", "Armour"], ["EvadeChance", "Evade chance", "%"], ["BlockChance", "Block chance", "%"],
  ["FireResist", "Fire resistance", "%"], ["ColdResist", "Cold resistance", "%"], ["LightningResist", "Lightning resistance", "%"], ["ChaosResist", "Chaos resistance", "%"],
  ["PhysicalMaximumHitTaken", "Biggest physical hit survived"], ["ChaosMaximumHitTaken", "Biggest chaos hit survived"],
  ["Str", "Strength", "", true], ["Dex", "Dexterity", "", true], ["Int", "Intelligence", "", true]];
const CMP_SLOTS = ["Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt", "Weapon 1 Swap", "Weapon 2 Swap"];
const arr = x => Array.isArray(x) ? x : [];
const normMod = t => String(t).toLowerCase().replace(/\d+(\.\d+)?/g, "#").replace(/\s+/g, " ").trim();
const headline = o => o.claude ? { v: o.claude.dps, label: "damage per second, worked out by Claude", est: false }
  : o.dpsJob && ["waiting", "running"].includes(o.dpsJob.state) ? { v: o.herald ? o.herald.explosionPerHit : o.totalDps, label: "Path of Building only; Claude is still working out the real damage", est: true }
  : o.herald ? { v: o.herald.explosionPerHit, label: "explosion damage per hit", est: true }
  : { v: o.totalDps, label: "damage per second" + (o.included.length ? ` (${o.included.length} skill${o.included.length === 1 ? "" : "s"})` : ""), est: false };
const pct = (a, b) => b ? `${a >= b ? "+" : ""}${(100 * (a - b) / Math.abs(b)).toFixed(Math.abs(a - b) / Math.abs(b) < 0.1 ? 1 : 0)}%` : "";

function renderCompare(el) {
  const others = ch.builds.filter(b => b.id !== ch.id);
  if (!others.length) { el.innerHTML = `<div class="card note">There is no other build to compare with yet. Add one with "Add a build", or make one in the Build guide view.</div>`; return; }
  if (!others.find(b => b.id === ch.other)) ch.other = (others.find(b => b.id === state.profile) || others.find(b => b.source === "guide") || others[0]).id;
  el.innerHTML = `<div class="tbar"><label class="pick">Compare with<select class="cmpSel">${bOptions(others, ch.other)}</select></label>
    <span class="legend2"><i class="g"></i>your character is ahead <i class="r"></i>your character is behind</span></div><div class="cmpBody" id="cmpBody"></div>`;
  $(".cmpSel", el).onchange = e => { ch.other = e.target.value; localStorage.setItem("myCharOther", ch.other); drawCompare($(".cmpBody", el)); };
  drawCompare($(".cmpBody", el));
}
async function drawCompare(body) {
  const ida = ch.id, idb = ch.other;
  loading(body, "Calculating both builds in Path of Building");
  try {
    const A = await api("/api/overview?profile=" + encodeURIComponent(ida));
    const B = await api("/api/overview?profile=" + encodeURIComponent(idb));
    if (ch.id !== ida || ch.other !== idb || ch.view !== "compare") return;
    const ha = headline(A), hb = headline(B), same = !ha.est && !hb.est;
    const who = (o, h, tag) => `<div class="side2"><div class="who">${esc(o.name)}</div>
      <div class="sub">${tag} &middot; <b>${esc(o.character.ascendClassName || o.character.className)}</b> ${esc(o.character.className)} &middot; level <b>${o.character.level}</b></div>
      <div class="big sm">${fmt(h.v)}</div><div class="sub">${esc(h.label)} ${h.est ? '<span class="badge b-est">estimate</span>' : ""}</div></div>`;
    const mid = same ? (ha.v >= hb.v
        ? `<div class="vs up"><b>${pct(ha.v, hb.v)}</b><span>your damage is higher</span></div>`
        : `<div class="vs down"><b>${pct(ha.v, hb.v)}</b><span>your damage is lower<br>target does ${(hb.v / Math.max(1, ha.v)).toFixed(1)}&times; yours</span></div>`)
      : `<div class="vs"><b>vs</b><span>These two numbers measure different things (one is an estimate Path of Building does not calculate), so no percentage is shown.</span></div>`;
    let html = `<h1 class="vh">Compare ${esc(A.name)} with ${esc(B.name)}</h1><div class="card cmpHead">${who(A, ha, "Your character")}${mid}${who(B, hb, "Compared with")}</div>`;
    if (A.character.className !== B.character.className) html += `<div class="card note">These builds are different classes, so most skills, gear and passives will differ. Read this as a list of what the other build uses.</div>`;

    // stats
    const sa = A.stats, sb = B.stats;
    const rows = CMP_STATS.filter(([k]) => (sa[k] || 0) !== 0 || (sb[k] || 0) !== 0).map(([k, l, u, neutral]) => {
      const a = sa[k] || 0, b = sb[k] || 0, d = a - b;
      const cls = neutral || Math.abs(d) < 0.5 ? "dim" : d > 0 ? "up" : "down";
      const w = Math.max(a, b) > 0 ? [100 * a / Math.max(a, b), 100 * b / Math.max(a, b)] : [0, 0];
      return `<tr><td>${l}</td><td class="num">${fmt(a)}${u || ""}</td><td class="num">${fmt(b)}${u || ""}</td>
        <td class="bars"><i class="${neutral ? "" : cls}" style="width:${w[0]}%"></i><i class="b" style="width:${w[1]}%"></i></td>
        <td class="num ${cls}">${Math.abs(d) < 0.5 ? "same" : `${d > 0 ? "+" : ""}${fmt(d)}${u || ""}${!u && b ? ` (${pct(a, b)})` : ""}`}</td></tr>`;
    }).join("");
    html += `<div class="cgrid"><div class="card"><h2>Defences and stats</h2><table class="cmp"><tr><th>Stat</th><th class="num">Yours</th><th class="num">Target</th><th></th><th class="num">Difference</th></tr>${rows}</table></div>`;

    // skills and gems
    const ma = Object.fromEntries(A.skills.map(r => [r.skill, r])), mb = Object.fromEntries(B.skills.map(r => [r.skill, r]));
    const names = [...new Set([...B.skills.filter(r => ma[r.skill]).map(r => r.skill), ...B.skills.map(r => r.skill), ...A.skills.map(r => r.skill)])];
    const sups = (r, other, cls) => r ? `<div class="gl"><span class="lv">Lv ${r.level ?? "?"}</span>${r.supports.map(x =>
      `<span class="ico sup ${other && !other.supports.includes(x) ? cls : ""}" data-icon="${esc(x)}" ${textTip(x + (other && !other.supports.includes(x) ? (cls === "miss" ? " \u2014 you do not have this support here" : " \u2014 not used by the target") : ""))}>${esc(x[0])}</span>`).join("")}
      ${r.dps ? `<span class="dpsm">${fmt(r.dps)}/s</span>` : ""}</div>` : `<div class="gl dim">\u2014</div>`;
    let nMiss = 0, nDiff = 0;
    const srows = names.map(n => {
      const a = ma[n], b = mb[n];
      let st;
      if (a && b) {
        const miss = b.supports.filter(x => !a.supports.includes(x)), extra = a.supports.filter(x => !b.supports.includes(x)), lv = (a.level || 0) - (b.level || 0);
        if (!miss.length && !extra.length && lv >= 0) st = `<span class="st good">match</span>`;
        else { nDiff++; st = `<span class="st ${miss.length || lv < 0 ? "bad" : "warn"}">${[lv < 0 ? `${-lv} level${lv === -1 ? "" : "s"} behind` : "", miss.length ? `${miss.length} support${miss.length === 1 ? "" : "s"} missing` : "", !miss.length && extra.length ? "different supports" : ""].filter(Boolean).join(", ")}</span>`; }
      } else if (b) { nMiss++; st = `<span class="st bad">you do not have it</span>`; }
      else st = `<span class="st">not in the target</span>`;
      return `<div class="crow ${a && b ? "" : b ? "onlyb" : "onlya"}">${ico(n, "gem")}<div class="nm"><span class="nmt">${esc(n)}</span>${(a || b).isMinion ? '<span class="tag">minion</span>' : ""}</div>${sups(a, b, "extra")}${sups(b, a, "miss")}<div>${st}</div></div>`;
    }).join("");
    html += `<div class="card"><h2>Skills and gems <span class="side">${nMiss} missing &middot; ${nDiff} different</span></h2>
      <div class="crow hd"><span></span><span>Skill</span><span>Yours</span><span>Target</span><span></span></div>${srows}</div></div>`;

    // gear
    const ga = Object.fromEntries((A.gear || []).map(g => [g.slot, g])), gb = Object.fromEntries((B.gear || []).map(g => [g.slot, g]));
    const rawB = Object.fromEntries((B.items || []).map(i => [i.slot, i.raw]));
    const gname = g => g ? `<div class="gn ${rcls(g.rarity)}">${esc(g.title || g.name)}${g.title && g.baseName ? `<small>${esc(g.baseName)}</small>` : ""}</div>` : `<div class="gn dim">empty</div>`;
    const grow = CMP_SLOTS.filter(s => ga[s] || gb[s]).map(s => {
      const a = ga[s], b = gb[s];
      const ka = a ? arr(a.mods).map(m => normMod(m.text)) : [], kb = b ? arr(b.mods).map(m => normMod(m.text)) : [];
      const miss = b ? arr(b.mods).filter(m => !ka.includes(normMod(m.text))) : [], extra = a ? arr(a.mods).filter(m => !kb.includes(normMod(m.text))) : [];
      const sameItem = a && b && (a.title || a.name) === (b.title || b.name) && a.baseName === b.baseName;
      const st = sameItem ? `<span class="st good">same item</span>` : !a && b ? `<span class="st bad">empty on yours</span>` : a && !b ? `<span class="st">target has none</span>`
        : !miss.length ? `<span class="st good">same modifiers</span>` : `<span class="st warn">${miss.length} modifier${miss.length === 1 ? "" : "s"} you lack</span>`;
      const list = (l, cls, label) => l.length ? `<div class="ml ${cls}"><span>${label}</span>${l.slice(0, 8).map(m => `<div>${esc(m.text)}</div>`).join("")}${l.length > 8 ? `<div class="dim">and ${l.length - 8} more</div>` : ""}</div>` : "";
      return `<div class="grow"><div class="gs">${esc(s)}</div>
        <div class="gi">${slotTile(a, "", "")}${gname(a)}</div><div class="gi">${slotTile(b, "", "")}${gname(b)}</div>
        <div class="gv">${st}${b && rawB[s] && !sameItem ? `<button class="ghost small tryIt" data-slot="${esc(s)}">Try it on mine</button>` : ""}</div>
        ${sameItem ? "" : `<div class="gd">${list(miss, "miss", "On the target's item, not on yours")}${list(extra, "extra", "On yours, not on the target's")}</div>`}
        <div class="gt" data-out="${esc(s)}"></div></div>`;
    }).join("");
    html += `<div class="card"><h2>Gear <span class="side">hover an item &middot; "Try it on mine" calculates the target's item on your character</span></h2>
      <div class="grow hd"><span>Slot</span><span>Yours</span><span>Target</span><span></span></div>${grow || '<div class="note">No equipped items to compare.</div>'}</div>`;

    // passive tree
    const ta = A.tree || {}, tb = B.tree || {};
    const tsec = (label, key) => {
      const a = arr(ta[key]), b = arr(tb[key]);
      const miss = b.filter(x => !a.includes(x)), extra = a.filter(x => !b.includes(x)), both = a.filter(x => b.includes(x));
      if (!a.length && !b.length) return "";
      const chips = (l, cls) => l.map(x => `<span class="chip ${cls}">${esc(x)}</span>`).join("");
      return `<h3>${label} <span class="dim small">${both.length} shared &middot; ${miss.length} only on the target &middot; ${extra.length} only on yours</span></h3>
        ${miss.length ? `<div class="chipsx"><span class="cl">Target has, you do not</span>${chips(miss, "miss")}</div>` : ""}
        ${extra.length ? `<div class="chipsx"><span class="cl">You have, target does not</span>${chips(extra, "extra")}</div>` : ""}
        ${both.length ? `<div class="chipsx"><span class="cl">Shared</span>${chips(both, "both")}</div>` : ""}`;
    };
    if (A.tree && B.tree) html += `<div class="card"><h2>Passive tree <span class="side">yours ${ta.points} points (+${ta.ascPoints} ascendancy) &middot; target ${tb.points} points (+${tb.ascPoints} ascendancy)</span></h2>
      ${tsec("Keystones", "keystones")}${tsec("Notables", "notables")}${tsec("Ascendancy", "ascendancy")}</div>
      ${ta.state && tb.state ? '<section class="card treecard"><h2>Both trees on one map</h2><div class="treeHost"></div></section>' : ""}`;

    body.innerHTML = html;
    if (ta.state && tb.state && $(".treeHost", body)) mountTree($(".treeHost", body), ida, ta.state, tb.state);
    $$(".tryIt", body).forEach(btn => btn.onclick = async () => {
      const slot = btn.dataset.slot, out = $(`[data-out="${CSS.escape(slot)}"]`, body);
      btn.disabled = true; out.innerHTML = `<div class="note"><span class="spin">Calculating on your character</span></div>`;
      try { const r = await post("/api/preview", { profile: ida, text: rawB[slot], slot }); out.innerHTML = previewTable(r); }
      catch (e) { out.innerHTML = `<div class="err">${esc(e.message)}</div>`; }
      btn.disabled = false;
    });
    hydrateIcons();
  } catch (e) { failed(body, e); }
}

// ----------------------------------------------------------- guide builder --
const GG_STATUS = { running: ["working", "warn"], done: ["ready", "good"], nobuild: ["no build made", "bad"], error: ["failed", "bad"] };
const mins = s => s < 90 ? `${Math.round(s)} s` : `${Math.round(s / 60)} min`;
function guideCard(j, open) {
  const [label, cls] = GG_STATUS[j.status] || [j.status, ""];
  const done = j.status === "done";
  return `<div class="card gg" data-job="${esc(j.id)}"><h2>${esc(j.name)} <span class="st ${cls}">${label}</span>
      <span class="side">${j.character ? esc((j.character.ascendClassName || j.character.className || "") + " level " + j.character.level) + " &middot; " : ""}${ago(j.started)}</span></h2>
    ${j.links.length ? `<div class="note">${j.links.map(u => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\/(www\.)?/, "").slice(0, 70))}</a>`).join(" &middot; ")}</div>` : ""}
    ${j.status === "running" ? `<div class="ggsteps">${j.steps.slice(-7).map((s, i, l) => `<div class="${i === l.length - 1 ? "spin" : "dim"}">${esc(s)}</div>`).join("")}</div>
      <div class="row" style="margin-top:10px"><span class="small dim">Running for ${mins(Date.now() / 1000 - j.started)}. You can use the other tabs meanwhile.</span><button class="ghost small ggStop">Stop</button></div>` : ""}
    ${j.error ? `<div class="note err">${esc(j.error)}</div>` : ""}
    ${done ? `<div class="row" style="margin:4px 0 12px"><button class="ggCompare">Compare my character with it</button><button class="ggOpen">Show it like a character</button>
      <button class="ggCopy">Copy the file to Path of Building</button><span class="ggMsg small dim" role="status"></span></div>` : ""}
    ${j.text && j.status !== "running" ? `<details ${open || !done ? "open" : ""}><summary>${done ? "Written guide" : "What the assistant reported"}</summary><div class="mdtext">${md(j.text)}</div></details>` : ""}</div>`;
}
async function renderGuideBuilder(el) {
  const me = ch.builds.find(b => b.id === ch.id);
  el.innerHTML = pageHead("Make a Path of Building guide", "", `<span class="ctx">for ${esc(me ? me.name : "")}</span>`) + `<div class="two"><section class="card"><h2>Sources</h2>
      <label class="fl" style="margin-top:0">Links, one per line<textarea class="ggLinks" rows="3" placeholder="https://..."></textarea></label>
      <label class="fl">Your own notes (optional)<textarea class="ggNotes" rows="4" placeholder="For example: use the endgame version, my budget is 5 Divine, I do not have the unique helmet yet..."></textarea></label>
      <label class="fl">Name for this guide<input class="ggName"></label>
      <div class="row gap"><button class="ggGo primary">Make the guide</button><span class="ggErr small err" role="alert"></span></div>
      <details><summary>What to paste, and what the assistant can read</summary><p class="note">Paste the guide you want to follow: a written guide, a Path of Building link, a poe.ninja link or a YouTube video. Add anything else you want taken into account.
        An assistant (Claude, through Claude Code on this PC) reads them and makes a Path of Building file you can compare your character with. It usually takes several minutes.
        It is told to use only what the sources say and to list what it could not confirm. For a video it can read the title and description only, not what is said in it,
        so a video works best when its description links to a written guide or a Path of Building export.
        Some sites refuse automated reading (Mobalytics does; add those guides with "Add a build": it asks you to save the page). When that happens no build is made and you are told what to paste instead. The surest way: use the guide's "Export to Path of Building" button and paste that code or link in the notes or links box.</p></details></section>
    <div class="ggList"><div class="loading" role="status"><span class="spin">Loading earlier guides</span></div></div></div>`;
  $(".ggGo", el).onclick = async () => {
    const btn = $(".ggGo", el), err = $(".ggErr", el); err.textContent = ""; btn.disabled = true;
    try {
      await post("/api/guidegen", { links: $(".ggLinks", el).value.split(/\s+/).filter(Boolean), notes: $(".ggNotes", el).value, name: $(".ggName", el).value, character: ch.id });
      $(".ggLinks", el).value = ""; $(".ggNotes", el).value = ""; $(".ggName", el).value = "";
      drawGuideJobs(el, true);
    } catch (e) { err.textContent = e.message; }
    btn.disabled = false;
  };
  drawGuideJobs(el, true);
}
async function drawGuideJobs(el, first) {
  clearTimeout(ch.timer);
  const list = $(".ggList", el);
  if (!list || ch.view !== "guide") return;
  try {
    const d = await api("/api/guidegen");
    const openIds = new Set($$(".gg details[open]", list).map(x => x.closest(".gg").dataset.job));
    const wasRunning = new Set($$(".gg .ggStop", list).map(x => x.closest(".gg").dataset.job));
    list.innerHTML = d.jobs.length ? d.jobs.map((j, i) => guideCard(j, openIds.has(j.id) || wasRunning.has(j.id) || (first && i === 0))).join("")
      : `<div class="card note">No guides made yet.</div>`;
    $$(".gg", list).forEach(card => {
      const j = d.jobs.find(x => x.id === card.dataset.job), q = s => $(s, card);
      if (q(".ggStop")) q(".ggStop").onclick = async () => { await post("/api/guidegen", { stop: j.id }); drawGuideJobs(el); };
      if (q(".ggCompare")) q(".ggCompare").onclick = () => { ch.other = j.build; localStorage.setItem("myCharOther", j.build); ch.view = "compare"; loadCharacter(); };
      if (q(".ggOpen")) q(".ggOpen").onclick = () => { ch.id = j.build; localStorage.setItem("myChar", j.build); ch.view = "char"; loadCharacter(); };
      if (q(".ggCopy")) q(".ggCopy").onclick = async () => { try { const r = await post("/api/builds/copy", { id: j.build }); q(".ggMsg").textContent = `Copied as ${r.file}. Open it from Path of Building's build list.`; } catch (e) { q(".ggMsg").textContent = e.message; } };
    });
    if (d.jobs.some(j => j.status === "running")) ch.timer = setTimeout(() => drawGuideJobs(el), 3000);
    else if (wasRunning.size) api("/api/builds").then(b => { ch.builds = b.builds; }).catch(() => {});
  } catch (e) { failed(list, e); }
}

// -------------------------------------------------------------------- chat --
const sessKey = () => "chatSession:" + state.profile;
function md(s) {
  return esc(s).replace(/^#{1,4} (.+)$/gm, "<b>$1</b>").replace(/^(\s*)[-*] /gm, "$1\u2022 ")
    .replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>").replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}
const toolName = n => n.startsWith("mcp__pob__") ? "Path of Building: " + n.slice(10).replace(/_/g, " ")
  : ({ Skill: "crafting skill", WebSearch: "web search", WebFetch: "reading a page", Bash: "running a script", Read: "reading a file" }[n] || n.replace(/^mcp__/, "").replace(/_+/g, " "));
async function chatStatus() {
  const el = $("#chatStatus");
  el.innerHTML = '<span class="spin">Checking Claude Code</span>';
  try {
    const s = await api("/api/chat/status");
    el.innerHTML = s.ready ? `<span class="pill state">Signed in &middot; Claude ${esc(s.model)}</span> <span>Build context: <b>${esc(prof().name)}</b> &middot; Path of Building and the crafting skill connected</span>`
      : `<span class="pill state bad">Not ready</span> <span class="err">${esc(s.reason)}</span> <button id="chatSetup" class="small">Connect Claude</button> <button id="chatCheck" class="small">Check again</button>`;
    $("#chatSend").disabled = !s.ready;
    if ($("#chatCheck")) { $("#chatCheck").onclick = chatStatus; $("#chatSetup").onclick = () => $("#openSetup").click(); }
  } catch (e) { el.innerHTML = `<span class="err">${esc(e.message)}</span>`; }
}
const chatFiles = [];   // files waiting to go out with the next message
const CHAT_EXT = /\.(png|jpe?g|webp|gif|pdf|txt|md|csv|json|xml|log)$/i, CHAT_MAX = 10 * 1024 * 1024, CHAT_MAX_FILES = 6;
function drawChatFiles(err) {
  $("#chatFiles").innerHTML = chatFiles.map((f, i) => `<span class="fchip">${f.img ? `<img src="${f.data}" alt="">` : ""}<span class="fn">${esc(f.name)}</span>
    <button type="button" class="small" data-rm="${i}" aria-label="Remove ${esc(f.name)}">Remove</button></span>`).join("")
    + (err ? `<span class="err small" role="alert">${esc(err)}</span>` : "");
  $$("#chatFiles [data-rm]").forEach(b => b.onclick = () => { chatFiles.splice(+b.dataset.rm, 1); drawChatFiles(); });
}
async function addChatFiles(list) {
  let err = "";
  for (const file of list) {
    const name = file.name || "screenshot.png";
    if (chatFiles.length >= CHAT_MAX_FILES) { err = `At most ${CHAT_MAX_FILES} files per message.`; break; }
    if (!CHAT_EXT.test(name)) { err = `"${name}" cannot be attached. Pictures, PDF and text files work.`; continue; }
    if (file.size > CHAT_MAX) { err = `"${name}" is larger than 10 MB.`; continue; }
    try {
      const data = await new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = () => rej(r.error); r.readAsDataURL(file); });
      chatFiles.push({ name, data, img: /^data:image\//.test(data) });
    } catch (e) { err = `"${name}" could not be read.`; }
  }
  drawChatFiles(err);
}
function addMsg(cls, text, files) {
  const d = document.createElement("div"); d.className = "msg " + cls;
  d.innerHTML = cls === "bot" ? '<div class="tools"></div><div class="text"></div>' : md(text)
    + ((files || []).length ? `<div class="atts">${files.map(f => f.img ? `<img src="${f.data}" alt="${esc(f.name)}">` : `<span class="fchip"><span class="fn">${esc(f.name)}</span></span>`).join("")}</div>` : "");
  $("#chatLog").appendChild(d); d.scrollIntoView({ block: "end" }); return d;
}
async function sendChat(ev) {
  ev.preventDefault();
  const input = $("#chatInput"), text = input.value.trim();
  if ((!text && !chatFiles.length) || $("#chatSend").disabled) return;
  const files = chatFiles.splice(0); drawChatFiles();
  input.value = ""; addMsg("user", text, files);
  const bot = addMsg("bot", ""), tools = $(".tools", bot), body = $(".text", bot);
  body.classList.add("spin");
  $("#chatSend").disabled = true;
  let full = ""; const seen = new Set();
  try {
    const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ profile: state.profile, message: text, session: localStorage.getItem(sessKey()),
        files: files.map(f => ({ name: f.name, data: f.data })) }) });
    if (!r.ok) throw new Error((await r.json()).error || r.statusText);
    const reader = r.body.getReader(), dec = new TextDecoder(); let buf = "";
    for (;;) {
      const { value, done } = await reader.read(); if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 2);
        if (!line.startsWith("data: ")) continue;
        const e = JSON.parse(line.slice(6));
        if (e.type === "text") full += e.text;
        else if (e.type === "break" && full && !full.endsWith("\n")) full += "\n\n";
        else if (e.type === "tool" && e.name !== "ToolSearch") { const n = toolName(e.name); if (!seen.has(n)) { seen.add(n); tools.insertAdjacentHTML("beforeend", `<span class="toolchip">${esc(n)}</span>`); } }
        else if (e.type === "session") localStorage.setItem(sessKey(), e.id);
        else if (e.type === "error") { full += `\n**Error:** ${e.text}`; localStorage.removeItem(sessKey()); }
        body.innerHTML = md(full.trim()); bot.scrollIntoView({ block: "end" });
      }
    }
  } catch (e) { body.innerHTML = `<span class="err">${esc(e.message)}</span>`; }
  body.classList.remove("spin"); $("#chatSend").disabled = false; input.focus();
}

// --------------------------------------------------------------------- nav --
const LOADERS = { overview: loadOverview, character: loadCharacter, guide: loadGuide, trials: loadTrials, waystones: loadWaystones, prices: loadPrices, crafting: loadCrafting, chat: chatStatus };
const TAB_NAMES = { overview: "Overview", character: "My character", guide: "Guide", trials: "Trials", waystones: "Waystones", prices: "Prices", crafting: "Crafting", chat: "Chat" };
function show(tab) {
  if (!LOADERS[tab]) tab = "overview";
  state.tab = tab;
  if (!state.profiles.length && tab !== "character") {   // first run: nothing to show before a build is added
    $$("#tabs a").forEach(a => { if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    $$(".tab").forEach(s => s.classList.toggle("on", s.id === tab));
    state.loaded[tab] = false;
    return welcome($("#" + tab));
  }
  $("#tip").style.display = "none";
  $$("#tabs a").forEach(a => { if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  $$(".tab").forEach(s => s.classList.toggle("on", s.id === tab));
  document.title = `${TAB_NAMES[tab]} - PoE2 Build Dashboard`;
  if (!state.loaded[tab]) { state.loaded[tab] = true; LOADERS[tab](); }
}
/** Every section has its own address (#trials, #prices, ...), so Back and bookmarks work. */
const go = tab => { if (location.hash.slice(1) === tab) show(tab); else location.hash = tab; };
window.addEventListener("hashchange", () => { show(location.hash.slice(1)); scrollTo(0, 0); $("#main").focus({ preventScroll: true }); });
function drawBuilds() {
  const html = state.profiles.map(p => `<div class="bRow"><button role="radio" data-p="${p.id}" aria-checked="${p.id === state.profile}">${esc(p.name)}</button>${p.added ? `<button class="bDel ghost" data-del="${p.id}" aria-label="Remove ${esc(p.name)} from the list" title="Remove from the list">&times;</button>` : ""}</div>`).join("");
  if (html !== state.buildsHtml) { state.buildsHtml = html; $("#builds").innerHTML = html; }   // keeps the focus while nothing changes
  $$("#builds .bDel").forEach(b => b.onclick = async e => {
    e.stopPropagation();
    const p = state.profiles.find(x => x.id === b.dataset.del);
    if (!p || !confirm(`Remove "${p.name}" from the list? Its Path of Building file is kept.`)) return;
    try { await post("/api/builds/remove", { id: p.id }); if (state.profile === p.id) state.profile = null; await loadProfiles(); show(state.tab); }
    catch (err) { alert(err.message); }
  });
  drawSetups();
  $$("#builds button[role=radio]").forEach(b => b.onclick = () => {
    if (b.dataset.p === state.profile) return;
    state.profile = b.dataset.p; localStorage.setItem("profile", state.profile);
    state.loaded = {}; state.plan = 0; $("#chatLog").innerHTML = ""; drawBuilds(); show(state.tab);
  });
}
const pollProfiles = () => loadProfiles().catch(() => { clearTimeout(state.setupTimer); state.setupTimer = setTimeout(pollProfiles, 8000); });
async function loadProfiles() {
  const d = await api("/api/profiles");
  const before = new Set(state.profiles.map(p => p.id));
  const wasEmpty = !state.profiles.length;
  state.profiles = d.profiles;
  state.setups = d.setups || []; state.pagesDir = d.pagesDir;
  if (!prof()) state.profile = (d.profiles[0] || {}).id || null;
  if (wasEmpty && d.profiles.length && before.size === 0 && state.started) { state.loaded = {}; show(state.tab); }
  drawBuilds();
  // a build that just finished setting up: say so in the rail
  const fresh = before.size ? d.profiles.filter(p => !before.has(p.id)) : [];
  fresh.forEach(p => { const b = $(`#builds button[data-p="${p.id}"]`); if (b) b.classList.add("fresh"); });
  clearTimeout(state.setupTimer);
  // always look again: a page saved in the folder can start a build at any moment
  const soon = state.setups.some(s => s.status === "running" || s.status === "needpage");
  state.setupTimer = setTimeout(pollProfiles, soon ? 3000 : 8000);
}
/* ---------- "Add a build" (left rail) ----------
   A link or Path of Building code, plus optional notes and extra sources. The guide builder agent makes the
   build file and a written guide (a few minutes); the build then joins the list and its chat uses everything. */
const STAGES = ["Reading the guide", "Claude is making the build", "Calculating it in Path of Building", "Writing Trial and Waystone advice"];
/** Progress of a build being made: which of the four parts it is in, the last thing done, and the time so far. */
function progress(s) {
  const n = s.stage || 1, min = Math.max(0, Math.floor((Date.now() / 1000 - s.started) / 60)), last = (s.steps || []).slice(-1)[0] || "Starting";
  return `<div class="pBar" role="progressbar" aria-label="Making the build" aria-valuemin="1" aria-valuemax="4" aria-valuenow="${n}">${STAGES.map((_, i) => `<i class="${i + 1 < n ? "on" : i + 1 === n ? "now" : ""}"></i>`).join("")}</div>
    <div class="pStage">Step ${n} of 4: ${esc(STAGES[n - 1])}</div>
    <div class="pLast">${esc(last)} · ${min < 1 ? "less than a minute" : min + " min"} so far</div>`;
}
function drawSetups() {
  const el = $("#setups"); if (!el) return;
  const html = (state.setups || []).map(s => {
    const run = s.status === "running", wait = s.status === "needpage";
    return `<div class="setup ${run ? "run" : wait ? "wait" : "bad"}" title="${esc((s.steps || []).join("\n"))}">
      <div class="sName">${run ? '<span class="spin"></span>' : ""}${esc(s.name)}</div>
      <div class="sStep small">${run ? progress(s) : wait ? `${esc(s.error)} <button class="linkBtn sPage" data-job="${s.id}">Save the guide page</button> and the build goes on by itself.` : `<span class="err">${esc(s.error || "Could not set it up.")}</span>`}</div>
      <button class="ghost sDel" data-job="${s.id}">${run ? "Stop" : "Remove"}</button></div>`;
  }).join("");
  const running = state.setups.find(s => s.status === "running"), isNew = running && state.shown !== running.id;
  state.shown = running ? running.id : null;
  if (html !== state.setupsHtml) { state.setupsHtml = html; el.innerHTML = html; }     // keeps the focus while nothing changes
  if (isNew) $(".setup.run", el).scrollIntoView({ block: "nearest" });
  $$(".sPage", el).forEach(b => b.onclick = () => pageDialog(b.dataset.job));
  // a build that just started waiting for its page: show the steps once, and close them when it goes on
  const waits = state.setups.filter(s => s.status === "needpage").map(s => s.id), dlg = $("#pageDlg");
  state.asked = state.asked || new Set();
  if (dlg.open && !waits.includes(dlg.dataset.job)) pageRunning(dlg.dataset.job);
  else if (dlg.open && $("#pgAsk").hidden) pageDialog(dlg.dataset.job);       // that page could not be read: ask again
  const next = waits.find(id => !state.asked.has(id));
  if (next && !document.querySelector("dialog[open]")) pageDialog(next);
  $$("#setups .sDel", el).forEach(b => b.onclick = async () => {
    if (b.textContent === "Stop" && !confirm("Stop setting up this build?")) return;
    try { await post("/api/builds/remove", { job: b.dataset.job }); await loadProfiles(); } catch (err) { alert(err.message); }
  });
}
/** The same window once the page was found: how far the build is, then a button to open it. */
function pageRunning(id) {
  const dlg = $("#pageDlg"), s = state.setups.find(x => x.id === id), p = state.profiles.find(x => x.id === "b" + id);
  if (!s && !p) return dlg.close();        // removed
  const bad = s && s.status !== "running";
  $("#pgAsk").hidden = true; $("#pgRun").hidden = false; dlg.setAttribute("aria-labelledby", "pgRunTitle");
  $("#pgRunTitle").textContent = s ? (bad ? "The build was not added" : `Making ${s.name}`) : `${p.name} is ready`;
  const h = !s ? "" : bad ? `<span class="err">${esc(s.error || "Could not set it up.")}</span>` : progress(s);
  if ($("#pgProg").innerHTML !== h) $("#pgProg").innerHTML = h;
  $("#pgRunNote").textContent = !s ? "It is in the list on the left." : bad ? "" : "This usually takes 5 to 10 minutes. You can close this window: the progress stays in the left column.";
  $("#pgShow").hidden = !!s || !p;
  $("#pgShow").onclick = () => { dlg.close(); const b = $(`#builds button[data-p="${p.id}"]`); if (b) b.click(); go("overview"); };
  $("#pgHide").onclick = $(".dlgX", $("#pgRun")).onclick = () => dlg.close();
}
/** The steps for saving a guide page the app may not read itself. The server watches the folder. */
function pageDialog(id) {
  const s = state.setups.find(x => x.id === id), dlg = $("#pageDlg"), msg = $("#pgMsg"); if (!s) return;
  state.asked.add(id); dlg.dataset.job = id;
  $("#pgAsk").hidden = false; $("#pgRun").hidden = true; dlg.setAttribute("aria-labelledby", "pgTitle");
  const err = e => { msg.innerHTML = `<span class="err">${esc(e.message)}</span>`; };
  const go = async body => { msg.textContent = ""; $("#pgSaved").disabled = true; try { await post("/api/builds/page", { job: id, ...body }); await loadProfiles(); } catch (e) { err(e); } $("#pgSaved").disabled = false; };
  msg.textContent = ""; $("#pgFile").value = "";
  $("#pgTitle").textContent = `Save the guide page: ${s.name}`;
  $("#pgWhy").textContent = s.error || ""; $("#pgDir").textContent = state.pagesDir || "";
  $("#pgOpen").disabled = !s.pageLink; $("#pgOpen").onclick = () => window.open(s.pageLink, "_blank", "noopener");
  $("#pgCopy").onclick = async () => { try { await navigator.clipboard.writeText(state.pagesDir); msg.textContent = "Path copied."; } catch { getSelection().selectAllChildren($("#pgDir")); msg.textContent = "Press Ctrl+C to copy the path."; } };
  $("#pgFolder").onclick = () => post("/api/builds/page", { folder: true }).catch(err);
  $("#pgFile").onchange = async e => { const f = e.target.files[0]; if (f) go({ page: await f.text(), pageName: f.name }); };
  $("#pgSaved").onclick = () => go({ saved: true });
  $("#pgSkip").onclick = () => go({ skip: true });
  $(".dlgX", $("#pgAsk")).onclick = () => dlg.close();
  if (!dlg.open) dlg.showModal();
}
function addTab(t) {
  [["B", "abTabB", "abPaneB"], ["X", "abTabX", "abPaneX"]].forEach(([k, tab, pane]) => {
    const on = k === t;
    $("#" + tab).classList.toggle("on", on); $("#" + tab).setAttribute("aria-selected", on); $("#" + tab).tabIndex = on ? 0 : -1;
    $("#" + pane).hidden = !on;
  });
}
function wireAddBuild() {
  const dlg = $("#addDlg");
  const close = () => dlg.close();
  $("#addBuild").onclick = () => { $("#abMsg").textContent = ""; $("#abGo").disabled = false; addTab("B"); dlg.showModal(); $("#abSrc").focus(); };
  $(".dlgX", dlg).onclick = close; $(".abCancel", dlg).onclick = close;
  $("#abTabB").onclick = () => addTab("B"); $("#abTabX").onclick = () => addTab("X");
  $(".abTabs").onkeydown = e => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { const t = $("#abTabB").getAttribute("aria-selected") === "true" ? "X" : "B"; addTab(t); $(t === "B" ? "#abTabB" : "#abTabX").focus(); } };
  $(".abForm", dlg).onsubmit = async e => {
    e.preventDefault();
    const src = $("#abSrc").value.trim(), msg = $("#abMsg"), file = $("#abPage").files[0];
    if (!src && !file) { addTab("B"); msg.innerHTML = '<span class="err">Paste a build link or a Path of Building code.</span>'; $("#abSrc").focus(); return; }
    $("#abGo").disabled = true; msg.innerHTML = '<span class="spin">Starting</span>';
    try {
      await post("/api/builds/new", { source: src, page: file ? await file.text() : "", pageName: file ? file.name : "", name: $("#abName").value, notes: $("#abNotes").value, sources: $("#abSources").value });
      ["#abSrc", "#abName", "#abNotes", "#abSources", "#abPage"].forEach(s => $(s).value = "");
      close(); await loadProfiles();
    } catch (err) { msg.innerHTML = `<span class="err">${esc(err.message)}</span>`; $("#abGo").disabled = false; loadProfiles().catch(() => {}); }
  };
}
/** Tells the dashboard this tab is open. It stops itself a few seconds after its last tab is closed. */
function keepAlive() {
  let fails = 0;
  const es = new EventSource("/api/alive");
  es.onmessage = () => { fails = 0; $("#gone").hidden = true; };
  es.onerror = () => { if (++fails >= 3) $("#gone").hidden = false; };
}
/* ---------- trade search for one item ----------
   The scale button on an item opens this panel: one row per modifier with a min / max slider that starts at
   the build's value, then "Search on trade" opens the official trade site with those filters. */
const TP = { item: null, data: null, opener: null, last: null };
const numStep = v => (Math.abs(v) < 10 && !Number.isInteger(v) ? 0.01 : 1);
const fmtN = v => String(Math.round(v * 100) / 100);
// Slider ends: the line's real possible values when Path of Building knows them (unique roll range, or the tiers
// this base can roll at its item level), otherwise a guess around the build's value.
function rowBounds(v, rg) {
  if (rg && rg.hi > rg.lo) return { lo: Math.min(rg.lo, v), hi: Math.max(rg.hi, v) };
  if (rg && rg.hi === rg.lo && rg.lo === v) return { lo: v, hi: v };
  const a = Math.abs(v), top = a <= 1 ? 2 : a <= 10 ? Math.ceil(a * 2) : Math.ceil(a * 1.6 / 5) * 5;
  return v < 0 ? { lo: -top, hi: 0 } : { lo: 0, hi: top };
}
// the build's value is the limit to beat: a minimum, or for "reduced" lines (negative numbers) a maximum
function startRow(m) {
  if (!m.numeric) { m.min = m.max = null; return; }
  if (m.value < 0) { m.min = null; m.max = m.value; } else { m.min = m.value; m.max = null; }
}
async function openTrade(key, opener) {
  const g = TRADE_ITEMS.get(key); if (!g) return;
  const el = $("#tradePanel");
  TP.item = g; TP.opener = opener; TP.last = null;
  el.hidden = false; document.body.classList.add("tpOpen");
  el.innerHTML = `<div class="tpHead"><h2 id="tpTitle" tabindex="-1">${esc(g.title || g.baseName || g.slot)}</h2>
    <button type="button" class="ghost tpClose" aria-label="Close">&times;</button></div><div class="tpBody"><div class="loading" role="status"><span class="spin">Matching the modifiers to trade filters</span></div></div>`;
  $(".tpClose", el).onclick = closeTrade;
  $("#tpTitle").focus();
  try {
    TP.data = await post("/api/trade/mods", { item: g });
    if (TP.item !== g) return;
    TP.data.mods.forEach(m => { startRow(m); const b = m.numeric ? rowBounds(m.value, m.range) : null; m.lo = b && b.lo; m.hi = b && b.hi; });
    drawTrade();
  } catch (e) { $(".tpBody", el).innerHTML = `<div class="err" role="alert">${esc(e.message)}</div>`; }
}
function closeTrade() {
  const el = $("#tradePanel"); el.hidden = true; el.innerHTML = ""; document.body.classList.remove("tpOpen");
  TP.item = TP.data = null;
  if (TP.opener && document.body.contains(TP.opener)) TP.opener.focus();
}
function drawTrade() {
  const el = $("#tradePanel"), d = TP.data, g = TP.item;
  const kindTag = { rune: "rune", implicit: "implicit", enchant: "enchant", fractured: "fractured", desecrated: "desecrated", crafted: "crafted" };
  const rows = d.mods.map((m, i) => {
    const tag = kindTag[m.kind] ? `<span class="tpKind k-${m.kind}">${kindTag[m.kind]}</span>` : "";
    const rg = m.range, open = (k) => (m[k] ?? (rg ? fmtN(k === "min" ? m.lo : m.hi) : ""));
    const abs = (a, b) => (b <= 0 ? `${fmtN(-b)}–${fmtN(-a)} (reduced)` : `${fmtN(a)}–${fmtN(b)}`);
    const possible = !rg ? "" : rg.src === "roll" ? `Rolls ${abs(rg.lo, rg.hi)} on this unique`
      : `${abs(rg.lo, rg.hi)} possible on this base${rg.ilvl ? ` at item level ${rg.ilvl}` : " (any item level)"}${rg.top ? `, top tier from item level ${rg.top}` : ""}`;
    const fixed = m.numeric && m.lo === m.hi;
    const slider = m.numeric && m.matched && fixed ? `<div class="tpPossible small dim">Fixed value: always ${fmtN(Math.abs(m.value))} on this item.</div>`
      : m.numeric && m.matched ? `${possible ? `<div class="tpPossible small dim">${possible}</div>` : ""}<div class="tpRange">
        <label class="vh" for="tpMin${i}">Minimum</label><input id="tpMin${i}" class="tpNum" type="number" step="${numStep(m.value)}" data-i="${i}" data-k="min" value="${open("min")}" placeholder="min">
        <div class="dual" style="--a:${(((m.min ?? m.lo) - m.lo) / (m.hi - m.lo)) * 100}%;--b:${(((m.max ?? m.hi) - m.lo) / (m.hi - m.lo)) * 100}%">
          <input type="range" aria-label="Minimum for ${esc(m.text)}" min="${m.lo}" max="${m.hi}" step="${numStep(m.value)}" value="${m.min ?? m.lo}" data-i="${i}" data-k="min">
          <input type="range" aria-label="Maximum for ${esc(m.text)}" min="${m.lo}" max="${m.hi}" step="${numStep(m.value)}" value="${m.max ?? m.hi}" data-i="${i}" data-k="max">
        </div>
        <label class="vh" for="tpMax${i}">Maximum</label><input id="tpMax${i}" class="tpNum" type="number" step="${numStep(m.value)}" data-i="${i}" data-k="max" value="${open("max")}" placeholder="max">
      </div>` : "";
    return `<div class="tpRow${m.matched ? "" : " off"}${m.on ? " on" : ""}">
      <label class="tpChk"><input type="checkbox" data-on="${i}" ${m.on ? "checked" : ""} ${m.matched ? "" : "disabled"}>
        <span class="tpTxt">${esc(m.text)} ${tag}</span></label>
      ${m.matched ? slider : `<div class="small dim">${esc(m.note || "")}</div>`}</div>`;
  }).join("");
  const unique = d.unique;
  $(".tpBody", el).innerHTML = `
    <div class="tpMeta"><span class="${rcls(g.rarity)} tpBase">${esc(g.baseName || "")}</span>
      <span class="small dim">${esc(d.categoryLabel || "")}${unique ? " &middot; this unique by name" : ""} &middot; ${esc(d.league)}</span></div>
    <div class="tpOpts">
      ${unique ? "" : `<label class="pick"><input type="checkbox" id="tpBase" checked> Same base type (${esc(g.baseName || "")})</label>`}
      <label class="pick">Sellers<select id="tpStatus"><option value="online">Online</option><option value="securable">Instant buyout</option><option value="any">Any</option></select></label>
    </div>
    <p class="small dim tpHint">Each slider starts at this build's value; the left handle is the minimum, the right one the maximum (far left = no minimum, far right = no maximum). "Reduced" lines count as negative numbers, so for them the build's value is the maximum. Runes, implicits and enchants start unticked because a buyer can change them or they come with the base.</p>
    <div class="tpRows">${rows}</div>`;
  if (!$(".tpFoot", el)) el.insertAdjacentHTML("beforeend", `<div class="tpFoot"><div class="tpMsg small" aria-live="polite"></div>
    <div class="row"><button type="button" class="ghost tpReset">Reset to build values</button><a class="btn primary tpGo" href="#" target="_blank" rel="noopener noreferrer">Search on trade</a></div></div>`);
  wireTrade();
}
function wireTrade() {
  const el = $("#tradePanel"), d = TP.data;
  const setRow = (i) => {
    const m = d.mods[i], row = $$(".tpRow", el)[i];
    const dual = $(".dual", row); if (!dual) return;
    dual.style.setProperty("--a", (((m.min ?? m.lo) - m.lo) / (m.hi - m.lo)) * 100 + "%");
    dual.style.setProperty("--b", (((m.max ?? m.hi) - m.lo) / (m.hi - m.lo)) * 100 + "%");
    const [rmin, rmax] = $$("input[type=range]", dual);
    rmin.value = m.min ?? m.lo; rmax.value = m.max ?? m.hi;
    $("input.tpNum[data-k=min]", row).value = m.min ?? (m.range ? fmtN(m.lo) : ""); $("input.tpNum[data-k=max]", row).value = m.max ?? (m.range ? fmtN(m.hi) : "");
  };
  $$("input[data-on]", el).forEach(cb => cb.onchange = () => { const m = d.mods[+cb.dataset.on]; m.on = cb.checked; cb.closest(".tpRow").classList.toggle("on", cb.checked); });
  $$(".dual input[type=range]", el).forEach(r => r.oninput = () => {
    const m = d.mods[+r.dataset.i], v = +r.value;
    if (r.dataset.k === "min") m.min = v <= m.lo ? null : Math.min(v, m.max ?? m.hi);   // far left = no minimum
    else m.max = v >= m.hi ? null : Math.max(v, m.min ?? m.lo);
    if (!m.on) { m.on = true; $(`input[data-on="${r.dataset.i}"]`, el).checked = true; r.closest(".tpRow").classList.add("on"); }
    setRow(+r.dataset.i);
  });
  $$("input.tpNum", el).forEach(n => n.onchange = () => {
    const m = d.mods[+n.dataset.i]; let v = n.value === "" ? null : +n.value;
    // typing the end of the possible range is the same as leaving that end open
    if (v != null && m.range && ((n.dataset.k === "min" && v <= m.lo) || (n.dataset.k === "max" && v >= m.hi))) v = null;
    m[n.dataset.k] = v;
    if (v != null) { m.lo = Math.min(m.lo, v); m.hi = Math.max(m.hi, v); $$(`.tpRow:nth-child(${+n.dataset.i + 1}) input[type=range]`, el).forEach(r => { r.min = m.lo; r.max = m.hi; }); }
    setRow(+n.dataset.i);
  });
  $(".tpReset", el).onclick = () => { d.mods.forEach(m => { startRow(m); m.on = m.matched && !["rune", "implicit", "enchant"].includes(m.kind); }); drawTrade(); };
  $$("#tpBase, #tpStatus", el).forEach(x => x.onchange = updateTradeLink);
  el.oninput = el.onchange = () => updateTradeLink();   // any slider, box or tick
  updateTradeLink();
}
// The search goes in the link itself (the trade site reads ?q=<search as JSON>), as Mobalytics and other build
// sites do: the browser runs it on click, so nothing waits on the dashboard or its request limit.
function tradeHref() {
  const d = TP.data, el = $("#tradePanel");
  const q = { status: { option: $("#tpStatus", el).value } }, tf = {};
  if (d.unique) { q.name = d.title; tf.rarity = { option: "unique" }; }
  else {
    tf.rarity = { option: "nonunique" };
    if ($("#tpBase", el) && $("#tpBase", el).checked && d.baseName) q.type = d.baseName;
  }
  if (d.category && !q.type) tf.category = { option: d.category };
  q.filters = { type_filters: { filters: tf } };
  const filters = d.mods.filter(m => m.on && m.matched && m.ids.length).map(m => {
    const id = m.ids[0];   // the line's own kind (explicit, fractured, desecrated, rune ...)
    if (id.includes("|")) { const [base, opt] = id.split("|"); return { id: base, value: { option: /^\d+$/.test(opt) ? +opt : opt }, disabled: false }; }
    const v = {};
    if (m.min != null && m.min !== "") v.min = +m.min;
    if (m.max != null && m.max !== "") v.max = +m.max;
    return Object.keys(v).length ? { id, value: v, disabled: false } : { id, disabled: false };
  });
  q.stats = [{ type: "and", filters, disabled: false }];
  return `https://www.pathofexile.com/trade2/search/poe2/${encodeURIComponent(d.league)}?q=${encodeURIComponent(JSON.stringify({ query: q, sort: { price: "asc" } }))}`;
}
function updateTradeLink() {
  const el = $("#tradePanel"), go = $(".tpGo", el); if (!go || !TP.data) return;
  go.href = tradeHref();
  const n = TP.data.mods.filter(m => m.on && m.matched).length;
  $(".tpMsg", el).textContent = n ? `${n} line${n === 1 ? "" : "s"} in the search.` : (TP.data.unique ? "Searching this unique by name only." : "No lines ticked: the search is the base type alone.");
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-trade]");
  if (b) { e.preventDefault(); e.stopPropagation(); openTrade(b.dataset.trade, b); }
});
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("#tradePanel").hidden) closeTrade(); });

/* ---------- setup ----------
   What the dashboard needs on this PC, with a button for each thing the user has to do. */
const setupRow = (ok, need, name, where, fix, acts) => `<li class="hc ${ok ? "ok" : need ? "bad" : "warn"}"><b>${ok ? "OK" : need ? "Missing" : "Optional"}</b> ${esc(name)}${where ? ` <span class="small dim">${esc(where)}</span>` : ""}
  ${ok ? "" : `<div class="small">${esc(fix)}</div>`}${acts ? `<div class="row gap">${acts}</div>` : ""}</li>`;
const setupBtn = (what, label, primary) => `<button type="button" class="${primary ? "primary" : "small"}" data-setup="${what}">${label}</button>`;
const SETUP_LABEL = { ytdlp: "Install yt-dlp", ffmpeg: "Install ffmpeg", git: "Install Git" };
async function drawSetup(el) {
  const list = $(".setupList", el);
  try {
    const h = await api("/api/health"), c = h.chat;
    const act = x => x.act === "pob" ? setupBtn("pob", x.ok ? "Change folder" : "Select folder", !x.ok)
      : x.act === "builds" ? setupBtn("builds", x.ok ? "Change folder" : "Select folder") : !x.ok && SETUP_LABEL[x.act] ? setupBtn(x.act, SETUP_LABEL[x.act]) : "";
    const claude = setupRow(c.ready, true, "Claude" + (c.ready ? `: connected (model ${c.model})` : ""), "",
      c.needsInstall ? "The chat, the DPS and the build setup use Claude Code with your own Claude plan. Install it, then sign in."
        : c.needsLogin ? "Sign in with your Claude account. Anthropic's own page opens in your browser; the dashboard never sees your login." : c.reason || "",
      c.ready ? "" : c.needsInstall ? setupBtn("claude", "Install Claude Code", true) : c.needsLogin ? setupBtn("login", "Connect Claude", true) : "");
    const need = h.checks.filter(x => x.need || x.act === "builds"), extra = h.checks.filter(x => !need.includes(x));
    list.innerHTML = `<ul class="health">${need.slice(0, 1).map(x => setupRow(x.ok, x.need, x.name, x.where, x.fix, act(x))).join("")}${claude}
      ${need.slice(1).map(x => setupRow(x.ok, x.need, x.name, x.where, x.fix, act(x))).join("")}</ul>
      <details class="setupMore"><summary>Extra tools (${extra.filter(x => x.ok).length} of ${extra.length} ready)</summary><ul class="health">${extra.map(x => setupRow(x.ok, x.need, x.name, x.where, x.fix, act(x))).join("")}</ul></details>
      <p class="small dim">League: ${esc(h.league)}</p><p class="setupMsg small" role="status"></p><button type="button" class="small setupCheck">Check again</button>`;
    $(".setupCheck", list).onclick = () => { list.innerHTML = '<span class="spin">Checking</span>'; drawSetup(el); };
    $$("[data-setup]", list).forEach(b => b.onclick = () => runSetup(el, b, h));
    return h;
  } catch (e) { list.innerHTML = `<span class="err">${esc(e.message)}</span>`; }
}
async function runSetup(el, b, h) {
  const what = b.dataset.setup, msg = $(".setupMsg", el);
  try {
    if (what === "pob" || what === "builds") {
      const now = h.checks.find(x => x.act === what).where, win = window.pywebview && window.pywebview.api;
      const path = win ? await win.pick_folder(now) : prompt(what === "pob" ? "Path of Building (PoE2) folder" : "Folder with your builds", now);
      if (!path) return;
      await post("/api/setup", { folder: what, path });
      await loadProfiles(); await drawSetup(el);
      return;
    }
    await post("/api/setup", { run: what });
    msg.innerHTML = `<span class="spin">${what === "login" ? "Sign in on the page that opened, then come back here" : "Follow the window that opened"}</span>`;
    // look again every few seconds until it is done (10 minutes at most)
    const key = what === "login" || what === "claude" ? null : what;
    for (let i = 0; i < 150 && el.isConnected && msg.isConnected; i++) {
      await new Promise(r => setTimeout(r, 4000));
      const n = await api("/api/health").catch(() => null); if (!n) continue;
      const done = key ? n.checks.find(x => x.act === key).ok : what === "login" ? n.chat.ready : !n.chat.needsInstall;
      if (done) { if (msg.isConnected) await drawSetup(el); return; }
    }
  } catch (e) { msg.innerHTML = `<span class="err">${esc(e.message)}</span>`; }
}
/** First run (no build yet): connect everything, then add a build. */
async function welcome(el) {
  el.innerHTML = pageHead("Welcome", "Connect Path of Building and Claude, then add a build.")
    + `<section class="card"><h2>1. Set up</h2><div class="setupList"><span class="spin">Checking</span></div></section>
      <section class="card"><h2>2. Add your first build</h2><p>Paste a guide link (Maxroll, poe.ninja, pobb.in, a YouTube video ...) or a Path of Building export code, and optionally notes for the chat. The dashboard sets it up once (a few minutes): Path of Building's numbers, a written guide, and Trial and Waystone advice for that build.</p>
      <p><button class="primary" id="welcomeAdd">Add a build</button></p>
      <p class="small dim">Your own characters: <b>My character</b> lists the builds saved in Path of Building on this PC and can import a character from poe.ninja.</p></section>`;
  $("#welcomeAdd", el).onclick = () => $("#addBuild").click();
  drawSetup(el);
}
function wireSetup() {
  const d = $("#setupDlg");
  $("#openSetup").onclick = () => { $(".setupList", d).innerHTML = '<span class="spin">Checking</span>'; d.showModal(); drawSetup(d); };
  $(".dlgX", d).onclick = () => d.close();
  api("/api/app").then(a => {
    $("#appVer").textContent = "Version " + a.version;
    if (a.update) $("#appUpdate").innerHTML = `<a href="${esc(a.update.url)}" target="_blank" rel="noopener">Version ${esc(a.update.version)} is available</a>`;
  }).catch(() => {});
}
async function init() {
  keepAlive();
  wireAddBuild(); wireSetup();
  try { await loadProfiles(); } catch (e) { return failed($("#overview"), e); }
  $("#chatForm").onsubmit = sendChat;
  $("#chatInput").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#chatForm").requestSubmit(); } };
  $("#chatNew").onclick = () => { localStorage.removeItem(sessKey()); $("#chatLog").innerHTML = ""; chatFiles.length = 0; drawChatFiles(); };
  $("#chatAttach").onclick = () => $("#chatFile").click();
  $("#chatFile").onchange = e => { addChatFiles([...e.target.files]); e.target.value = ""; };
  $("#chatInput").addEventListener("paste", e => { const fs = [...((e.clipboardData || {}).files || [])]; if (fs.length) { e.preventDefault(); addChatFiles(fs); } });
  const drop = $("#chat"), hasFiles = e => [...(e.dataTransfer ? e.dataTransfer.types : [])].includes("Files");
  drop.addEventListener("dragover", e => { if (hasFiles(e)) { e.preventDefault(); $("#chatForm").classList.add("drop"); } });
  drop.addEventListener("dragleave", e => { if (!drop.contains(e.relatedTarget)) $("#chatForm").classList.remove("drop"); });
  drop.addEventListener("drop", e => { if (hasFiles(e)) { e.preventDefault(); $("#chatForm").classList.remove("drop"); addChatFiles([...e.dataTransfer.files]); } });
  if (state.profile) api("/api/prices?profile=" + state.profile).then(d => { state.rates = d.rates; }).catch(() => {});
  state.started = true;
  show(location.hash.slice(1) || "overview");
}
init();
