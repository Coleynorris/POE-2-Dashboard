"use strict";
/* Passive tree view. Positions, names and pictures come from Path of Building's own tree data on this PC. */
const PT = { graphs: {}, imgs: {} };

function ptImage(ver, file) {
  const k = ver + "/" + file;
  if (!PT.imgs[k]) PT.imgs[k] = new Promise(res => { const im = new Image(); im.onload = () => res(im); im.onerror = () => res(null); im.src = `/tree-art/${ver}/${file}`; });
  return PT.imgs[k];
}

function ptPrep(g) {
  g.byId = new Map(g.nodes.map(n => [n.id, n]));
  g.spriteOf = {};
  for (const [file, m] of Object.entries(g.sprites || {})) for (const [name, c] of Object.entries(m)) g.spriteOf[name] = [file, c[0], c[1], c[2], c[3]];
  const R = g.orbitRadii || [], seen = new Set();
  g.links = [];
  for (const n of g.nodes) for (const [oid, orbit] of (Array.isArray(n.c) ? n.c : [])) {
    const m = g.byId.get(oid);
    if (!m) continue;
    const k = n.id < oid ? n.id + ":" + oid : oid + ":" + n.id;
    if (seen.has(k)) continue;
    seen.add(k);
    const L = { a: n, b: m };
    if (orbit !== 0 && R[Math.abs(orbit)]) {
      const r = R[Math.abs(orbit)], dx = m.x - n.x, dy = m.y - n.y, dist = Math.hypot(dx, dy);
      if (dist && dist < r * 2) {
        const perp = Math.sqrt(r * r - dist * dist / 4) * (orbit > 0 ? 1 : -1);
        L.cx = n.x + dx / 2 + perp * (dy / dist); L.cy = n.y + dy / 2 - perp * (dx / dist); L.r = r;
      }
    } else if (n.g === m.g && n.o === m.o && R[n.o] && n.ang != null) {
      const r = R[n.o];
      L.cx = n.x - Math.sin(n.ang) * r; L.cy = n.y + Math.cos(n.ang) * r; L.r = r;
    }
    if (L.r) {
      L.a1 = Math.atan2(n.y - L.cy, n.x - L.cx); L.a2 = Math.atan2(m.y - L.cy, m.x - L.cx);
      let d = L.a2 - L.a1;
      while (d > Math.PI) d -= 2 * Math.PI;
      while (d < -Math.PI) d += 2 * Math.PI;
      L.ccw = d < 0;
    }
    g.links.push(L);
  }
  return g;
}

function ptGraph(pid, ver) {
  if (!PT.graphs[ver]) PT.graphs[ver] = api("/api/treegraph?profile=" + encodeURIComponent(pid)).then(ptPrep).catch(e => { delete PT.graphs[ver]; throw e; });
  return PT.graphs[ver];
}

const PT_COL = { both: "#ffb14a", mine: "#5fb0f5", theirs: "#f0584a", one: "#ffb14a", off: "#4a443c" };

/**
 * Draw a passive tree into `wrap`.
 * a: tree state of the build shown (from the overview). b: optional second build, for the compare colours.
 */
async function mountTree(wrap, pid, a, b) {
  wrap.innerHTML = `<div class="note"><span class="spin">Loading the passive tree</span></div>`;
  let g;
  try { g = await ptGraph(pid, a.version); } catch (e) { wrap.innerHTML = `<div class="err">${esc(e.message)}</div>`; return; }
  if (b && b.version !== a.version) b = null;
  const ver = g.version;
  const hiddenA = new Set(a.hidden || []), hiddenB = b ? new Set(b.hidden || []) : null;
  const ascs = new Set([a.ascendancy, a.secondary, b && b.ascendancy, b && b.secondary].filter(Boolean));
  const A = a.alloc || {}, B = b ? (b.alloc || {}) : null;
  const vis = g.nodes.filter(n => n.t !== "ClassStart" && !(hiddenA.has(n.id) && (!hiddenB || hiddenB.has(n.id))) && (!n.a || ascs.has(n.a)));
  const visSet = new Set(vis.map(n => n.id));
  const stateOf = id => { const x = A[id], y = B && B[id]; return B ? (x && y ? "both" : x ? "mine" : y ? "theirs" : "off") : (x ? "one" : "off"); };
  const links = g.links.filter(L => visSet.has(L.a.id) && visSet.has(L.b.id));
  const linkState = L => {
    const s1 = stateOf(L.a.id), s2 = stateOf(L.b.id);
    if (s1 === "off" || s2 === "off") return "off";
    if (!B) return "one";
    const mine = A[L.a.id] && A[L.b.id], theirs = B[L.a.id] && B[L.b.id];
    return mine && theirs ? "both" : mine ? "mine" : theirs ? "theirs" : "off";
  };
  for (const L of links) L.st = linkState(L);

  wrap.innerHTML = `<div class="ptree"><canvas></canvas>
    <div class="ptbtns"><button class="small ghost" data-f="build">Fit build</button><button class="small ghost" data-f="asc">Ascendancy</button><button class="small ghost" data-f="all">Whole tree</button>
      <button class="small ghost" data-z="1.35" aria-label="Zoom in">+</button><button class="small ghost" data-z="0.74" aria-label="Zoom out">&minus;</button>
      <button class="small ghost" data-x="full" aria-pressed="false">Full screen</button></div>
    ${B ? `<div class="ptleg"><span><i style="background:${PT_COL.both}"></i>both</span><span><i style="background:${PT_COL.mine}"></i>only yours</span><span><i style="background:${PT_COL.theirs}"></i>only the target</span></div>` : ""}
    <div class="pthint">drag to move &middot; scroll to zoom &middot; hover a passive</div></div>`;
  const box = $(".ptree", wrap), cv = $("canvas", wrap), ctx = cv.getContext("2d");
  const view = { s: 0.05, x: 0, y: 0 };
  let W = 0, H = 0, dpr = 1, hover = null, raf = 0, touched = false;
  const imgs = {};
  const need = new Set(["skills.webp", "frame.webp"]);
  const cls = g.classes[a.class] || {};
  const bgName = n => (g.spriteOf[n] || [])[0];
  const centre = (cls.asc && cls.asc[a.ascendancy] && cls.asc[a.ascendancy].bg && cls.asc[a.ascendancy].bg.image) || (cls.bg && cls.bg.image);
  if (centre && bgName(centre)) need.add(bgName(centre));
  for (const f of need) ptImage(ver, f).then(im => { imgs[f] = im; draw(); });

  const sx = x => (x - view.x) * view.s + W / 2, sy = y => (y - view.y) * view.s + H / 2;
  function resize() {
    dpr = window.devicePixelRatio || 1; W = box.clientWidth; H = box.clientHeight;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    if (!touched) fit("build", true); else draw();
  }
  function fit(kind, auto) {
    if (!auto) touched = true;
    if (!W || !H) return;
    let pts = kind === "all" ? vis.filter(n => !n.a) : kind === "asc" ? vis.filter(n => n.a && (n.a === a.ascendancy || n.a === a.secondary))
      : vis.filter(n => !n.a && stateOf(n.id) !== "off");
    if (!pts.length) pts = vis.filter(n => !n.a);
    if (!pts.length) return;
    const xs = pts.map(n => n.x), ys = pts.map(n => n.y);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    view.x = (x0 + x1) / 2; view.y = (y0 + y1) / 2;
    view.s = Math.min(1.2, Math.min(W / (x1 - x0 + 900), H / (y1 - y0 + 900)));
    draw();
  }
  function sprite(name, cx, cy, half, alpha) {
    const sp = g.spriteOf[name], im = sp && imgs[sp[0]];
    if (!im) return false;
    if (alpha != null) ctx.globalAlpha = alpha;
    ctx.drawImage(im, sp[1], sp[2], sp[3], sp[4], cx - half, cy - half, half * 2, half * 2);
    if (alpha != null) ctx.globalAlpha = 1;
    return true;
  }
  const info = n => A[n.id] || (B && B[n.id]) || null;
  function draw() { cancelAnimationFrame(raf); raf = requestAnimationFrame(paint); }
  function paint() {
    if (!W || !H) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#0a0a0c"; ctx.fillRect(0, 0, W, H);
    const s = view.s;
    // class art in the middle of the tree
    if (centre && cls.bg) sprite(centre, sx((cls.bg.x || 0)), sy((cls.bg.y || 0)), (cls.bg.width || 1500) * s, 0.9);
    // and behind the ascendancy's own passives
    for (const st of [a, b]) {
      const ab = st && cls.asc && cls.asc[st.ascendancy] && cls.asc[st.ascendancy].bg;
      if (ab && ab.image && (st === a || st.ascendancy !== a.ascendancy)) sprite(ab.image, sx(ab.x), sy(ab.y), (ab.width || 1500) * s, 0.5);
    }
    // connections
    const pad = 200 * s + 20, inView = (x, y) => x > -pad && x < W + pad && y > -pad && y < H + pad;
    ctx.lineCap = "round";
    for (const pass of ["off", "on"]) for (const L of links) {
      if ((L.st === "off") !== (pass === "off")) continue;
      const x1 = sx(L.a.x), y1 = sy(L.a.y), x2 = sx(L.b.x), y2 = sy(L.b.y);
      if (!inView(x1, y1) && !inView(x2, y2)) continue;
      ctx.strokeStyle = PT_COL[L.st];
      ctx.globalAlpha = L.st === "off" ? 0.55 : 1;
      ctx.lineWidth = Math.max(L.st === "off" ? 0.6 : 1.6, (L.st === "off" ? 9 : 16) * s);
      ctx.beginPath();
      if (L.r) ctx.arc(sx(L.cx), sy(L.cy), L.r * s, L.a1, L.a2, L.ccw); else { ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); }
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    // nodes
    for (const pass of ["off", "on"]) for (const n of vis) {
      const st = stateOf(n.id);
      if ((st === "off") !== (pass === "off")) continue;
      const x = sx(n.x), y = sy(n.y);
      if (!inView(x, y)) continue;
      const on = st !== "off", inf = info(n);
      let half = (n.w || 37) * s, fhalf = (n.ow || n.w || 54) * s;
      // zoomed out, the passives you took that matter most keep a readable size
      const min = !on ? 0 : n.t === "Keystone" ? 11 : n.t === "Notable" ? 8.5 : n.t === "Socket" ? 7 : 0;
      if (min && fhalf < min) { half *= min / fhalf; fhalf = min; }
      if (fhalf < 5) {           // zoomed out: a dot says more than a tiny picture
        const r = Math.max(on ? 2 : 1, fhalf * (n.t === "Normal" ? 0.55 : 0.8));
        ctx.fillStyle = on ? PT_COL[st] : (n.t === "Normal" ? "#3c3833" : "#6b6358");
        ctx.beginPath(); ctx.arc(x, y, r, 0, 6.2832); ctx.fill();
        continue;
      }
      if (n.t === "AscendClassStart") { sprite("AscendancyMiddle", x, y, fhalf * 2, on ? 1 : 0.6); continue; }
      if (n.t !== "Socket") {
        ctx.save(); ctx.beginPath(); ctx.arc(x, y, half * 0.98, 0, 6.2832); ctx.clip();
        if (!sprite((inf && inf.ic) || n.ic, x, y, half, on ? 1 : 0.45)) { ctx.fillStyle = on ? "#57452c" : "#1b1a18"; ctx.fill(); }
        ctx.restore();
      }
      const ov = n.ov || (g.overlays[n.t] ? [g.overlays[n.t].alloc, g.overlays[n.t].unalloc] : null);
      if (ov) sprite(on ? ov[0] : ov[1], x, y, fhalf, on ? 1 : 0.8);
      if (n.t === "Socket" || n.js) {
        const j = (a.jewels || {})[n.id] || (b && (b.jewels || {})[n.id]);
        if (j && on) { ctx.fillStyle = j.rarity === "UNIQUE" ? "#af6025" : j.rarity === "RARE" ? "#e8e06a" : "#8888ff";
          ctx.beginPath(); ctx.arc(x, y, fhalf * 0.36, 0, 6.2832); ctx.fill(); }
      }
      if (on && (B || (inf && inf.m))) {     // compare colour, or a weapon-set passive
        ctx.strokeStyle = B ? PT_COL[st] : (inf.m === 1 ? "#6fcf7f" : "#c865e0");
        ctx.lineWidth = Math.max(1.5, 7 * s);
        ctx.beginPath(); ctx.arc(x, y, fhalf * 0.92, 0, 6.2832); ctx.stroke();
      }
      if (hover === n) { ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(x, y, fhalf * 0.98 + 2, 0, 6.2832); ctx.stroke(); }
    }
  }
  function pick(px, py) {
    let best = null, bd = 1e9;
    for (const n of vis) {
      const dx = sx(n.x) - px, dy = sy(n.y) - py, d = dx * dx + dy * dy, r = Math.max(7, (n.ow || n.w || 54) * view.s);
      if (d < r * r && d < bd) { bd = d; best = n; }
    }
    return best;
  }
  function tipFor(n, ev) {
    const tipEl = $("#tip");
    if (!n) { tipEl.style.display = "none"; return; }
    const st = stateOf(n.id), inf = info(n), j = (a.jewels || {})[n.id] || (b && (b.jewels || {})[n.id]);
    const name = (inf && inf.n) || n.n, stats = (inf && inf.s) || n.s || [];
    const kind = n.t === "Keystone" ? "Keystone" : n.t === "Notable" ? (n.a ? "Ascendancy notable" : "Notable") : n.t === "Socket" ? "Jewel socket" : n.a ? "Ascendancy passive" : "Passive";
    const tag = B ? { both: "both builds have it", mine: "only yours", theirs: "only the target", off: "not taken" }[st]
      : st === "off" ? "not taken" : inf && inf.m ? `taken for weapon set ${inf.m}` : "taken";
    tipEl.className = ""; tipEl.dataset.k = "";
    tipEl.innerHTML = `<div class="item ptip ${n.t === "Keystone" ? "unique" : n.t === "Notable" ? "rare" : "normal"}"><div class="hd">${esc(name)}</div>
      <div class="bd"><div class="p"><div>${kind}${n.a ? " &middot; " + esc(n.a) : ""}</div></div>
      ${stats.length ? `<div class="sepl"></div>${stats.map(x => `<div class="ptl">${esc(x)}</div>`).join("")}` : ""}
      ${j ? `<div class="sepl"></div><div class="p"><div>Jewel: <b>${esc(j.name || j.base || "")}</b>${j.base && j.name !== j.base ? " (" + esc(j.base) + ")" : ""}</div></div>` : ""}</div>
      <div class="ft"><span style="color:${st === "off" ? "var(--dim)" : PT_COL[st]}">${tag}</span></div></div>`;
    tipEl.style.display = "block";
    const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
    let x = ev.clientX + 18, y = ev.clientY + 14;
    if (x + w > innerWidth - 6) x = ev.clientX - w - 14;
    if (y + h > innerHeight - 6) y = Math.max(6, innerHeight - h - 6);
    tipEl.style.left = Math.max(6, x) + "px"; tipEl.style.top = y + "px";
  }
  let drag = null;
  cv.addEventListener("pointerdown", e => { touched = true; drag = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y }; cv.setPointerCapture(e.pointerId); cv.classList.add("drag"); tipFor(null); });
  cv.addEventListener("pointerup", e => { drag = null; cv.classList.remove("drag"); });
  cv.addEventListener("pointermove", e => {
    if (drag) { view.x = drag.vx - (e.clientX - drag.x) / view.s; view.y = drag.vy - (e.clientY - drag.y) / view.s; draw(); return; }
    const r = cv.getBoundingClientRect(), n = pick(e.clientX - r.left, e.clientY - r.top);
    if (n !== hover) { hover = n; draw(); }
    tipFor(n, e);
  });
  cv.addEventListener("pointerleave", () => { hover = null; tipFor(null); draw(); });
  function zoom(f, px, py) {
    touched = true;
    const ns = Math.max(0.012, Math.min(2.2, view.s * f));
    const tx = (px - W / 2) / view.s + view.x, ty = (py - H / 2) / view.s + view.y;
    view.s = ns; view.x = tx - (px - W / 2) / ns; view.y = ty - (py - H / 2) / ns;
    draw();
  }
  cv.addEventListener("wheel", e => { e.preventDefault(); const r = cv.getBoundingClientRect(); zoom(e.deltaY < 0 ? 1.18 : 1 / 1.18, e.clientX - r.left, e.clientY - r.top); tipFor(null); }, { passive: false });
  $$("[data-f]", wrap).forEach(bn => bn.onclick = () => fit(bn.dataset.f));
  // the tree can take over the whole window; Escape or the same button brings it back
  const fullBtn = $("[data-x=full]", wrap);
  const setFull = on => { box.classList.toggle("full", on); fullBtn.textContent = on ? "Exit full screen" : "Full screen";
    fullBtn.setAttribute("aria-pressed", on); document.documentElement.style.overflow = on ? "hidden" : ""; };
  fullBtn.onclick = () => setFull(!box.classList.contains("full"));
  document.addEventListener("keydown", e => { if (e.key === "Escape" && document.body.contains(box) && box.classList.contains("full")) setFull(false); });
  $$("[data-z]", wrap).forEach(bn => bn.onclick = () => zoom(+bn.dataset.z, W / 2, H / 2));
  if (![...ascs].some(x => vis.some(n => n.a === x))) $('[data-f="asc"]', wrap).style.display = "none";
  new ResizeObserver(() => { if (document.body.contains(cv)) resize(); }).observe(box);
  resize();
}
