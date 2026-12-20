(function(){
let E = null, loading = null;
const ES = {ds: "zillow", view: "changes", level: "zip", type: "all"};
const LV = {zip: "Zip", county: "County", metro: "Metro", us: "United States", all: "All"};
const TY = {all: "All homes", sfr: "Single-family", condo: "Condos", rent: "Rent", raw: "All homes, unsmoothed"};
const COLS = ["--s1", "--s2", "--s3", "--s4", "--s5"];
const H = () => window.presH;

function seg(id, opts, cur, on){
  const s = document.getElementById(id); s.innerHTML = "";
  opts.forEach(([k, n, dis]) => { const b = el("button", {type: "button", "aria-pressed": k === cur}, esc(n)); if (dis) b.disabled = true; b.onclick = () => on(k); s.appendChild(b); });
}
const fmtv = (v, fmt) => v == null ? "—" : fmt === "money" ? H().money(v) : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString() : (+v.toPrecision(3)).toString();
const toT = t => typeof t === "number" ? t : new Date(+t.slice(0, 4), +t.slice(5, 7) - 1, 15);
const tLabel = t => typeof t === "number" ? String(t) : t;

async function edaLoad(){
  if (E) return E;
  loading ||= fetch("pres_data/eda.json").then(r => r.json()).then(j => (E = j));
  return loading;
}

function view(){ return E.v[`${ES.ds}|${ES.view}|${ES.level}|${ES.type}`]; }
function menuView(){ return E.menu.find(d => d.key === ES.ds).views.find(v => v.key === ES.view); }

function controls(){
  const dsSel = document.getElementById("edaDs"), vSel = document.getElementById("edaView");
  dsSel.innerHTML = E.menu.filter(d => d.views.length).map(d => `<option value="${d.key}">${esc(d.name)}</option>`).join("");
  dsSel.value = ES.ds;
  const ds = E.menu.find(d => d.key === ES.ds);
  if (!ds.views.some(v => v.key === ES.view)) ES.view = ds.views[0].key;
  vSel.innerHTML = ds.views.map(v => `<option value="${v.key}">${esc(v.name)}</option>`).join("");
  vSel.value = ES.view;
  const mv = menuView();
  if (!mv.levels.includes(ES.level)) ES.level = mv.levels[0];
  const types = mv.types.filter(t => E.v[`${ES.ds}|${ES.view}|${ES.level}|${t}`]);
  if (!types.includes(ES.type)) ES.type = types[0];
  const allLv = ["zip", "county", "metro"].filter(l => mv.levels.includes(l));
  document.getElementById("edaLevelCtl").style.display = allLv.length ? "" : "none";
  seg("edaLevel", allLv.map(l => [l, LV[l]]), ES.level, k => { ES.level = k; draw(); });
  const showT = mv.types.length > 1;
  document.getElementById("edaTypeCtl").style.display = showT ? "" : "none";
  seg("edaType", mv.types.map(t => [t, TY[t], !E.v[`${ES.ds}|${ES.view}|${ES.level}|${t}`]]), ES.type, k => { ES.type = k; draw(); });
  dsSel.onchange = () => { ES.ds = dsSel.value; ES.view = E.menu.find(d => d.key === ES.ds).views[0].key; draw(); };
  vSel.onchange = () => { ES.view = vSel.value; draw(); };
}

function draw(){
  if (!E) return;
  controls();
  const v = view(), box = document.getElementById("edaChart");
  document.getElementById("edaTitle").textContent = v ? v.title : "";
  document.getElementById("edaEyebrow").textContent = `${E.menu.find(d => d.key === ES.ds).name}, ${LV[ES.level] || ""}${ES.type !== "all" ? ", " + TY[ES.type] : ""}`;
  document.getElementById("edaNote").textContent = v ? v.note : "";
  document.getElementById("edaLegend").innerHTML = "";
  const st = v && v.stats;
  document.getElementById("edaStats").innerHTML = st ? [["10th percentile", st.p10], ["median", st.p50], ["90th percentile", st.p90]]
    .map(([k, x]) => `<div class="tile"><div class="v">${fmtv(x, v.fmt)}</div><div class="k">${esc(k)}${st.unit ? ", " + esc(st.unit) : ""}</div></div>`).join("")
    + `<div class="tile"><div class="v">${st.n.toLocaleString()}</div><div class="k">values behind these numbers</div></div>` : "";
  if (!v) { box.innerHTML = ""; return; }
  ({hist, band: lines, lines, hbar, heat, density, groupbars, ranges})[v.kind](box, v);
}

function frame(box, v, h, {xs, ys, lw=52, lb=28}){
  const [svg, W] = H().svgIn(box, h);
  const m = {l: lw, r: 16, t: 6, b: lb};
  xs.range([m.l, W - m.r]); ys.range([h - m.b, m.t]);
  svg.append("g").attr("class", "grid").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(ys).ticks(5).tickSize(-(W - m.l - m.r)).tickFormat(""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${h - m.b})`).call(d3.axisBottom(xs).ticks(Math.max(3, Math.floor(W / 90))).tickSize(3)
    .tickFormat(v.xfmt || (xs.domain()[0] instanceof Date ? d3.timeFormat("%Y") : (d => String(d)))));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(ys).ticks(5).tickSize(3).tickFormat(v.fmt === "money" ? (d => H().money(d)) : d3.format("~s")));
  if (v.zero && ys.domain()[0] < 0 && ys.domain()[1] > 0) svg.append("line").attr("class", "ref").style("stroke-dasharray", "none").attr("x1", m.l).attr("x2", W - m.r).attr("y1", ys(0)).attr("y2", ys(0));
  if (v.y) svg.append("text").attr("class", "stage").attr("x", m.l).attr("y", -2).text(v.y);
  return {svg, W, m};
}

function lines(box, v){
  const S = v.data.series, t = v.data.t.map(toT), isDate = t[0] instanceof Date;
  const vals = S.flatMap(s => (s.q10 ? [...s.q10, ...s.q90] : s.v)).filter(x => x != null);
  const xs = (isDate ? d3.scaleTime() : d3.scaleLinear()).domain(d3.extent(t));
  const ys = d3.scaleLinear().domain(d3.extent(vals)).nice();
  const {svg, W, m} = frame(box, v, 300, {xs, ys, lw: v.fmt === "money" ? 60 : 52});
  S.forEach((s, k) => {
    const c = H().css(COLS[k % COLS.length]), y = s.q50 || s.v;
    if (s.q10) svg.append("path").attr("fill", c).attr("fill-opacity", 0.16)
      .attr("d", d3.area().defined((_, i) => s.q10[i] != null && s.q90[i] != null).x((_, i) => xs(t[i])).y0((_, i) => ys(s.q10[i])).y1((_, i) => ys(s.q90[i]))(t));
    svg.append("path").attr("fill", "none").attr("stroke", c).attr("stroke-width", 2)
      .attr("d", d3.line().defined((_, i) => y[i] != null).x((_, i) => xs(t[i])).y((_, i) => ys(y[i]))(t));
  });
  H().legend("edaLegend", S.map((s, k) => [s.name, COLS[k % COLS.length]]));
  const cross = svg.append("line").attr("class", "ref").attr("y1", m.t).attr("y2", 300 - m.b).style("opacity", 0);
  svg.append("rect").attr("x", m.l).attr("y", m.t).attr("width", W - m.l - m.r).attr("height", 300 - m.t - m.b).attr("fill", "transparent")
    .on("mousemove", ev => {
      const [px] = d3.pointer(ev), x0 = xs.invert(px), i = d3.minIndex(t, d => Math.abs(d - x0));
      cross.attr("x1", xs(t[i])).attr("x2", xs(t[i])).style("opacity", 1);
      H().tip(ev, `<b>${esc(tLabel(v.data.t[i]))}</b>` + S.map(s => s.q10
        ? `<div class="r"><span>${esc(s.name.split(" (")[0])}</span><span>${fmtv(s.q50[i], v.fmt)}</span></div><div class="r"><span>10th to 90th</span><span>${fmtv(s.q10[i], v.fmt)} to ${fmtv(s.q90[i], v.fmt)}</span></div>`
        : `<div class="r"><span>${esc(s.name)}</span><span>${fmtv(s.v[i], v.fmt)}</span></div>`).join(""));
    })
    .on("mouseleave", ev => { cross.style("opacity", 0); H().tip(ev, null); });
}

function hist(box, v){
  const d = v.data, e = d.edges, n = d.counts.length, lg = d.log10;
  const xs = d3.scaleLinear().domain([e[0], e[n]]), ys = d3.scaleLinear().domain([0, d3.max(d.counts)]).nice();
  const vv = {...v, fmt: null, xfmt: lg ? (t => H().money(Math.pow(10, t))) : (v.fmt === "money" ? (t => H().money(t)) : null)};
  const {svg, m} = frame(box, vv, 280, {xs, ys});
  d.counts.forEach((c, i) => {
    const b = svg.append("rect").attr("x", xs(e[i]) + 0.5).attr("width", Math.max(1, xs(e[i + 1]) - xs(e[i]) - 1)).attr("y", ys(c)).attr("height", ys(0) - ys(c))
      .attr("rx", 1.5).attr("fill", H().css("--s1"));
    const lo = lg ? H().money(Math.pow(10, e[i])) : fmtv(e[i], v.fmt), hi = lg ? H().money(Math.pow(10, e[i + 1])) : fmtv(e[i + 1], v.fmt);
    H().hov(b, `<b>${lo} to ${hi}</b><div class="r"><span>${esc(v.y || "count")}</span><span>${c.toLocaleString()}</span></div>`);
  });
  const st = v.stats;
  if (st) [["10th", st.p10], ["median", st.p50], ["90th", st.p90]].forEach(([k, x]) => {
    const px = xs(lg ? Math.log10(x) : x);
    if (px < m.l || px > xs.range()[1]) return;
    svg.append("line").attr("class", "ref").attr("x1", px).attr("x2", px).attr("y1", m.t).attr("y2", ys(0)).style("stroke", H().css(k === "median" ? "--ink" : "--ink3"));
    svg.append("text").attr("class", "lbl").attr("x", px + 3).attr("y", m.t + 10).style("font-size", "11px").text(k);
  });
}

function hbar(box, v){
  const L = v.data.labels, vals = v.data.v, rh = 20, h = L.length * rh + 30;
  const [svg, W] = H().svgIn(box, h);
  const m = {l: Math.min(230, W * 0.45), r: 50, t: 4, b: 24};
  const lim = Math.max(0.05, d3.max(vals, Math.abs));
  const x = d3.scaleLinear().domain([-lim, lim]).nice().range([m.l, W - m.r]);
  svg.append("g").attr("class", "grid").attr("transform", `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(6).tickSize(-(h - m.t - m.b)).tickFormat(""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(6).tickSize(3));
  svg.append("line").attr("class", "ref").style("stroke-dasharray", "none").attr("x1", x(0)).attr("x2", x(0)).attr("y1", m.t).attr("y2", h - m.b);
  L.forEach((l, i) => {
    const y = m.t + i * rh, c = vals[i] >= 0 ? "--s1" : "--s2";
    svg.append("text").attr("class", "lbl").attr("x", m.l - 8).attr("y", y + rh / 2 + 4).attr("text-anchor", "end").style("font-size", "11.5px").text(l);
    const b = svg.append("rect").attr("x", Math.min(x(0), x(vals[i]))).attr("y", y + 3).attr("width", Math.abs(x(vals[i]) - x(0))).attr("height", rh - 6).attr("rx", 3).attr("fill", H().css(c));
    H().hov(b, `<b>${esc(l)}</b><div class="r"><span>correlation with the target</span><span>${vals[i].toFixed(3)}</span></div>`);
    svg.append("text").attr("class", "val").attr("x", vals[i] >= 0 ? x(vals[i]) + 4 : x(vals[i]) - 4).attr("text-anchor", vals[i] >= 0 ? "start" : "end").attr("y", y + rh / 2 + 4).text(vals[i].toFixed(2));
  });
  H().legend("edaLegend", [["rises with the target", "--s1"], ["falls as the target rises", "--s2"]]);
}

function heat(box, v){
  const R = v.data.rows, C = v.data.cols, rh = 22, h = R.length * rh + 34;
  const [svg, W] = H().svgIn(box, h);
  const m = {l: 150, r: 10, t: 4, b: 26}, cw = (W - m.l - m.r) / C.length;
  const col = d3.scaleSequential(d3.interpolateRgb(H().css("--line"), H().css("--s1"))).domain([0, 1]);
  R.forEach((r, i) => {
    svg.append("text").attr("class", "lbl").attr("x", m.l - 8).attr("y", m.t + i * rh + rh / 2 + 4).attr("text-anchor", "end").style("font-size", "11.5px").text(r);
    C.forEach((c, j) => {
      const x = v.data.v[i][j];
      const b = svg.append("rect").attr("x", m.l + j * cw + 0.5).attr("y", m.t + i * rh + 1).attr("width", Math.max(1, cw - 1)).attr("height", rh - 2).attr("rx", 2)
        .attr("fill", x == null ? H().css("--panel") : col(x));
      H().hov(b, `<b>${esc(r)}, ${c}</b><div class="r"><span>missing</span><span>${x == null ? "—" : Math.round(100 * x) + "%"}</span></div>`);
    });
  });
  C.forEach((c, j) => { if (j % Math.ceil(C.length / Math.max(4, Math.floor((W - m.l) / 46))) === 0)
    svg.append("text").attr("class", "lbl").attr("x", m.l + j * cw + cw / 2).attr("y", h - 8).attr("text-anchor", "middle").style("font-size", "11px").text(c); });
  document.getElementById("edaLegend").innerHTML = `<span><span class="sw" style="width:60px;height:10px;border-radius:3px;background:linear-gradient(90deg,${H().css("--line")},${H().css("--s1")})"></span> 0% to 100% missing</span>`;
}

function density(box, v){
  const e = v.data.edges, n = e.length - 1, cnt = v.data.counts;
  const xs = d3.scaleLinear().domain([e[0], e[n]]), ys = d3.scaleLinear().domain([e[0], e[n]]);
  const [svg, W] = H().svgIn(box, 340);
  const side = Math.min(W - 70, 300), m = {l: 52 + (W - 70 - side) / 2, t: 6};
  xs.range([m.l, m.l + side]); ys.range([m.t + side, m.t]);
  const mx = d3.max(cnt.flat()), col = d3.scaleSequentialLog(d3.interpolateRgb(H().css("--line"), H().css("--s1"))).domain([1, Math.max(2, mx)]);
  cnt.forEach((row, j) => row.forEach((c, i) => { if (!c) return;
    const b = svg.append("rect").attr("x", xs(e[i])).attr("y", ys(e[j + 1])).attr("width", xs(e[i + 1]) - xs(e[i]) + 0.3).attr("height", ys(e[j]) - ys(e[j + 1]) + 0.3).attr("fill", col(c));
    H().hov(b, `<b>${fmtv(e[i])} to ${fmtv(e[i + 1])}, ${fmtv(e[j])} to ${fmtv(e[j + 1])}</b><div class="r"><span>points</span><span>${c.toLocaleString()}</span></div>`); }));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${m.t + side})`).call(d3.axisBottom(xs).ticks(7).tickSize(3));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${m.l},0)`).call(d3.axisLeft(ys).ticks(7).tickSize(3));
  svg.append("line").attr("class", "ref").attr("x1", xs(e[0])).attr("y1", ys(e[0])).attr("x2", xs(e[n])).attr("y2", ys(e[n]));
  svg.append("text").attr("class", "lbl").attr("x", xs(e[n]) - 4).attr("y", ys(e[n]) + 14).attr("text-anchor", "end").style("font-size", "11px").text("y = x");
  svg.append("text").attr("class", "stage").attr("x", m.l).attr("y", -2).text(v.y);
  svg.append("text").attr("class", "lbl").attr("x", m.l + side / 2).attr("y", m.t + side + 30).attr("text-anchor", "middle").style("font-size", "11.5px").text(v.x);
  document.getElementById("edaLegend").innerHTML = `<span><span class="sw" style="width:60px;height:10px;border-radius:3px;background:linear-gradient(90deg,${H().css("--line")},${H().css("--s1")})"></span> few to many points (log scale)</span>`;
}

function groupbars(box, v){
  const L = v.data.labels, S = v.data.series, vals = S.flatMap(s => s.v);
  const xs = d3.scaleBand().domain(L.map((l, i) => i)).paddingInner(0.25), ys = d3.scaleLinear().domain(d3.extent([0, ...vals])).nice();
  const vv = {...v, xfmt: i => L[i], zero: true};
  const {svg} = frame(box, vv, 280, {xs, ys});
  const bw = xs.bandwidth() / S.length;
  S.forEach((s, k) => s.v.forEach((x, i) => {
    const b = svg.append("rect").attr("x", xs(i) + k * bw + 1).attr("width", Math.max(1, bw - 2)).attr("y", ys(Math.max(0, x))).attr("height", Math.abs(ys(x) - ys(0))).attr("rx", 2)
      .attr("fill", H().css(COLS[k]));
    H().hov(b, `<b>${"January February March April May June July August September October November December".split(" ")[i]}</b><div class="r"><span>${esc(s.name)}</span><span>${x.toFixed(2)}% a month</span></div>`);
  }));
  H().legend("edaLegend", S.map((s, k) => [s.name, COLS[k]]));
}

function ranges(box, v){
  const R = v.data.rows, rh = 28, h = R.length * rh + 30;
  const [svg, W] = H().svgIn(box, h);
  const m = {l: Math.min(220, W * 0.42), r: 16, t: 4, b: 24};
  const x = d3.scaleLinear().domain([v.data.from, v.data.to]).range([m.l, W - m.r]);
  svg.append("g").attr("class", "grid").attr("transform", `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(7).tickSize(-(h - m.t - m.b)).tickFormat(""));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${h - m.b})`).call(d3.axisBottom(x).ticks(7).tickSize(3).tickFormat(d3.format("d")));
  R.forEach(([n, a, b], i) => {
    const y = m.t + i * rh;
    svg.append("text").attr("class", "lbl").attr("x", m.l - 8).attr("y", y + rh / 2 + 4).attr("text-anchor", "end").text(n);
    const r = svg.append("rect").attr("x", x(a)).attr("y", y + 6).attr("width", Math.max(4, x(b) - x(a))).attr("height", rh - 12).attr("rx", 4).attr("fill", H().css("--s1"));
    H().hov(r, `<b>${esc(n)}</b><div class="r"><span>covers</span><span>${Math.floor(a)} to ${Math.floor(b)}</span></div>`);
  });
  svg.append("line").attr("class", "ref").attr("x1", x(2000.2)).attr("x2", x(2000.2)).attr("y1", m.t).attr("y2", h - m.b);
}

window.presEda = async function(){
  const box = document.getElementById("edaChart");
  if (!E) { box.innerHTML = `<p class="note">Loading the Week 3 views…</p>`; try { await edaLoad(); } catch (e) { box.innerHTML = `<p class="note">Could not load pres_data/eda.json (${esc(e.message)}).</p>`; return; } }
  draw();
};
})();
