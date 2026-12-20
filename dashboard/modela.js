(function(){
"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const cssv = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const money = v => v == null ? "—" : v >= 1e6 ? "$" + (v / 1e6).toFixed(2) + "M" : "$" + Math.round(v / 1000) + "k";
const pct = (v, d = 0) => v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d) + "%";
const TYPES = [["all", "All"], ["houses", "Houses"], ["condos", "Condos"], ["coops", "Co-ops"]];
const TNAME = {houses: "House", condos: "Condo", coops: "Co-op"};
const BORO = ["Manhattan", "Bronx", "Brooklyn", "Queens", "Staten Island"];
const METRICS = {
  e:  {name: "Estimate vs sale price (%)", stops: [-30, -15, -5, 5, 15, 30], div: true, fmt: v => pct(v)},
  ae: {name: "Size of the miss (%)", stops: [5, 10, 20, 30, 50], fmt: v => v + "%"},
  a:  {name: "Sale price", stops: [300, 500, 800, 1200, 2000, 4000], fmt: v => money(v * 1000), k: true},
  p:  {name: "Model estimate", stops: [300, 500, 800, 1200, 2000, 4000], fmt: v => money(v * 1000), k: true},
  g5: {name: "Value change forecast, next 5 years (%)", stops: [10, 15, 20, 25, 30], fmt: v => pct(v)},
};
const LOTS = {off: "Off", lu: "Land use", yb: "Year built", fl: "Floors"};
const LU_COL = ["#f4e3a1", "#f2b56b", "#d9774f", "#e8a0bf", "#c25b5b", "#a68fc6", "#9aa5a3", "#7fb2d9", "#8cc58a", "#b9b2a5", "#d9d4c7", "#cccccc"];
const A = {map: null, sum: null, sales: null, ds: null, metric: "e", type: "all", lots: "off", sel: null, ready: false, data: false};
const DATA_METRICS = ["a"];
const HEAD = {model: ["NYC sale prices: estimate vs sale", "Sales from January 2025 to October 2026, valued by the 1-year model (trained on 2003–2024). A lot with several sales shows their median."],
  data: ["NYC sales and tax lots", "Every 2025–26 sale in the test set on its PLUTO tax lot, colored by sale price. Zoom in to color every NYC lot by land use, year built or floors."]};

function seg(id, opts, cur, on){
  const box = $(id); box.innerHTML = "";
  opts.forEach(([k, n]) => { const b = document.createElement("button"); b.type = "button"; b.textContent = n; b.setAttribute("aria-pressed", k === cur);
    b.onclick = () => { box.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); on(k); }; box.appendChild(b); });
}
const getJSON = u => fetch(u).then(r => { if (!r.ok) throw new Error(u + " " + r.status); return r.json(); });
const summary = () => A.sum || (A.sum = getJSON("data_a/summary.json"));
const salesP = () => A.salesP || (A.salesP = getJSON("data_a/sales.json").then(d => (A.sales = d)));

function ramp(m){
  const M = METRICS[m], n = M.stops.length + 1;
  if (M.div) return d3.quantize(d3.interpolateRgbBasis([cssv("--s1"), cssv("--mid"), cssv("--s2")]), n);
  return d3.quantize(d3.interpolateRgb(cssv("--mid"), cssv(m === "ae" ? "--s8" : "--accent")), n);
}
function fillExpr(m){
  const cols = ramp(m), e = ["step", ["get", m], cols[0]];
  METRICS[m].stops.forEach((s, i) => e.push(s, cols[i + 1]));
  return e;
}
function legend(){
  const M = METRICS[A.metric], cols = ramp(A.metric), st = M.stops;
  const lab = i => i === 0 ? "below " + M.fmt(st[0]) : i === st.length ? M.fmt(st[st.length - 1]) + " or more" : M.fmt(st[i - 1]) + " to " + M.fmt(st[i]);
  $("aLegend").innerHTML = cols.map((c, i) => `<span><span class="sw" style="background:${c}"></span> ${esc(lab(i))}</span>`).join("")
    + (A.metric === "e" ? `<span class="note">below 0: estimate under the sale price</span>` : "")
    + (A.lots !== "off" ? `<span class="note">every lot shows from zoom 13 (a few blocks across)</span>` : "");
}
function setDataMode(on){
  const first = A.dataSet === undefined; if (!first && A.data === on) return;
  A.data = on; A.dataSet = true;
  const sec = $("v-nyc"), [h, l] = HEAD[on ? "data" : "model"];
  sec.querySelector("h1").textContent = h; sec.querySelector(".lede").textContent = l;
  $("aTiles").hidden = on; sec.querySelector(".grid2").hidden = on;
  A.metric = on ? "a" : "e"; A.lots = on ? "lu" : "off";
  fillColor(); seg("aLots", Object.entries(LOTS), A.lots, k => { A.lots = k; restyle(); });
  if (A.sel) openLot(A.sel); restyle();
}
function fillColor(){
  const ks = Object.keys(METRICS).filter(k => !A.data || DATA_METRICS.includes(k));
  $("aColor").innerHTML = ks.map(k => `<option value="${k}">${esc(METRICS[k].name)}</option>`).join("");
  $("aColor").value = A.metric;
}
function lotsPaint(){
  if (A.lots === "lu") { const e = ["match", ["get", "lu"]]; LU_COL.forEach((c, i) => e.push(i, c)); e.push("#cccccc"); return e; }
  if (A.lots === "yb") return ["step", ["get", "yb"], "#dddddd", 1, "#5e4fa2", 1900, "#3288bd", 1930, "#66c2a5", 1960, "#e6f598", 1990, "#fdae61", 2010, "#d53e4f"];
  return ["step", ["get", "fl"], "#dddddd", 1, "#f7fbff", 3, "#c6dbef", 6, "#6baed6", 13, "#2171b5", 30, "#08306b"];
}
function restyle(){
  const m = A.map; if (!m || !A.ready) return;
  m.setPaintProperty("sold", "fill-color", fillExpr(A.metric));
  m.setFilter("sold", A.type === "all" ? null : ["==", ["get", "t"], ["houses", "condos", "coops"].indexOf(A.type)]);
  m.setFilter("sold-line", A.sel ? ["==", ["get", "bbl"], A.sel] : ["==", ["get", "bbl"], ""]);
  if (m.getLayer("lots")) { m.setLayoutProperty("lots", "visibility", A.lots === "off" ? "none" : "visible"); if (A.lots !== "off") m.setPaintProperty("lots", "fill-color", lotsPaint()); }
  legend();
}

async function initMap(){
  if (A.map) return;
  fillColor();
  $("aColor").onchange = e => { A.metric = e.target.value; restyle(); };
  seg("aType", TYPES, A.type, k => { A.type = k; restyle(); });
  seg("aLots", Object.entries(LOTS), A.lots, k => { A.lots = k; restyle(); });
  if (!window.maplibregl || !window.pmtiles) { $("aLoading").textContent = "The map library did not load (it needs an internet connection)."; return; }
  const proto = new pmtiles.Protocol(); maplibregl.addProtocol("pmtiles", proto.tile);
  const url = f => "pmtiles://" + new URL("data_a/" + f, location.href).href;
  const m = A.map = new maplibregl.Map({container: "amap", style: "https://tiles.openfreemap.org/styles/positron", center: [-73.94, 40.70], zoom: 10.3, minZoom: 9, maxZoom: 18, attributionControl: {compact: true}});
  m.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right");
  m.on("load", () => {
    m.addSource("lots", {type: "vector", url: url("lots.pmtiles"), attribution: "NYC DCP MapPLUTO 26v2"});
    m.addSource("sold", {type: "vector", url: url("sold.pmtiles"), attribution: "Model A test sales"});
    m.addLayer({id: "lots", type: "fill", source: "lots", "source-layer": "lots", minzoom: 13, layout: {visibility: "none"}, paint: {"fill-color": "#ddd", "fill-opacity": .55, "fill-outline-color": "rgba(0,0,0,.15)"}});
    m.addLayer({id: "sold", type: "fill", source: "sold", "source-layer": "sold", paint: {"fill-color": fillExpr(A.metric), "fill-opacity": .9, "fill-outline-color": "rgba(0,0,0,.25)"}});
    m.addLayer({id: "sold-line", type: "line", source: "sold", "source-layer": "sold", paint: {"line-color": cssv("--ink"), "line-width": 2.5}, filter: ["==", ["get", "bbl"], ""]});
    A.ready = true; $("aLoading").hidden = true; restyle();
    const tip = new maplibregl.Popup({closeButton: false, closeOnClick: false, offset: 8, className: "atip"});
    m.on("mousemove", "sold", ev => { const p = ev.features[0].properties; m.getCanvas().style.cursor = "pointer";
      tip.setLngLat(ev.lngLat).setHTML(A.data ? `<b>${p.n} sale${p.n > 1 ? "s" : ""}</b><div>median sale ${money(p.a * 1000)}</div>`
        : `<b>${p.n} sale${p.n > 1 ? "s" : ""}</b><div>sale ${money(p.a * 1000)}, estimate ${money(p.p * 1000)}</div><div>${pct(p.e)} vs sale</div>`).addTo(m); });
    m.on("mouseleave", "sold", () => { m.getCanvas().style.cursor = ""; tip.remove(); });
    m.on("click", "sold", ev => openLot(ev.features[0].properties.bbl));
  });
  salesP().then(buildSearch);
}

async function openLot(bbl, fly){
  A.sel = String(bbl); restyle();
  const box = $("aDetail"); box.innerHTML = `<p class="note">Loading…</p>`;
  await salesP();
  const L = A.sales.lots[A.sel]; if (!L) { box.innerHTML = `<p class="note">No sales on this lot.</p>`; return; }
  if (fly) A.map.flyTo({center: L.c, zoom: 17});
  const C = A.sales.cols, ix = Object.fromEntries(C.map((c, i) => [c, i])), S = L.s, r0 = S[S.length - 1];
  const boro = BORO[+A.sel[0] - 1] || "";
  box.innerHTML = `<div><div class="eyebrow">${esc(boro)}, BBL ${esc(A.sel)}</div><h2>${esc(r0[ix.address])}</h2></div>
    <div class="kpis">${(A.data ? [[S.length, S.length > 1 ? "sales, 2025–26" : "sale, 2025–26"], [money(d3.median(S, r => r[ix.actual_price])), "median sale"]]
        : [[S.length, S.length > 1 ? "sales, 2025–26" : "sale, 2025–26"], [money(r0[ix.value_now]), "estimated value now"], [money(r0[ix.value_5y]), "in 5 years"]])
      .map(([v, k]) => `<div class="kpi"><div class="v">${esc(v)}</div><div class="k">${esc(k)}</div></div>`).join("")}</div>
    <div class="tbl"><table><thead><tr><th>Unit</th><th>Type</th><th>Sold</th><th class="n">Sale</th>${A.data ? "" : `<th class="n">Estimate</th><th class="n">Diff.</th>`}</tr></thead><tbody>
    ${S.slice().reverse().map(r => `<tr><td>${esc(r[ix.apartment] || "—")}</td><td>${esc(TNAME[r[ix.type]] || r[ix.type])}</td><td>${esc(String(r[ix.sale_date]).slice(0, 7))}</td>
      <td class="n">${money(r[ix.actual_price])}</td>${A.data ? "" : `<td class="n">${money(r[ix.predicted_price_best_1yr])}</td><td class="n">${pct(r[ix.error_pct])}</td>`}</tr>`).join("")}</tbody></table></div>
    <p class="note">${[r0[ix.sqft] ? Math.round(r0[ix.sqft]).toLocaleString() + " sq ft" : "", r0[ix.year_built] ? "built " + r0[ix.year_built] : "", r0[ix.beds] ? r0[ix.beds] + " beds" : ""].filter(Boolean).join(", ")}</p>`;
}

function buildSearch(){
  const ix = A.sales.cols.indexOf("address"), list = [];
  Object.entries(A.sales.lots).forEach(([bbl, L]) => { const a = L.s[L.s.length - 1][ix]; if (a) list.push([String(a).toUpperCase(), bbl]); });
  const q = $("aQ"), sg = $("aSugg");
  q.oninput = () => { const v = q.value.trim().toUpperCase(); if (v.length < 3) { sg.hidden = true; return; }
    const hits = list.filter(([a]) => a.includes(v)).slice(0, 8);
    sg.innerHTML = hits.map(([a, b]) => `<button type="button" data-b="${b}">${esc(a)} <span class="mono">${b}</span></button>`).join("") || `<div class="note">No sale at that address</div>`;
    sg.hidden = false; sg.querySelectorAll("button").forEach(btn => btn.onclick = () => { sg.hidden = true; q.value = btn.textContent; openLot(btn.dataset.b, true); }); };
  q.onblur = () => setTimeout(() => sg.hidden = true, 200);
}

async function drawResults(){
  const S = await summary(), T = S.byType;
  $("aTiles").innerHTML = [[S.n.toLocaleString(), "homes on the map"], [S.all.mdape + "%", "median miss"], [S.all.within20 + "%", "within 20% of the price"],
    ...["houses", "condos", "coops"].map(t => [T[t].mdape + "%", TNAME[t].toLowerCase() + "s, median miss"])]
    .map(([v, k]) => `<div class="tile"><div class="v">${esc(v)}</div><div class="k">${esc(k)}</div></div>`).join("");
  $("aBoro").innerHTML = `<table><thead><tr><th>Borough</th><th class="n">Houses</th><th class="n">Condos</th><th class="n">Co-ops</th></tr></thead><tbody>${BORO.map(b =>
    `<tr><td>${b}</td>${["houses", "condos", "coops"].map(t => `<td class="n">${S.byBoro[b][t] == null ? "—" : S.byBoro[b][t] + "%"}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  const mx = 100;
  $("aTypeChart").innerHTML = ["houses", "condos", "coops"].map(t => `<div class="abar"><span class="abar-l">${TNAME[t]}s</span>
    <span class="abar-t"><span style="width:${T[t].within10}%;background:var(--accent)"></span><span style="width:${T[t].within20 - T[t].within10}%;background:var(--accent-soft)"></span></span>
    <span class="abar-v mono">${T[t].within10}% / ${T[t].within20}%</span></div>`).join("") + `<p class="note">Share of homes valued within 10% (dark) and 20% (light) of the sale price.</p>`;
}

const TCOL = {houses: "--s1", condos: "--s2", coops: "--s3"}, TKEYS = ["houses", "condos", "coops"];
function svgBox(id, h){ const el = $(id), w = Math.max(280, el.clientWidth || 420); el.innerHTML = ""; return [d3.select(el).append("svg").attr("width", w).attr("height", h).attr("viewBox", `0 0 ${w} ${h}`), w]; }
function salesRows(){
  if (A.rows) return A.rows;
  const C = A.sales.cols, ix = Object.fromEntries(C.map((c, i) => [c, i])), out = [];
  Object.entries(A.sales.lots).forEach(([bbl, L]) => L.s.forEach(r => out.push({t: r[ix.type], m: String(r[ix.sale_date]).slice(0, 7), p: r[ix.actual_price], y: r[ix.year_built], b: +bbl[0] - 1})));
  return (A.rows = out.filter(r => TKEYS.includes(r.t)));
}
function drawSalesCharts(){
  const R = salesRows(), col = t => cssv(TCOL[t]);
  $("daLegend").innerHTML = TKEYS.map(t => `<span><span class="sw" style="background:${col(t)}"></span> ${TNAME[t]}s</span>`).join("");
  { const [svg, w] = svgBox("daPrice", 150), x = d3.scaleLog().domain([1e5, 1e7]).range([80, w - 16]);
    svg.append("g").attr("transform", "translate(0,128)").call(d3.axisBottom(x).tickValues([1e5, 3e5, 1e6, 3e6, 1e7]).tickFormat(v => money(v))).call(g => g.select(".domain").remove());
    TKEYS.forEach((t, i) => { const v = R.filter(r => r.t === t && r.p > 0).map(r => r.p).sort(d3.ascending), q = k => d3.quantileSorted(v, k), y = 14 + i * 38;
      svg.append("text").attr("x", 0).attr("y", y + 14).attr("fill", cssv("--ink2")).attr("font-size", 13).text(TNAME[t] + "s");
      svg.append("rect").attr("x", x(q(.1))).attr("y", y + 3).attr("width", x(q(.9)) - x(q(.1))).attr("height", 16).attr("rx", 3).attr("fill", col(t)).attr("opacity", .3);
      svg.append("rect").attr("x", x(q(.25))).attr("y", y + 3).attr("width", x(q(.75)) - x(q(.25))).attr("height", 16).attr("rx", 3).attr("fill", col(t)).attr("opacity", .8);
      svg.append("line").attr("x1", x(q(.5))).attr("x2", x(q(.5))).attr("y1", y).attr("y2", y + 22).attr("stroke", cssv("--ink")).attr("stroke-width", 2);
      svg.append("text").attr("x", x(q(.5)) + 4).attr("y", y - 1).attr("font-size", 11).attr("fill", cssv("--ink")).text(money(q(.5))); }); }
  { const months = [...new Set(R.map(r => r.m))].sort(), cnt = d3.rollup(R, v => v.length, r => r.m, r => r.t);
    const st = d3.stack().keys(TKEYS).value((m, k) => (cnt.get(m) || new Map()).get(k) || 0)(months);
    const [svg, w] = svgBox("daMonth", 170), x = d3.scaleBand().domain(months).range([40, w - 6]).padding(.15), y = d3.scaleLinear().domain([0, d3.max(st[2], d => d[1])]).nice().range([145, 8]);
    svg.append("g").attr("transform", "translate(40,0)").call(d3.axisLeft(y).ticks(4).tickFormat(d3.format("~s"))).call(g => g.select(".domain").remove());
    svg.append("g").attr("transform", "translate(0,145)").call(d3.axisBottom(x).tickValues(months.filter(m => /-(01|07)$/.test(m))).tickFormat(m => m.replace("-01", " Jan").replace("-07", " Jul").slice(2)));
    st.forEach(s => svg.append("g").attr("fill", col(s.key)).selectAll("rect").data(s).join("rect").attr("x", (d, i) => x(months[i])).attr("width", x.bandwidth()).attr("y", d => y(d[1])).attr("height", d => y(d[0]) - y(d[1]))); }
  { const cnt = d3.rollup(R, v => v.length, r => r.b, r => r.t), tot = BORO.map((b, i) => d3.sum(TKEYS, t => (cnt.get(i) || new Map()).get(t) || 0)), mx = d3.max(tot);
    $("daBoro").innerHTML = BORO.map((b, i) => `<div class="abar"><span class="abar-l">${b}</span><span class="abar-t">${TKEYS.map(t => `<span style="width:${((cnt.get(i) || new Map()).get(t) || 0) / mx * 100}%;background:${col(t)}"></span>`).join("")}</span><span class="abar-v mono">${tot[i].toLocaleString()}</span></div>`).join(""); }
  { const R2 = R.filter(r => r.y >= 1800 && r.y <= 2026), dec = d3.range(1880, 2030, 10), cnt = d3.rollup(R2, v => v.length, r => Math.max(1880, Math.floor(r.y / 10) * 10), r => r.t);
    const st = d3.stack().keys(TKEYS).value((d, k) => (cnt.get(d) || new Map()).get(k) || 0)(dec);
    const [svg, w] = svgBox("daYear", 170), x = d3.scaleBand().domain(dec).range([40, w - 6]).padding(.15), y = d3.scaleLinear().domain([0, d3.max(st[2], d => d[1])]).nice().range([145, 8]);
    svg.append("g").attr("transform", "translate(40,0)").call(d3.axisLeft(y).ticks(4).tickFormat(d3.format("~s"))).call(g => g.select(".domain").remove());
    svg.append("g").attr("transform", "translate(0,145)").call(d3.axisBottom(x).tickValues(dec.filter(d => d % 40 === 0)).tickFormat(d => d === 1880 ? "≤1880" : d + "s"));
    st.forEach(s => svg.append("g").attr("fill", col(s.key)).selectAll("rect").data(s).join("rect").attr("x", (d, i) => x(dec[i])).attr("width", x.bandwidth()).attr("y", d => y(d[1])).attr("height", d => y(d[0]) - y(d[1]))); }
}

const STEPS = [["All sales", 2170000], ["Residential only", 1800000], ["Sales of $10k or more", 1276000], ["Market sales (ACRIS)", 1170000], ["Outliers vs Zillow removed", 1126000]];
async function drawDatasets(){
  if (!A.ds) A.ds = await getJSON("data_a/datasets.json");
  $("daTiles").innerHTML = [["6", "datasets"], ["2.17M", "NYC sales, 2003–2026"], ["1.13M", "sales left after cleaning"], ["about 45 GB", "full files"]]
    .map(([v, k]) => `<div class="tile"><div class="v">${esc(v)}</div><div class="k">${esc(k)}</div></div>`).join("");
  $("daSteps").innerHTML = STEPS.map(([n, v]) => `<div class="abar"><span class="abar-l">${esc(n)}</span><span class="abar-t"><span style="width:${v / STEPS[0][1] * 100}%;background:var(--s1)"></span></span><span class="abar-v mono">${(v / 1e6).toFixed(2)}M</span></div>`).join("");
  $("daGrid").innerHTML = A.ds.map(d => `<div class="card panelstack dscard"><div><div class="eyebrow">${esc(d.full)}</div><h2>${esc(d.name)}</h2></div>
    <p class="note">${esc(d.what)}</p>
    <div class="kpis"><div class="kpi"><div class="v">${d.sampleCols}</div><div class="k">columns</div></div><div class="kpi"><div class="v">${d.emptyCols}</div><div class="k">empty in the sample</div></div><div class="kpi"><div class="v">${d.mostlyEmpty}</div><div class="k">over 90% empty</div></div></div>
    <div class="tbl"><table><thead><tr>${d.cols.map(c => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${d.rows.map(r => `<tr>${r.map(v => `<td>${esc(String(v).slice(0, 40))}</td>`).join("")}</tr>`).join("")}</tbody></table></div></div>`).join("");
  salesP().then(drawSalesCharts);
}

const TEAM = [["Test sales", "74,528, January 2025 to October 2026"], ["Median miss", "9.79% (houses 9.68%, condos 8.59%, co-ops 11.24%)"],
  ["Within 20%", "77.1% of sales"], ["Baselines", "median by zip and building class 25%; hedonic ridge 17.9%"],
  ["5-year test", "trained to 2020: 11.20% with current inputs, 13.45% with every input frozen"]];
function drawAbout(){ $("aboutA").innerHTML = TEAM.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join(""); }

const lab = $("edLabel"); if (lab) lab.textContent = (window.EDITION || {}).label || "";
let mapResize;
window.modelA = {show(v){
  if (v === "nyc" || v === "dataa") { setDataMode(v === "dataa"); if (v === "nyc") drawResults(); initMap(); if (A.map) { clearTimeout(mapResize); mapResize = setTimeout(() => A.map.resize(), 50); } }
  if (v === "dataa") drawDatasets();
  if (v === "abouta") drawAbout();
}};
})();
