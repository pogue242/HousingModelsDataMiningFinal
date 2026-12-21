"use strict";
const LEVELS = ["metro","county","city","zip"];
const LNAME = {metro:"Metro",county:"County",city:"City",zip:"Zip"};
const PL = {metro:"Metros",county:"Counties",city:"Cities",zip:"Zips"};
const NA16 = -32768, NA8 = -128;
const METRICS = [
  {k:"live", name:"Live forecast: next 12 months from the latest data", kind:"chg", dom:0.08, needsModel:true},
  {k:"pred", name:"Forecast: next 12 months", kind:"chg", dom:0.12, needsModel:true},
  {k:"past", name:"What happened: past 12 months", kind:"chg", dom:0.15},
  {k:"next", name:"What happened: next 12 months", kind:"chg", dom:0.15},
  {k:"err", name:"Forecast error (forecast − actual)", kind:"err", dom:0.10, needsModel:true},
  {k:"local", name:"Local part (forecast − national part)", kind:"chg", dom:0.06},
  {k:"value", name:"Typical home value", kind:"val"},
];
const MODELS = [   // replaced at start-up by meta.modelTypes (dashboard/names.py)
  {k:"main", name:"Main model (national trend + local average of 3 models)", short:"Main model", slot:"--s1"},
  {k:"mom", name:"Momentum: repeat the last 12 months", short:"Momentum", slot:"--s4"},
];
const MSLOT = {main:"--s1", ar:"--s2", lgbm:"--s3", mom:"--s4", lgbm_rel:"--s5", ar_ridge:"--s6", mean:"--ink2", zero:"--ink3"};
const ED = window.EDITION || {};
const KEEP = new Set(Array.isArray(ED.mapModels) ? ED.mapModels : ["mean","mom","main"]);
let keepK = k => KEEP.has(String(k).replace(/_raw$/, ""));
let pn = s => String(s);
function initModels(){
  const mt = D.meta.modelTypes; if (!mt) return;
  if (ED.mapModels === "all") mt.forEach(m => KEEP.add(m.key));
  MODELS.splice(0, MODELS.length, ...mt.filter(m => KEEP.has(m.key)).map(m => ({k:m.key, name:pn(m.name), short:pn(m.short), desc:m.desc, family:m.family, slot:MSLOT[m.key] || "--ink2"})));
}
const mcolor = k => (MODELS.find(m=>m.k===k) || {}).slot || "--ink2";
const MIDX = {main:0, ar:1, lgbm:2, lgbm_rel:3};
const MPLAIN = {main:"Main model", ar:"National trend only", lgbm:"LightGBM, every column", lgbm_rel:"National trend + one LightGBM", mom:"Momentum", mean:"Flat guess", zero:"Always 0%", ar_ridge:"National trend + ridge"};
const MN = k => { const m = MODELS.find(m=>m.k===k); if (m) return m.short;
  const t = ((typeof D !== "undefined" && D.meta && D.meta.modelTypes) || []).find(m=>m.key===k); return MPLAIN[k] || (t ? pn(t.short) : k); };
const LIVEKEY = {main:"main", ar:"ar", lgbm:"lgbm", lgbm_rel:"rel", mom:"mom"};
const S = {mode:"fc", level:"metro", metric:"live", model:"main", cls:"from_reg", cmpMode:"models", scView:"published", scWin:"22", scScope:"all", f:0, sel:null, view:"explore", resLevel:"zip", natLevel:"metro", design:{}, cmpOn:{}, cmpScope:"all"};
const D = {meta:null, results:null, geo:null, regions:{}, maps:{}, details:{}, idx:{}, live:{}, shapes:{}, dmaps:{}, dpred:{}, agg:{}, dir:{}};
const isLive = () => S.metric==="live";
const liveOf = lv => D.live[lv] || null;
const liveDesign = (lv, dk=design(lv)) => (((D.meta.live || {})[lv] || {}).designs || {})[dk] || null;
const hasLiveD = (lv, dk) => !!liveDesign(lv, dk);
async function ensureLiveD(lv, dk=design(lv)){
  const ld = liveDesign(lv, dk); if (!ld) return null;
  const id = lv + "__" + dk; D.liveD ||= {};
  if (!D.liveD[id]) D.liveD[id] = new Int16Array(await getBin(`data/live_${id}.bin`));
  return D.liveD[id];
}
function liveVal(lv, i, model, dk=design(lv)){
  const ld = liveDesign(lv, dk), A = D.liveD && D.liveD[lv + "__" + dk];
  if (ld && A) { const k = ld.models.indexOf(model); if (k < 0) return null; const c = A[k*D.meta.levels[lv].N + i]; return c===NA16 ? null : c/10000; }
  const L = liveOf(lv); if (dk !== "main" || !L || !(model in LIVEKEY)) return null; return L[LIVEKEY[model]][i];
}
const liveHas = (lv, model, dk=design(lv)) => { const ld = liveDesign(lv, dk); return ld ? ld.models.includes(model) : dk === "main" && model in LIVEKEY; };
const liveNat = (lv, model=S.model) => { const ld = liveDesign(lv); return ld && ld.nat[model] != null ? ld.nat[model] : (liveOf(lv) || {}).nat; };
const CSSC = new Map();
const css = n => { let v = CSSC.get(n); if (v === undefined) { v = getComputedStyle(document.documentElement).getPropertyValue(n).trim(); CSSC.set(n, v); } return v; };

const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const mlabel = m => { const t = 2 + m; return MON[((t%12)+12)%12] + " " + (2000 + Math.floor(t/12)); };
const mdate = m => new Date(2000, 2 + m, 15);
const pct = (x, d=1) => x==null||!isFinite(x) ? "—" : ((Math.exp(x)-1)*100 >= 0 ? "+" : "−") + Math.abs((Math.exp(x)-1)*100).toFixed(d) + "%";
const pp = (x, d=1) => x==null||!isFinite(x) ? "—" : (x>=0?"+":"−") + Math.abs(x*100).toFixed(d) + " pts";
const money = v => v==null||!isFinite(v) ? "—" : v >= 1e6 ? "$" + (v/1e6).toFixed(2) + "M" : "$" + Math.round(v/1000) + "k";
const f4 = x => x==null||!isFinite(x) ? "—" : x.toFixed(4);
const missPts = (x, d=2) => x==null||!isFinite(x) ? "—" : (x*100).toFixed(d) + " pts";
const el = (tag, attrs={}, html) => { const e = document.createElement(tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (html!=null) e.innerHTML = html; return e; };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

const PREF = new Map();
function grab(p){
  let pr = PREF.get(p);
  if (!pr) { pr = fetch(p).then(r => { if (!r.ok) throw new Error(p + " " + r.status); return r.arrayBuffer(); }); PREF.set(p, pr); pr.catch(() => PREF.delete(p)); }
  return pr;
}
async function getBin(p){ const b = await grab(p); PREF.delete(p); return b; }
async function getJSON(p){ return JSON.parse(new TextDecoder().decode(await getBin(p))); }
function prefetchLevels(){
  const go = () => LEVELS.filter(lv => lv !== S.level && !D.maps[lv]).forEach(lv => {
    const files = [`data/regions_${lv}.json`, `data/map_${lv}.bin`, `data/scores_${lv}.json`, `data/agg_${lv}.json`];
    if (D.meta.live && D.meta.live[lv]) files.push(`data/live_${lv}.json`);
    if (D.meta.shapes && D.meta.shapes[lv]) files.push(`data/${D.meta.shapes[lv].lods[0].file}`);
    files.forEach(f => grab(f).catch(() => {}));
  });
  (window.requestIdleCallback || (f => setTimeout(f, 1500)))(go, {timeout:3000});
}
function ensureLevel(lv){
  if (!D.lvP) D.lvP = {};
  if (!D.lvP[lv]) D.lvP[lv] = loadLevel(lv).catch(e => { delete D.lvP[lv]; throw e; });
  return D.lvP[lv];
}
async function loadLevel(lv){
  const jobs = [];
  if (!D.regions[lv]) jobs.push(getJSON(`data/regions_${lv}.json`).then(R => {
    const n = R.id.length; R.n = n;
    R.label = Array.from({length:n}, (_, i) => lv==="zip" ? `${R.name[i]} ${R.city[i]||""}, ${R.state[i]}` : lv==="metro" ? R.name[i] : `${R.name[i]}, ${R.state[i]}`);
    if (D.regions[lv]) return;
    D.regions[lv] = R;
    if (lv==="county") { D.idx.fips = new Map(); R.fips.forEach((f,i)=>{ if(f) D.idx.fips.set(f,i); }); }
  }));
  if (!D.maps[lv]) jobs.push(getBin(`data/map_${lv}.bin`).then(buf => {
    const L = D.meta.levels[lv], N = L.N, F = D.meta.quarterFrames.length, Q = L.mapPredMonths.length;
    D.maps[lv] = {v:new Int16Array(buf, 0, F*N), p:new Int8Array(buf, F*N*2, (L.mapK||3)*Q*N), N, F, Q,
      qpos:new Map(L.mapPredMonths.map((m,i)=>[m,i])), ppos:new Map(L.predMonths.map((m,i)=>[m,i]))};
  }));
  if (!D.live[lv] && D.meta.live && D.meta.live[lv]) jobs.push(getJSON(`data/live_${lv}.json`).then(x => { D.live[lv] = x; }, () => { D.live[lv] = null; }));
  if (D.meta.shapes && D.meta.shapes[lv] && !D.shapes[lv]) {
    D.shapes[lv] = D.meta.shapes[lv].lods.map(l => ({grid:l.grid, file:l.file, data:null, loading:null}));
    jobs.push(loadLod(lv, 0));
  }
  await Promise.all(jobs);
}

function loadLod(lv, k){
  const L = D.shapes[lv][k];
  if (L.data) return Promise.resolve(L.data);
  if (!L.loading) L.loading = getBin(`data/${L.file}`).then(buf => {
    const h = new Int32Array(buf, 0, 3), N = h[0], nR = h[1], nP = h[2];
    let o = 12;
    const featRing = new Int32Array(buf, o, N+1); o += 4*(N+1);
    const ringPt = new Int32Array(buf, o, nR+1); o += 4*(nR+1);
    const ringXY = new Int32Array(buf, o, 2*nR); o += 8*nR;
    const dd = new Int16Array(buf, o, 2*nP);
    L.raw = {N, featRing, ringPt, ringXY, dd};
    L.data = MAP.proj ? projectLod(L) : null;
    return L.data;
  });
  return L.loading;
}
function projectLod(L){
  const {N, featRing, ringPt, ringXY, dd} = L.raw, g = L.grid, P = new Float32Array(dd.length);
  for (let r=0; r<ringPt.length-1; r++){
    let x = ringXY[2*r], y = ringXY[2*r+1];
    for (let p=ringPt[r]; p<ringPt[r+1]; p++){
      x += dd[2*p]; y += dd[2*p+1];
      const q = MAP.proj([x*g, y*g]);
      P[2*p] = q ? q[0] : NaN; P[2*p+1] = q ? q[1] : NaN;
    }
  }
  const bb = new Float32Array(4*N).fill(NaN);
  for (let i=0;i<N;i++){
    let x0=Infinity, y0=Infinity, x1=-Infinity, y1=-Infinity;
    for (let r=featRing[i]; r<featRing[i+1]; r++) for (let p=ringPt[r]; p<ringPt[r+1]; p++){
      const x = P[2*p], y = P[2*p+1]; if (x!==x) continue;
      if (x<x0) x0=x; if (x>x1) x1=x; if (y<y0) y0=y; if (y>y1) y1=y;
    }
    if (x0<=x1) { bb[4*i]=x0; bb[4*i+1]=y0; bb[4*i+2]=x1; bb[4*i+3]=y1; }
  }
  return {N, featRing, ringPt, P, bb, paths:new Array(N)};
}
function shapePath(S_, i){
  if (S_.paths[i] !== undefined) return S_.paths[i];
  const {featRing, ringPt, P} = S_;
  if (featRing[i]===featRing[i+1]) return (S_.paths[i] = null);
  const path = new Path2D();
  for (let r=featRing[i]; r<featRing[i+1]; r++){
    let started = false;
    for (let p=ringPt[r]; p<ringPt[r+1]; p++){ const x = P[2*p], y = P[2*p+1]; if (x!==x) continue; if (started) path.lineTo(x,y); else { path.moveTo(x,y); started = true; } }
    if (started) path.closePath();
  }
  return (S_.paths[i] = path);
}
function shapeD(S_, i){
  const {featRing, ringPt, P} = S_; let d = "";
  for (let r=featRing[i]; r<featRing[i+1]; r++){
    let c = "M";
    for (let p=ringPt[r]; p<ringPt[r+1]; p++){ const x = P[2*p], y = P[2*p+1]; if (x!==x) continue; d += c + x.toFixed(2) + "," + y.toFixed(2); c = "L"; }
    if (c==="L") d += "Z";
  }
  return d;
}
function curShapes(lv){
  const Ls = D.shapes[lv]; if (!Ls || !MAP.proj) return null;
  for (const L of Ls) if (L.raw && !L.data) L.data = projectLod(L);
  if (!Ls[0].data) return null;
  if (Ls.length > 1 && MAP.t.k >= (lv==="metro" ? 4 : 3)) {
    if (Ls[1].data) return Ls[1].data;
    loadLod(lv, 1).then(() => { if (S.level===lv) { drawPoints(); drawSel(); } });
  }
  return Ls[0].data;
}
const hitCtx = document.createElement("canvas").getContext("2d");
function pickShape(lv, x, y){
  const Sh = curShapes(lv); if (!Sh) return null;
  const bb = Sh.bb;
  for (let i=0;i<Sh.N;i++){
    if (!(x>=bb[4*i] && x<=bb[4*i+2] && y>=bb[4*i+1] && y<=bb[4*i+3])) continue;
    const p = shapePath(Sh, i); if (p && hitCtx.isPointInPath(p, x, y, "evenodd")) return i;
  }
  return null;
}
async function ensureDetail(lv, i){
  const L = D.meta.levels[lv];
  const ch = L.chunks.find(c => i >= c.start && i < c.start + c.n);
  const key = lv + "_" + ch.key;
  if (!D.details[key]) {
    const buf = await getBin(`data/detail_${key}.bin`);
    const M = D.meta.months.length, PM = L.predMonths.length, n = ch.n;
    D.details[key] = {v:new Int16Array(buf, 0, n*M), p:new Int16Array(buf, n*M*2, 4*PM*n), n, start:ch.start, M, PM};
  }
  return D.details[key];
}

const DSLOT = ["--s1","--s2","--s3","--s5","--s6","--s7","--s8","--s4"];
const designs = lv => (D.meta.designs && D.meta.designs[lv] && D.meta.designs[lv].list.filter(d => ED.designs === "all" || (Array.isArray(ED.designs) ? ED.designs.includes(d.key) : (d.key === "main" || d.group === "Main data")))) || [{key:"main", name:D.meta.levels[lv].model, short:"Main", mapPredMonths:D.meta.levels[lv].mapPredMonths}];
const design = lv => S.design[lv] || "main";
const designOf = (lv, k) => designs(lv).find(d=>d.key===k);
const dcolor = (lv, k) => k==="mom" ? "--ink3" : DSLOT[Math.max(0, designs(lv).findIndex(d=>d.key===k)) % DSLOT.length];
async function ensureDesign(lv, k){
  if (D.dmaps[lv+"__"+k]) return;
  const d = designOf(lv, k); if (!d || !d.models) return;
  const N = D.meta.levels[lv].N;
  const buf = await getBin(`data/map_${lv}__${k}.bin`);
  D.dmaps[lv+"__"+k] = {p:new Int8Array(buf), N, Q:d.mapPredMonths.length, mi:new Map(d.models.map((m,j)=>[m,j])), qpos:new Map(d.mapPredMonths.map((m,i)=>[m,i]))};
}
const dirInfo = () => null, ensureDir = async () => {}, dirVal = () => null;
const modelsOf = lv => (designOf(lv, design(lv)) || {}).models || ["main"];
async function ensureDPred(lv, i){
  const L = D.meta.levels[lv], dz = D.meta.designs && D.meta.designs[lv];
  if (!dz || !dz.extra.length) return null;
  const ch = L.chunks.find(c => i >= c.start && i < c.start + c.n), key = lv + "_" + ch.key;
  if (!D.dpred[key]) { const buf = await getBin(`data/dpred_${key}.bin`); D.dpred[key] = {p:new Int16Array(buf), n:ch.n, start:ch.start, K:dz.extra.length, DM:dz.dMonths.length}; }
  return D.dpred[key];
}
async function ensureAgg(lv){ if (!D.agg[lv]) D.agg[lv] = await getJSON(`data/agg_${lv}.json`); return D.agg[lv]; }
const targetOf = (lv, k=design(lv)) => (designOf(lv, k) || {}).target || "pub";
const TORDER = ["pub", "raw", "sfr", "condo", "rent"];
const TNAME = {pub:"Home values, all homes", raw:"Home values, all homes (unsmoothed index)", sfr:"Single-family home values", condo:"Condo values", rent:"Rent"};
const TSHORT = {pub:"All homes", raw:"All homes, unsmoothed", sfr:"Single-family", condo:"Condos", rent:"Rent"};
const TDESC = {pub:"Zillow's typical home value for all homes (houses and condos), smoothed and seasonally adjusted.",
  raw:"Zillow's typical home value before smoothing and seasonal adjustment, so it jumps more month to month.",
  sfr:"Zillow's typical value of single-family houses only.", condo:"Zillow's typical value of condos and co-ops only (fewer areas have one).",
  rent:"Zillow's typical asking rent (ZORI). It starts in 2015, so rent forecasts are tested only from 2018."};
const TCOL = {pub:"--s1", raw:"--s6", sfr:"--s3", condo:"--s5", rent:"--s2"};
const targetsOf = lv => TORDER.filter(t => designs(lv).some(d => (d.target || "pub") === t));
const designHas = (lv, dk, m) => isLive() ? liveHas(lv, m, dk) : (m === "mom" || ((designOf(lv, dk) || {}).models || []).includes(m));
const liveOK = (lv, dk) => hasLiveD(lv, dk) || (dk === "main" && !!liveOf(lv));
function targetDesigns(lv){
  const out = [], cur = ["sfr", "condo", "rent"].some(k => designOf(lv, k));
  const pubK = cur ? "main" : ["plain_old", "all_old"].find(k => designOf(lv, k));
  ["pub", "sfr", "condo", "rent"].forEach(t => { const dk = t === "pub" ? pubK : cur ? (designOf(lv, t) ? t : null) : (designs(lv).find(d => d.target === t) || {}).key; if (dk) out.push({t, dk}); });
  return out.length > 1 ? out : [];
}
const isData = () => S.mode === "data";
const yrs = d => `past forecasts ${d.from.slice(0,4)}–${d.to.slice(0,4)}`;
function fillTargetSel(){
  const ts = document.getElementById("targetSel"), lv = S.level, tl = targetsOf(lv);
  ts.innerHTML = "";
  tl.forEach(t => { const no = isLive() && !designs(lv).some(d => (d.target || "pub") === t && liveOK(lv, d.key));
    const o = el("option",{value:t, title:TDESC[t]}, TNAME[t] + (no ? " (no live forecast)" : "")); if (no) o.disabled = true; ts.appendChild(o); });
  ts.value = targetOf(lv);
  document.getElementById("targetCtl").style.display = tl.length > 1 ? "" : "none";
}
function fillDesignSel(){
  const sel = document.getElementById("designSel"), lv = S.level, tg = targetOf(lv);
  fillTargetSel(); syncModelSel();
  const cls = METRICS.find(m=>m.k===S.metric).cls;
  const list = designs(lv).filter(d => (d.target || "pub") === tg);
  sel.innerHTML = "";
  const groups = [...new Set(list.map(d => d.group || ""))];
  groups.forEach(g => { const og = g ? el("optgroup",{label:g}) : sel;
    list.filter(d => (d.group || "") === g).forEach(d => { const noLive = isLive() && !liveOK(lv, d.key), noM = !cls && !designHas(lv, d.key, S.model);
      const o = el("option",{value:d.key, title:d.desc || ""}, noLive ? `${d.short}, no live forecast` : noM ? `${d.short}, no ${MN(S.model).toLowerCase()}` : d.short);
      if (noLive || noM) o.disabled = true; og.appendChild(o); });
    if (g) sel.appendChild(og); });
  sel.value = design(lv);
  document.getElementById("designCtl").style.display = list.length > 1 ? "" : "none";
}
function pickNote(){
  const box = document.getElementById("pickNote"); if (!box) return;
  const lv = S.level, d = designOf(lv, design(lv)) || {}, mt = METRICS.find(m=>m.k===S.metric);
  if (isBase()) { const v = baseVar(lv); box.innerHTML = v ? `<b>Base data: ${esc(v.name)}</b><span class="tag">${esc(v.source)}</span> ${esc(v.desc)} No model involved: this is the data itself.` : ""; return; }
  const m = MODELS.find(x=>x.k===S.model) || {}, t = d.target || "pub";
  const tg = targetsOf(lv).length > 1 || t !== "pub" ? `<b>Predicting: ${esc(TNAME[t])}.</b> ${esc(TDESC[t])} Checked against that same index. ` : "";
  box.innerHTML = tg + `<b>Model: ${esc(m.name || "")}.</b> ${esc(m.desc || "")} `
    + `<b>Data &amp; setup: ${esc(d.name || "")}</b><span class="tag">${d.from ? yrs(d) : ""}</span> ${esc(d.desc || "")}`;
}
function syncModelSel(){
  const sel = document.getElementById("modelSel"), lv = S.level, mt = METRICS.find(m=>m.k===S.metric);
  const lbl = document.querySelector('label[for="modelSel"]');
  sel.innerHTML = "";
  if (lbl) lbl.textContent = "Model";
  const live = isLive(), have = new Set(live ? [] : ["mom"]);
  designs(lv).filter(d => (d.target || "pub") === targetOf(lv)).forEach(d =>
    (live ? ((liveDesign(lv, d.key) || {}).models || (d.key === "main" && liveOf(lv) ? Object.keys(LIVEKEY) : [])) : (d.models || [])).forEach(k => have.add(k)));
  const okOf = m => have.has(m.k);
  const fams = D.meta.families || [...new Set(MODELS.map(m=>m.family || "Models"))];
  fams.forEach(fm => { const ms = MODELS.filter(m => (m.family || "Models") === fm); if (!ms.length) return;
    const og = el("optgroup",{label:fm});
    ms.slice().sort((a,b) => okOf(b) - okOf(a)).forEach(m => { const ok = okOf(m); const o = el("option",{value:m.k, title:m.desc||""}, m.name + (ok ? "" : live ? " (no live forecast)" : " (not run for this)")); if (!ok) o.disabled = true; og.appendChild(o); });
    sel.appendChild(og); });
  if (!have.has(S.model) || !designHas(lv, design(lv), S.model)) S.model = "main";
  sel.value = S.model;
  pickNote();
}
async function setDesign(k){
  S.design[S.level] = k; fillDesignSel(); document.getElementById("designSel").value = k;
  S.scView = targetOf(S.level, k) === "raw" ? "unsmoothed" : "published";
  try { await ensureDesign(S.level, k); } catch(e) { console.error(e); }
  if (isLive()) { if (hasLiveD(S.level, k)) { try { await ensureLiveD(S.level, k); } catch(e) { console.error(e); } } else if (k!=="main") { S.metric = "pred"; document.getElementById("metricSel").value = "pred"; } }
  syncModelSel(); (S.cmpOn[S.level] ||= defaultOn(S.level)).add(k);
  render(); drawCompare(); drawScores(); if (S.sel) drawDetail();
}

const QF = () => D.meta.quarterFrames;
const pendSet = lv => (D.meta.levels[lv]._ps ||= new Set(D.meta.levels[lv].pendingMonths || []));
const isPending = (lv, m) => pendSet(lv).has(m);
const lastTested = lv => { const L = D.meta.levels[lv], ps = pendSet(lv); for (let k=L.predMonths.length-1;k>=0;k--) if (!ps.has(L.predMonths[k])) return L.predMonths[k]; return null; };
function lp(lv, i, f){ const M = D.maps[lv]; if (f<0||f>=M.F) return null; const v = M.v[f*M.N+i]; return v===NA16 ? null : v/2000; }
function predD(lv, mk, i, f, dk=design(lv)){
  const DM = D.dmaps[lv+"__"+dk]; if (!DM) return dk==="main" && mk in MIDX ? predQ(lv, MIDX[mk], i, f) : null;
  const j = DM.mi.get(mk), q = DM.qpos.get(QF()[f]); if (j==null || q==null) return null;
  const v = DM.p[(j*DM.Q + q)*DM.N + i]; return v===NA8 ? null : v/250;
}
function actD(lv, i, f, dk=design(lv)){
  const d = designOf(lv, dk), DM = D.dmaps[lv+"__"+dk]; if (!d || !d.ownActual || !DM) return undefined;
  const q = DM.qpos.get(QF()[f]); if (q==null) return null;
  const v = DM.p[(d.models.length*DM.Q + q)*DM.N + i]; return v===NA8 ? null : v/250;
}
function predQ(lv, k, i, f){
  const M = D.maps[lv]; const q = M.qpos.get(QF()[f]); if (q==null) return null;
  const v = M.p[(k*M.Q + q)*M.N + i]; return v===NA8 ? null : v/250;
}
function natAt(lv, m){ const L = D.meta.levels[lv]; const j = D.maps[lv].ppos.get(m); return j==null ? null : L.nat[j]; }
function metricVal(lv, i, f, metric=S.metric, model=S.model){
  if (isBase(metric)) return baseVal(lv, i, QF()[f], baseKey(metric));
  if (metric==="live") return liveVal(lv, i, model);
  const a = lp(lv,i,f);
  if (metric==="value") return a==null ? null : Math.exp(a);
  let past = (a!=null && lp(lv,i,f-4)!=null) ? a - lp(lv,i,f-4) : null;
  let next = (a!=null && lp(lv,i,f+4)!=null) ? lp(lv,i,f+4) - a : null;
  const own = actD(lv, i, f);
  if (own !== undefined) { next = own; const pr4 = actD(lv, i, f-4); if (metric!=="past") past = pr4 === undefined ? past : pr4; }
  if (metric==="past") return past;
  if (metric==="next") return next;
  const pr = model==="mom" ? (predD(lv,"main",i,f)!=null ? past : null) : predD(lv, model, i, f);
  if (metric==="pred") return pr;
  if (metric==="err") return pr==null||next==null ? null : pr - next;
  if (metric==="local") { const p0 = predQ(lv,0,i,f), n = natAt(lv, QF()[f]); return p0==null||n==null ? null : p0 - n; }
  return null;
}

const isBase = (k=S.metric) => k.startsWith("b:");
const baseKey = (k=S.metric) => k.slice(2);
const baseVar = (lv, key=baseKey()) => D.base && (D.base.levels[lv] || []).find(v => v.key === key);
async function ensureBase(lv, key){
  const v = baseVar(lv, key); if (!v) return null;
  const id = lv + "/" + key; if (!D.baseArr) D.baseArr = {};
  if (!D.baseArr[id]) { const buf = await getBin(`data/base_${lv}_${key}.bin`); D.baseArr[id] = new Int16Array(buf); }
  return D.baseArr[id];
}
const bdec = (v, c) => c===NA16 ? null : v.enc[0]==="log" ? Math.exp(c / v.enc[2] + v.enc[1]) : c / v.enc[1];
function baseT(v, m){
  const B = D.base;
  if (!B._mi) { B._mi = new Map(B.months.map((s,j)=>[s,j])); B._yi = new Map(B.years.map((y,j)=>[y,j])); }
  const t = 2 + m, ym = `${2000 + Math.floor(t/12)}-${String(t%12 + 1).padStart(2,"0")}`;
  if (v.freq === "year") { const y = 2000 + Math.floor(t/12); for (let back=0; back<=12; back++) { const j = B._yi.get(y-back); if (j!=null && j - v.t0 >= 0 && j - v.t0 < v.nt) return {t:j - v.t0, lag:back}; } return null; }
  const j = B._mi.get(ym); return j==null || j - v.t0 < 0 || j - v.t0 >= v.nt ? null : {t:j - v.t0, lag:0};
}
function baseVal(lv, i, m, key=baseKey()){
  const v = baseVar(lv, key), A = D.baseArr && D.baseArr[lv + "/" + key]; if (!v || !A) return null;
  const T = baseT(v, m); if (!T) return null;
  return bdec(v, A[T.t * D.meta.levels[lv].N + i]);
}
const baseLabel = (v, t) => v.freq === "year" ? String(D.base.years[t + v.t0]) : (() => { const [y, mo] = D.base.months[t + v.t0].split("-"); return MON[+mo - 1] + " " + y; })();
const baseDate = (v, t) => v.freq === "year" ? new Date(D.base.years[t + v.t0], 6, 1) : (() => { const [y, mo] = D.base.months[t + v.t0].split("-"); return new Date(+y, +mo - 1, 15); })();
function bfmt(v, x){
  if (x==null || !isFinite(x)) return "—";
  if (v.fmt === "money") return x >= 1e6 ? "$" + (x/1e6).toFixed(2) + "M" : x >= 1e4 ? "$" + Math.round(x/1000) + "k" : "$" + Math.round(x).toLocaleString();
  if (v.fmt === "pct") return (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(1) + "%";
  if (v.fmt === "pct0") return x.toFixed(0) + "%";
  if (v.fmt === "int") return Math.round(x).toLocaleString();
  return (Math.abs(x) < 10 ? x.toFixed(2) : Math.round(x).toLocaleString()) + (v.unit && !/^[$%]/.test(v.unit) && v.unit !== "people" ? " " + v.unit : "");
}
const bax = v => t => v.fmt === "num" ? (Math.abs(t) < 10 ? (+t.toFixed(2)).toString() : Math.round(t).toLocaleString()) : bfmt(v, t);
function baseScale(v){
  const n = (v.breaks || []).length + 1;
  const seq = d3.quantize(d3.interpolateRgbBasis([css("--mid"), "#9cc3ef", "#3987e5", "#1c5cab", "#0b2e5c"]), n);
  const div = d3.quantize(d3.interpolateRgbBasis([css("--neg"), d3.interpolateRgb(css("--neg"), css("--mid"))(0.6), css("--mid"), d3.interpolateRgb(css("--pos"), css("--mid"))(0.6), css("--pos")]), n);
  return d3.scaleThreshold().domain(v.breaks || []).range(v.scale === "div" ? div : seq);
}
function baseMetrics(){
  if (!D.base) return;
  const seen = new Map();
  LEVELS.forEach(lv => (D.base.levels[lv] || []).forEach(v => { if (!seen.has(v.key)) seen.set(v.key, v); }));
  seen.forEach((v, key) => METRICS.push({k:"b:" + key, name:v.name, kind:"base", group:"Base data, " + ({"Census ACS":"Census", "Census BPS":"Census", "SEDA":"Schools (SEDA)"}[v.source] || v.source)}));
}
function drawBasePanel(){
  const lv = S.level, v = baseVar(lv), box = document.getElementById("scatter"), note = document.getElementById("scatterNote");
  box.innerHTML = "";
  { const h3 = box.parentElement.querySelector("h3"); if (h3) h3.textContent = v ? `${v.name}: every ${LNAME[lv].toLowerCase()} over time` : "Base data"; }
  const A = v && D.baseArr && D.baseArr[lv + "/" + v.key];
  if (!v || !A) { note.textContent = ""; box.innerHTML = `<div class="empty">This dataset is not available for ${PL[lv].toLowerCase()}.</div>`; return; }
  const N = D.meta.levels[lv].N, log = v.enc[0] === "log";
  const rows = baseSpread(lv, v, A, N);
  const cur = baseT(v, QF()[S.f]);
  const sel = S.sel && S.sel.lv === lv ? S.sel.i : null;
  const W = Math.max(300, box.clientWidth || 400), H = 230, m = {l:56, r:10, t:10, b:22};
  const x = d3.scaleTime().domain(d3.extent(rows, r=>r.d)).range([m.l, W-m.r]);
  let srows = [];
  if (sel != null) for (let t = 0; t < v.nt; t++) { const c = A[t*N + sel]; if (c !== NA16) srows.push({d:baseDate(v, t), v:bdec(v, c)}); }
  const lo = d3.min([d3.min(rows, r=>r.lo), d3.min(srows, r=>r.v)]), hi = d3.max([d3.max(rows, r=>r.hi), d3.max(srows, r=>r.v)]);
  const y = (log ? d3.scaleLog().domain([Math.max(lo, 1e-9), hi]) : d3.scaleLinear().domain([Math.min(0, lo), hi]).nice()).range([H-m.b, m.t]);
  const svg = lineChart(box, {W, H, x, y, m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4, log ? "~s" : undefined).tickFormat(bax(v)).tickSize(3));
  svg.append("path").datum(rows).attr("fill", css("--s1")).attr("opacity", 0.14).attr("d", d3.area().x(r=>x(r.d)).y0(r=>y(r.lo)).y1(r=>y(r.hi)));
  svg.append("path").datum(rows).attr("fill","none").attr("stroke", css("--s1")).attr("stroke-width", 2).attr("d", d3.line().x(r=>x(r.d)).y(r=>y(r.med)));
  if (sel != null) { svg.append("path").datum(srows).attr("fill","none").attr("stroke", css("--ink")).attr("stroke-width", 1.8).attr("d", d3.line().x(r=>x(r.d)).y(r=>y(r.v))); }
  if (cur) { const xx = x(baseDate(v, cur.t)); svg.append("line").attr("x1",xx).attr("x2",xx).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2"); }
  box.appendChild(el("div",{class:"legend"}, `<span><span class="sw" style="background:var(--s1)"></span> middle ${LNAME[lv].toLowerCase()} (median)</span><span><span class="swd" style="background:var(--s1);opacity:.25"></span> middle 80% of ${PL[lv].toLowerCase()}</span>` + (sel!=null ? `<span><span class="sw" style="background:var(--ink)"></span> ${esc(D.regions[lv].label[sel])}</span>` : "")));
  const byT = new Map(rows.map(r=>[+r.d, r])), sByT = new Map(srows.map(r=>[+r.d, r]));
  crosshair(svg, box, {W,H,m,x}, d => { let best = null, bd = 1e18; rows.forEach(r => { const dd = Math.abs(r.d - d); if (dd < bd) { bd = dd; best = r; } }); if (!best) return null;
    const s = sByT.get(+best.d);
    return {x:x(best.d), html:`<b>${baseLabel(v, best.t)}</b><div class="kv"><span>Median</span><span>${bfmt(v, best.med)}</span><span>10th – 90th percentile</span><span>${bfmt(v, best.lo)} – ${bfmt(v, best.hi)}</span><span>${PL[lv]} with data</span><span>${best.n.toLocaleString()}</span>${s ? `<span>${esc(D.regions[lv].label[sel])}</span><span>${bfmt(v, s.v)}</span>` : ""}</div>`}; });
  if (cur) {
    const xs = []; for (let i = 0; i < N; i++) { const c = A[cur.t*N + i]; if (c !== NA16) xs.push(bdec(v, c)); }
    xs.sort((a,b)=>a-b);
    note.innerHTML = `<b>${baseLabel(v, cur.t)}</b>${cur.lag ? ` (latest year with data)` : ""}, ${xs.length.toLocaleString()} ${PL[lv].toLowerCase()}, median <b class="mono">${bfmt(v, d3.quantileSorted(xs, 0.5))}</b>, middle 80% ${bfmt(v, d3.quantileSorted(xs, 0.1))} to ${bfmt(v, d3.quantileSorted(xs, 0.9))}. Source: ${esc(v.source)}.`;
    box.appendChild(el("h3",{style:"margin-top:12px"}, `How ${PL[lv].toLowerCase()} spread at ${baseLabel(v, cur.t)}`));
    const hb = el("div",{class:"chart"}); box.appendChild(hb);
    const sc = baseScale(v), W2 = Math.max(300, hb.clientWidth || 400), H2 = 150, m2 = {l:40, r:10, t:6, b:24};
    const lo2 = d3.quantileSorted(xs, 0.005), hi2 = d3.quantileSorted(xs, 0.995);
    const xb = (log ? d3.scaleLog().domain([Math.max(lo2, 1e-9), hi2]) : d3.scaleLinear().domain([lo2, hi2]).nice()).range([m2.l, W2-m2.r]);
    const bins = d3.bin().domain(xb.domain()).thresholds(log ? d3.range(31).map(k => Math.exp(Math.log(xb.domain()[0]) + k*(Math.log(xb.domain()[1]) - Math.log(xb.domain()[0]))/30)) : 30)(xs.filter(z => z >= xb.domain()[0] && z <= xb.domain()[1]));
    const yb = d3.scaleLinear().domain([0, d3.max(bins, b=>b.length)]).nice().range([H2-m2.b, m2.t]);
    const s2 = d3.select(hb).append("svg").attr("viewBox",`0 0 ${W2} ${H2}`).attr("height",H2);
    s2.append("g").attr("class","axis").attr("transform",`translate(0,${H2-m2.b})`).call(d3.axisBottom(xb).ticks(5, log ? "~s" : undefined).tickFormat(bax(v)).tickSize(3));
    s2.append("g").attr("class","axis").attr("transform",`translate(${m2.l},0)`).call(d3.axisLeft(yb).ticks(3).tickSize(3));
    s2.selectAll(null).data(bins).join("rect").attr("x", b=>xb(b.x0)+0.5).attr("width", b=>Math.max(0.5, xb(b.x1)-xb(b.x0)-1)).attr("y", b=>yb(b.length)).attr("height", b=>yb(0)-yb(b.length)).attr("rx",1.5)
      .attr("fill", b => sc((b.x0+b.x1)/2)).append("title").text(b => `${bfmt(v,b.x0)} – ${bfmt(v,b.x1)}: ${b.length.toLocaleString()} ${PL[lv].toLowerCase()}`);
    if (sel != null) { const sv = baseVal(lv, sel, QF()[S.f]); if (sv!=null && sv >= xb.domain()[0] && sv <= xb.domain()[1]) s2.append("line").attr("x1",xb(sv)).attr("x2",xb(sv)).attr("y1",m2.t).attr("y2",H2-m2.b).attr("stroke",css("--ink")).attr("stroke-width",2); }
  } else note.innerHTML = `No ${v.name.toLowerCase()} at ${mlabel(QF()[S.f])}: it runs ${baseLabel(v, 0)} – ${baseLabel(v, v.nt-1)}. Move the timeline.`;
}
const SPREAD = new Map();
function baseSpread(lv, v, A, N){
  const id = lv + "/" + v.key; if (SPREAD.has(id)) return SPREAD.get(id);
  const rows = [], xs = new Float64Array(N);
  for (let t = 0; t < v.nt; t++) {
    let n = 0; for (let i = 0; i < N; i++) { const c = A[t*N + i]; if (c !== NA16) xs[n++] = c; }
    if (n < 5) continue;
    const s = xs.subarray(0, n).sort();
    const q = p => { const h = (n - 1) * p, j = Math.floor(h), a = bdec(v, s[j]), b = bdec(v, s[Math.min(n - 1, j + 1)]); return a + (b - a) * (h - j); };
    rows.push({d:baseDate(v, t), t, med:q(0.5), lo:q(0.1), hi:q(0.9), n});
  }
  SPREAD.set(id, rows); return rows;
}
function drawNational(){
  const card = document.getElementById("natCard"); if (!card) return;
  card.hidden = !(D.base && isBase());
  if (card.hidden) return;
  const box = document.getElementById("natGrid"); box.innerHTML = "";
  const m0 = QF()[S.f], t = 2 + m0, d0 = new Date(2000 + Math.floor(t/12), t%12, 15);
  D.base.national.forEach(s => {
    const cell = el("div",{class:"natcell"}); cell.appendChild(el("div",{class:"k", title:s.desc}, `${esc(s.name)}`)); box.appendChild(cell);
    const ch = el("div",{class:"chart"}); cell.appendChild(ch);
    const pts = s.dates.map((ds, j) => { const [y, mo] = ds.split("-"); return {d:new Date(+y, +mo-1, 15), v:s.values[j]}; });
    const W = Math.max(220, ch.clientWidth || 260), H = 110, m = {l:40, r:6, t:6, b:18};
    const x = d3.scaleTime().domain(d3.extent(pts, p=>p.d)).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain(d3.extent(pts, p=>p.v).concat(/%/.test(s.unit) && /change/.test(s.name) ? [0] : [])).nice().range([H-m.b, m.t]);
    const svg = d3.select(ch).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
    svg.append("g").attr("class","grid").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(3).tickSize(-(W-m.l-m.r)).tickFormat(""));
    svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(3).tickSize(2));
    svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(4).tickSize(2));
    if (y.domain()[0] < 0) svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
    svg.append("path").datum(pts).attr("fill","none").attr("stroke",css("--s7")).attr("stroke-width",1.6).attr("d", d3.line().x(p=>x(p.d)).y(p=>y(p.v)));
    if (d0 >= x.domain()[0] && d0 <= x.domain()[1]) svg.append("line").attr("x1",x(d0)).attr("x2",x(d0)).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2");
    let cv = null; pts.forEach(p => { if (p.d <= d0) cv = p; });
    cell.appendChild(el("div",{class:"s"}, cv ? `${MON[cv.d.getMonth()]} ${cv.d.getFullYear()}: <b class="mono">${cv.v.toFixed(Math.abs(cv.v) < 20 ? 2 : 0)}</b> ${esc(s.unit)}` : ""));
    crosshair(svg, ch, {W,H,m,x}, d => { let best = null, bd = 1e18; pts.forEach(p => { const dd = Math.abs(p.d - d); if (dd < bd) { bd = dd; best = p; } }); return best && {x:x(best.d), html:`<b>${MON[best.d.getMonth()]} ${best.d.getFullYear()}</b><div class="kv"><span>${esc(s.name)}</span><span>${best.v.toFixed(2)} ${esc(s.unit)}</span></div>`}; });
  });
}
function drawAreaBase(box, lv, i){
  const v = baseVar(lv), A = v && D.baseArr && D.baseArr[lv + "/" + v.key]; if (!A) return;
  const N = D.meta.levels[lv].N, pts = [];
  for (let t = 0; t < v.nt; t++) { const c = A[t*N + i]; if (c !== NA16) pts.push({d:baseDate(v, t), t, v:bdec(v, c)}); }
  box.appendChild(el("h3",{}, `${v.name} here`));
  if (!pts.length) { box.appendChild(el("p",{class:"note"}, "No values for this area.")); return; }
  const ch = el("div",{class:"chart"}); box.appendChild(ch);
  const W = Math.max(300, ch.clientWidth || 380), H = 180, m = {l:56, r:10, t:8, b:22}, log = v.enc[0] === "log";
  const x = d3.scaleTime().domain(d3.extent(pts, p=>p.d)).range([m.l, W-m.r]);
  const ex = d3.extent(pts, p=>p.v);
  const y = (log ? d3.scaleLog().domain(ex) : d3.scaleLinear().domain(v.scale === "div" ? [Math.min(0, ex[0]), Math.max(0, ex[1])] : ex).nice()).range([H-m.b, m.t]);
  const svg = lineChart(ch, {W, H, x, y, m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4, log ? "~s" : undefined).tickFormat(bax(v)).tickSize(3));
  if (v.scale === "div") svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
  svg.append("path").datum(pts).attr("fill","none").attr("stroke",css("--ink")).attr("stroke-width",1.8).attr("d", d3.line().x(p=>x(p.d)).y(p=>y(p.v)));
  if (v.freq === "year") svg.selectAll(null).data(pts).join("circle").attr("cx",p=>x(p.d)).attr("cy",p=>y(p.v)).attr("r",3).attr("fill",css("--ink"));
  const cur = baseT(v, QF()[S.f]); if (cur) { const xx = x(baseDate(v, cur.t)); if (xx >= m.l && xx <= W-m.r) svg.append("line").attr("x1",xx).attr("x2",xx).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2"); }
  crosshair(svg, ch, {W,H,m,x}, d => { let best = null, bd = 1e18; pts.forEach(p => { const dd = Math.abs(p.d - d); if (dd < bd) { bd = dd; best = p; } }); return best && {x:x(best.d), html:`<b>${baseLabel(v, best.t)}</b><div class="kv"><span>${esc(v.name)}</span><span>${bfmt(v, best.v)}</span></div>`}; });
  box.appendChild(el("p",{class:"note"}, esc(v.desc || "")));
}

function fillMetricSel(){
  const ms = document.getElementById("metricSel"); ms.innerHTML = "";
  const list = METRICS.filter(m => (m.kind === "base") === isData());
  [...new Set(list.map(m => m.group || "Forecasts"))].forEach(g => { const og = el("optgroup",{label:isData() ? g.replace("Base data, ", "") : g});
    list.filter(m => (m.group || "Forecasts") === g).forEach(m => og.appendChild(el("option",{value:m.k}, m.name))); ms.appendChild(og); });
  const lv = S.level;
  ms.querySelectorAll("option").forEach(o => { const m = METRICS.find(x=>x.k===o.value); o.disabled = !!(m && m.cls && !dirInfo(lv)) || (isBase(o.value) && !(D.base && baseVar(lv, baseKey(o.value)))); });
  ms.value = S.metric;
}
const H1 = {};
async function setMode(md){
  if (md === S.mode) return;
  if (isData()) S.lastBase = S.metric; else S.lastFc = S.metric;
  S.mode = md;
  S.metric = isData() ? (S.lastBase || "b:zhvi") : (S.lastFc || "pred");
  if (isData() && !baseVar(S.level, baseKey())) S.metric = "b:zhvi";
  if (S.metric === "live") { S.f = QF().length-1; document.getElementById("slider").value = S.f; }
  document.querySelectorAll("#modeSeg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.m === md));
  document.getElementById("controls").classList.toggle("datamode", isData());
  const h1 = document.querySelector("#v-explore h1");
  if (!H1.h) H1.h = h1.innerHTML;
  h1.innerHTML = isData() ? "Model B data on the map" : H1.h;
  fillMetricSel();
  if (isBase()) { try { await ensureBase(S.level, baseKey()); } catch(e) {} }
  if (!isData() && isLive() && hasLiveD(S.level, design(S.level))) { try { await ensureLiveD(S.level); } catch(e) {} }
  fillDesignSel(); render(); drawCompare(); drawScores(); if (S.sel) drawDetail();
}

function colorScale(){
  const mt = METRICS.find(m=>m.k===S.metric);
  if (mt.kind==="base") { const v = baseVar(S.level); return {f: v ? baseScale(v) : () => css("--nodata"), mt, v}; }
  if (mt.kind==="val") {
    const s = d3.scaleSequentialLog(d3.interpolateRgbBasis([css("--mid"), "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])).domain([60000, 1200000]).clamp(true);
    return {f:s, mt};
  }
  const neg = mt.kind==="err" ? "#eb6834" : css("--neg"), pos = mt.kind==="err" ? "#6250d6" : css("--pos");
  const s = d3.scaleDivergingPow(d3.interpolateRgbBasis([neg, d3.interpolateRgb(neg, css("--mid"))(0.55), css("--mid"), d3.interpolateRgb(pos, css("--mid"))(0.55), pos])).domain([-mt.dom, 0, mt.dom]).exponent(0.5).clamp(true);
  return {f:s, mt};
}
function drawLegend(){
  const {f, mt} = colorScale(), box = document.getElementById("legend"); box.innerHTML = "";
  if (mt.kind==="cls" || mt.kind==="rw") {
    const items = mt.kind==="cls" ? [["Up (more than +1%)",1],["Flat (within ±1%)",0],["Down (more than −1%)",-1]] : [["Right call",1],["Wrong call",0]];
    items.forEach(([n,v]) => box.appendChild(el("span",{}, `<span class="swd" style="background:${f(v)}"></span> ${n}`)));
    box.appendChild(el("span",{}, `<span class="swd" style="background:var(--nodata);border:1px solid var(--line)"></span> no data`)); return;
  }
  if (mt.kind==="base") {
    const v = baseVar(S.level); if (!v) return;
    const b = v.breaks || [], cols = f.range ? f.range() : [];
    cols.forEach((c, k) => { const lab = k===0 ? `under ${bfmt(v, b[0])}` : k===b.length ? `${bfmt(v, b[b.length-1])}+` : `${bfmt(v, b[k-1])} – ${bfmt(v, b[k])}`;
      box.appendChild(el("span",{}, `<span class="swd" style="background:${c}"></span> ${lab}`)); });
    box.appendChild(el("span",{}, `<span class="swd" style="background:var(--nodata);border:1px solid var(--line)"></span> no data`)); return;
  }
  const W = 220, H = 34, svg = d3.select(box).append("svg").attr("width", W).attr("height", H).attr("aria-hidden","true");
  const id = "lg" + Math.random().toString(36).slice(2,7);
  const g = svg.append("defs").append("linearGradient").attr("id", id);
  const dom = mt.kind==="val" ? [Math.log(60000), Math.log(1200000)] : [-mt.dom, mt.dom];
  d3.range(0, 1.0001, 0.1).forEach(t => { const x = dom[0] + t*(dom[1]-dom[0]); g.append("stop").attr("offset", t).attr("stop-color", f(mt.kind==="val" ? Math.exp(x) : x)); });
  svg.append("rect").attr("x",8).attr("y",4).attr("width",W-16).attr("height",10).attr("rx",3).attr("fill",`url(#${id})`);
  const ticks = mt.kind==="val" ? [[0,"$60k"],[0.5,money(Math.exp((dom[0]+dom[1])/2))],[1,"$1.2M+"]] : [[0, pct(-mt.dom,0)], [0.5, mt.kind==="err" ? "0" : "0%"], [1, pct(mt.dom,0)+"+"]];
  ticks.forEach(([t,s]) => svg.append("text").attr("x", 8 + t*(W-16)).attr("y", 28).attr("text-anchor", t===0?"start":t===1?"end":"middle").attr("class","lbl").text(s));
  const nd = el("span", {}, `<span class="swd" style="background:var(--nodata);border:1px solid var(--line)"></span> no data`); box.appendChild(nd);
  if (mt.kind==="err") box.appendChild(el("span",{class:"note"},"orange = too low, violet = too high"));
}

const MAP = {};
function setupMap(){
  const box = document.getElementById("mapbox"), svg = d3.select("#mapsvg");
  const W = 975, H = 610;
  svg.attr("viewBox", `0 0 ${W} ${H}`).attr("preserveAspectRatio","xMidYMid meet");
  const us = D.geo;
  MAP.proj = d3.geoAlbersUsa().fitExtent([[10,10],[W-10,H-10]], topojson.feature(us, us.objects.nation));
  MAP.path = d3.geoPath(MAP.proj);
  MAP.W = W; MAP.H = H;
  MAP.g = svg.append("g");
  MAP.counties = topojson.feature(us, us.objects.counties).features;
  MAP.cpaths = MAP.g.append("g").selectAll("path").data(MAP.counties).join("path").attr("d", MAP.path).attr("vector-effect","non-scaling-stroke");
  MAP.g.append("path").datum(topojson.mesh(us, us.objects.states, (a,b)=>a!==b)).attr("d", MAP.path).attr("fill","none").attr("class","stmesh").attr("vector-effect","non-scaling-stroke");
  MAP.g.append("path").datum(topojson.mesh(us, us.objects.nation)).attr("d", MAP.path).attr("fill","none").attr("class","natmesh").attr("vector-effect","non-scaling-stroke");
  MAP.g2 = d3.select("#mapsel").attr("viewBox", `0 0 ${W} ${H}`).attr("preserveAspectRatio","xMidYMid meet").append("g");
  MAP.selRing = MAP.g2.append("g");
  MAP.t = d3.zoomIdentity;
  MAP.zoom = d3.zoom().scaleExtent([1, 40]).translateExtent([[0,0],[W,H]]).on("zoom", ev => { MAP.t = ev.transform; MAP.g.attr("transform", ev.transform); MAP.g2.attr("transform", ev.transform); drawPoints(); drawSel(); });
  svg.call(MAP.zoom).on("dblclick.zoom", null);
  document.getElementById("zin").onclick = () => svg.transition().duration(250).call(MAP.zoom.scaleBy, 2);
  document.getElementById("zout").onclick = () => svg.transition().duration(250).call(MAP.zoom.scaleBy, 0.5);
  document.getElementById("zreset").onclick = () => svg.transition().duration(300).call(MAP.zoom.transform, d3.zoomIdentity);
  svg.on("mousemove", onHover).on("mouseleave", () => { document.getElementById("tip").hidden = true; MAP.hover = null; drawSel(); });
  svg.on("click", ev => { const i = pick(ev); if (i!=null) selectArea(S.level, i, false); });
  new ResizeObserver(() => { if (!MAPVIEW(S.view) || !box.clientWidth) return; sizeCanvas(); drawPoints(); }).observe(box);
  sizeCanvas();
}
function sizeCanvas(){
  const c = document.getElementById("mapcanvas"), r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  c.width = Math.max(1, Math.round(r.width*dpr)); c.height = Math.max(1, Math.round(r.height*dpr));
  const s = Math.min(r.width/MAP.W, r.height/MAP.H); MAP.vb = {s, ox:(r.width - MAP.W*s)/2, oy:(r.height - MAP.H*s)/2, dpr};
}
function projectLevel(lv){
  const R = D.regions[lv]; if (R.xy) return;
  R.xy = new Float32Array(R.n*2).fill(NaN);
  const pts = [];
  for (let i=0;i<R.n;i++){ if (R.lat[i]==null) continue; const p = MAP.proj([R.lon[i], R.lat[i]]); if (!p) continue; R.xy[2*i]=p[0]; R.xy[2*i+1]=p[1]; pts.push(i); }
  R.qt = d3.quadtree(pts, i=>R.xy[2*i], i=>R.xy[2*i+1]);
  R.order = pts.slice().sort((a,b)=>(R.rank[b]??1e9)-(R.rank[a]??1e9));
}
function radius(lv, i){
  const k = MAP.t.k, R = D.regions[lv];
  if (lv==="metro") return Math.max(2.6, 13 - 2.1*Math.log2((R.rank[i]||1)+1)) / Math.sqrt(k) * 1.1;
  if (lv==="city") return Math.max(1.6, 6 - 0.9*Math.log2((R.rank[i]||1)+1)) / Math.pow(k, 0.6);
  return 1.7 / Math.pow(k, 0.55);
}
let RF = 0;
function render(){ if (!RF) RF = requestAnimationFrame(() => { RF = 0; renderNow(); }); }
function renderNow(){
  if (!D.maps[S.level] || !MAPVIEW(S.view)) return;
  const {f} = colorScale(), lv = S.level;
  const nod = css("--nodata"), land = css("--land");
  MAP.g.select(".stmesh").attr("stroke", css("--stateline")).attr("stroke-width", 0.9);
  MAP.g.select(".natmesh").attr("stroke", css("--stateline")).attr("stroke-width", 1);
  if (lv==="county") {
    MAP.cpaths.attr("fill", d => { const i = D.idx.fips.get(d.id); if (i==null) return nod; const v = metricVal(lv, i, S.f); return v==null ? nod : f(v); })
      .attr("stroke", css("--border")).attr("stroke-width", 0.25);
  } else {
    MAP.cpaths.attr("fill", land).attr("stroke", css("--border")).attr("stroke-width", 0.3);
  }
  drawPoints(); drawSel(); drawLegend(); updateTitles(); drawScatter(); drawLists(); drawTimelineMarker(); cmpMarker(); drawNational(); pickNote();
}
function drawPoints(){
  const c = document.getElementById("mapcanvas"), ctx = c.getContext("2d");
  ctx.setTransform(1,0,0,1,0,0); ctx.clearRect(0,0,c.width,c.height);
  if (S.level==="county" || !D.maps[S.level] || !MAP.vb) return;
  const lv = S.level, R = D.regions[lv]; projectLevel(lv);
  const {f} = colorScale(), {s, ox, oy, dpr} = MAP.vb, t = MAP.t;
  ctx.setTransform(dpr*s*t.k, 0, 0, dpr*s*t.k, dpr*(ox + s*t.x), dpr*(oy + s*t.y));
  const ring = css("--border"), nod = css("--nodata");
  const Sh = curShapes(lv);
  if (Sh) {
    const cw = c.width/dpr, chh = c.height/dpr;
    const vx0 = ((0-ox)/s - t.x)/t.k, vx1 = ((cw-ox)/s - t.x)/t.k, vy0 = ((0-oy)/s - t.y)/t.k, vy1 = ((chh-oy)/s - t.y)/t.k;
    const bb = Sh.bb, stroke = lv==="metro" || t.k >= 2.5;
    ctx.lineWidth = (lv==="metro" ? 0.7 : 0.45) / t.k; ctx.strokeStyle = ring; ctx.lineJoin = "round";
    for (let i=0;i<Sh.N;i++){
      if (!(bb[4*i+2] >= vx0 && bb[4*i] <= vx1 && bb[4*i+3] >= vy0 && bb[4*i+1] <= vy1)) continue;
      const p = shapePath(Sh, i); if (!p) continue;
      const v = metricVal(lv, i, S.f);
      ctx.fillStyle = v==null ? nod : f(v); ctx.fill(p, "evenodd");
      if (stroke) ctx.stroke(p);
    }
    ctx.strokeStyle = css("--stateline"); ctx.lineWidth = 0.9 / t.k;
    if (!MAP.stPath) MAP.stPath = new Path2D(MAP.path(topojson.mesh(D.geo, D.geo.objects.states, (a,b)=>a!==b)));
    ctx.stroke(MAP.stPath);
  }
  ctx.lineWidth = (lv==="zip" ? 0.25 : 0.6) / t.k;
  ctx.strokeStyle = ring;
  for (const i of R.order){
    if (Sh && Sh.featRing[i] !== Sh.featRing[i+1]) continue;
    const v = metricVal(lv, i, S.f);
    if (v==null && lv==="zip") continue;
    const r = radius(lv,i);
    ctx.beginPath(); ctx.arc(R.xy[2*i], R.xy[2*i+1], r, 0, 2*Math.PI);
    ctx.fillStyle = v==null ? nod : f(v); ctx.fill();
    if (lv!=="zip" || t.k > 3) ctx.stroke();
  }
}
function drawSel(){
  MAP.selRing.selectAll("*").remove();
  const draw = (i, cls) => {
    if (i==null) return;
    if (S.level==="county") {
      const fips = D.regions.county.fips[i]; const feat = MAP.counties.find(d=>d.id===fips); if (!feat) return;
      MAP.selRing.append("path").attr("d", MAP.path(feat)).attr("fill","none").attr("stroke", css("--ink")).attr("stroke-width", cls==="sel"?2.6:1.6).attr("vector-effect","non-scaling-stroke");
    } else {
      const Sh = curShapes(S.level);
      if (Sh && Sh.featRing[i] !== Sh.featRing[i+1]) {
        MAP.selRing.append("path").attr("d", shapeD(Sh, i)).attr("fill","none").attr("fill-rule","evenodd").attr("stroke", css("--ink")).attr("stroke-width", cls==="sel"?2.6:1.6).attr("vector-effect","non-scaling-stroke");
        return;
      }
      const R = D.regions[S.level]; projectLevel(S.level); if (isNaN(R.xy[2*i])) return;
      MAP.selRing.append("circle").attr("cx", R.xy[2*i]).attr("cy", R.xy[2*i+1]).attr("r", radius(S.level,i) + 2.5/MAP.t.k).attr("fill","none").attr("stroke", css("--ink")).attr("stroke-width", cls==="sel"?2:1.2).attr("vector-effect","non-scaling-stroke");
    }
  };
  if (S.sel && S.sel.lv===S.level) draw(S.sel.i, "sel");
  if (MAP.hover!=null) draw(MAP.hover, "hov");
}
function pick(ev){
  if (!D.maps[S.level]) return null;
  if (S.level==="county") { const d = ev.target.__data__; if (!d || !d.id) return null; const i = D.idx.fips.get(d.id); return i==null ? null : i; }
  const R = D.regions[S.level]; projectLevel(S.level);
  const [px, py] = d3.pointer(ev, MAP.g.node());
  const Sh = curShapes(S.level);
  if (Sh) {
    const j = pickShape(S.level, px, py); if (j!=null) return j;
    const d = R.qt.find(px, py, 10 / MAP.t.k);
    return d!=null && Sh.featRing[d]===Sh.featRing[d+1] ? d : null;
  }
  return R.qt.find(px, py, 14 / MAP.t.k) ?? null;
}
function onHover(ev){
  const i = pick(ev), tip = document.getElementById("tip");
  MAP.hover = i; drawSel();
  if (i==null) { tip.hidden = true; return; }
  const lv = S.level, R = D.regions[lv], f = S.f;
  const a = lp(lv,i,f);
  const rows = [["Home value", money(a==null?null:Math.exp(a))], ["Past 12 months", pct(metricVal(lv,i,f,"past"))],
    [MN(S.model) + " forecast", pct(metricVal(lv,i,f,"pred"))], ["What happened next", pct(metricVal(lv,i,f,"next"))]];
  if (isBase()) { const v = baseVar(lv), T = v && baseT(v, QF()[f]);
    rows.splice(0, rows.length, [v ? v.name + (T ? ", " + baseLabel(v, T.t) : "") : "", v ? bfmt(v, metricVal(lv,i,f)) : "—"], ["Home value", money(a==null?null:Math.exp(a))], ["Past 12 months", pct(metricVal(lv,i,f,"past"))]); }
  if (isLive()) { const L = liveOf(lv); rows.splice(2, 2, [MN(S.model) + ", live " + liveSpan(lv), pct(metricVal(lv,i,f,"live"))], ["Average over all " + PL[lv].toLowerCase(), pct(liveNat(lv))]); }
  tip.innerHTML = `<b>${esc(R.label[i])}</b><div class="note">${mlabel(QF()[f])}</div><div class="kv">${rows.map(r=>`<span>${r[0]}</span><span>${r[1]}</span>`).join("")}</div>`;
  tip.hidden = false;
  const bx = document.getElementById("mapbox").getBoundingClientRect();
  let x = ev.clientX - bx.left + 14, y = ev.clientY - bx.top + 14;
  if (x + 260 > bx.width) x = ev.clientX - bx.left - 270;
  if (y + 130 > bx.height) y = ev.clientY - bx.top - 140;
  tip.style.left = Math.max(4,x) + "px"; tip.style.top = Math.max(4,y) + "px";
}
function liveSpan(lv){ const L = liveOf(lv); if (!L) return ""; const m = L.originIdx; return `${mlabel(m)} → ${mlabel(m+12)}`; }
function updateTitles(){
  const mt = METRICS.find(m=>m.k===S.metric), mo = MODELS.find(m=>m.k===S.model);
  if (isLive()) {
    const L = liveOf(S.level), lm = D.meta.live && D.meta.live[S.level];
    document.getElementById("mapEyebrow").textContent = `${PL[S.level]}, forecast made ${L ? mlabel(L.originIdx) : "—"}`;
    document.getElementById("mapTitle").textContent = `Live forecast, ${liveSpan(S.level)}, ${mo.short}${design(S.level)!=="main" ? ", " + designOf(S.level, design(S.level)).short : ""}`;
    document.getElementById("modelCtl").style.visibility = "visible";
    document.getElementById("dateBig").textContent = L ? liveSpan(S.level) : "—";
    document.getElementById("tlnote").textContent = L
      ? `${S.model==="main" && design(S.level)==="main" ? lm.model : MN(S.model) + (design(S.level)!=="main" ? " (" + designOf(S.level, design(S.level)).short + ")" : "")}, fitted once on every month whose 12-month outcome is known (to ${lm.train_last_date}), then run on the latest month of data. These forecasts are not scored yet: the outcome arrives in ${mlabel(L.originIdx+12)}. Move the slider to see the tested forecasts instead.`
      : `No live forecast for ${PL[S.level].toLowerCase()} yet: run python src/6_live_forecast/forecast_live.py ${S.level}, then python dashboard/build_live.py.`;
    return;
  }
  const showPick = vis => ["designCtl","targetCtl"].forEach(id => document.getElementById(id).style.visibility = vis);
  if (isBase()) {
    const v = baseVar(S.level), T = v && baseT(v, QF()[S.f]);
    document.getElementById("mapEyebrow").textContent = `${PL[S.level]}, base data, ${v ? v.source : ""}`;
    document.getElementById("mapTitle").textContent = v ? v.name : mt.name;
    document.getElementById("modelCtl").style.visibility = "hidden"; showPick("hidden");
    document.getElementById("dateBig").textContent = T ? baseLabel(v, T.t) : mlabel(QF()[S.f]);
    document.getElementById("tlnote").textContent = !v ? `Not available for ${PL[S.level].toLowerCase()}.`
      : `${v.desc} Source: ${v.source}. Data from ${baseLabel(v, 0)} to ${baseLabel(v, v.nt-1)}${v.freq==="year" ? ", one value a year" : ""}.` + (T ? (T.lag ? ` No ${D.base.years[T.t+v.t0]+T.lag} value yet: showing ${baseLabel(v, T.t)}.` : "") : ` Nothing at ${mlabel(QF()[S.f])}: move the timeline.`);
    return;
  }
  showPick("visible");
  document.getElementById("mapEyebrow").textContent = `${PL[S.level]}, ${mlabel(QF()[S.f])}`;
  const dk = design(S.level), dsh = dk!=="main" ? designOf(S.level, dk).short : null;
  document.getElementById("mapTitle").textContent = mt.cls ? (mt.needsModel ? `${mt.name}, ${clsName(S.level, S.cls)}` : mt.name)
    : mt.needsModel ? `${mt.name}, ${mo ? mo.short : "Main model"}${dsh ? ", " + dsh : ""}` : mt.name;
  document.getElementById("modelCtl").style.visibility = mt.needsModel ? "visible" : "hidden";
  document.getElementById("dateBig").textContent = mlabel(QF()[S.f]);
  const L = D.meta.levels[S.level], pm = L.predMonths;
  const has = D.maps[S.level].qpos.has(QF()[S.f]);
  const dsel = designOf(S.level, design(S.level));
  let note = design(S.level)!=="main" && dsel ? `Map: ${dsel.name}, tested ${dsel.from} to ${dsel.to}${dsel.quarterOnly ? " at quarter-ends" : ""}, ${dsel.areas.toLocaleString()} ${PL[S.level].toLowerCase()}. Area charts and the timeline strip use ${L.model.charAt(0).toLowerCase() + L.model.slice(1)}.` : `${L.model}. Tested forecasts ${mlabel(pm[0])} – ${mlabel(lastTested(S.level) ?? pm[pm.length-1])} (${L.tests})` + ((L.pendingMonths||[]).length ? `; forecasts made ${mlabel(L.pendingMonths[0])} – ${mlabel(L.pendingMonths[L.pendingMonths.length-1])} use ${L.pendingModel} with the same yearly retraining, and are not scored yet.` : ".");
  if ((mt.needsModel || mt.k==="local") && !has) note = `No forecasts at this date for ${PL[S.level].toLowerCase()}. ` + note + " Move the slider into the shaded band.";
  const lastOut = D.meta.months.length - 13;
  if (isPending(S.level, QF()[S.f])) note = `Forecast made ${mlabel(QF()[S.f])}: not scored yet, the outcome arrives in ${mlabel(QF()[S.f]+12)}. ` + note;
  if (mt.k==="next" || mt.k==="err") note += ` “What happened next” needs 12 more months of data, so it ends in ${mlabel(lastOut)}.`;
  document.getElementById("tlnote").textContent = note;
}

const TL = {};
function drawTimeline(){
  const box = document.getElementById("tlchart"); box.innerHTML = "";
  const W = box.clientWidth || 700, H = 74, m = {l:42, r:10, t:6, b:18};
  const svg = d3.select(box).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("height", H);
  const months = D.meta.months, us = D.meta.us;
  const x = d3.scaleTime().domain([mdate(0), mdate(months.length-1)]).range([m.l, W-m.r]);
  const ch = []; for (let k=12;k<us.length;k++) if (us[k]!=null && us[k-12]!=null) ch.push([k, (us[k]-us[k-12])/2000]);
  const y = d3.scaleLinear().domain(d3.extent(ch, d=>d[1])).nice().range([H-m.b, m.t]);
  const L = D.meta.levels[S.level], pm = L.predMonths;
  const lt = lastTested(S.level) ?? pm[pm.length-1], pend = L.pendingMonths || [];
  svg.append("rect").attr("x", x(mdate(pm[0]))).attr("width", x(mdate(lt)) - x(mdate(pm[0]))).attr("y", m.t).attr("height", H-m.b-m.t).attr("fill", css("--accent-soft"));
  if (pend.length) svg.append("rect").attr("x", x(mdate(lt))).attr("width", x(mdate(pend[pend.length-1])) - x(mdate(lt))).attr("y", m.t).attr("height", H-m.b-m.t).attr("fill", css("--accent-soft")).attr("opacity", 0.45);
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W>600?13:6).tickSize(3));
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(3).tickFormat(v=>pct(v,0)).tickSize(3));
  svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--line"));
  svg.append("path").datum(ch).attr("fill","none").attr("stroke",css("--ink2")).attr("stroke-width",1.6).attr("d", d3.line().x(d=>x(mdate(d[0]))).y(d=>y(d[1])));
  if (W > 520) svg.append("text").attr("x", x(mdate(pm[0]))+4).attr("y", m.t+11).attr("class","lbl").text("forecasts tested here");
  if (W > 520 && pend.length) svg.append("text").attr("x", x(mdate(pend[pend.length-1]))-2).attr("y", H-m.b-4).attr("text-anchor","end").attr("class","lbl").text("not scored yet");
  svg.append("text").attr("x", m.l+4).attr("y", m.t+11).attr("class","lbl").text("US home values, 12-month change");
  TL.x = x; TL.svg = svg; TL.H = H; TL.m = m;
  TL.marker = svg.append("line").attr("y1", m.t).attr("y2", H-m.b).attr("stroke", css("--ink")).attr("stroke-width", 1.5);
  svg.on("click", ev => { const [px] = d3.pointer(ev); const d = x.invert(px); let best = 0, bd = 1e18; QF().forEach((mm,fi)=>{ const dd = Math.abs(mdate(mm)-d); if (dd<bd){bd=dd;best=fi;} }); setFrame(best); }).style("cursor","pointer");
  drawTimelineMarker();
}
function drawTimelineMarker(){ if (!TL.marker) return; const L = liveOf(S.level); const xx = TL.x(mdate(isLive() && L ? L.originIdx : QF()[S.f])); TL.marker.attr("x1", xx).attr("x2", xx); }
function setFrame(f){ if (isLive()) { S.metric = "pred"; document.getElementById("metricSel").value = "pred"; } S.f = Math.max(0, Math.min(QF().length-1, f)); document.getElementById("slider").value = S.f; render(); if (S.sel) drawDetail(); }

const pctI = x => x==null||!isFinite(x) ? "—" : Math.round(x*100) + "%";
function drawScatter(){
  if (isBase()) return drawBasePanel();
  if (isLive()) return drawLiveHist();
  const box = document.getElementById("scatter"); box.innerHTML = "";
  { const h3 = box.parentElement.querySelector("h3"); if (h3) h3.textContent = "Forecast vs actual, every area"; }
  const lv = S.level, M = D.maps[lv], R = D.regions[lv];
  const model = S.model;
  const pts = [];
  for (let i=0;i<M.N;i++){ const p = metricVal(lv,i,S.f,"pred",model), y = metricVal(lv,i,S.f,"next"); if (p!=null && y!=null) pts.push([p,y,i]); }
  const note = document.getElementById("scatterNote");
  if (!pts.length) { note.textContent = ""; const m0 = QF()[S.f];
    box.innerHTML = isPending(lv, m0) ? `<div class="empty">The forecasts made in ${mlabel(m0)} are on the map, but their outcome arrives in ${mlabel(m0+12)}, so they cannot be checked yet. Pick a date up to ${mlabel(lastTested(lv))} to compare forecasts with what happened.</div>`
      : `<div class="empty">No tested forecasts at ${mlabel(m0)} for this level. Pick a date inside the shaded band on the timeline (and no later than ${mlabel(lastTested(lv))}, so the outcome is known).</div>`; return; }
  const rmse = Math.sqrt(d3.mean(pts, d=>(d[0]-d[1])**2));
  const momR = Math.sqrt(d3.mean(pts, d=>{ const m = metricVal(lv,d[2],S.f,"past"); return m==null?null:(m-d[1])**2; }));
  note.innerHTML = `${pts.length.toLocaleString()} ${PL[lv].toLowerCase()}, typical miss at this date: <b class="mono">${missPts(rmse)}</b> for ${(model==="main" && design(lv)!=="main" ? designOf(lv, design(lv)).short : MODELS.find(m=>m.k===model).short).toLowerCase()} vs <span class="mono">${missPts(momR)}</span> for momentum. Dots on the diagonal were forecast exactly.`;
  const W = box.clientWidth || 400, H = Math.min(340, Math.max(240, W*0.75)), m = {l:46,r:10,t:8,b:34};
  const ext = d3.extent(pts.flatMap(d=>[d[0],d[1]])); const lo = Math.max(-0.4, ext[0]), hi = Math.min(0.5, ext[1]);
  const x = d3.scaleLinear().domain([lo,hi]).nice().range([m.l, W-m.r]), y = d3.scaleLinear().domain(x.domain()).range([H-m.b, m.t]);
  const wrap = d3.select(box).style("height", H+"px");
  const svg = wrap.append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H).style("position","absolute").style("inset","0");
  svg.append("g").attr("class","grid").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(5).tickSize(-(H-m.t-m.b)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(5).tickFormat(v=>pct(v,0)).tickSize(3));
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat(v=>pct(v,0)).tickSize(3));
  svg.append("line").attr("x1",x(x.domain()[0])).attr("y1",y(x.domain()[0])).attr("x2",x(x.domain()[1])).attr("y2",y(x.domain()[1])).attr("stroke",css("--ink3")).attr("stroke-dasharray","4 3");
  svg.append("text").attr("x",W-m.r).attr("y",H-4).attr("text-anchor","end").attr("class","lbl").text("forecast →");
  svg.append("text").attr("x",m.l+4).attr("y",m.t+10).attr("class","lbl").text("↑ actual");
  const cv = wrap.append("canvas").style("position","absolute").style("inset","0").style("width","100%").style("height",H+"px").node();
  const dpr = window.devicePixelRatio||1; cv.width = W*dpr; cv.height = H*dpr; const ctx = cv.getContext("2d"); ctx.scale(dpr,dpr);
  ctx.fillStyle = css("--s1"); ctx.globalAlpha = pts.length > 5000 ? 0.18 : pts.length > 1000 ? 0.35 : 0.6;
  const r = pts.length > 5000 ? 1.3 : 2.4;
  for (const [p,yy] of pts){ if (p<x.domain()[0]||p>x.domain()[1]||yy<y.domain()[0]||yy>y.domain()[1]) continue; ctx.beginPath(); ctx.arc(x(p), y(yy), r, 0, 6.283); ctx.fill(); }
  ctx.globalAlpha = 1;
  if (S.sel && S.sel.lv===lv) { const s = pts.find(d=>d[2]===S.sel.i); if (s){ ctx.strokeStyle = css("--ink"); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x(s[0]), y(s[1]), 5, 0, 6.283); ctx.stroke(); } }
  const qt = d3.quadtree(pts, d=>x(d[0]), d=>y(d[1]));
  const tip = el("div",{class:"tip",hidden:""}); box.appendChild(tip);
  svg.on("mousemove", ev => { const [px,py] = d3.pointer(ev); const d = qt.find(px,py,10); if(!d){tip.hidden=true;return;}
    tip.innerHTML = `<b>${esc(R.label[d[2]])}</b><div class="kv"><span>Forecast</span><span>${pct(d[0])}</span><span>Happened</span><span>${pct(d[1])}</span></div>`; tip.hidden=false;
    tip.style.left = Math.min(px+12, W-200)+"px"; tip.style.top = Math.max(0,py-50)+"px"; })
    .on("mouseleave", ()=>tip.hidden=true)
    .on("click", ev => { const [px,py] = d3.pointer(ev); const d = qt.find(px,py,10); if (d) selectArea(lv, d[2], true); });
}
function drawLiveHist(){
  const box = document.getElementById("scatter"); box.innerHTML = "";
  const lv = S.level, L = liveOf(lv), R = D.regions[lv], note = document.getElementById("scatterNote");
  const h3 = box.parentElement.querySelector("h3"); if (h3) h3.textContent = "Live forecasts, every area";
  if (!L) { note.textContent = ""; box.innerHTML = `<div class="empty">No live forecast for this level yet.</div>`; return; }
  const v = []; for (let i=0;i<R.n;i++){ const a = metricVal(lv,i,S.f,"live"); if (a!=null) v.push(a); }
  if (!v.length) { note.textContent = ""; box.innerHTML = `<div class="empty">No live forecast from this model for this data / setup.</div>`; return; }
  const sv = v.slice().sort(d3.ascending), down = d3.mean(v, d=>d<0?1:0), med = d3.median(v);
  note.innerHTML = `${v.length.toLocaleString()} ${PL[lv].toLowerCase()}, median <b class="mono">${pct(med)}</b>, <b class="mono">${Math.round(down*100)}%</b> forecast to fall, average <span class="mono">${pct(liveNat(lv))}</span> (${esc(MN(S.model))}${design(lv)!=="main" ? ", " + esc(designOf(lv, design(lv)).short) : ""}). Not scored yet.`;
  const W = box.clientWidth || 400, H = 260, m = {l:46,r:10,t:10,b:34};
  const lo = Math.max(-0.25, d3.quantile(sv, 0.002)), hi = Math.min(0.3, d3.quantile(sv, 0.998));
  const x = d3.scaleLinear().domain([lo, hi]).nice().range([m.l, W-m.r]);
  const bins = d3.bin().domain(x.domain()).thresholds(x.ticks(40))(v.filter(d=>d>=x.domain()[0]&&d<=x.domain()[1]));
  const y = d3.scaleLinear().domain([0, d3.max(bins, b=>b.length)]).nice().range([H-m.b, m.t]);
  d3.select(box).style("height", null);
  const svg = d3.select(box).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
  svg.append("g").attr("class","grid").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W-m.l-m.r)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(d3.format("~s")).tickSize(3));
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(6).tickFormat(d=>pct(d,0)).tickSize(3));
  svg.selectAll(null).data(bins).join("rect").attr("x",b=>x(b.x0)+1).attr("width",b=>Math.max(1,x(b.x1)-x(b.x0)-2)).attr("y",b=>y(b.length)).attr("height",b=>y(0)-y(b.length)).attr("rx",2)
    .attr("fill",b=>css(b.x1<=0?"--neg":"--pos")).append("title").text(b=>`${pct(b.x0)} to ${pct(b.x1)}: ${b.length} areas`);
  const nat = liveNat(lv);
  if (nat!=null && nat >= x.domain()[0] && nat <= x.domain()[1]) { svg.append("line").attr("x1",x(nat)).attr("x2",x(nat)).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--s2")).attr("stroke-width",2);
    svg.append("text").attr("x",x(nat)+4).attr("y",m.t+10).attr("class","lbl").text("average"); }
  svg.append("text").attr("x",W-m.r).attr("y",H-4).attr("text-anchor","end").attr("class","lbl").text("live forecast, next 12 months →");
}
function drawLists(){
  const lv = S.level, M = D.maps[lv], R = D.regions[lv];
  const bv = isBase() ? baseVar(lv) : null;
  const metric = isBase() ? S.metric : ["val","cls","rw"].includes(METRICS.find(m=>m.k===S.metric).kind) ? "pred" : S.metric;
  const mt = METRICS.find(m=>m.k===metric);
  document.getElementById("listsTitle").textContent = isLive() ? `Highest and lowest live forecasts, ${liveSpan(lv)}` : bv ? `Highest and lowest: ${bv.name.toLowerCase()}` : `Highest and lowest at this date: ${mt.name.toLowerCase()}`;
  const mdl = METRICS.find(m=>m.k===S.metric).cls ? "main" : S.model;
  const v = []; for (let i=0;i<M.N;i++){ const a = metricVal(lv,i,S.f,metric,mdl); if (a!=null) v.push([a,i]); }
  const mk = (id, arr, title) => {
    const box = document.getElementById(id); box.innerHTML = "";
    if (!arr.length){ box.innerHTML = `<div class="empty">Nothing to rank at this date.</div>`; return; }
    const t = el("table"); t.innerHTML = `<thead><tr><th>${title}</th><th style="text-align:right">${bv ? "Value" : metric==="err"?"Error":"Change"}</th></tr></thead>`;
    const tb = el("tbody");
    arr.forEach(([a,i]) => { const tr = el("tr",{class:"click"}); tr.innerHTML = `<td>${esc(R.label[i])}</td><td class="n">${bv ? bfmt(bv, a) : metric==="err"?pp(a):pct(a)}</td>`; tr.onclick = () => selectArea(lv,i,true); tb.appendChild(tr); });
    t.appendChild(tb); box.appendChild(t);
  };
  v.sort((a,b)=>b[0]-a[0]);
  mk("listUp", v.slice(0,8), "Highest"); mk("listDown", v.slice(-8).reverse(), "Lowest");
}

async function selectArea(lv, i, zoomTo){
  S.sel = {lv, i};
  if (lv !== S.level) { await setLevel(lv); }
  drawSel(); drawScatter();
  if (zoomTo && lv!=="county") {
    const R = D.regions[lv]; projectLevel(lv);
    const Sh = curShapes(lv), bb = Sh && Sh.bb;
    if (bb && bb[4*i]===bb[4*i]) { const [x0,y0,x1,y1] = [bb[4*i],bb[4*i+1],bb[4*i+2],bb[4*i+3]]; const k = Math.max(1, Math.min(40, 0.3/Math.max((x1-x0)/MAP.W,(y1-y0)/MAP.H))); d3.select("#mapsvg").transition().duration(500).call(MAP.zoom.transform, d3.zoomIdentity.translate(MAP.W/2-k*(x0+x1)/2, MAP.H/2-k*(y0+y1)/2).scale(k)); }
    else if (!isNaN(R.xy[2*i])) { const k = Math.max(MAP.t.k, lv==="metro"?2.5:lv==="city"?5:7); d3.select("#mapsvg").transition().duration(500).call(MAP.zoom.transform, d3.zoomIdentity.translate(MAP.W/2 - k*R.xy[2*i], MAP.H/2 - k*R.xy[2*i+1]).scale(k)); }
  } else if (zoomTo && lv==="county") {
    const feat = MAP.counties.find(d=>d.id===D.regions.county.fips[i]);
    if (feat){ const [[x0,y0],[x1,y1]] = MAP.path.bounds(feat); const k = Math.min(8, 0.18/Math.max((x1-x0)/MAP.W,(y1-y0)/MAP.H)); d3.select("#mapsvg").transition().duration(500).call(MAP.zoom.transform, d3.zoomIdentity.translate(MAP.W/2-k*(x0+x1)/2, MAP.H/2-k*(y0+y1)/2).scale(k)); }
  }
  drawDetail();
}
function findByName(lv, name, state){
  const R = D.regions[lv]; if (!R) return null;
  for (let i=0;i<R.n;i++) if (R.name[i]===name && (state==null || R.state[i]===state)) return i;
  return null;
}
async function jump(lv, name, state){ await setLevel(lv); const i = findByName(lv, name, state); if (i!=null) selectArea(lv, i, true); }

async function drawDetailData(){
  const box = document.getElementById("detail"), {lv, i} = S.sel, R = D.regions[lv], v = baseVar(lv), tok = (S.detTok = (S.detTok || 0) + 1);
  box.innerHTML = "";
  box.appendChild(el("div",{class:"eyebrow"}, `${LNAME[lv]}, base data`));
  box.appendChild(el("h2",{}, esc(R.label[i])));
  const crumbs = [];
  if (lv==="zip") { if (R.city[i]) crumbs.push(["city", R.city[i], R.state[i]]); if (R.county[i]) crumbs.push(["county", R.county[i], R.state[i]]); if (R.metro[i]) crumbs.push(["metro", R.metro[i], null]); }
  if (lv==="city") { if (R.county[i]) crumbs.push(["county", R.county[i], R.state[i]]); if (R.metro[i]) crumbs.push(["metro", R.metro[i], null]); }
  if (lv==="county" && R.metro[i]) crumbs.push(["metro", R.metro[i], null]);
  if (crumbs.length) { const c = el("div",{class:"row",style:"gap:6px"}); crumbs.forEach(([l,n,st]) => { const b = el("span",{class:"chip link",role:"button",tabindex:"0"}, `${LNAME[l]}: ${esc(n)}`); b.onclick = () => jump(l,n,st); c.appendChild(b); }); box.appendChild(c); }
  if (!v) { box.appendChild(el("p",{class:"note"}, "This dataset is not available at this level.")); return; }
  await ensureBase(lv, v.key);
  if (tok !== S.detTok || !S.sel || S.sel.i!==i || S.sel.lv!==lv) return;
  const A = D.baseArr[lv + "/" + v.key], N = D.meta.levels[lv].N, T = baseT(v, QF()[S.f]);
  const st = (k,val,sub) => `<div class="stat"><div class="k">${k}</div><div class="v">${val}</div>${sub?`<div class="s">${sub}</div>`:""}</div>`;
  const stats = el("div",{class:"stats"});
  if (T) {
    const x0 = bdec(v, A[T.t*N + i]), step = v.freq === "year" ? 1 : 12, xp = T.t - step >= 0 ? bdec(v, A[(T.t-step)*N + i]) : null;
    let below = 0, n = 0; if (x0 != null) for (let j = 0; j < N; j++) { const c = A[T.t*N + j]; if (c === NA16) continue; n++; if (bdec(v, c) < x0) below++; }
    const chg = x0==null || xp==null ? "—" : v.scale === "div" || v.fmt === "pct" || v.fmt === "pct0" ? (x0 - xp >= 0 ? "+" : "−") + Math.abs(x0 - xp).toFixed(1) + " pts" : pct(Math.log(x0/xp));
    stats.innerHTML = st(`${esc(v.name)}, ${baseLabel(v, T.t)}`, bfmt(v, x0)) + st(v.freq === "year" ? "Change over 1 year" : "Change over 12 months", chg)
      + st("Higher than", x0==null ? "—" : Math.round(100*below/Math.max(1,n)) + "%", `of ${n.toLocaleString()} ${PL[lv].toLowerCase()}`);
  } else stats.innerHTML = st(esc(v.name), "—", `no data at ${mlabel(QF()[S.f])}`);
  box.appendChild(stats);
  drawAreaBase(box, lv, i);
  box.appendChild(el("h3",{}, "Other datasets for this area"));
  const ch = el("div",{class:"row",style:"gap:6px;flex-wrap:wrap"});
  (D.base.levels[lv] || []).forEach(b => { const c = el("span",{class:"chip link"+(b.key===v.key?" on":""),role:"button",tabindex:"0",title:b.desc}, esc(b.name));
    c.onclick = async () => { S.metric = "b:" + b.key; document.getElementById("metricSel").value = S.metric; await ensureBase(lv, b.key); render(); drawDetail(); }; ch.appendChild(c); });
  box.appendChild(ch);
}
async function drawDetail(){
  const box = document.getElementById("detail");
  if (!S.sel) { box.innerHTML = `<div class="eyebrow">Area detail</div><h2>Click an area</h2><p class="note">Click a dot or county on the map, a dot in the scatter, a row in the lists, or search by name. You will see its home-value history, every forecast the model made for it and how the latest forecast was built.</p>`; return; }
  if (isData()) return drawDetailData();
  const {lv, i} = S.sel, R = D.regions[lv], L = D.meta.levels[lv], tok = (S.detTok = (S.detTok || 0) + 1);
  const stale = () => tok !== S.detTok || !S.sel || S.sel.i!==i || S.sel.lv!==lv;
  box.innerHTML = `<div class="note">Loading ${esc(R.label[i])}…</div>`;
  const det = await ensureDetail(lv, i);
  if (stale()) return;
  const M = det.M, PM = det.PM, j = i - det.start;
  const val = m => { const v = det.v[j*M + m]; return v===NA16 ? null : v/2000; };
  const pr = (k, pi) => { const v = det.p[(k*PM + pi)*det.n + j]; return v===NA16 ? null : v/10000; };
  const pm = L.predMonths, m0 = QF()[S.f];
  const hist = []; for (let m=0;m<M;m++){ const a = val(m); if (a!=null) hist.push([m,a]); }
  const fc = pm.map((m,pi) => ({m, main:pr(0,pi), ar:pr(1,pi), lgbm:pr(2,pi), rel:pr(3,pi), lgbm_rel:pr(3,pi), a:val(m),
    mom: (val(m)!=null && val(m-12)!=null) ? val(m)-val(m-12) : null,
    act: (val(m)!=null && m+12<M && val(m+12)!=null) ? val(m+12)-val(m) : null, nat:L.nat[pi], lm:L.lgbmMean[pi]})).filter(d=>d.main!=null);
  const crumbs = [];
  if (lv==="zip") { if (R.city[i]) crumbs.push(["city", R.city[i], R.state[i]]); if (R.county[i]) crumbs.push(["county", R.county[i], R.state[i]]); if (R.metro[i]) crumbs.push(["metro", R.metro[i], null]); }
  if (lv==="city") { if (R.county[i]) crumbs.push(["county", R.county[i], R.state[i]]); if (R.metro[i]) crumbs.push(["metro", R.metro[i], null]); }
  if (lv==="county" && R.metro[i]) crumbs.push(["metro", R.metro[i], null]);
  box.innerHTML = "";
  box.appendChild(el("div",{class:"eyebrow"}, `${LNAME[lv]}, size rank ${R.rank[i]!=null ? (R.rank[i]+1).toLocaleString() : "—"}`));
  box.appendChild(el("h2",{}, esc(R.label[i])));
  if (crumbs.length) { const c = el("div",{class:"row",style:"gap:6px"}); crumbs.forEach(([l,n,s]) => { const b = el("span",{class:"chip link",role:"button",tabindex:"0"}, `${LNAME[l]}: ${esc(n)}`); b.onclick = () => jump(l,n,s); b.onkeydown = e=>{ if(e.key==="Enter") jump(l,n,s); }; c.appendChild(b); }); box.appendChild(c); }
  const cur = fc.find(d=>d.m===m0);
  const mv = isLive() && liveOf(lv) ? liveOf(lv).originIdx : m0;
  const a0 = val(mv);
  const stats = el("div",{class:"stats"});
  const st = (k,v,s) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div>${s?`<div class="s">${s}</div>`:""}</div>`;
  stats.innerHTML = st("Home value, " + mlabel(mv), money(a0==null?null:Math.exp(a0))) +
    st("Past 12 months", pct(a0!=null&&val(mv-12)!=null ? a0-val(mv-12) : null)) +
    (isLive() ? "" : st("Forecast, next 12 months", pct(cur?.main), cur ? `made ${mlabel(m0)}` : "no forecast at this date") +
    (cur && cur.act==null && isPending(lv, m0) ? st("What happened", "—", `not known until ${mlabel(m0+12)}`) : st("What happened", pct(cur?.act), cur && cur.act!=null ? `miss ${pp(cur.main-cur.act)}` : "")));
  box.appendChild(stats);
  if (isBase()) drawAreaBase(box, lv, i);
  const LV = liveOf(lv), liveMain = LV ? LV.main[i] : null;
  const live = LV && liveMain!=null ? {m:LV.originIdx, main:liveMain, ar:LV.ar[i], lgbm:LV.lgbm[i], rel:LV.rel[i], nat:LV.nat, lm:LV.lgbmMean, a:val(LV.originIdx), act:null} : null;
  if (LV) { const lt = el("div",{class:"stat live"}); lt.innerHTML = `<div class="k">Live forecast, ${liveSpan(lv)}</div><div class="v">${pct(liveMain)}</div><div class="s">${live ? `home value ${money(live.a==null?null:Math.exp(live.a))} → about ${money(live.a==null?null:Math.exp(live.a+liveMain))}, not scored yet` : "no live forecast for this area"}</div>`; box.appendChild(lt); }
  if (!fc.length) { box.appendChild(el("p",{class:"note"}, "This area has home values but no tested forecasts (it joined Zillow too late or lacks features).")); }
  const t22 = S.scWin === "22", yr = m => 2000 + Math.floor((2 + m) / 12);
  const sc = fc.filter(d => d.act!=null && (!t22 || yr(d.m) >= 2022));
  if (sc.length) {
    const r = k => Math.sqrt(d3.mean(sc, d=>(d[k]-d.act)**2));
    const t = el("div",{class:"tbl"});
    t.innerHTML = `<table><thead><tr><th>This area's record</th><th style="text-align:right">Typical miss</th><th style="text-align:right">Right direction</th></tr></thead><tbody>${
      [["main",MN("main")],["ar",MN("ar")],["lgbm_rel",MN("lgbm_rel")],["lgbm",MN("lgbm")],["mom",MN("mom")]].filter(([k]) => !Array.isArray(ED.mapModels) || KEEP.has(k)).map(([k,n]) => `<tr${k==="main"?' class="hl"':""}><td>${n}</td><td class="n">${missPts(r(k))}</td><td class="n">${Math.round(100*d3.mean(sc,d=>Math.sign(d[k])===Math.sign(d.act)?1:0))}%</td></tr>`).join("")
    }</tbody></table><p class="note">${sc.length} tested forecasts, made ${t22 ? "in 2022–2025" : `${mlabel(sc[0].m)} to ${mlabel(sc[sc.length-1].m)}`} (switch with Test years below the map).${t22 ? "" : ` The ${LNAME[lv].toLowerCase()}-wide typical miss of the main model is ${missPts(L.rmse.main)}.`}</p>`;
    box.appendChild(t);
  }
  box.appendChild(el("h3",{}, "Home value and forecasts"));
  const c1 = el("div",{class:"chart"}); box.appendChild(c1);
  drawValueChart(c1, hist, fc, m0, live);
  if (fc.length) {
    box.appendChild(el("h3",{}, "12-month change, forecast vs actual"));
    const c2 = el("div",{class:"chart"}); box.appendChild(c2);
    drawChangeChart(c2, fc, m0);
  }
  const dz = D.meta.designs && D.meta.designs[lv];
  if (dz && dz.extra.length) {
    let dp = null; try { dp = await ensureDPred(lv, i); } catch(e) {}
    if (stale()) return;
    if (dp) {
      const jj = i - dp.start, fcm = new Map(fc.map(d=>[d.m,d]));
      const dv = (k, t) => { const v = dp.p[(k*dp.DM + t)*dp.n + jj]; return v===NA16 ? null : v/10000; };
      const rows = dz.dMonths.map((mm, t) => { const r = {m:mm, act:(val(mm)!=null && mm+12<M && val(mm+12)!=null) ? val(mm+12)-val(mm) : null, main:fcm.get(mm)?.main ?? null,
        mom:(val(mm)!=null && val(mm-12)!=null) ? val(mm)-val(mm-12) : null}; dz.extra.forEach((k,kk) => r[k] = dv(kk, t)); return r; });
      const keys = targetOf(lv) === "raw" ? [] : designs(lv).filter(d => (d.target || "pub") === "pub").map(d=>d.key).filter(k => rows.some(r=>r[k]!=null));
      if (keys.length > 1) {
        box.appendChild(el("h3",{}, "Every design vs actual"));
        const c2b = el("div",{class:"chart"}); box.appendChild(c2b);
        drawDesignChart(c2b, rows, keys, lv, m0);
      }
      const tds = targetDesigns(lv).filter(x => (x.dk === "main" || dz.extra.includes(x.dk)) && rows.some(r => r[x.dk]!=null));
      if (tds.length > 1) { box.appendChild(el("h3",{}, "Forecasts for this area: all homes vs single-family vs condos vs rent")); const ct = el("div",{class:"chart"}); box.appendChild(ct); drawTargetChart(ct, rows, tds, m0); }
    }
  }
  if (ED.id !== "public") await drawAreaScores(box, lv, i);
  if (stale()) return;
  const useLive = isLive() && live;
  box.appendChild(el("h3",{}, useLive ? `Live forecast, ${liveSpan(lv)}: national and local parts` : `Forecast made ${mlabel(m0)}: national and local parts`));
  const c3 = el("div",{class:"chart"}); box.appendChild(c3);
  drawDecomp(c3, useLive ? live : cur, lv);
}
function lineChart(box, {W, H, x, y, m}){
  const svg = d3.select(box).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
  svg.append("g").attr("class","grid").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W-m.l-m.r)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(W>420?7:4).tickSize(3));
  return svg;
}
function crosshair(svg, box, {W,H,m,x}, rowsAt){
  const tip = el("div",{class:"tip",hidden:""}); box.style.position="relative"; box.appendChild(tip);
  const ln = svg.append("line").attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink3")).attr("stroke-width",1).style("display","none");
  svg.append("rect").attr("x",m.l).attr("y",m.t).attr("width",W-m.l-m.r).attr("height",H-m.t-m.b).attr("fill","transparent")
    .on("mousemove", ev => { const [px] = d3.pointer(ev); const r = rowsAt(x.invert(px)); if(!r){tip.hidden=true;ln.style("display","none");return;}
      ln.attr("x1",r.x).attr("x2",r.x).style("display",null);
      tip.innerHTML = r.html; tip.hidden = false; const bw = box.clientWidth; const sx = r.x*bw/W;
      tip.style.left = (sx + 200 > bw ? sx - 205 : sx + 10) + "px"; tip.style.top = "4px"; })
    .on("mouseleave", ()=>{tip.hidden=true;ln.style("display","none");});
}
function drawValueChart(box, hist, fc, m0, live){
  const W = Math.max(300, box.clientWidth || 380), H = 210, m = {l:48,r:10,t:10,b:22};
  const M = D.meta.months.length;
  const fv = fc.filter(d=>d.a!=null).map(d=>({m:d.m+12, v:d.a+d.main, from:d.m}));
  const lv2 = live && live.a!=null ? [[live.m, live.a], [live.m+12, live.a+live.main]] : null;
  const all = hist.map(d=>d[1]).concat(fv.map(d=>d.v)).concat(lv2 ? [lv2[1][1]] : []);
  const x = d3.scaleTime().domain([mdate(hist[0]?.[0] ?? 0), mdate(Math.max(M-1, ...fv.map(d=>d.m), lv2 ? lv2[1][0] : 0))]).range([m.l, W-m.r]);
  const y = d3.scaleLinear().domain(d3.extent(all)).nice().range([H-m.b, m.t]);
  const svg = lineChart(box, {W,H,x,y,m});
  const yt = y.ticks(4); svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).tickValues(yt).tickFormat(v=>money(Math.exp(v))).tickSize(3));
  if (fc.length){ const a = fc[0].m, b = fc[fc.length-1].m; svg.insert("rect",":first-child").attr("x",x(mdate(a))).attr("width",x(mdate(b))-x(mdate(a))).attr("y",m.t).attr("height",H-m.t-m.b).attr("fill",css("--accent-soft")).attr("opacity",0.6); }
  const ln = d3.line().x(d=>x(mdate(d[0]))).y(d=>y(d[1]));
  const lvp = S.sel ? S.sel.lv : S.level, fvT = fv.filter(d=>!isPending(lvp, d.from)), fvP = fv.filter(d=>isPending(lvp, d.from));
  svg.append("path").datum(fvT.map(d=>[d.m,d.v])).attr("fill","none").attr("stroke",css("--s1")).attr("stroke-width",2.2).attr("stroke-dasharray","5 3").attr("d", ln);
  if (fvP.length) svg.append("path").datum((fvT.length ? [fvT[fvT.length-1]] : []).concat(fvP).map(d=>[d.m,d.v])).attr("fill","none").attr("stroke",css("--s1")).attr("stroke-width",1.6).attr("stroke-dasharray","1 3").attr("stroke-linecap","round").attr("d", ln);
  svg.append("path").datum(hist).attr("fill","none").attr("stroke",css("--ink")).attr("stroke-width",2).attr("d", ln);
  const cur = fc.find(d=>d.m===m0);
  if (cur && cur.a!=null){
    const pts = [[m0,cur.a],[m0+12,cur.a+cur.main]];
    svg.append("path").datum(pts).attr("stroke",css("--s1")).attr("stroke-width",2.2).attr("fill","none").attr("d",ln);
    svg.append("circle").attr("cx",x(mdate(m0+12))).attr("cy",y(cur.a+cur.main)).attr("r",4.5).attr("fill",css("--s1")).attr("stroke",css("--panel")).attr("stroke-width",2);
    svg.append("circle").attr("cx",x(mdate(m0))).attr("cy",y(cur.a)).attr("r",3.5).attr("fill",css("--ink")).attr("stroke",css("--panel")).attr("stroke-width",1.5);
  }
  if (lv2) {
    svg.append("path").datum(lv2).attr("stroke",css("--s2")).attr("stroke-width",2.4).attr("fill","none").attr("d",ln);
    svg.append("circle").attr("cx",x(mdate(lv2[1][0]))).attr("cy",y(lv2[1][1])).attr("r",4.5).attr("fill",css("--panel")).attr("stroke",css("--s2")).attr("stroke-width",2.2);
    svg.append("text").attr("x",x(mdate(lv2[1][0]))-6).attr("y",y(lv2[1][1])-9).attr("text-anchor","end").attr("class","lbl").text("live " + money(Math.exp(lv2[1][1])));
  }
  const lg = el("div",{class:"legend"}, (lv2 ? `<span><span class="sw" style="background:var(--s2)"></span> live forecast to ${mlabel(lv2[1][0])}</span>` : "") + `<span><span class="sw" style="background:var(--ink)"></span> actual home value</span><span><span class="sw" style="background:var(--s1)"></span> forecast value 12 months later (dashed: every tested forecast${fvP.length ? "; dotted: made after " + mlabel(lastTested(lvp)) + ", not scored yet" : ""})</span>`);
  box.appendChild(lg);
  const hm = new Map(hist), fm = new Map(fv.map(d=>[d.m,d]));
  crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); if (mm<0) return null;
    const a = hm.get(mm), f = fm.get(mm); if (a==null && !f) return null;
    return {x:x(mdate(mm)), html:`<b>${mm<M?mlabel(mm):"after data"}</b><div class="kv"><span>Actual</span><span>${money(a==null?null:Math.exp(a))}</span>${f?`<span>Forecast (made ${mlabel(f.from)}${isPending(lvp, f.from) ? ", not scored yet" : ""})</span><span>${money(Math.exp(f.v))}</span>`:""}</div>`}; });
}
function drawChangeChart(box, fc, m0){
  const W = Math.max(300, box.clientWidth || 380), H = 200, m = {l:44,r:10,t:10,b:22};
  const keys = [["act","What happened","--ink"],["main",MN("main"),"--s1"],["ar",MN("ar"),"--s2"],["mom",MN("mom"),"--s4"]];
  const vals = fc.flatMap(d=>keys.map(k=>d[k[0]]).filter(v=>v!=null));
  const x = d3.scaleTime().domain([mdate(fc[0].m), mdate(fc[fc.length-1].m)]).range([m.l, W-m.r]);
  const y = d3.scaleLinear().domain(d3.extent(vals)).nice().range([H-m.b, m.t]);
  const svg = lineChart(box, {W,H,x,y,m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(v=>pct(v,0)).tickSize(3));
  svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
  keys.slice().reverse().forEach(([k,,c]) => svg.append("path").datum(fc.filter(d=>d[k]!=null)).attr("fill","none").attr("stroke",css(c)).attr("stroke-width", k==="act"||k==="main"?2:1.4).attr("opacity", k==="ar"||k==="mom"?0.85:1).attr("d", d3.line().defined(d=>d[k]!=null).x(d=>x(mdate(d.m))).y(d=>y(d[k]))));
  if (m0>=fc[0].m && m0<=fc[fc.length-1].m) svg.append("line").attr("x1",x(mdate(m0))).attr("x2",x(mdate(m0))).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2");
  box.appendChild(el("div",{class:"legend"}, keys.map(([,n,c])=>`<span><span class="sw" style="background:var(${c})"></span> ${n}</span>`).join("") + `<span class="note">dated by when the forecast was made</span>`));
  const byM = new Map(fc.map(d=>[d.m,d]));
  crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); const r = byM.get(mm) || byM.get(mm-1) || byM.get(mm+1); if (!r) return null;
    return {x:x(mdate(r.m)), html:`<b>Made ${mlabel(r.m)}</b><div class="kv">${keys.map(([k,n])=>`<span>${n}</span><span>${pct(r[k])}</span>`).join("")}</div>`}; });
}
function drawDesignChart(box, rows0, keys, lv, m0){
  const on = (S.cmpOn[lv] ||= defaultOn(lv));
  const shown = keys.filter(k => on.has(k));
  const rows = rows0.filter(r => r.act!=null || keys.some(k=>r[k]!=null));
  const name = k => designOf(lv,k).short;
  const W = Math.max(300, box.clientWidth || 380), H = 200, m = {l:44,r:10,t:10,b:22};
  const vals = rows.flatMap(r => [r.act, ...shown.map(k=>r[k])]).filter(v=>v!=null);
  const x = d3.scaleTime().domain([mdate(rows[0].m), mdate(rows[rows.length-1].m)]).range([m.l, W-m.r]);
  const y = d3.scaleLinear().domain(d3.extent(vals.concat([0]))).nice().range([H-m.b, m.t]);
  const svg = lineChart(box, {W,H,x,y,m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(v=>pct(v,0)).tickSize(3));
  svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
  const line = k => d3.line().defined(d=>d[k]!=null).x(d=>x(mdate(d.m))).y(d=>y(d[k]));
  svg.append("path").datum(rows).attr("fill","none").attr("stroke",css("--ink")).attr("stroke-width",2.4).attr("d", line("act"));
  shown.slice().reverse().forEach(k => svg.append("path").datum(rows.filter(r=>r[k]!=null)).attr("fill","none").attr("stroke",css(dcolor(lv,k))).attr("stroke-width", k===design(lv)?2:1.4).attr("d", line(k)));
  if (m0>=rows[0].m && m0<=rows[rows.length-1].m) svg.append("line").attr("x1",x(mdate(m0))).attr("x2",x(mdate(m0))).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2");
  box.appendChild(el("div",{class:"legend"}, `<span><span class="sw" style="background:var(--ink)"></span> What happened</span>` + shown.map(k=>`<span><span class="sw" style="background:var(${dcolor(lv,k)})"></span> ${esc(name(k))}</span>`).join("") + `<span class="note">turn designs on or off in "Actual vs every model design"</span>`));
  const byM = new Map(rows.map(r=>[r.m,r]));
  crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); const r = byM.get(mm) || byM.get(mm-1) || byM.get(mm+1) || byM.get(mm-2) || byM.get(mm+2); if (!r) return null;
    return {x:x(mdate(r.m)), html:`<b>Made ${mlabel(r.m)}</b><div class="kv"><span>What happened</span><span>${pct(r.act)}</span>${keys.map(k=>`<span><span class="sw" style="background:var(${dcolor(lv,k)})"></span> ${esc(name(k))}</span><span>${pct(r[k])}</span>`).join("")}</div>`}; });
  const sc = k => rows.filter(r => r.act!=null && r[k]!=null);
  const common = rows.filter(r => r.act!=null && keys.every(k => r[k]!=null));
  const rm = (rs, k) => rs.length ? Math.sqrt(d3.mean(rs, r=>(r[k]-r.act)**2)) : null;
  const t = el("div",{class:"tbl"});
  t.innerHTML = `<table><thead><tr><th>Design</th><th style="text-align:right">Forecasts</th><th style="text-align:right">Typical miss</th><th style="text-align:right">Right direction</th><th style="text-align:right">Typical miss, shared months</th></tr></thead><tbody>${
    keys.concat(["mom"]).map(k => { const s = sc(k); return `<tr${k===design(lv)?' class="hl"':""}><td><span class="sw" style="background:var(${dcolor(lv,k)})"></span> ${esc(k==="mom" ? MN("mom") : name(k))}</td><td class="n">${s.length}</td><td class="n">${missPts(rm(s,k))}</td><td class="n">${s.length ? Math.round(100*d3.mean(s,r=>Math.sign(r[k])===Math.sign(r.act)?1:0)) + "%" : "—"}</td><td class="n">${missPts(rm(common.filter(r=>r[k]!=null),k))}</td></tr>`; }).join("")
  }</tbody></table><p class="note">"Shared months" (${common.length}) are the months every design above forecast this area, the fair comparison.</p>`;
  box.appendChild(t);
}
function drawDecomp(box, cur, lv){
  if (!cur) { box.appendChild(el("p",{class:"note"}, "No forecast at this date. Move the timeline into the tested period to see the national and local parts.")); return; }
  const nat = cur.nat, rel = cur.rel - nat, dl = cur.lgbm - cur.lm, dr = 3*(cur.main - nat) - rel - dl, loc = cur.main - nat;
  const rows = [
    ["National trend (the same for every " + LNAME[lv].toLowerCase() + ")", nat, "--s2", "n"],
    ["Local view 1: LightGBM trained on gaps from the national average", rel, "--s3", "l"],
    ["Local view 2: LightGBM forecast minus its date average", dl, "--s3", "l"],
    ["Local view 3: ridge forecast minus its date average", dr, "--s3", "l"],
    ["Local part = average of the three views", loc, "--s1", "a"],
    ["Forecast = national + local", cur.main, "--s1", "t"],
  ];
  const W = Math.max(300, box.clientWidth || 380), rh = 34, H = rows.length*rh + 26, m = {l:8, r:58};
  const ext = d3.max(rows, r=>Math.abs(r[1])) || 0.05;
  const x = d3.scaleLinear().domain([-ext, ext]).nice().range([m.l, W-m.r]);
  const svg = d3.select(box).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
  svg.append("line").attr("x1",x(0)).attr("x2",x(0)).attr("y1",0).attr("y2",H-20).attr("stroke",css("--ink3"));
  rows.forEach(([name,v,c,kind],k) => {
    const y0 = k*rh;
    svg.append("text").attr("x",m.l).attr("y",y0+11).attr("class","lbl").style("font-weight", kind==="t"?"700":"400").text(name);
    const xa = x(Math.min(0,v)), w = Math.max(1, Math.abs(x(v)-x(0)));
    svg.append("rect").attr("x",xa).attr("y",y0+15).attr("width",w).attr("height",12).attr("rx",3).attr("fill",css(c)).attr("opacity", kind==="l"?0.75:1);
    svg.append("text").attr("x",W-4).attr("y",y0+25).attr("text-anchor","end").attr("class","lbl mono").style("fill",css("--ink")).text(pct(v));
    if (kind==="a") svg.append("line").attr("x1",m.l).attr("x2",W-4).attr("y1",y0+rh+1).attr("y2",y0+rh+1).attr("stroke",css("--line"));
  });
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-20})`).call(d3.axisBottom(x).ticks(5).tickFormat(v=>pct(v,0)).tickSize(3));
  const what = cur.act!=null ? ` Twelve months later the actual change was <b class="mono">${pct(cur.act)}</b>; the country-wide average was <b class="mono">${pct(D.meta.levels[lv].actualMean[D.maps[lv].ppos.get(cur.m)])}</b>.` : "";
  box.appendChild(el("p",{class:"note"}, `The national part is the same for every ${LNAME[lv].toLowerCase()} at this date. The local part is what makes this area different.${what}`));
}

function drawCompareTargets(A, lv){
  const tds = targetDesigns(lv).filter(x => A.designs[x.dk]), src = {}, ser = [];
  tds.forEach(({t, dk}) => { const o = S.cmpScope === "all" ? {...A.designs[dk].models.main, act:A.designs[dk].act} : (A.states[S.cmpScope] || {})[dk]; if (!o) return;
    src["t_"+t] = o; src["a_"+t] = {pred:o.act, act:o.act};
    ser.push({k:"a_"+t, t, act:true, name:`${TSHORT[t]}: what happened`, color:TCOL[t]}, {k:"t_"+t, t, name:`${TSHORT[t]}: forecast`, color:TCOL[t]}); });
  const on = (S.cmpTOn ||= new Set(ser.map(s => s.k)));
  document.getElementById("cmpTitle").textContent = "Home values vs single-family vs condos vs rent";
  document.getElementById("cmpEyebrow").textContent = `${PL[lv]}, ${S.cmpScope==="all" ? "every area" : "areas in " + S.cmpScope}, tested forecasts, main model`;
  document.getElementById("cmpNote").innerHTML = `One colour per thing predicted. The <b>solid</b> line is what happened (that index's 12-month change, averaged over the ${PL[lv].toLowerCase()} it covers), the <b>dashed</b> line the main model's forecast made at that date. All of them come from the same data and the same recipe, so the gaps are about the markets, not the method. Rent starts later because Zillow's rent index begins in 2015, and condo indexes exist for fewer areas. Pick one in “What to predict” to map it.`;
  const hs = [...document.querySelectorAll("#cmpCard h3")];
  ["Average 12-month change: forecast (dashed) vs what happened (solid)", "Average miss (forecast − actual)", "Typical miss (RMSE, percentage points)"].forEach((t, j) => { if (hs[j]) hs[j].textContent = t; });
  const chips = document.getElementById("cmpChips"); chips.innerHTML = "";
  ser.forEach(s => { const b = el("span",{class:"chip tog",role:"button",tabindex:"0","aria-pressed":on.has(s.k)?"true":"false"}, `<span class="sw" style="background:var(${s.color})${s.act ? "" : ";opacity:.55"}"></span>${esc(s.name)}`);
    const tg = () => { on.has(s.k) ? on.delete(s.k) : on.add(s.k); drawCompare(); }; b.onclick = tg; b.onkeydown = e => { if (e.key==="Enter"||e.key===" ") { e.preventDefault(); tg(); } }; chips.appendChild(b); });
  CMP.markers = [];
  const months = A.months;
  const chart = (id, H, getv, fmt, fcOnly) => {
    const box = document.getElementById(id); box.innerHTML = "";
    const sh = ser.filter(s => on.has(s.k) && src[s.k] && !(fcOnly && s.act));
    const W = Math.max(300, box.clientWidth || 600), m = {l:46,r:10,t:10,b:22};
    const rows = months.map((mm, j) => { const r = {m:mm}; sh.forEach(s => r[s.k] = getv(src[s.k], j)); return r; });
    const vals = rows.flatMap(r => sh.map(s => r[s.k])).filter(v => v!=null && isFinite(v));
    if (!vals.length) { box.appendChild(el("p",{class:"note"},"Nothing to show: turn on a line above.")); return; }
    const x = d3.scaleTime().domain([mdate(months[0]), mdate(months[months.length-1])]).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain(d3.extent(vals.concat([0]))).nice().range([H-m.b, m.t]);
    const svg = lineChart(box, {W,H,x,y,m});
    svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(fmt).tickSize(3));
    if (y.domain()[0] < 0) svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
    const line = k => d3.line().defined(d=>d[k]!=null).x(d=>x(mdate(d.m))).y(d=>y(d[k]));
    sh.forEach(s => svg.append("path").datum(rows.filter(r=>r[s.k]!=null)).attr("fill","none").attr("stroke",css(s.color)).attr("stroke-width", s.act ? 2.2 : 1.6).attr("stroke-dasharray", s.act || fcOnly ? null : "5 3").attr("d", line(s.k)));
    const ln = svg.append("line").attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2").style("display","none");
    CMP.markers.push({ln, x});
    const byM = new Map(rows.map(r=>[r.m, r]));
    crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); const r = byM.get(mm) || byM.get(mm-1) || byM.get(mm+1) || byM.get(mm-2) || byM.get(mm+2); if (!r) return null;
      return {x:x(mdate(r.m)), html:`<b>Made ${mlabel(r.m)}</b><div class="kv">${sh.map(s=>`<span><span class="sw" style="background:var(${s.color})"></span> ${esc(fcOnly ? TSHORT[s.t] : s.name)}</span><span>${r[s.k]==null?"—":fmt(r[s.k])}</span>`).join("")}</div>`}; });
  };
  chart("cmpMean", 230, (o,j) => o.pred[j], v=>pct(v,1), false);
  chart("cmpBias", 170, (o,j) => o.pred[j]==null||o.act[j]==null ? null : o.pred[j]-o.act[j], v=>pp(v,0), true);
  chart("cmpRmse", 170, (o,j) => o.rmse ? o.rmse[j] : null, v=>(v*100).toFixed(0)+" pts", true);
  document.getElementById("cmpMean").appendChild(el("div",{class:"legend"}, tds.map(({t}) => `<span><span class="sw" style="background:var(${TCOL[t]})"></span> ${TSHORT[t]}</span>`).join("") + `<span>solid = what happened, dashed = forecast</span>`));
  cmpMarker();
  const dirc = v => v==null ? "—" : Math.round(v*100) + "%";
  const tb = document.getElementById("cmpTable");
  tb.innerHTML = `<table><thead><tr><th>Predicting (click to map it)</th><th>Years tested</th><th style="text-align:right">${PL[lv]}</th><th style="text-align:right">Typical miss</th><th style="text-align:right">Momentum's miss</th><th style="text-align:right">Direction right</th></tr></thead><tbody>${
    tds.map(({t, dk}) => { const d = designOf(lv, dk), P = A.designs[dk].pooled, p = P.main || {}, pm = P.mom || {};
      return `<tr class="pick${dk===design(lv)?" hl":""}" data-k="${dk}" title="${esc(d.desc || "")}"><td><span class="sw" style="background:var(${TCOL[t]})"></span> ${esc(TNAME[t])}</td><td class="mono">${d.from.slice(0,4)}–${d.to.slice(0,4)}</td><td class="n">${(d.areas||0).toLocaleString()}</td><td class="n">${missPts(p.rmse)}</td><td class="n">${missPts(pm.rmse)}</td><td class="n">${dirc(p.dir)}</td></tr>`; }).join("")
  }</tbody></table><p class="note">Main model of each, whole level, every tested month. The rows can cover different areas and years (see the years column), so compare each with its own momentum column: that shows how much the model adds for that kind of home.</p>`;
  tb.querySelectorAll("tr.pick").forEach(tr => tr.onclick = () => setDesign(tr.dataset.k));
}
function drawTargetChart(box, rows0, tds, m0){
  const rows = rows0.filter(r => tds.some(x => r[x.dk]!=null));
  const W = Math.max(300, box.clientWidth || 380), H = 190, m = {l:44,r:10,t:10,b:22};
  const vals = rows.flatMap(r => tds.map(x => r[x.dk])).filter(v => v!=null);
  if (!vals.length) return;
  const x = d3.scaleTime().domain(d3.extent(rows, r => mdate(r.m))).range([m.l, W-m.r]);
  const y = d3.scaleLinear().domain(d3.extent(vals.concat([0]))).nice().range([H-m.b, m.t]);
  const svg = lineChart(box, {W,H,x,y,m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(v=>pct(v,0)).tickSize(3));
  if (y.domain()[0] < 0) svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
  tds.forEach(({t, dk}) => svg.append("path").datum(rows.filter(r => r[dk]!=null)).attr("fill","none").attr("stroke",css(TCOL[t])).attr("stroke-width",1.7).attr("d", d3.line().x(r=>x(mdate(r.m))).y(r=>y(r[dk]))));
  if (m0!=null) { const xx = x(mdate(m0)); if (xx >= m.l && xx <= W-m.r) svg.append("line").attr("x1",xx).attr("x2",xx).attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2"); }
  box.appendChild(el("div",{class:"legend"}, tds.map(({t}) => `<span><span class="sw" style="background:var(${TCOL[t]})"></span> ${TSHORT[t]}</span>`).join("")));
  const byM = new Map(rows.map(r=>[r.m, r]));
  crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); const r = byM.get(mm) || byM.get(mm-1) || byM.get(mm+1); if (!r) return null;
    return {x:x(mdate(r.m)), html:`<b>Made ${mlabel(r.m)}</b><div class="kv">${tds.map(({t, dk}) => `<span><span class="sw" style="background:var(${TCOL[t]})"></span> ${TSHORT[t]}</span><span>${pct(r[dk])}</span>`).join("")}</div>`}; });
  box.appendChild(el("p",{class:"note"}, "Each point is the main model's forecast of the next 12 months, made at that date (same data and recipe for all four). How they compare with what happened is in the card under the map, “Compare: home vs single-family vs condo vs rent”."));
}

const CMP = {markers:[]};
function defaultOn(lv){
  const ks = designs(lv).map(d=>d.key);
  let first = ["main"];
  const pick = ks.length <= 4 ? ks : first.filter(k=>ks.includes(k));
  return new Set([...pick, design(lv), "mom"]);
}
const defaultModelsOn = () => new Set(ED.modelsOn || ["main","mom","mean"]);
function cmpMarker(){
  const m0 = isLive() && liveOf(S.level) ? null : QF()[S.f];
  CMP.markers.forEach(({ln, x}) => { if (m0==null || !x) { ln.style("display","none"); return; } const xx = x(mdate(m0)); const [a,b] = x.range(); ln.style("display", xx>=a && xx<=b ? null : "none").attr("x1",xx).attr("x2",xx); });
}
async function drawCompare(){
  if (isData()) { document.getElementById("cmpCard").hidden = true; return; }
  const lv = S.level; let A;
  try { A = await ensureAgg(lv); } catch(e) { document.getElementById("cmpCard").hidden = true; return; }
  if (S.level !== lv) return;
  document.getElementById("cmpCard").hidden = false;
  const byModel = S.cmpMode === "models", dk = A.designs[design(lv)] ? design(lv) : "main", D0 = A.designs[dk];
  document.getElementById("cmpMode").value = S.cmpMode;
  const sc = document.getElementById("cmpScope"), states = Object.keys(A.states);
  if (sc.dataset.lv !== lv) { sc.innerHTML = ""; sc.appendChild(el("option",{value:"all"}, `All ${PL[lv].toLowerCase()}`)); states.forEach(s => sc.appendChild(el("option",{value:s}, `${PL[lv]} in ${s}`))); sc.dataset.lv = lv; }
  if (byModel || (S.cmpScope!=="all" && !A.states[S.cmpScope])) S.cmpScope = "all";
  sc.value = S.cmpScope; sc.disabled = byModel; sc.title = byModel ? "Model types are averaged over every area; switch to designs to pick a state" : "";
  const tOpt = document.querySelector('#cmpMode option[value="targets"]'); tOpt.disabled = !targetDesigns(lv).length;
  const hs = [...document.querySelectorAll("#cmpCard h3")]; hs.forEach(h => h.dataset.orig ||= h.textContent);
  if (S.cmpMode === "targets" && !tOpt.disabled) return drawCompareTargets(A, lv);
  if (S.cmpMode === "targets") { S.cmpMode = "designs"; document.getElementById("cmpMode").value = "designs"; }
  hs.forEach(h => h.textContent = h.dataset.orig);
  const list = designs(lv).filter(d => A.designs[d.key] && (d.target || "pub") === targetOf(lv));
  const dname = designOf(lv, dk).short;
  let ser, src = {};
  if (byModel) {
    ser = Object.keys(D0.models).filter(keepK).map(mk => ({k:mk, name:MN(mk), full:(MODELS.find(m=>m.k===mk)||{}).desc || MN(mk), color:mcolor(mk)}));
    ser.forEach(s => src[s.k] = {...D0.models[s.k], act:D0.act});
  } else {
    ser = [...list.map(d=>({k:d.key, name:d.short, full:d.name, color:dcolor(lv,d.key)})), {k:"mom", name:MN("mom"), full:"Momentum: next year's change = last year's", color:dcolor(lv,"mom")}];
    if (S.cmpScope==="all") { list.forEach(d => src[d.key] = {...A.designs[d.key].models.main, act:A.designs[d.key].act}); src.mom = {...A.designs.main.models.mom, act:A.designs.main.act}; }
    else src = A.states[S.cmpScope];
  }
  const on = byModel ? (S.cmpModelsOn ||= defaultModelsOn()) : (S.cmpOn[lv] ||= defaultOn(lv));
  document.getElementById("cmpTitle").textContent = byModel ? `Actual vs every model type, ${dname}` : "Actual vs every design (data and setup)";
  document.getElementById("cmpEyebrow").textContent = `${PL[lv]}, ${S.cmpScope==="all" ? "every area" : "areas in " + S.cmpScope}, tested forecasts`;
  document.getElementById("cmpNote").innerHTML = byModel
    ? `Each line averages one model type's 12-month forecasts over the ${PL[lv].toLowerCase()} in the <b>${esc(dname)}</b> design, dated by when the forecast was made. Every model type here was tested on exactly the same areas and months, so their misses compare directly. Change the design above the map to see another design's model types.`
    : `Each line averages a design's main-model forecasts over the ${PL[lv].toLowerCase()} it forecasts at each month, dated by when the forecast was made. Designs differ in data and setup (years, areas, monthly or quarterly). <b>What happened</b> is the real Zillow change, averaged over the main design's areas; the miss charts score every design on its own areas.`;
  const chips = document.getElementById("cmpChips"); chips.innerHTML = "";
  ser.forEach(s => { const b = el("span",{class:"chip tog",role:"button",tabindex:"0","aria-pressed":on.has(s.k)?"true":"false",title:s.full}, `<span class="sw" style="background:var(${s.color})"></span>${esc(s.name)}`);
    const t = () => { on.has(s.k) ? on.delete(s.k) : on.add(s.k); drawCompare(); if (!byModel && S.sel && S.sel.lv===lv) drawDetail(); };
    b.onclick = t; b.onkeydown = e => { if (e.key==="Enter"||e.key===" ") { e.preventDefault(); t(); } }; chips.appendChild(b); });
  CMP.markers = [];
  const shown = ser.filter(s => on.has(s.k) && src[s.k]);
  const months = A.months, act = ((byModel ? D0 : (src.main || src[shown[0]?.k])) || {}).act || [];
  const chart = (id, H, getv, {zero=true, withAct=false, fmt=v=>pct(v,0)}={}) => {
    const box = document.getElementById(id); box.innerHTML = "";
    const W = Math.max(300, box.clientWidth || 600), m = {l:46,r:10,t:10,b:22};
    const rows = months.map((mm, j) => { const r = {m:mm}; shown.forEach(s => r[s.k] = getv(src[s.k], j)); if (withAct) r.act = act[j]; return r; });
    const vals = rows.flatMap(r => [...shown.map(s=>r[s.k]), withAct ? r.act : null]).filter(v=>v!=null && isFinite(v));
    if (!vals.length) { box.appendChild(el("p",{class:"note"},"Nothing to show: turn on a line above.")); return; }
    const x = d3.scaleTime().domain([mdate(months[0]), mdate(months[months.length-1])]).range([m.l, W-m.r]);
    const y = d3.scaleLinear().domain(d3.extent(zero ? vals.concat([0]) : vals)).nice().range([H-m.b, m.t]);
    const svg = lineChart(box, {W,H,x,y,m});
    svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(fmt).tickSize(3));
    if (zero && y.domain()[0] < 0) svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
    const line = k => d3.line().defined(d=>d[k]!=null).x(d=>x(mdate(d.m))).y(d=>y(d[k]));
    if (withAct) svg.append("path").datum(rows).attr("fill","none").attr("stroke",css("--ink")).attr("stroke-width",2.6).attr("d", line("act"));
    const hi = byModel ? "main" : design(lv);
    shown.slice().reverse().forEach(s => svg.append("path").datum(rows.filter(r=>r[s.k]!=null)).attr("fill","none").attr("stroke",css(s.color)).attr("stroke-width", s.k===hi ? 2.2 : 1.5).attr("stroke-dasharray", s.k==="mom" ? "4 3" : null).attr("d", line(s.k)));
    const ln = svg.append("line").attr("y1",m.t).attr("y2",H-m.b).attr("stroke",css("--ink2")).attr("stroke-dasharray","2 2").style("display","none");
    CMP.markers.push({ln, x});
    const byM = new Map(rows.map(r=>[r.m, r]));
    crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); const r = byM.get(mm) || byM.get(mm-1) || byM.get(mm+1) || byM.get(mm-2) || byM.get(mm+2); if (!r) return null;
      const items = (withAct ? [["What happened", r.act, "--ink"]] : []).concat(shown.map(s=>[s.name, r[s.k], s.color]));
      return {x:x(mdate(r.m)), html:`<b>Made ${mlabel(r.m)}</b><div class="kv">${items.map(([n,v,c])=>`<span><span class="sw" style="background:var(${c})"></span> ${esc(n)}</span><span>${v==null?"—":fmt(v)}</span>`).join("")}</div>`}; });
  };
  chart("cmpMean", 230, (o,j) => o.pred[j], {withAct:true, fmt:v=>pct(v,1)});
  chart("cmpBias", 170, (o,j) => o.pred[j]==null||o.act[j]==null ? null : o.pred[j]-o.act[j], {fmt:v=>pp(v,0)});
  chart("cmpRmse", 170, (o,j) => o.rmse[j], {zero:true, fmt:v=>(v*100).toFixed(0)+" pts"});
  document.getElementById("cmpMean").appendChild(el("div",{class:"legend"}, `<span><span class="sw" style="background:var(--ink)"></span> What happened</span>` + shown.map(s=>`<span><span class="sw" style="background:var(${s.color})"></span> ${esc(s.name)}</span>`).join("")));
  cmpMarker();
  const tb = document.getElementById("cmpTable");
  const dirc = v => v==null ? "—" : Math.round(v*100) + "%";
  if (byModel) {
    const P = D0.pooled, ks = Object.keys(P).sort((a,b) => P[a].rmse - P[b].rmse);
    tb.innerHTML = `<table><thead><tr><th>Model type (click to map it)</th><th style="text-align:right">Typical miss</th><th style="text-align:right">Average miss</th><th style="text-align:right">Direction right</th><th style="text-align:right">vs momentum</th></tr></thead><tbody>${
      ks.map(k => { const p = P[k]; const gain = p.mom_same ? 1 - p.rmse_same/p.mom_same : null;
        return `<tr class="pick${k===S.model?" hl":""}" data-k="${k}" title="${esc((MODELS.find(m=>m.k===k)||{}).desc||"")}"><td><span class="sw" style="background:var(${mcolor(k)})"></span> ${esc(MN(k))}</td><td class="n">${missPts(p.rmse)}</td><td class="n">${pp(p.bias,1)}</td><td class="n">${dirc(p.dir)}</td><td class="n">${gain==null||k==="mom"?"—":(gain>=0?Math.round(gain*100)+"% smaller miss":Math.round(-gain*100)+"% bigger miss")}</td></tr>`; }).join("")
    }</tbody></table><p class="note">${esc(dname)} design, ${(P.main||P[ks[0]]).n.toLocaleString()} tested forecasts, the same ones for every row. <b>Typical miss</b> (RMSE): how far a forecast usually lands from what happened, in percentage points of the 12-month change. <b>Average miss</b>: forecast minus actual on average (negative = too low). <b>Direction right</b>: share where rise vs fall was called correctly.</p>`;
    tb.querySelectorAll("tr.pick").forEach(tr => tr.onclick = () => { S.model = tr.dataset.k; if (METRICS.find(m=>m.k===S.metric).cls) { S.metric = "pred"; document.getElementById("metricSel").value = "pred"; } syncModelSel(); render(); drawCompare(); });
  } else {
    const mainName = designOf(lv,"main").short;
    tb.innerHTML = `<table><thead><tr><th>Design (click to map it)</th><th>Years tested</th><th style="text-align:right">${PL[lv]}</th><th style="text-align:right">Typical miss, own forecasts</th><th style="text-align:right">Direction right</th><th style="text-align:right">Shared forecasts: this design</th><th style="text-align:right">${esc(mainName)}</th><th style="text-align:right">${MN("mom")}</th></tr></thead><tbody>${
      list.map(d => { const p = A.designs[d.key].pooled.main || {}; return `<tr class="pick${d.key===design(lv)?" hl":""}" data-k="${d.key}"><td><span class="sw" style="background:var(${dcolor(lv,d.key)})"></span> ${esc(d.name)}</td><td class="mono">${d.from.slice(0,4)}–${d.to.slice(0,4)}${d.quarterOnly?" (quarter-ends)":""}</td><td class="n">${d.areas.toLocaleString()}</td><td class="n">${missPts(p.rmse)}</td><td class="n">${dirc(p.dir)}</td><td class="n">${d.key==="main"?"—":missPts(p.rmse_same)}</td><td class="n">${d.key==="main"?"—":missPts(p.main_same)}</td><td class="n">${missPts(p.mom_same)}</td></tr>`; }).join("")
    }</tbody></table><p class="note">Main model of each design, whole level, every tested month. <b>Typical miss</b> (RMSE) is in percentage points of the 12-month change: 5 pts means a forecast of +4% usually lands within about ±5 points of what happened. "Shared forecasts" scores a design and the ${esc(mainName.toLowerCase())} on only the area-months both forecast, so those two numbers compare directly; designs tested on different years or areas should not be ranked on their own-forecast miss.</p>`;
    tb.querySelectorAll("tr.pick").forEach(tr => tr.onclick = () => setDesign(tr.dataset.k));
  }
}

const SCCOL = {main:"--s1", main_raw:"--s1", nosplit:"--s7", natcombo:"--s2", natcombo_raw:"--s2", ar:"--s2", ar_raw:"--s2", arima:"--s8", arima_raw:"--s8", sarima:"--s8", sarimax:"--s8",
  main61:"--s4", main61_raw:"--s4", lgbm:"--s7", mom:"--ink3", mom_raw:"--ink3", mean:"--ink2", mean_raw:"--ink2", zero:"--ink2"};
let SCDEFAULT = ["main", "main_raw", "natcombo", "sarima", "mom", "mom_raw"];
const sccol = k => SCCOL[k] || "--ink2";
async function ensureScores(lv){ if (!D.scores) D.scores = {}; if (!D.scores[lv]) { const SC = await getJSON(`data/scores_${lv}.json`); SC.views.forEach(v => v.models.forEach(m => { m.name = pn(m.name); m.keep = keepK(m.key); })); D.scores[lv] = SC; } return D.scores[lv]; }
async function ensureAreaScores(lv, i){
  const L = D.meta.levels[lv], ch = L.chunks.find(c => i >= c.start && i < c.start + c.n), key = lv + "_" + ch.key;
  if (!D.areaScores) D.areaScores = {};
  if (!D.areaScores[key]) {
    const SC = await ensureScores(lv), buf = await getBin(`data/score_${key}.bin`);
    let off = 0; const views = {};
    SC.views.forEach(v => { const F = SC.fields.length + v.years.length, len = v.models.length * F * ch.n; views[v.key] = {a:new Int16Array(buf, off, len), F}; off += len * 2; });
    D.areaScores[key] = {views, n:ch.n, start:ch.start};
  }
  return D.areaScores[key];
}
const isT22 = v => v.window === "2022-2025";
const scView = SC => SC.views.find(v => (v.base || v.key) === S.scView && isT22(v) === (S.scWin === "22"))
  || SC.views.find(v => (v.base || v.key) === S.scView) || SC.views[0];
const scOnFor = (lv, V) => { const id = lv + "/" + V.key; if (!S.scOn) S.scOn = {};
  if (!S.scOn[id]) { const ks = V.models.map(m=>m.key); let on = SCDEFAULT.filter(k => ks.includes(k)); if (on.length < 3) on = [...new Set([V.ref, ...V.models.slice().sort((a,b)=>a.rmse-b.rmse).slice(0,3).map(m=>m.key), ks.includes("mom") ? "mom" : null].filter(Boolean))]; S.scOn[id] = new Set(on); }
  return S.scOn[id]; };
const fmtLag = v => v==null ? "—" : v + (v===1 ? " month" : " months");
const fmtR = v => v==null || !isFinite(v) ? "—" : v.toFixed(2);
const bar = (v, max, c) => v==null ? "" : `<span class="mtrack"><span class="mbar" style="width:${Math.max(3, 100*v/max).toFixed(0)}%;background:var(${c})"></span></span>`;

async function drawScores(){
  const lv = S.level, card = document.getElementById("scCard"); let SC;
  if (isData() || !["pub", "raw"].includes(targetOf(lv))) { card.hidden = true; return; }  // scores exist for home values only
  try { SC = await ensureScores(lv); } catch(e) { card.hidden = true; return; }
  if (S.level !== lv) return;
  card.hidden = false;
  const V0 = scView(SC); S.scView = V0.base || V0.key; const V = {...V0, models: V0.models.filter(m => m.keep)};
  const vs = document.getElementById("scView"), bases = SC.views.filter(v => !isT22(v));
  vs.innerHTML = bases.map(v => `<option value="${v.base || v.key}">${esc(v.name)}</option>`).join(""); vs.value = S.scView;
  document.getElementById("scViewCtl").hidden = bases.length < 2;
  const hasT22 = SC.views.some(isT22), ws = document.getElementById("scWin");
  document.getElementById("scWinCtl").hidden = !hasT22;
  ws.innerHTML = [["22", "2022–2025"], ["all", `${bases[0].years[0]}–${bases[0].years[bases[0].years.length - 1]}`]]
    .map(([k, n]) => `<button type="button" data-w="${k}" aria-pressed="${(S.scWin === "22") === (k === "22")}">${n}</button>`).join("");
  ws.querySelectorAll("button").forEach(b => b.onclick = () => { S.scWin = b.dataset.w; drawScores(); if (S.sel) drawDetail(); });
  const sc = document.getElementById("scScope"), states = Object.keys(V.states || {}).sort();
  if (sc.dataset.lv !== lv) { sc.innerHTML = `<option value="all">All ${PL[lv].toLowerCase()}</option>` + states.map(s=>`<option value="${s}">${PL[lv]} in ${s}</option>`).join(""); sc.dataset.lv = lv; }
  if (S.scScope !== "all" && !V.states[S.scScope]) S.scScope = "all";
  sc.value = S.scScope;
  const st = S.scScope === "all" ? null : V.states[S.scScope];
  const on = scOnFor(lv, V0), ref = V.models.find(m=>m.key===V.ref) || V.models[0];
  const rows = V.models.map(m => st ? {...m, rmse:st[m.key]?.[0], nat:st[m.key]?.[1], loc:st[m.key]?.[2], byYear:(st[m.key]||[]).slice(3), skill:null, lag:null, corr0:null, dm:null} : m).filter(m => m.rmse!=null).sort((a,b)=>a.rmse-b.rmse);
  document.getElementById("scEyebrow").textContent = `${PL[lv]}, ${st ? "areas in " + S.scScope : "every area"}, ${V.rows.toLocaleString()} area-months, the same for every model, forecasts made ${V.years[0]}–${V.years[V.years.length-1]}`;
  const raw = (V.base || V.key) === "unsmoothed", pub = SC.views.find(v => (v.base || v.key) === "published" && isT22(v) === isT22(V));
  const pubMain = pub && pub.models.find(m=>m.key==="main"), rawMain = raw && V.models.find(m=>m.key==="main");
  document.getElementById("scNote").innerHTML = (raw
    ? `Every forecast here is checked against Zillow's <b>unsmoothed</b> index, which moves more month to month than the published one, so every miss is larger: the published-index main model misses by <b>${missPts(rawMain?.rmse)}</b> here vs ${missPts(pubMain?.rmse)} on the published index. Models trained on either index are listed, scored on the zip-months both indexes cover so they compare directly (on every unsmoothed zip-month, including zips the published index lacks, misses run a little higher). `
    : "") + `Rows in <b>bold</b> are drawn in the charts; click a row to add or remove it. The table scores ${st ? "these areas" : "the whole level"}; ${st ? "the national lines and the lag curves need every area, so they show the whole level." : "the charts below it show when each model misses."}`;
  const chips = document.getElementById("scChips"); chips.innerHTML = "";
  V.models.forEach(m => { const b = el("span",{class:"chip tog",role:"button",tabindex:"0","aria-pressed":on.has(m.key)?"true":"false",title:m.desc||""}, `<span class="sw" style="background:var(${sccol(m.key)})"></span>${esc(m.name)}`);
    const t = () => { on.has(m.key) ? on.delete(m.key) : on.add(m.key); drawScores(); if (S.sel && S.sel.lv===lv) drawDetail(); };
    b.onclick = t; b.onkeydown = e => { if (e.key==="Enter"||e.key===" ") { e.preventDefault(); t(); } }; chips.appendChild(b); });
  const mx = d3.max(rows, r=>r.rmse), tb = document.getElementById("scTable");
  const full = !st;
  tb.innerHTML = `<table class="sctbl"><thead><tr><th>Model</th><th>Typical miss</th><th>National part</th><th>Local part</th>${full ? `<th style="text-align:right">Local skill</th><th style="text-align:right">Months late</th><th style="text-align:right">On-time match</th><th style="text-align:right">vs ${esc(ref.name.split(" (")[0])}</th>` : ""}</tr></thead><tbody>${
    rows.map(m => `<tr class="pick${on.has(m.key)?" on":""}${m.key===V.ref?" hl":""}" data-k="${m.key}" title="${esc(m.desc||"")}"><td><span class="sw" style="background:var(${sccol(m.key)})"></span> ${esc(m.name)}</td>`
      + `<td class="n barcell">${bar(m.rmse, mx, sccol(m.key))}<span>${missPts(m.rmse)}</span></td><td class="n barcell">${bar(m.nat, mx, "--ink3")}<span>${missPts(m.nat)}</span></td><td class="n barcell">${bar(m.loc, mx, "--ink3")}<span>${missPts(m.loc)}</span></td>`
      + (full ? `<td class="n">${fmtR(m.skill)}</td><td class="n">${fmtLag(m.lag)}</td><td class="n">${fmtR(m.corr0)}</td><td class="n">${m.key===V.ref ? "—" : m.dm==null ? "—" : (m.dm < -2 ? "<b>real win</b> " : m.dm > 2 ? "worse " : "no clear gap ") + `<span class="note">t ${m.dm.toFixed(1)}</span>`}</td>` : "")
      + `</tr>`).join("")
  }</tbody></table><p class="note"><b>Typical miss</b>: how far a forecast usually lands from what happened, in percentage points of the 12-month change. <b>National part</b>: the miss every area shares that month (the average forecast vs the average change). <b>Local part</b>: what is left, how well the model placed each area against the average. ${full ? `<b>Local skill</b>: share of the area-to-area differences the model explains (0 = none, 1 = all). <b>Months late</b>: the national forecast lines up best with what happened this many months later. <b>On-time match</b>: correlation of the national forecast with what happened, with no shift (1 = perfect). <b>vs ${esc(ref.name)}</b>: month-by-month test (Diebold–Mariano); "real win" when t is below −2.` : ""}</p>`;
  tb.querySelectorAll("tr.pick").forEach(tr => tr.onclick = () => { const k = tr.dataset.k; on.has(k) ? on.delete(k) : on.add(k); drawScores(); if (S.sel && S.sel.lv===lv) drawDetail(); });
  const shown = rows.filter(m => on.has(m.key));
  scLines("scYears", V.years, shown.map(m => ({k:m.key, name:m.name, v:m.byYear})), {fmt:v=>(v*100).toFixed(0)+" pts", tipFmt:v=>missPts(v), zero:true, xfmt:d3.format("d")});
  const nl = V.months.map(mm => +mm.slice(0,4) + (+mm.slice(5,7)-1)/12);
  scLines("scNat", nl, [{k:"_act", name:"What happened", v:V.actualNat, color:"--ink", w:2.6}, ...V.models.filter(m=>on.has(m.key)).map(m => ({k:m.key, name:m.name, v:m.natPred}))],
    {fmt:v=>pct(v,0), tipFmt:v=>pct(v,1), zero:true, xfmt:d3.format("d"), tipX:x=>{ const y=Math.floor(x+1e-6), mo=Math.round((x-y)*12); return new Date(y, mo, 1).toLocaleString("en-US",{month:"short",year:"numeric"}); }});
  scLines("scLag", d3.range(13), V.models.filter(m=>on.has(m.key)).map(m => ({k:m.key, name:m.name, v:m.curve, peak:m.lag})), {fmt:v=>v.toFixed(1), tipFmt:v=>fmtR(v), xfmt:v=>v, xlab:"forecast made this many months later", points:true});
}
function scLines(id, xs, series, {fmt, tipFmt, zero=false, xfmt, xlab, points=false, tipX}={}){
  const box = document.getElementById(id); box.innerHTML = "";
  const W = Math.max(300, box.clientWidth || 600), H = 220, m = {l:50,r:12,t:10,b:xlab?34:22};
  const vals = series.flatMap(s => s.v).filter(v => v!=null && isFinite(v));
  if (!vals.length) { box.appendChild(el("p",{class:"note"},"Nothing to show: pick a model above.")); return; }
  const x = d3.scaleLinear().domain(d3.extent(xs)).range([m.l, W-m.r]);
  const y = d3.scaleLinear().domain(d3.extent(zero ? vals.concat([0]) : vals)).nice().range([H-m.b, m.t]);
  const svg = d3.select(box).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
  svg.append("g").attr("class","grid").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(W-m.l-m.r)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(fmt).tickSize(3));
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(Math.min(xs.length, W>500?12:6)).tickFormat(xfmt).tickSize(3));
  if (xlab) svg.append("text").attr("x",(W+m.l)/2).attr("y",H-4).attr("text-anchor","middle").attr("class","lbl").text(xlab);
  if (zero && y.domain()[0] < 0) svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
  series.slice().reverse().forEach(s => { const c = css(s.color || sccol(s.k)), d = xs.map((xx,j)=>[xx, s.v[j]]).filter(p=>p[1]!=null);
    svg.append("path").datum(d).attr("fill","none").attr("stroke",c).attr("stroke-width",s.w || (s.k==="main"||s.k==="main_raw" ? 2.8 : 2)).attr("stroke-dasharray", /^mom/.test(s.k) ? "4 3" : null).attr("d", d3.line().x(p=>x(p[0])).y(p=>y(p[1])));
    if (points) svg.selectAll(null).data(d).join("circle").attr("cx",p=>x(p[0])).attr("cy",p=>y(p[1])).attr("r",2.5).attr("fill",c);
    if (s.peak!=null && s.v[s.peak]!=null) svg.append("circle").attr("cx",x(xs[s.peak])).attr("cy",y(s.v[s.peak])).attr("r",5.5).attr("fill",c).attr("stroke",css("--panel")).attr("stroke-width",2); });
  box.appendChild(el("div",{class:"legend"}, series.map(s=>`<span><span class="sw" style="background:var(${s.color || sccol(s.k)})"></span> ${esc(s.name)}${s.peak!=null ? `, ${fmtLag(s.peak)} late` : ""}</span>`).join("")));
  crosshair(svg, box, {W,H,m,x}, xv => { let j = 0, best = 1e9; xs.forEach((xx,jj)=>{ const dd = Math.abs(xx-xv); if (dd < best) { best = dd; j = jj; } });
    return {x:x(xs[j]), html:`<b>${tipX ? tipX(xs[j]) : xlab ? xs[j] + " months later" : xfmt(xs[j])}</b><div class="kv">${series.map(s=>`<span><span class="sw" style="background:var(${s.color || sccol(s.k)})"></span> ${esc(s.name)}</span><span>${tipFmt(s.v[j])}</span>`).join("")}</div>`}; });
}
async function drawAreaScores(box, lv, i){
  let SC, AS; try { SC = await ensureScores(lv); AS = await ensureAreaScores(lv, i); } catch(e) { return; }
  const V = scView(SC), A = AS.views[V.key], j = i - AS.start, n = AS.n, F = A.F;
  const get = (mi, f) => { const v = A.a[(mi*F + f)*n + j]; return v===NA16 ? null : v; };
  const g = (mi, f) => { const v = get(mi, f); return v==null ? null : v/10000; };
  const rows = V.models.map((m, mi) => ({...m, rmse:g(mi,0), nat:g(mi,1), loc:g(mi,2), lag:get(mi,3), n:get(mi,5),
    byYear:V.years.map((y,yy) => g(mi, 6+yy))})).filter(m => m.rmse!=null && m.keep).sort((a,b)=>a.rmse-b.rmse);
  if (!rows.length) return;
  const on = scOnFor(lv, V), mx = d3.max(rows, r=>r.rmse);
  box.appendChild(el("h3",{}, `Model scores here${SC.views.length>1 ? ", " + V.name.replace(/^Scored /, "").replace(/^Predicting /, "predicting ") : ""}`));
  const t = el("div",{class:"tbl"});
  t.innerHTML = `<table class="sctbl"><thead><tr><th>Model</th><th>Typical miss</th><th style="text-align:right">National part</th><th style="text-align:right">Local part</th><th style="text-align:right">Months late</th></tr></thead><tbody>${
    rows.map(m => `<tr class="${on.has(m.key)?"on":""}${m.key===V.ref?" hl":""}" title="${esc(m.desc||"")}"><td><span class="sw" style="background:var(${sccol(m.key)})"></span> ${esc(m.name)}</td><td class="n barcell">${bar(m.rmse, mx, sccol(m.key))}<span>${missPts(m.rmse)}</span></td><td class="n">${missPts(m.nat)}</td><td class="n">${missPts(m.loc)}</td><td class="n">${fmtLag(m.lag)}</td></tr>`).join("")
  }</tbody></table><p class="note">${rows[0].n} months, the same for every model. National part: the month's shared miss; local part: this area's own miss on top of it. Months late: when this area's forecasts line up best with what happened here. Switch the index or the models in "How well each model scored".</p>`;
  box.appendChild(t);
  const c = el("div",{class:"chart",id:"scAreaYears"}); box.appendChild(el("h3",{}, "Typical miss here, by year the forecast was made")); box.appendChild(c);
  scLines("scAreaYears", V.years, rows.filter(m=>on.has(m.key)).map(m=>({k:m.key, name:m.name, v:m.byYear})), {fmt:v=>(v*100).toFixed(0)+" pts", tipFmt:v=>missPts(v), zero:true, xfmt:d3.format("d")});
}

function buildControls(){
  const seg = document.getElementById("levelSeg");
  LEVELS.forEach(lv => { const b = el("button",{type:"button","data-l":lv}, LNAME[lv] + (lv!=="metro"?"":"")); b.onclick = () => setLevel(lv); seg.appendChild(b); });
  const ms = document.getElementById("metricSel");
  const mseg = document.getElementById("modeSeg");
  [["fc","Forecasts"],["data","Data only"]].forEach(([k,n]) => { const b = el("button",{type:"button","data-m":k,"aria-pressed":S.mode===k, title:k==="data" ? "The datasets themselves, no models" : "Forecasts and how they scored"}, n); b.onclick = () => setMode(k); mseg.appendChild(b); });
  fillMetricSel();
  ms.onchange = async () => { S.metric = ms.value;
    if (isBase()) { try { await ensureBase(S.level, baseKey()); } catch(e) {} }
    if (isLive()) { const lv = S.level, dk = design(lv);
      if (!hasLiveD(lv, dk) && dk !== "main") { const first = designs(lv).find(d => (d.target||"pub") === targetOf(lv) && hasLiveD(lv, d.key)); S.design[lv] = first ? first.key : "main"; try { await ensureDesign(lv, design(lv)); } catch(e) {} }
      if (hasLiveD(lv, design(lv))) { try { await ensureLiveD(lv); } catch(e) {} }
      fillDesignSel(); } if (isLive()) { S.f = QF().length-1; document.getElementById("slider").value = S.f; }
    fillDesignSel(); render(); drawCompare(); drawScores(); if (S.sel) drawDetail(); };
  const mo = document.getElementById("modelSel");
  mo.onchange = async () => {
    const k = mo.value, lv = S.level; S.model = k;
    if (!designHas(lv, design(lv), k)) { const d = designs(lv).find(d => (d.target || "pub") === targetOf(lv) && designHas(lv, d.key, k)); if (d) { await setDesign(d.key); return; } }
    fillDesignSel(); pickNote(); render(); drawCompare(); };
  document.getElementById("designSel").onchange = e => setDesign(e.target.value);
  document.getElementById("targetSel").onchange = e => { const tg = e.target.value, lv = S.level, of = designs(lv).filter(d => (d.target || "pub") === tg && (!isLive() || liveOK(lv, d.key)));
    const first = of.find(d => designHas(lv, d.key, S.model)) || of[0]; if (first) setDesign(first.key); };
  document.getElementById("cmpMode").onchange = e => { S.cmpMode = e.target.value; drawCompare(); };
  document.getElementById("cmpScope").onchange = e => { S.cmpScope = e.target.value; drawCompare(); };
  document.getElementById("scView").onchange = e => { S.scView = e.target.value; drawScores(); if (S.sel) drawDetail(); };
  document.getElementById("scScope").onchange = e => { S.scScope = e.target.value; drawScores(); };
  const sl = document.getElementById("slider"); sl.max = QF().length-1;
  sl.oninput = () => setFrame(+sl.value);
  const play = document.getElementById("play"); let timer = null;
  play.onclick = () => { if (timer){ clearInterval(timer); timer=null; play.textContent="Play"; return; }
    play.textContent = "Pause"; timer = setInterval(() => { setFrame(S.f >= QF().length-1 ? 0 : S.f+1); }, S.level==="zip"?650:450); };
  window.addEventListener("keydown", e => { if (!MAPVIEW(S.view) || e.target.tagName==="INPUT" && e.target.type!=="range" || e.target.tagName==="SELECT") return; if (e.key==="ArrowRight") setFrame(S.f+1); if (e.key==="ArrowLeft") setFrame(S.f-1); });
  const q = document.getElementById("q"), sg = document.getElementById("sugg"); let hits = [], on = 0;
  const show = () => { sg.innerHTML = ""; hits.forEach((h,k) => { const d = el("div",{class:k===on?"on":""}, `<span class="eyebrow">${LNAME[h.lv]}</span> ${esc(D.regions[h.lv].label[h.i])}`); d.onmousedown = e => { e.preventDefault(); choose(k); }; sg.appendChild(d); }); sg.hidden = !hits.length; };
  const choose = k => { const h = hits[k]; if (!h) return; sg.hidden = true; q.value = D.regions[h.lv].label[h.i]; selectArea(h.lv, h.i, true); };
  q.oninput = () => { const s = q.value.trim().toLowerCase(); hits = []; on = 0; if (s.length < 2) { show(); return; }
    for (const lv of LEVELS) { const R = D.regions[lv]; if (!R) continue; for (let i=0;i<R.n && hits.length<12;i++){ if (R.label[i].toLowerCase().startsWith(s) || (s.length>3 && R.label[i].toLowerCase().includes(s))) hits.push({lv,i}); } }
    show(); };
  q.onkeydown = e => { if (e.key==="ArrowDown"){on=Math.min(hits.length-1,on+1);show();e.preventDefault();} if(e.key==="ArrowUp"){on=Math.max(0,on-1);show();e.preventDefault();} if(e.key==="Enter"){choose(on);} if(e.key==="Escape"){sg.hidden=true;} };
  q.onblur = () => setTimeout(()=>sg.hidden=true, 150);
  q.onfocus = () => { LEVELS.forEach(lv => ensureRegionsOnly(lv)); };
}
async function ensureRegionsOnly(lv){
  if (D.regions[lv]) return;
  const R = await getJSON(`data/regions_${lv}.json`); const n = R.id.length; R.n = n;
  R.label = Array.from({length:n}, (_, i) => lv==="zip" ? `${R.name[i]} ${R.city[i]||""}, ${R.state[i]}` : lv==="metro" ? R.name[i] : `${R.name[i]}, ${R.state[i]}`);
  D.regions[lv] = R;
  if (lv==="county") { D.idx.fips = new Map(); R.fips.forEach((f,i)=>{ if(f) D.idx.fips.set(f,i); }); }
}
async function setLevel(lv){
  S.level = lv;
  document.querySelectorAll("#levelSeg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.l===lv));
  const ld = document.getElementById("maploading"); ld.hidden = !!D.maps[lv]; ld.textContent = `Loading ${LNAME[lv].toLowerCase()} data…`;
  try { await ensureLevel(lv); } catch(e){ ld.textContent = "Could not load the data for this level: " + e.message; return; }
  ld.hidden = true;
  if (S.level !== lv) return;
  try { await ensureDesign(lv, design(lv)); } catch(e) { S.design[lv] = "main"; }
  if (hasLiveD(lv, design(lv))) { try { await ensureLiveD(lv); } catch(e) { console.error(e); } }
  try { await ensureDir(lv); } catch(e) {}
  document.querySelectorAll("#metricSel option").forEach(o => { const m = METRICS.find(x=>x.k===o.value); o.disabled = !!(m && m.cls && !dirInfo(lv)) || (isBase(o.value) && !baseVar(lv, baseKey(o.value))); });
  if (isBase() && !baseVar(lv)) { S.metric = "b:zhvi"; document.getElementById("metricSel").value = S.metric; }
  if (isBase()) { try { await ensureBase(lv, baseKey()); } catch(e) {} }
  if (METRICS.find(m=>m.k===S.metric).cls && !dirInfo(lv)) { S.metric = "pred"; document.getElementById("metricSel").value = "pred"; }
  fillDesignSel();
  drawTimeline(); render(); drawCompare(); drawScores();
}

function drawWF(){
  const Y = +document.getElementById("wfYear").value; document.getElementById("wfYearLbl").textContent = Y;
  const box = document.getElementById("wfchart"); box.innerHTML = "";
  const W = box.clientWidth || 520, H = 92, m = {l:8,r:8};
  const x = d3.scaleTime().domain([new Date(2000,0,1), new Date(2027,0,1)]).range([m.l, W-m.r]);
  const svg = d3.select(box).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
  const seg = [[new Date(2000,2,1), new Date(Y-1,0,1), "--s1", "train: rows dated up to " + (Y-2) + "-12, outcomes known"],
               [new Date(Y-1,0,1), new Date(Y,0,1), "--line", "gap"], [new Date(Y,0,1), new Date(Y+1,0,1), "--s2", "test " + Y]];
  seg.forEach(([a,b,c,t],k) => { svg.append("rect").attr("x",x(a)).attr("y",14).attr("width",Math.max(2,x(b)-x(a)-2)).attr("height",24).attr("rx",3).attr("fill",css(c)); });
  svg.append("text").attr("x",x(new Date(2000,2,1))+6).attr("y",30).attr("class","lbl").style("fill","#fff").text("training rows (" + (Y-2000-1) + " years)");
  svg.append("text").attr("x",x(new Date(Y,6,1))).attr("y",10).attr("text-anchor","middle").attr("class","lbl").text("test " + Y);
  svg.append("text").attr("x",x(new Date(Y-1,6,1))).attr("y",52).attr("text-anchor","middle").attr("class","lbl").text("12-month gap");
  const arr = (d0, y0, c) => { svg.append("line").attr("x1",x(d0)).attr("x2",x(new Date(d0.getFullYear()+1,d0.getMonth(),1))).attr("y1",y0).attr("y2",y0).attr("stroke",css(c)).attr("stroke-width",2); svg.append("circle").attr("cx",x(d0)).attr("cy",y0).attr("r",3).attr("fill",css(c)); };
  arr(new Date(Y-2,11,1), 62, "--s1"); arr(new Date(Y,5,1), 62, "--s2");
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-16})`).call(d3.axisBottom(x).ticks(W>500?9:5).tickSize(3));
  document.getElementById("wfText").innerHTML = `To test ${Y}, the model trains on rows dated before Jan ${Y-1}. The last training row (Dec ${Y-2}) has its 12-month outcome by Dec ${Y-1}, before the test year starts. Then it forecasts every month of ${Y}. The left arrow shows the last training row's outcome window; the right arrow shows one test forecast's window. The model is retrained for every test year and the results are pooled.`;
}
function drawNat(){
  const lv = S.natLevel, L = D.meta.levels[lv];
  document.querySelectorAll(".lvlname").forEach(e=>e.textContent = LNAME[lv].toLowerCase());
  const box = document.getElementById("natchart"); box.innerHTML = "";
  const W = box.clientWidth || 700, H = 240, m = {l:46,r:12,t:10,b:24};
  const pm = L.predMonths;
  const rows = pm.map((mm,k)=>({m:mm, nat:L.nat[k], act:L.actualMean[k]})).filter(d=>d.act!=null && isFinite(d.act));
  const x = d3.scaleTime().domain([mdate(pm[0]), mdate(pm[pm.length-1])]).range([m.l, W-m.r]);
  const y = d3.scaleLinear().domain(d3.extent(rows.flatMap(d=>[d.nat,d.act]))).nice().range([H-m.b, m.t]);
  const svg = lineChart(box, {W,H,x,y,m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat(v=>pct(v,0)).tickSize(3));
  svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3")).attr("stroke-width",0.8);
  svg.append("path").datum(rows).attr("fill","none").attr("stroke",css("--ink")).attr("stroke-width",2).attr("d",d3.line().x(d=>x(mdate(d.m))).y(d=>y(d.act)));
  svg.append("path").datum(rows).attr("fill","none").attr("stroke",css("--s2")).attr("stroke-width",2).attr("d",d3.line().x(d=>x(mdate(d.m))).y(d=>y(d.nat)));
  box.appendChild(el("div",{class:"legend"}, `<span><span class="sw" style="background:var(--ink)"></span> average change that happened</span><span><span class="sw" style="background:var(--s2)"></span> national part of the forecast</span>`));
  const byM = new Map(rows.map(d=>[d.m,d]));
  crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); const r = byM.get(mm)||byM.get(mm-1)||byM.get(mm+1)||byM.get(mm-2); if(!r) return null;
    return {x:x(mdate(r.m)), html:`<b>Made ${mlabel(r.m)}</b><div class="kv"><span>National part</span><span>${pct(r.nat)}</span><span>Happened (avg)</span><span>${pct(r.act)}</span><span>Miss</span><span>${pp(r.nat-r.act)}</span></div>`}; });
}
function drawLocal(){
  const box = document.getElementById("localchart"); box.innerHTML = "";
  const lv = S.level, M = D.maps[lv]; if (!M) return;
  const m0 = QF()[S.f], L = D.meta.levels[lv], j = M.ppos.get(m0);
  const note = document.getElementById("localNote");
  if (j==null || L.actualMean[j]==null || !isFinite(L.actualMean[j])) { note.textContent = `Uses the level and date chosen on the map (${LNAME[lv]}, ${mlabel(m0)}). There is no tested forecast at that date; pick one inside the shaded band on the Explore timeline.`; return; }
  const pts = []; for (let i=0;i<M.N;i++){ const p = metricVal(lv,i,S.f,"local"), n = metricVal(lv,i,S.f,"next"); if (p!=null && n!=null) pts.push([p, n - L.actualMean[j]]); }
  const r = d3.mean(pts,d=>d[0]*d[1]) / Math.sqrt(d3.mean(pts,d=>d[0]**2) * d3.mean(pts,d=>d[1]**2));
  pts.sort((a,b)=>a[0]-b[0]); const nb = 10, bins = d3.range(nb).map(b => { const s = pts.slice(Math.floor(b*pts.length/nb), Math.floor((b+1)*pts.length/nb)); return {p:d3.mean(s,d=>d[0]), a:d3.mean(s,d=>d[1]), n:s.length, b}; });
  note.innerHTML = `${PL[lv]} at ${mlabel(m0)} (the level and date chosen on the map), sorted into 10 equal groups by the local part of their forecast. If the local part works, the groups the model favored should beat the national average more. Correlation between forecast and actual local parts: <b class="mono">${r.toFixed(2)}</b>.`;
  const W = box.clientWidth || 700, H = 240, m = {l:52,r:12,t:12,b:36};
  const x = d3.scaleBand().domain(bins.map(d=>d.b)).range([m.l, W-m.r]).padding(0.25);
  const y = d3.scaleLinear().domain(d3.extent(bins.flatMap(d=>[d.p,d.a,0]))).nice().range([H-m.b, m.t]);
  const svg = d3.select(box).append("svg").attr("viewBox",`0 0 ${W} ${H}`).attr("height",H);
  svg.append("g").attr("class","grid").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickSize(-(W-m.l-m.r)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(5).tickFormat(v=>pp(v,0)).tickSize(3));
  svg.append("line").attr("x1",m.l).attr("x2",W-m.r).attr("y1",y(0)).attr("y2",y(0)).attr("stroke",css("--ink3"));
  const bw = x.bandwidth()/2 - 1;
  bins.forEach(d => {
    [[d.p,"--s1",0],[d.a,"--ink2",1]].forEach(([v,c,o]) => svg.append("rect").attr("x",x(d.b)+o*(bw+2)).attr("width",bw).attr("y",Math.min(y(v),y(0))).attr("height",Math.max(1,Math.abs(y(v)-y(0)))).attr("rx",2).attr("fill",css(c))
      .append("title").text(`Group ${d.b+1} (${d.n} areas): ${o? "actual" : "forecast"} local part ${pp(v)}`));
  });
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).tickFormat(b=>b===0?"lowest":b===nb-1?"highest":b+1).tickSize(0));
  svg.append("text").attr("x",(W+m.l)/2).attr("y",H-4).attr("text-anchor","middle").attr("class","lbl").text("groups of areas, by the model's local part");
  box.appendChild(el("div",{class:"legend"}, `<span><span class="swd" style="background:var(--s1)"></span> forecast gap from national</span><span><span class="swd" style="background:var(--ink2)"></span> actual gap from national average</span>`));
}

const SOURCES = [
  ["Zillow ZHVI","Typical home value, all homes, single-family and condo","zip, city, county, metro, state, monthly 2000–2026","the target and the area's own trend"],
  ["Zillow ZORI","Typical rent","zip, city, county, metro, monthly 2015–2026","rent trend, rent yield, rent target"],
  ["Realtor.com inventory","Active listings, days on market, price cuts, new listings","zip, county, metro, monthly from Jul 2016","listings features (lst_)"],
  ["Census building permits","New housing units permitted, by building size","county, annual","supply features (sup_, msup_)"],
  ["Census population estimates","Population and its growth","county, annual","supply features"],
  ["FRED","Mortgage rate, CPI, unemployment, permits, starts, building costs","national, monthly or weekly","macro features (mac_)"],
  ["Census ACS 5-year","Income, rent burden, owner share, vacancy, college share, households","county, zip, annual, lagged 1–2 years","census features (acs_, hh_)"],
  ["SEDA","School test scores","county, district → zip, annual","school features (sch_)"],
  ["HUD USPS crosswalk","Zip-to-county shares","zip ↔ county","joining county data to zips"],
];
function drawData(){
  const box = document.getElementById("covchart"); box.innerHTML = "";
  const W = box.clientWidth || 700, H = 240, m = {l:52,r:70,t:10,b:24};
  const months = D.meta.months;
  const x = d3.scaleTime().domain([mdate(0), mdate(months.length-1)]).range([m.l, W-m.r]);
  const y = d3.scaleLog().domain([300, 40000]).range([H-m.b, m.t]);
  const svg = lineChart(box, {W,H,x,y,m});
  svg.append("g").attr("class","axis").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).tickValues([300,1000,3000,10000,30000]).tickFormat(d3.format("~s")).tickSize(3));
  const cols = {metro:"--s1",county:"--s2",city:"--s3",zip:"--s4"};
  LEVELS.forEach(lv => { const c = D.meta.levels[lv].coverage; svg.append("path").datum(c.map((v,k)=>[k,v]).filter(d=>d[1]>0)).attr("fill","none").attr("stroke",css(cols[lv])).attr("stroke-width",2).attr("d",d3.line().x(d=>x(mdate(d[0]))).y(d=>y(d[1])));
    svg.append("text").attr("x",W-m.r+6).attr("y",y(c[c.length-1])+4).attr("class","lbl").text(`${LNAME[lv]} ${c[c.length-1].toLocaleString()}`); });
  box.appendChild(el("div",{class:"legend"}, LEVELS.map(lv=>`<span><span class="sw" style="background:var(${cols[lv]})"></span> ${PL[lv]}</span>`).join("")));
  crosshair(svg, box, {W,H,m,x}, d => { const mm = Math.round((d.getFullYear()-2000)*12 + d.getMonth() - 2); if (mm<0||mm>=months.length) return null; return {x:x(mdate(mm)), html:`<b>${mlabel(mm)}</b><div class="kv">${LEVELS.map(lv=>`<span>${PL[lv]}</span><span>${D.meta.levels[lv].coverage[mm].toLocaleString()}</span>`).join("")}</div>`}; });
  return;
  document.getElementById("countsTbl").innerHTML = `<table><thead><tr><th>Level</th><th>Model shown</th><th>Tests</th><th style="text-align:right">Areas on map</th><th style="text-align:right">Tested forecasts</th><th style="text-align:right">Typical miss, main model</th><th style="text-align:right">Typical miss, momentum</th></tr></thead><tbody>${LEVELS.map(lv=>{const L=D.meta.levels[lv]; return `<tr><td>${LNAME[lv]}</td><td>${L.model}</td><td>${L.tests}</td><td class="n">${L.N.toLocaleString()}</td><td class="n">${L.nPred.toLocaleString()}</td><td class="n">${missPts(L.rmse.main)}</td><td class="n">${missPts(L.rmse.momentum)}</td></tr>`;}).join("")}</tbody></table>`;
  document.getElementById("srcTbl").innerHTML = `<table><thead><tr><th>Source</th><th>What it measures</th><th>Level and timing</th><th>Used for</th></tr></thead><tbody>${SOURCES.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

const PARTS = {data:["data","dataa"], a:["nyc","abouta"], b:["explore","forecast","models","how"]};
const SHOW = {data:["explore","data"], dataa:["nyc","dataa"]};
const MAPVIEW = v => v === "explore" || v === "data";
const VIEWS = Object.values(PARTS).flat();
const partOf = v => Object.keys(PARTS).find(p => PARTS[p].includes(v));
function route(){
  const v = (location.hash||"#nyc").slice(1); S.view = VIEWS.includes(v) ? v : "nyc";
  const part = partOf(S.view), shown = SHOW[S.view] || [S.view];
  const soon = (ED.soon || []).includes(S.view);
  VIEWS.forEach(k => { const e = document.getElementById("v-"+k); if (e) e.hidden = soon || !shown.includes(k); });
  const sv = document.getElementById("v-soon"); if (sv) sv.hidden = !soon;
  const ms = document.getElementById("modeSeg"); if (ms) ms.closest(".ctl").hidden = true;
  document.documentElement.dataset.view = S.view;
  const dp = document.getElementById("dataPick");
  if (dp) { dp.hidden = part !== "data"; dp.querySelectorAll("button").forEach(b => { b.setAttribute("aria-pressed", b.dataset.v === S.view); b.onclick = () => { location.hash = b.dataset.v; }; }); }
  document.querySelectorAll("nav.tabs a").forEach(a => { a.hidden = partOf(a.dataset.v) !== part || part === "data"; if (a.dataset.v===S.view) a.setAttribute("aria-current","page"); else a.removeAttribute("aria-current"); });
  const ps = document.getElementById("partSel"); if (ps) ps.value = part;
  if (soon) { const a = document.querySelector(`nav.tabs a[data-v="${S.view}"]`); document.getElementById("soonTitle").textContent = a ? a.textContent : ""; return; }
  if (part === "a" || S.view === "dataa") { if (window.modelA) window.modelA.show(S.view); return; }
  drawView();
}
function drawView(){
  if (!D.meta) return;
  if (MAPVIEW(S.view) && S.mode !== (S.view === "data" ? "data" : "fc")) { setMode(S.view === "data" ? "data" : "fc").then(drawView); return; }
  if (MAPVIEW(S.view) && !S.zipOpened) { S.zipOpened = true; if (S.level !== "zip") { setLevel("zip").then(() => { const i = findByName("zip", "85004", "AZ"); if (i != null) selectArea("zip", i, false); drawView(); }); return; } }
  if (MAPVIEW(S.view)) { drawTimeline(); render(); drawDetail(); drawScores(); }
  if (S.view==="data") { drawData(); presData(); if (window.presEda) presEda(); }
  if (S.view==="how" && document.getElementById("wfchart")) {
    drawWF(); drawNat();
    const f0 = S.f, L = D.meta.levels[S.level], M = D.maps[S.level], q = QF();
    const ok = k => { const j = M && M.ppos.get(q[k]); return j != null && L.actualMean[j] != null && isFinite(L.actualMean[j]); };
    if (M) { let k = Math.min(S.f, q.length - 1); while (k > 0 && !ok(k)) k--; S.f = k; }
    drawLocal(); S.f = f0;
  }
  if (S.view==="models") presModels();
  if (S.view==="forecast") presForecast();
}

(async function(){
  window.addEventListener("hashchange", route);
  const ps0 = document.getElementById("partSel"); if (ps0) ps0.onchange = () => { location.hash = PARTS[ps0.value][0]; };
  route();
  try {
    let results = Promise.resolve(null);
    [D.meta, D.results, D.geo, D.pres] = await Promise.all([getJSON("data/meta.json"), results, getJSON("data/counties-10m.json"), getJSON(ED.pres || "pres_data/pres.json")]);
    initModels();
    try { D.base = await getJSON("data/base.json"); } catch(e) { D.base = null; }
    baseMetrics();
  } catch(e) { document.getElementById("detail").innerHTML = `<p>Could not load the data files (${esc(e.message)}). Open this page through a web server, for example <span class="mono">python -m http.server</span> in the dashboard folder.</p>`; return; }
  const L = D.meta.levels.metro;
  const hasLive = !!(D.meta.live && D.meta.live.metro);
  S.f = hasLive ? QF().length-1 : QF().indexOf(L.mapPredMonths[L.mapPredMonths.length-1]);
  if (!hasLive) S.metric = "pred";
  document.getElementById("slider").value = S.f;
  buildControls(); setupMap();
  const ns = document.getElementById("natSeg"); if (ns) LEVELS.forEach(lv => { const b = el("button",{type:"button","data-l":lv,"aria-pressed":lv===S.natLevel}, LNAME[lv]); b.onclick = () => { S.natLevel = lv; ns.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed", x.dataset.l===lv)); drawNat(); }; ns.appendChild(b); });
  if (document.getElementById("wfYear")) document.getElementById("wfYear").oninput = drawWF;
  await setLevel("metro");
  const i = findByName("metro", "Phoenix, AZ"); if (i!=null) { S.sel = {lv:"metro", i}; }
  route();
  prefetchLevels();
  let rt; window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(drawView, 200); });
  const retheme = () => { CSSC.clear(); drawView(); };
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", retheme);
  new MutationObserver(retheme).observe(document.documentElement, {attributes:true, attributeFilter:["data-theme"]});
})();
