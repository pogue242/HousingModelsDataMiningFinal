
(function(){
const P = () => D.pres;
const ED = window.EDITION || {}, PUB = ED.id === "public";
const f1 = v => v == null ? "—" : v.toFixed(1);
const f2 = v => v == null ? "—" : v.toFixed(2);
const pts = v => v == null ? "—" : v.toFixed(2) + " pts";
const sgn = (v, d=1) => v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d) + "%";
const money = v => v == null ? "—" : v >= 1e6 ? "$" + (v/1e6).toFixed(2) + "M" : v >= 1e4 ? "$" + Math.round(v/1000) + "k" : "$" + Math.round(v).toLocaleString();
const big = v => v >= 1e6 ? (v/1e6).toFixed(v >= 1e7 ? 0 : 2) + "M" : v >= 1e4 ? Math.round(v/1000) + "k" : Math.round(v).toLocaleString();
const share = v => v == null ? "—" : Math.round(v*100) + "%";
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const nice = s => cap(s.replace("every zip", "zip").replace(", all homes", "").replace("unsmoothed index", "unsmoothed"));

let TIP;
function tip(ev, html){
  if (!TIP) { TIP = el("div", {class:"ptip"}); document.body.appendChild(TIP); }
  if (!html) { TIP.hidden = true; return; }
  TIP.innerHTML = html; TIP.hidden = false;
  const r = TIP.getBoundingClientRect(), x = ev.clientX + 14, y = ev.clientY + 14;
  TIP.style.left = Math.min(x, innerWidth - r.width - 8) + "px";
  TIP.style.top = (y + r.height > innerHeight ? ev.clientY - r.height - 10 : y) + "px";
}
const hov = (sel, html) => sel.on("mousemove", ev => tip(ev, html)).on("mouseleave", ev => tip(ev, null));
function svgIn(box, H){
  box.innerHTML = ""; box.classList.add("pchart");
  const W = Math.max(300, box.clientWidth || 640);
  return [d3.select(box).append("svg").attr("viewBox", `0 -14 ${W} ${H + 14}`).attr("height", H + 14), W];
}
const legend = (id, items) => { const L = document.getElementById(id); if (L) L.innerHTML = items.map(([n, c, ring]) =>
  `<span><span class="sw" style="${ring ? `color:var(${c});width:10px;height:10px;border:2px solid var(${c});border-radius:50%;background:transparent` : `background:var(${c});width:12px;height:12px;border-radius:3px`}"></span> ${esc(n)}</span>`).join(""); };

function hbars(box, groups, {fmt=pts, domain, refs=[], rh=24, gap=26, lw}={}){
  const n = groups.reduce((s, g) => s + g.rows.length, 0), H = n*rh + groups.filter(g=>g.stage).length*gap + 30;
  const [svg, W] = svgIn(box, H);
  const m = {l: lw || Math.min(210, W*0.42), r: 60, t: 4, b: 24};
  const x = d3.scaleLinear().domain(domain || [0, d3.max(groups.flatMap(g=>g.rows.map(r=>r.v)))]).nice().range([m.l, W-m.r]);
  svg.append("g").attr("class","grid").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(5).tickSize(-(H-m.t-m.b)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(5).tickSize(3));
  let y = m.t;
  groups.forEach(g => {
    if (g.stage) { y += 8; svg.append("text").attr("class","stage").attr("x", 0).attr("y", y + 10).text(g.stage); y += gap - 8; }
    g.rows.forEach(r => {
      const c = r.color || "--ink3", x0 = x(x.domain()[0]);
      svg.append("text").attr("class", "lbl" + (r.strong ? " strong" : "")).attr("x", m.l - 10).attr("y", y + rh/2 + 4).attr("text-anchor","end").text(r.name);
      const b = svg.append("rect").attr("x", x0).attr("y", y + 4).attr("width", Math.max(2, x(r.v) - x0)).attr("height", rh - 8).attr("rx", 4).attr("fill", css(c));
      hov(b, `<b>${esc(r.name)}</b><div class="r"><span>${esc(r.tipLabel || "typical miss")}</span><span>${fmt(r.v)}</span></div>`);
      svg.append("text").attr("class","val").attr("x", x(r.v) + 6).attr("y", y + rh/2 + 4).text(fmt(r.v));
      y += rh;
    });
  });
  refs.forEach(rf => { svg.append("line").attr("class","ref").attr("x1", x(rf.v)).attr("x2", x(rf.v)).attr("y1", m.t).attr("y2", H-m.b);
    svg.append("text").attr("class","lbl").attr("x", x(rf.v) + 4).attr("y", m.t + 10).style("font-size","11px").text(rf.label); });
}

function dotRows(box, rows, series, {fmt=pts, domain, rh=26, lw, mark, markHead, refLine}={}){
  const H = rows.length*rh + 30;
  const [svg, W] = svgIn(box, H);
  const m = {l: lw || Math.min(230, W*0.42), r: mark ? 78 : 20, t: 4, b: 24};
  const all = rows.flatMap(r => series.map(s => r.vals[s.key]).filter(v => v != null));
  const x = d3.scaleLinear().domain(domain || [Math.min(0, d3.min(all)), d3.max(all)]).nice().range([m.l, W-m.r]);
  svg.append("g").attr("class","grid").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(6).tickSize(-(H-m.t-m.b)).tickFormat(""));
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${H-m.b})`).call(d3.axisBottom(x).ticks(6).tickSize(3));
  if (x.domain()[0] < 0) svg.append("line").attr("class","ref").attr("x1", x(0)).attr("x2", x(0)).attr("y1", m.t).attr("y2", H-m.b).style("stroke-dasharray", "none");
  if (refLine) { svg.append("line").attr("class","ref").attr("x1", x(refLine.v)).attr("x2", x(refLine.v)).attr("y1", m.t).attr("y2", H-m.b);
    svg.append("text").attr("class","lbl").attr("x", x(refLine.v) + 4).attr("y", -4).style("font-size","11px").text(refLine.label); }
  if (markHead) svg.append("text").attr("class","stage").attr("x", W - m.r + 6).attr("y", -6).text(markHead);
  rows.forEach((r, k) => {
    const y = m.t + k*rh + rh/2, vs = series.map(s => r.vals[s.key]).filter(v => v != null);
    const g = svg.append("g");
    g.append("rect").attr("x", 0).attr("y", y - rh/2).attr("width", W).attr("height", rh).attr("fill", "transparent");
    g.append("text").attr("class","lbl" + (r.strong ? " strong" : "")).attr("x", m.l - 10).attr("y", y + 4).attr("text-anchor","end").text(r.name);
    if (vs.length > 1) g.append("line").attr("x1", x(d3.min(vs))).attr("x2", x(d3.max(vs))).attr("y1", y).attr("y2", y).attr("stroke", css("--line")).attr("stroke-width", 3).attr("stroke-linecap","round");
    series.forEach(s => { const v = r.vals[s.key]; if (v == null) return;
      g.append("circle").attr("cx", x(v)).attr("cy", y).attr("r", 6).attr("fill", s.ring ? css("--panel") : css(s.color)).attr("stroke", s.ring ? css(s.color) : css("--panel")).attr("stroke-width", 2); });
    if (mark && mark(r)) g.append("text").attr("class","val").attr("x", W - m.r + 6).attr("y", y + 4).text(mark(r));
    hov(g, `<b>${esc(r.name)}</b>` + series.filter(s => r.vals[s.key] != null).map(s => `<div class="r"><span>${esc(s.name)}</span><span>${fmt(r.vals[s.key])}</span></div>`).join("") + (r.extra || ""));
  });
}

function groupBars(box, measures, series){
  const rh = 15, H = measures.length * (series.length*rh + 34) + 4;
  const [svg, W] = svgIn(box, H);
  const m = {l: 110, r: 70};
  let y = 0;
  measures.forEach(me => {
    svg.append("text").attr("class","stage").attr("x", 0).attr("y", y + 12).text(me.label);
    y += 20;
    const x = d3.scaleLinear().domain([0, d3.max(me.vals)]).range([m.l, W - m.r]);
    me.vals.forEach((v, k) => {
      svg.append("text").attr("class","lbl").attr("x", m.l - 8).attr("y", y + rh - 3).attr("text-anchor","end").style("font-size","11.5px").text(series[k].name);
      const b = svg.append("rect").attr("x", m.l).attr("y", y + 2).attr("width", Math.max(2, x(v) - m.l)).attr("height", rh - 4).attr("rx", 3).attr("fill", css(series[k].color));
      hov(b, `<b>${esc(series[k].name)}</b><div class="r"><span>${esc(me.label)}</span><span>${me.fmt(v)}</span></div>`);
      svg.append("text").attr("class","val").attr("x", x(v) + 6).attr("y", y + rh - 3).text(me.fmt(v));
      y += rh;
    });
    y += 14;
  });
}

function spreads(box, rows){
  const rh = 46, H = rows.length*rh + 6;
  const [svg, W] = svgIn(box, H);
  const m = {l: 8, r: 8};
  rows.forEach((r, k) => {
    const y = k*rh, s = r.s, lo = Math.min(s.p10, r.latest ?? s.p10), hi = Math.max(s.p90, r.latest ?? s.p90), pad = (hi - lo) * 0.18 || 1;
    const x = d3.scaleLinear().domain([lo - pad, hi + pad]).range([m.l + Math.min(190, W*0.36), W - m.r - 10]);
    const g = svg.append("g");
    g.append("rect").attr("x", 0).attr("y", y).attr("width", W).attr("height", rh).attr("fill","transparent");
    g.append("text").attr("class","lbl strong").attr("x", 0).attr("y", y + 22).text(r.label);
    g.append("line").attr("x1", x.range()[0]).attr("x2", x.range()[1]).attr("y1", y + 18).attr("y2", y + 18).attr("stroke", css("--line2")).attr("stroke-width", 8).attr("stroke-linecap","round");
    g.append("line").attr("x1", x(s.p10)).attr("x2", x(s.p90)).attr("y1", y + 18).attr("y2", y + 18).attr("stroke", css("--s1")).attr("stroke-opacity", .35).attr("stroke-width", 8).attr("stroke-linecap","round");
    g.append("line").attr("x1", x(s.median)).attr("x2", x(s.median)).attr("y1", y + 10).attr("y2", y + 26).attr("stroke", css("--s1")).attr("stroke-width", 3);
    if (s.mean != null && s.mean >= x.domain()[0] && s.mean <= x.domain()[1]) g.append("circle").attr("cx", x(s.mean)).attr("cy", y + 18).attr("r", 3.5).attr("fill", css("--panel")).attr("stroke", css("--ink2")).attr("stroke-width", 1.5);
    if (r.latest != null) g.append("rect").attr("x", x(r.latest) - 4).attr("y", y + 12).attr("width", 8).attr("height", 12).attr("rx", 2).attr("fill", css("--s2")).attr("stroke", css("--panel")).attr("stroke-width", 1.5);
    g.append("text").attr("class","val").attr("x", x(s.p10)).attr("y", y + 42).attr("text-anchor","middle").style("fill", css("--ink3")).text(r.fmt(s.p10));
    g.append("text").attr("class","val").attr("x", x(s.p90)).attr("y", y + 42).attr("text-anchor","middle").style("fill", css("--ink3")).text(r.fmt(s.p90));
    g.append("text").attr("class","val").attr("x", x(s.median)).attr("y", y + 7).attr("text-anchor","middle").style("font-weight","600").text(r.fmt(s.median));
    hov(g, `<b>${esc(r.label)}</b>` + [["10th percentile", s.p10], ["median", s.median], ["mean", s.mean], ["90th percentile", s.p90], ["lowest", s.min], ["highest", s.max]]
      .filter(([, v]) => v != null).map(([k2, v]) => `<div class="r"><span>${k2}</span><span>${r.fmt(v)}</span></div>`).join("")
      + (r.latest != null ? `<div class="r"><span>${esc(r.latestLabel || "latest")}</span><span>${r.fmt(r.latest)}</span></div>` : "") + (r.n ? `<div class="r"><span>observations</span><span>${r.n.toLocaleString()}</span></div>` : ""));
  });
  legend2(box, [["10th to 90th percentile", "--s1", "band"], ["median", "--s1", "tick"], ["mean", "--ink2", "dot"]].concat(rows.some(r => r.latest != null) ? [["latest", "--s2", "box"]] : []));
}

function kpis(list){ return `<div class="kpis">${list.map(([v, k]) => `<div class="kpi"><div class="v">${v}</div><div class="k">${esc(k)}</div></div>`).join("")}</div>`; }
async function openOnMap(key){
  location.hash = "#explore";
  await setMode("data");
  if (!baseVar(S.level, key)) { const lv = LEVELS.find(l => baseVar(l, key)); if (lv) await setLevel(lv); }
  S.metric = "b:" + key; fillMetricSel();
  try { await ensureBase(S.level, key); } catch(e) {}
  render(); if (S.sel) drawDetail();
  window.scrollTo({top: 0, behavior: "smooth"});
}
function card(grid, {eyebrow, title, kp, chart, links}){
  const c = el("div", {class:"card ds"});
  c.innerHTML = `<div class="dshead"><div><div class="eyebrow">${esc(eyebrow)}</div><h2>${esc(title)}</h2></div></div>${kp ? kpis(kp) : ""}<div class="chart"></div>`
    + (links && links.length ? `<div class="maplinks">${links.map(([k, n]) => `<button class="btn" data-k="${k}">${esc(n)} on the map</button>`).join("")}</div>` : "");
  grid.appendChild(c);
  c.querySelectorAll(".maplinks button").forEach(b => b.onclick = () => openOnMap(b.dataset.k));
  chart(c.querySelector(".chart"));
}
function presData(){
  const E = P().eda, grid = document.getElementById("dsGrid"); grid.innerHTML = "";
  const DT = [["7", "datasets"], [E.zhvi.zips.toLocaleString(), "zips with a Zillow home value"], [String(E.zhvi.months), "months, " + E.zhvi.first.slice(0,4) + " to " + E.zhvi.last.slice(0,4)],
    [big(E.realtor.rows), "Realtor.com listing rows"], [String(Object.keys(E.fred).length), "national economy series"]];
  document.getElementById("dataTiles").innerHTML = DT
    .map(([v, k]) => `<div class="tile"><div class="v">${v}</div><div class="k">${esc(k)}</div></div>`).join("");
  const Sh = P().shape;
  if (Sh) document.getElementById("shapePanel").innerHTML = [
    [Sh.zips.toLocaleString() + " × " + Sh.cols, "Zillow's file", `one row per zip; ${Sh.place} columns describe the place, ${Sh.months} are months`],
    [big(Sh.long), "One row per zip-month", "reshaped long, so every month of every zip is one example to learn from"],
    [Sh.miss134.toFixed(2) + " → " + Sh.miss61.toFixed(2), "134 columns → 61", "typical miss of the main model, 2014–2025: same accuracy with fewer columns"]]
    .map(([v, t, k], i) => `${i ? '<div class="shapearrow" aria-hidden="true">→</div>' : ""}<div class="shapestep"><div class="v">${v}</div><div class="t">${esc(t)}</div><div class="k">${esc(k)}</div></div>`).join("");
  const Z = E.zhvi;
  card(grid, {eyebrow: "Zillow ZHVI, zip, city, county, metro, monthly " + Z.first.slice(0,4) + "–" + Z.last.slice(0,4), title: "Home values",
    kp: [[Z.zips.toLocaleString(), "zips"], [money(Z.value_latest.median), "median home value, " + Z.last], [share(Z.chg12_share_neg), "zip-months with a 12-month fall"], [share(Z.filled), "of zip-months filled"]],
    chart: b => spreads(b, [
      {label: "Home value, latest", s: Z.value_latest, fmt: money, n: Z.value_latest.n},
      {label: "12-month change, all months", s: Z.chg12, fmt: v => sgn(v), n: Z.chg12.n},
      {label: "12-month change, latest", s: Z.chg12_latest, fmt: v => sgn(v), n: Z.chg12_latest.n}]),
    links: [["zhvi", "Home value"], ["chg12", "12-month change"], ["chg12_raw", "Unsmoothed change"]]});
  const T = E.types, tn = Object.keys(T), tc = ["--ink2", "--s1", "--accent"];
  card(grid, {eyebrow: "Zillow ZHVI by home type, zip, monthly", title: "All homes, single-family and condos",
    kp: tn.map(n => [T[n].zips.toLocaleString(), n + " zips"]),
    chart: b => groupBars(b, [
      {label: "Median home value", fmt: money, vals: tn.map(n => T[n].value_median)},
      {label: "Typical 12-month swing (SD)", fmt: v => v.toFixed(1) + " pts", vals: tn.map(n => T[n].chg_sd)},
      {label: "Zips falling now", fmt: share, vals: tn.map(n => T[n].latest_share_neg)}], tn.map((n, k) => ({name: n, color: tc[k]})))});
  const R = E.zori;
  card(grid, {eyebrow: "Zillow ZORI, zip, city, county, metro, monthly " + R.first.slice(0,4) + "–" + R.last.slice(0,4), title: "Rents",
    kp: [[R.zips.toLocaleString(), "zips"], [money(R.rent_latest.median), "median monthly rent"], [R.yield.median.toFixed(1) + "%", "median rent yield"], [R.corr_value.toFixed(2), "correlation with home-value change"]],
    chart: b => spreads(b, [
      {label: "Monthly rent, latest", s: R.rent_latest, fmt: money, n: R.rent_latest.n},
      {label: "12-month rent change", s: R.chg12, fmt: v => sgn(v), n: R.chg12.n},
      {label: "Rent yield (rent ÷ value)", s: R.yield, fmt: v => v.toFixed(1) + "%", n: R.yield.n}]),
    links: [["zori", "Rent"]]});
  const L = E.realtor, rd = s => String(s).slice(0,4) + "-" + String(s).slice(4);
  card(grid, {eyebrow: "Realtor.com inventory, zip, monthly " + rd(L.first) + " to " + rd(L.last), title: "Listings",
    kp: [[big(L.rows), "rows"], [L.zips.toLocaleString(), "zips"], [money(L.median_listing_price.median), "median listing price"], [L.median_days_on_market.median + " days", "median time on market"]],
    chart: b => spreads(b, [
      {label: "Listing price", s: L.median_listing_price, fmt: money, n: L.median_listing_price.n},
      {label: "Active listings per zip", s: L.active_listing_count, fmt: v => Math.round(v).toLocaleString(), n: L.active_listing_count.n},
      {label: "Days on market", s: L.median_days_on_market, fmt: v => Math.round(v) + "", n: L.median_days_on_market.n},
      {label: "Share with a price cut", s: L.price_reduced_share, fmt: share, n: L.price_reduced_share.n}]),
    links: [["lprice", "Listing price"], ["dom", "Days on market"], ["cut", "Price cuts"]]});
  const F = E.fred;
  card(grid, {eyebrow: "FRED, Federal Reserve Bank of St. Louis, national, monthly 2000–2026", title: "The national economy",
    kp: [[F.MORTGAGE30US.latest.toFixed(2) + "%", "30-year mortgage rate, " + F.MORTGAGE30US.latest_date], [F.UNRATE.latest.toFixed(1) + "%", "unemployment, " + F.UNRATE.latest_date], [F.CPI_YOY.latest.toFixed(1) + "%", "inflation, " + F.CPI_YOY.latest_date]],
    chart: b => spreads(b, Object.values(F).map(v => ({label: v.label.replace(/ \(.*\)$/, ""), s: v, fmt: x => v.label.includes("(k") ? Math.round(x).toLocaleString() + "k" : x.toFixed(1) + "%", latest: v.latest, latestLabel: "latest, " + v.latest_date, n: v.n}))),
    links: [["zhvi", "Economy panel"]]});
  const B = E.permits;
  card(grid, {eyebrow: "Census building permits and population estimates, county, yearly " + B.years, title: "Building permits and population",
    kp: [[B.counties.toLocaleString(), "counties"], [big(B.units_2024), "homes permitted in 2024"], [share(B.pop_share_shrinking), "counties shrinking 2020–25"]],
    chart: b => { groupBars(b, [{label: "Single-family homes permitted (U.S.)", fmt: big, vals: [B.u1_peak[1], B.u1_2009, B.u1_2024]}],
      [{name: B.u1_peak[0] + " peak", color: "--ink2"}, {name: "2009", color: "--ink3"}, {name: "2024", color: "--s1"}]);
      const d = el("div"); b.appendChild(d); spreads(d, [
        {label: "Permits per 1,000 people, 2024", s: B.per1k_2024, fmt: v => v.toFixed(1), n: B.per1k_2024.n},
        {label: "Population growth 2020–25", s: B.pop_growth_20_25, fmt: v => sgn(v), n: B.pop_growth_20_25.n}]); },
    links: [["permits", "Permits"], ["pop", "Population"]]});
  const A = E.acs;
  card(grid, {eyebrow: "Census American Community Survey, 5-year, county " + A.vintages.split(", ")[0].replace(" (county)", "") + ", zip " + A.vintages.split(", ")[1].replace(" (zip)", ""), title: "Income, housing and households",
    kp: [[A.zctas.toLocaleString(), "zip areas"], [money(A.income.median), "median household income"], [A.value_to_income.median.toFixed(1) + "x", "home value to income"], [share(A.missing_income), "zip areas missing income"]],
    chart: b => spreads(b, [
      {label: "Household income", s: A.income, fmt: money, n: A.income.n},
      {label: "Home value to income", s: A.value_to_income, fmt: v => v.toFixed(1) + "x", n: A.value_to_income.n},
      {label: "Rent to income", s: A.rent_to_income, fmt: v => v.toFixed(0) + "%", n: A.rent_to_income.n},
      {label: "Owner-occupied", s: A.owner_share, fmt: v => v.toFixed(0) + "%", n: A.owner_share.n},
      {label: "Vacant", s: A.vacancy, fmt: v => v.toFixed(0) + "%", n: A.vacancy.n},
      {label: "College degree", s: A.college, fmt: v => v.toFixed(0) + "%", n: A.college.n},
      {label: "Median year built", s: A.year_built, fmt: v => Math.round(v) + "", n: A.year_built.n}]),
    links: [["income", "Income"]]});
  const SE = E.seda;
  card(grid, {eyebrow: "Stanford Education Data Archive (SEDA), county, yearly " + SE.years, title: "School test scores",
    kp: [[SE.counties.toLocaleString(), "counties"], [big(SE.rows), "rows"], [SE.corr_logvalue_2019.toFixed(2), "correlation with home value"], [share(SE.share_within_half_sd), "counties within 0.5 SD of the average"]],
    chart: b => spreads(b, [{label: "Score vs U.S. average, 2019", s: SE.score_2019, fmt: v => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(2), n: SE.score_2019.n}]),
    links: [["school", "School scores"]]});
  const fb = [...grid.querySelectorAll(".maplinks button")].find(b => b.textContent.startsWith("Economy"));
  if (fb) fb.onclick = async () => { await openOnMap("zhvi"); const n = document.getElementById("natCard"); if (n) n.scrollIntoView({behavior: "smooth"}); };
}
function legend2(box, items){
  box.appendChild(el("div", {class:"legend"}, items.map(([n, c, k]) => `<span>${k === "band" ? `<span class="sw" style="background:var(${c});opacity:.35;width:22px;height:8px;border-radius:4px"></span>`
    : k === "tick" ? `<span class="sw" style="background:var(${c});width:3px;height:14px"></span>` : k === "box" ? `<span class="sw" style="width:8px;height:12px;border-radius:2px;background:var(${c})"></span>` : k === "dot" ? `<span class="sw" style="width:9px;height:9px;border-radius:50%;border:1.5px solid var(${c});background:var(--panel)"></span>` : `<span class="sw" style="width:0;height:0;border-left:6px solid transparent;border-right:6px solid transparent;border-bottom:10px solid var(${c});border-radius:0;background:none"></span>`} ${esc(n)}</span>`).join("")));
}

const tiles = (id, list) => { document.getElementById(id).innerHTML = list.map(([v, k]) => `<div class="tile"><div class="v">${v}</div><div class="k">${esc(k)}</div></div>`).join(""); };
function seg(id, opts, cur, on){
  const s = document.getElementById(id); s.innerHTML = "";
  opts.forEach(([k, n, dis]) => { const b = el("button", {type: "button", "aria-pressed": k === cur}, esc(n)); if (dis) { b.disabled = true; b.title = dis; } b.onclick = () => on(k); s.appendChild(b); });
}
const PS = {idx: "published", win: "2022-2025", everyWin: "22", cmap: "all", level: "zip", type: "all"};
const LAD = [["Training average", "Flat guess: the long-run average"], ["Momentum", "Momentum: last year again"], ["ARIMA, one per zip", "ARIMA, one per zip"],
  ["Seasonal ARIMA, one per zip", "Seasonal ARIMA, one per zip", true], ["LightGBM alone", "LightGBM, every column"], ["National trend only", "National trend only"],
  ["Main model", "Main model: national + local"], ["Main model, 61 columns", "Main model, 61 columns"], ["No split: ridge + LightGBM", "No split: ridge + LightGBM"],
  ["Averaged national + main model", "Averaged national + main model"]];
let STRONG = /^(Main model|Flat guess)/;
const LEVELS_P = [["zip", "Zip"], ["metro", "Metro"], ["county", "County"], ["city", "City"]];
const TYPES_P = [["all", "All homes"], ["sfr", "Single-family"], ["condo", "Condos"], ["rent", "Rent"]];
const TWORD = {all: "all homes", sfr: "single-family", condo: "condos", rent: "rent"};
const LWORD = {zip: "every zip", metro: "metro", county: "county", city: "city"};
const dsName = (lv, tp, idx) => lv === "zip" && idx === "unsmoothed" ? "every zip, unsmoothed index, all homes" : `${LWORD[lv]}, ${TWORD[tp]}`;
const pickName = () => dsName(PS.level, PS.type, PS.idx);
const verdictCol = v => /^Better/.test(v) ? "--s3" : /^Worse/.test(v) ? "--s8" : "--ink3";

function ladderFor(lv, tp, idx, win){
  const A = P().ladderAll || {}, key = (lv === "zip" ? (idx === "unsmoothed" ? "zip_all_raw" : "zip_all") : lv === "city" ? "city_all" : lv) + "|" + tp;
  let v = A[key];
  if (v && (v.published || v.unsmoothed)) v = v[idx] || v.published;
  if (v && v[win]) return v[win];
  if (lv === "zip" && tp === "all") return P().ladder[idx][win];
  return null;
}
function drawEvo(){
  const box = document.getElementById("evo"); box.innerHTML = "";
  P().evo.forEach(part => {
    const c = el("div", {class: "card evopart"});
    c.innerHTML = `<div class="eyebrow">${esc(part.title)}</div><div class="evosteps">${part.steps.map(s => {
      const [n, name] = s.step.split(/\.\s+/);
      return `<div class="evostep"><div class="evonum">${esc(n)}</div><div class="evobody"><div class="evoname">${esc(name || s.step)}</div>`
        + `<div class="evochange">${esc(s.change)}</div><div class="evoresult">${esc(s.result)}</div></div>`
        + `<div class="evoverdict" style="color:var(${verdictCol(s.verdict)});border-color:var(${verdictCol(s.verdict)})">${esc(s.verdict)}</div></div>`; }).join("")}</div>`;
    if (part.foot) c.appendChild(el("p", {class: "note", style: "margin-top:8px"}, esc(part.foot)));
    box.appendChild(c);
  });
}
function pickers(){
  const raw = PS.level === "zip" && PS.type === "all";
  if (!raw) PS.idx = "published";
  seg("mLevel", LEVELS_P, PS.level, k => { PS.level = k; drawPicked(); });
  seg("mType", TYPES_P, PS.type, k => { PS.type = k; drawPicked(); });
  seg("ladIdx", [["published", "Published"], ["unsmoothed", "Unsmoothed", raw ? "" : "Zillow's unsmoothed index is used for zip, all homes"]], PS.idx, k => { PS.idx = k; drawPicked(); });
  seg("ladWin", [["2022-2025", "2022–2025"], ["2014-2025", "2014–2025"]], PS.win, k => { PS.win = k; drawPicked(); });
}
function drawLadder(){
  const M = P(), name = pickName(), e = M.every22.find(r => r.dataset === name), f = M.future.find(r => r.dataset === name.replace("unsmoothed index", "unsmoothed"));
  const Lw = ladderFor(PS.level, PS.type, PS.idx, PS.win), w = PS.win.replace("-", "–"), is22 = PS.win === "2022-2025";
  const box = document.getElementById("ladChart");
  document.getElementById("ladTitle").textContent = `${cap(name.replace("every zip", "zip").replace(", unsmoothed index", ""))}${PS.idx === "unsmoothed" ? ", unsmoothed index" : ""}: typical miss, total, national and local part`;
  const ser = [{key: "total", name: "Total miss", color: "--ink"}, {key: "national", name: "National part", color: "--s2", ring: true}, {key: "local", name: "Local part", color: "--s1", ring: true}];
  if (Lw) {
    const rows = LAD.filter(([k, , raw]) => Lw.rmse[k] != null && (!raw || PS.idx === "unsmoothed"));
    document.getElementById("ladEyebrow").textContent = `${PS.idx === "published" ? "Published index" : "Unsmoothed index (not seasonally adjusted)"}, ${w}, ${Lw.rows.toLocaleString()} area-months, ${Lw.zips.toLocaleString()} ${PS.level === "zip" ? "zips" : "areas"}, the same rows for every model`;
    legend("ladLegend", [["Total miss", "--ink"], ["National part", "--s2", true], ["Local part (ranking areas)", "--s1", true]]);
    dotRows(box, rows.map(([k, n]) => ({name: PS.level === "zip" ? n : n.replace("one per zip", "one per area"), strong: STRONG.test(n), vals: {total: Lw.rmse[k], national: Lw.national[k], local: Lw.local[k]}})), ser,
      {domain: [0, Math.ceil(d3.max(rows, ([k]) => Math.max(Lw.rmse[k], Lw.national[k] || 0, Lw.local[k] || 0)))], lw: 230,
       mark: r => r.vals.total.toFixed(2), markHead: "total", refLine: Lw.rmse["Training average"] != null ? {v: Lw.rmse["Training average"], label: "flat guess"} : null});
    const avg = Lw.rmse["Training average"], main = Lw.rmse["Main model"];
    const lo = rows.filter(([k]) => k !== "Training average").reduce((b, r) => Lw.rmse[r[0]] < Lw.rmse[b[0]] ? r : b);
    tiles("ladTiles", [[f2(main), `main model, ${w}`], [avg != null ? f2(avg) : "—", "flat guess (long-run average)"],
      [f2(Lw.rmse[lo[0]]), "lowest: " + lo[1].toLowerCase()], [f2(Lw.local["Main model"]) + " / " + f2(Lw.local["Training average"]), "local part: main model / flat guess"]]);
    document.getElementById("ladNote").textContent = avg != null && avg <= main
      ? `The flat guess (${f2(avg)}) beats the main model (${f2(main)}) here: ${w} ended near the long-run average. The models still rank areas better (local part).`
      : `The main model misses by ${f2(main)} points, against ${f2(avg)} for a flat guess. Momentum and LightGBM alone carry the last trend forward and miss most.`;
  } else {
    legend("ladLegend", [["Total miss", "--ink"]]);
    const mv = e ? (is22 ? e.main : e.main14) : null;
    document.getElementById("ladEyebrow").textContent = `${w}, the full model ladder for this dataset is still being scored; the main model is shown`;
    dotRows(box, [{name: "Main model (national + local ensemble)", strong: true, vals: {total: mv}}], ser.slice(0, 1), {domain: [0, 8], lw: 230, mark: r => r.vals.total != null ? r.vals.total.toFixed(2) : "", markHead: "total"});
    tiles("ladTiles", [[f2(mv), `main model, ${w}`], [f ? sgn(f.main) : "—", "forecast, Oct 2026 to Oct 2027"]]);
    document.getElementById("ladNote").textContent = "";
  }
}
function drawHomeTypes(){
  const M = P(), lv = PS.level, grid = document.getElementById("htGrid");
  document.getElementById("htHead").textContent = `Single-family, condos and rent: ${LEVELS_P.find(l => l[0] === lv)[1].toLowerCase()} level`;
  grid.innerHTML = "";
  ["sfr", "condo", "rent"].forEach(tp => {
    const n = dsName(lv, tp, "published"), e = M.every22.find(r => r.dataset === n), f = M.future.find(r => r.dataset === n);
    if (!e) return;
    const c = el("div", {class: "card panelstack" + (PS.type === tp ? " picked" : "")});
    let K = kpis([[f2(e.main), "main model, 2022–25"], [f2(e.main14), "main model, 2014–25"], [f ? sgn(f.main) : "—", "forecast, Oct 2026 to Oct 2027"], [f && f.fall != null ? f.fall + "%" : "—", "of areas forecast to fall"]]);
    c.innerHTML = `<div><div class="eyebrow">${esc(cap(n.replace("every zip", "zip")))}</div><h3>${esc(TYPES_P.find(t => t[0] === tp)[1])}</h3></div>` + K;
    c.onclick = () => { PS.type = tp; drawPicked(); };
    grid.appendChild(c);
  });
}
function drawEvery(){
  const M = P(), w = PS.everyWin, name = pickName();
  seg("everyWin", [["22", "2022–2025"], ["14", "2014–2025"]], w, k => { PS.everyWin = k; drawEvery(); });
  document.getElementById("everyEyebrow").textContent = w === "22" ? "Every dataset, scored once on 2022–2025"
    : "Every dataset, 2014–2025 (rent 2019–2025, metros and counties from 2010)";
  legend("everyLegend", [["Main model", "--s1"]]);
  dotRows(document.getElementById("everyChart"), M.every22.map(r => ({name: nice(r.dataset), strong: r.dataset === name, vals: {main: w === "22" ? r.main : r.main14}})),
    [{key: "main", name: "Main model", color: "--s1"}], {domain: [2, 7], lw: 200, mark: r => r.vals.main != null ? r.vals.main.toFixed(2) : "", markHead: "miss"});
}
function appendLegend(id, series){
  document.getElementById(id).appendChild(el("div", {class:"legend", style:"margin-top:6px"}, series.map(s => `<span><span class="sw" style="background:var(${s.color});width:10px;height:10px;border-radius:50%"></span> ${esc(s.name)}</span>`).join("")));
}
function drawPicked(){ pickers(); drawLadder(); drawHomeTypes(); drawEvery();
}
function presModels(){ drawEvo(); drawPicked(); }

const pc = x => (Math.exp(x) - 1) * 100;
function drawPath(){
  const T = P().path.tested, A = P().path.ahead, box = document.getElementById("pathChart");
  const dt = s => new Date(+s.slice(0, 4), +s.slice(5, 7) - 1, 15);
  const H = 360, [svg, W] = svgIn(box, H), m = {l: 44, r: 16, t: 10, b: 26};
  const K = ["actual", "main"];
  const all = T.flatMap(r => K.map(k => r[k])).concat(A.flatMap(r => [r.q25, r.q75, r.main])).map(pc);
  const x = d3.scaleTime().domain([dt(T[0].m), dt(A[A.length - 1].m)]).range([m.l, W - m.r]);
  const y = d3.scaleLinear().domain([Math.min(0, d3.min(all)), d3.max(all)]).nice().range([H - m.b, m.t]);
  svg.append("rect").attr("x", x(dt(A[0].m)) - 4).attr("y", m.t).attr("width", W - m.r - x(dt(A[0].m)) + 4).attr("height", H - m.t - m.b).attr("fill", css("--accent-soft")).attr("opacity", .55);
  svg.append("text").attr("class", "stage").attr("x", x(dt(A[0].m)) + 4).attr("y", m.t + 12).text("ahead");
  svg.append("g").attr("class", "grid").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(6).tickSize(-(W - m.l - m.r)).tickFormat(""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(y).ticks(6).tickFormat(v => v + "%").tickSize(3));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - m.b})`).call(d3.axisBottom(x).ticks(W > 600 ? 13 : 6).tickSize(3));
  svg.append("line").attr("class", "ref").attr("x1", m.l).attr("x2", W - m.r).attr("y1", y(0)).attr("y2", y(0)).style("stroke-dasharray", "none");
  const line = k => d3.line().x(r => x(dt(r.m))).y(r => y(pc(r[k])));
  svg.append("path").datum(A).attr("fill", css("--accent")).attr("opacity", .18).attr("d", d3.area().x(r => x(dt(r.m))).y0(r => y(pc(r.q25))).y1(r => y(pc(r.q75))));
  svg.append("path").datum(T).attr("fill", "none").attr("stroke", css("--s1")).attr("stroke-width", 1.6).attr("stroke-dasharray", "4 3").attr("d", line("main"));
  svg.append("path").datum(A).attr("fill", "none").attr("stroke", css("--s1")).attr("stroke-width", 1.6).attr("stroke-dasharray", "4 3").attr("d", line("main"));
  svg.append("path").datum(T).attr("fill", "none").attr("stroke", css("--ink")).attr("stroke-width", 2.4).attr("d", line("actual"));
  const last = A[A.length - 1];
  let endK = "main", endC = "--s1", LG = [["What happened", "--ink"], ["Main model", "--s1"], ["Middle half of zips, ahead", "--accent-soft"]], bestRow = () => "";
  svg.append("circle").attr("cx", x(dt(last.m))).attr("cy", y(pc(last[endK]))).attr("r", 5).attr("fill", css(endC));
  legend("pathLegend", LG);
  const rows = T.map(r => ({...r, kind: "t"})).concat(A.map(r => ({...r, kind: "a"})));
  const cross = svg.append("line").attr("y1", m.t).attr("y2", H - m.b).attr("stroke", css("--ink3")).attr("opacity", 0);
  svg.append("rect").attr("x", m.l).attr("y", m.t).attr("width", W - m.l - m.r).attr("height", H - m.t - m.b).attr("fill", "transparent")
    .on("mousemove", ev => { const [mx] = d3.pointer(ev), d = x.invert(mx); const r = rows.reduce((b, q) => Math.abs(dt(q.m) - d) < Math.abs(dt(b.m) - d) ? q : b);
      cross.attr("x1", x(dt(r.m))).attr("x2", x(dt(r.m))).attr("opacity", .6);
      const lab = dt(r.m).toLocaleString("en-US", {month: "short", year: "numeric"});
      tip(ev, `<b>12 months to ${lab}</b>` + (r.kind === "t" ? `<div class="r"><span>what happened</span><span>${sgn(pc(r.actual))}</span></div>` : `<div class="r"><span>forecast made</span><span>${dt(r.made).toLocaleString("en-US", {month: "short", year: "numeric"})}</span></div>`)
        + bestRow(r) + `<div class="r"><span>main model</span><span>${sgn(pc(r.main))}</span></div>`
        + (r.kind === "a" ? `<div class="r"><span>middle half of zips</span><span>${sgn(pc(r.q25))} to ${sgn(pc(r.q75))}</span></div><div class="r"><span>zips forecast to fall</span><span>${share(r.fall)}</span></div>` : "")); })
    .on("mouseleave", ev => { cross.attr("opacity", 0); tip(ev, null); });
}
function drawCountyMap(){
  const C = P().county, s = PS.cmap, V = C[s].v, names = P().countyNames, box = document.getElementById("cmapBox"), svg = d3.select("#cmapSvg");
  const SN = {all: "All homes", sfr: "Single-family", condo: "Condos", rent: "Rent"};
  seg("cmapSeg", Object.entries(SN), s, k => { PS.cmap = k; drawCountyMap(); });
  const vals = Object.values(V).map(pc);
  let who = "Main model";
  document.getElementById("cmapEyebrow").textContent = `${who}, ${SN[s].toLowerCase()}, ${vals.length.toLocaleString()} counties, ${Math.round(100 * vals.filter(v => v < 0).length / vals.length)}% forecast to fall`;
  const W = box.clientWidth || 900, H = Math.round(W / 1.6);
  svg.attr("viewBox", `0 0 ${W} ${H}`).attr("height", H); svg.selectAll("*").remove();
  const us = D.geo, proj = d3.geoAlbersUsa().fitExtent([[8, 8], [W - 8, H - 8]], topojson.feature(us, us.objects.nation)), path = d3.geoPath(proj);
  const breaks = [-4, -2, -1, 0, 1, 2, 4, 6];
  const cols = d3.quantize(d3.interpolateRgbBasis([css("--neg"), d3.interpolateRgb(css("--neg"), css("--mid"))(0.55), css("--mid"), d3.interpolateRgb(css("--pos"), css("--mid"))(0.55), css("--pos")]), breaks.length + 1);
  const sc = d3.scaleThreshold().domain(breaks).range(cols);
  svg.append("g").selectAll("path").data(topojson.feature(us, us.objects.counties).features).join("path").attr("d", path)
    .attr("fill", f => V[f.id] == null ? css("--nodata") : sc(pc(V[f.id]))).attr("stroke", css("--border")).attr("stroke-width", .25)
    .on("mousemove", (ev, f) => tip(ev, `<b>${esc(names[f.id] || f.properties.name || "")}</b><div class="r"><span>forecast, Oct 26 to Oct 27</span><span>${V[f.id] == null ? "no forecast" : sgn(pc(V[f.id]))}</span></div>`))
    .on("mouseleave", ev => tip(ev, null));
  svg.append("path").datum(topojson.mesh(us, us.objects.states, (a, b) => a !== b)).attr("fill", "none").attr("stroke", css("--stateline")).attr("stroke-width", .7).attr("d", path);
  const lab = (k) => k === 0 ? `below ${breaks[0]}%` : k === breaks.length ? `${breaks[k - 1]}% or more` : `${breaks[k - 1]}% to ${breaks[k]}%`;
  document.getElementById("cmapLegend").innerHTML = cols.map((c, k) => `<span><span class="sw" style="background:${c};width:14px;height:10px;border-radius:2px"></span> ${lab(k)}</span>`).join("") + `<span><span class="sw" style="background:var(--nodata);width:14px;height:10px;border-radius:2px"></span> no forecast</span>`;
}
function presForecast(){
  const F = P().future, z = F.find(r => r.dataset === "every zip, all homes"), zr = F.find(r => r.dataset === "every zip, rent"), zc = F.find(r => r.dataset === "every zip, condos");
  tiles("fcTiles", [[sgn(z.main), "home values, average zip"], [z.fall + "%", "of zips forecast to fall"], [sgn(zc.main), "condos, average zip"], [sgn(zr.main), "rents, average zip"], [sgn(z.sofar), "2026 so far (to Oct)"]]);
  document.getElementById("fcLede").textContent = "The main model's 12-month forecasts from the latest data (October 2026), so they cover November 2026 to October 2027.";
  drawPath(); drawCountyMap();
  legend("futLegend", [["Main model", "--s1"]]);
  dotRows(document.getElementById("futChart"), F.filter(r => !/unsmoothed/.test(r.dataset)).map(r => ({name: nice(r.dataset), vals: {main: r.main},
    extra: `<div class="r"><span>areas</span><span>${r.areas.toLocaleString()}</span></div>`})),
    [{key: "main", name: "Main model", color: "--s1"}], {fmt: v => sgn(v), domain: [-3, 5], lw: 200, mark: r => { const e = F.find(x => nice(x.dataset) === r.name); return e && e.fall != null ? e.fall + "%" : ""; }, markHead: "areas falling"});
}

window.presData = presData; window.presModels = presModels; window.presForecast = presForecast;
window.presH = {svgIn, hov, tip, legend, money, css: n => css(n)};
})();
