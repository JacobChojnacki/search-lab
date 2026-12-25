"use strict";
const $ = id => document.getElementById(id), REPLAY = window.REPLAY;
const esc = t => String(t).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const KINDS = { surface: "landscape", maze: "maze", tour: "tsp", harvest: "harvest" }, TAB = Object.fromEntries(Object.entries(KINDS).map(e => e.reverse()));
const LETTER = "ABCD", calm = matchMedia("(prefers-reduced-motion:reduce)").matches;

/* ---- engine: the Python solvers, reached over HTTP (local lab) or inside a worker (hosted page) ---- */
const Engine = {
  ready: false,
  async start() {
    if (document.querySelector("meta[name=engine]").content === "server") {
      this.send = async m => (await fetch("api", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(m) })).json();
    } else {
      const worker = new Worker("worker.js", { type: "module" }), waiting = new Map(); let n = 0, up, down;
      const boot = new Promise((a, b) => { up = a; down = b; });
      worker.onmessage = ({ data }) => {
        if (data.status) $("engine").textContent = data.status;
        else if (data.ready) up();
        else if (data.failed) down(new Error(data.failed));
        else { waiting.get(data.id)(JSON.parse(data.answer)); waiting.delete(data.id); }
      };
      worker.onerror = e => down(new Error(e.message || "the Python engine did not load"));
      this.send = m => new Promise(done => { waiting.set(++n, done); worker.postMessage({ id: n, ask: JSON.stringify(m) }); });
      await boot;
    }
    this.ready = true;
  },
  async ask(m) { const a = await this.send(m); if (a.error) throw new Error(a.error); return a.ok; },
};

/* ---- state ---- */
let K = "landscape", catalog = null, bench = null, job = 0;
const S = {}; // per kind: { spec, P, methods, params, budget, seed, runs, undo }
let clock = 0, playing = !calm, lastTick = 0, top_ = 1, shown = [];
const runs = () => S[K].runs, longest = () => Math.max(2, ...runs().filter(Boolean).map(r => r.effort));
const effortAt = u => Math.exp(u * Math.log(top_));
const frameAt = (R, e) => { let a = 0, b = R.frames.length - 1; while (a < b) { const m = (a + b + 1) >> 1; R.frames[m].e <= e ? a = m : b = m - 1; } return a; };
const info = key => catalog.methods[K].find(m => m.key === key);
const num = v => Math.round(v).toLocaleString("en-US");
const unit = () => S[K].P.unit;

function save() {
  const keep = { tab: K, kinds: Object.fromEntries(Object.entries(S).map(([k, s]) => [k, { spec: s.spec, methods: s.methods, params: s.params, budget: s.budget, seed: s.seed }])) };
  try { localStorage.setItem("search-lab-1", JSON.stringify(keep)); } catch { /* storage is optional */ }
}
function restore() { try { return JSON.parse(localStorage.getItem("search-lab-1")) || {}; } catch { return {}; } }

/* ---- panels ---- */
function buildPanels() {
  const s = S[K], many = REPLAY ? REPLAY.runs.length : 4;
  $("panels").replaceChildren(...Array.from({ length: many }, (_, i) => {
    const pick = el("select", { id: `method${i}`, ariaLabel: `Method ${LETTER[i] || i + 1}` });
    const list = REPLAY ? [REPLAY.runs[i]].map(r => ({ key: r.method, title: r.title, family: r.family })) : catalog.methods[K];
    for (const family of [...new Set(list.map(m => m.family))]) {
      const group = el("optgroup", { label: family[0].toUpperCase() + family.slice(1) });
      group.append(...list.filter(m => m.family === family).map(m => el("option", { value: m.key, textContent: m.title }))); pick.append(group);
    }
    pick.value = s.methods[i];
    pick.onchange = () => { s.methods[i] = pick.value; s.runs[i] = null; knobs(i); solve([i]); };
    const card = el("article", { className: "panel" });
    card.style.setProperty("--c", `var(--m${i % 4})`);
    const head = el("header"); head.append(el("span", { className: "badge", textContent: LETTER[i] || i + 1 }), pick);
    card.append(head, el("canvas", { ariaLabel: "Search in progress" }), el("div", { className: "gauge", hidden: K !== "harvest" }), el("div", { className: "now" }),
      el("p", { className: "note" }), el("p", { className: "picture" }), el("details", {}, el("summary", { textContent: "Settings" }), el("div", { className: "knobs" })));
    return card;
  }));
  for (let i = 0; i < many; i++) if (!REPLAY) knobs(i); else panel(i).querySelector("select").disabled = true;
}
const panel = i => $("panels").children[i];
function knobs(i) {
  const s = S[K], key = s.methods[i], box = panel(i).querySelector(".knobs"), m = info(key), own = s.params[key] = s.params[key] || {};
  panel(i).querySelector("details").hidden = !m.params.length;
  panel(i).querySelector(".picture").textContent = m.picture;
  box.replaceChildren(...m.params.map(p => {
    const id = `knob-${i}-${p.name}`, value = own[p.name] ?? p.default, row = el("div", { className: "knob" });
    row.append(el("label", { htmlFor: id, textContent: p.label }));
    if (p.choices.length) {
      const pick = el("select", { id }); pick.append(...p.choices.map(c => el("option", { value: c, textContent: c }))); pick.value = value;
      pick.onchange = () => { own[p.name] = pick.value; solve(slots(key)); }; row.append(pick); return row;
    }
    const fwd = v => p.log ? Math.log(v / p.low) / Math.log(p.high / p.low) : (v - p.low) / (p.high - p.low), inv = u => p.log ? p.low * (p.high / p.low) ** u : p.low + u * (p.high - p.low);
    const out = el("output"), bar = el("input", { id, type: "range", min: 0, max: 1, step: .005, value: fwd(value) });
    const tell = v => out.textContent = p.integer ? Math.round(v) : +v.toPrecision(2); tell(value);
    bar.oninput = () => tell(inv(+bar.value));
    bar.onchange = () => { const v = inv(+bar.value); own[p.name] = p.integer ? Math.round(v) : +v.toPrecision(3); solve(slots(key)); };
    row.append(out, bar); return row;
  }));
}
const slots = key => S[K].methods.flatMap((m, i) => m === key ? [i] : []);

/* ---- solving ---- */
async function solve(which = [0, 1, 2, 3], describe = false) {
  save(); if (REPLAY) return;
  const mine = ++job, s = S[K], kind = K;
  if (!Engine.ready) { say("The Python engine is still starting. Your change runs as soon as it is up."); solve.queued = [which, describe || solve.queued?.[1]]; return; }
  say(""); $("engine").textContent = "Solving";
  try {
    if (describe) { const P = await Engine.ask({ op: "describe", problem: s.spec }); if (mine !== job) return; s.P = P; s.runs = [null, null, null, null]; which = [0, 1, 2, 3]; about(); drawEditor(); }
    // slots left empty by a run that was overtaken are filled as well
    which = [...new Set([...which, ...s.runs.flatMap((r, i) => r ? [] : [i])])];
    for (const i of which) {
      const R = await Engine.ask({ op: "solve", problem: s.spec, method: s.methods[i], budget: s.budget, seed: s.seed, params: s.params[s.methods[i]] || {} });
      if (mine !== job || kind !== K) return;
      s.runs[i] = R; top_ = longest(); restart(); refresh();
    }
    $("engine").textContent = "Ready";
  } catch (e) { if (mine === job) { say(e.message[0].toUpperCase() + e.message.slice(1)); $("engine").textContent = "Ready"; } }
}
function say(text) { $("message").textContent = text; }
function restart() { clock = calm ? 1 : 0; playing = !calm; shown = []; }
function refresh() { shown = []; charts(); score(); paint(); }

/* ---- playback ---- */
function tick(now) {
  const dt = Math.min(.1, (now - lastTick) / 1000); lastTick = now;
  if (playing && runs().some(Boolean)) { clock = Math.min(1, clock + dt * +$("speed").value / 11); if (clock >= 1) playing = false; paint(); }
  requestAnimationFrame(tick);
}
function paint() {
  const s = S[K]; if (!s || !s.P) return;
  const e = effortAt(clock);
  $("play").classList.toggle("paused", !playing); $("play").ariaLabel = playing ? "Pause" : "Play";
  $("time").value = clock * 1000; $("spent").textContent = `${num(e)} ${unit()}`;
  [...$("panels").children].forEach((card, i) => {
    const R = s.runs[i], canvas = card.querySelector("canvas"), tag = R ? frameAt(R, e) : -1;
    if (shown[i] === tag) return; shown[i] = tag;
    const [g, w, h] = fit(canvas, ratio(s.P)), now = card.querySelector(".now"), note = card.querySelector(".note");
    if (!R) { g.fillStyle = C.plane; g.fillRect(0, 0, w, h); now.textContent = "Working"; note.textContent = ""; return; }
    DRAW[K](g, w, h, s.P, R, tag, C.m[i % 4]);
    const f = R.frames[tag], over = tag === R.frames.length - 1;
    now.replaceChildren(el("span", { textContent: over ? R.score : figure(f, R, tag) }), el("span", { textContent: over ? `${num(R.effort)} used` : "" }));
    note.classList.toggle("over", over); note.textContent = f.n ? f.n[0].toUpperCase() + f.n.slice(1) : "";
    if (K === "harvest") {
      const v = f.x || { v: 0, l: 0 };
      card.querySelector(".gauge").innerHTML = `<span>Collected</span><i><b style="width:${100 * v.v / s.P.total}%"></b></i><span>Battery</span><i class="batt"><b style="width:${100 * v.l}%"></b></i>`;
    }
  });
  document.querySelectorAll(".head").forEach(line => { const x = line.dataset; const u = +x.a + clock * (x.b - x.a); line.setAttribute("x1", u); line.setAttribute("x2", u); });
  heads(e);
}
function figure(f, R, k) {
  if (K === "maze") { const near = R._near[k]; return near === 0 ? `Exit found, path ${f.b ?? ""}` : near == null ? "Exit not reached yet" : `${num(near)} steps left at best`; }
  if (f.b == null) return "Building the first solution";
  if (K === "harvest") return `Best ${num(S[K].P.total - f.b)} of ${num(S[K].P.total)}`;
  return K === "tsp" ? `Best ${f.b >= 100 ? num(f.b) : f.b.toFixed(1)}` : `Best ${f.b.toPrecision(3)}`;
}

/* ---- charts ---- */
const NS = "http://www.w3.org/2000/svg";
const sv = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; return n; };
const shortNum = v => v < 0 ? "−" + shortNum(-v) : v >= 1e6 ? v / 1e6 + "M" : v >= 1000 ? v / 1000 + "k" : v >= 1 || v === 0 ? String(+v.toPrecision(3)) : v >= .001 ? String(+v.toPrecision(1)) : v.toExponential(0).replace("e-", "e−");
function nice(low, high, n = 4) { const raw = (high - low) / n || 1, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].find(m => m * p >= raw) * p, out = []; for (let v = Math.ceil(low / step) * step; v <= high + 1e-9; v += step) out.push(+v.toPrecision(12)); return out; }
function axes(svg, x, y, xt, yt, xl) {
  const w = svg.clientWidth || 500, h = svg.clientHeight || 280, m = { l: 52, r: 34, t: 10, b: 42 };
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`); svg.replaceChildren();
  const X = v => m.l + x(v) * (w - m.l - m.r), Y = v => h - m.b - y(v) * (h - m.t - m.b);
  for (const t of yt) svg.append(sv("line", { x1: m.l, x2: w - m.r, y1: Y(t), y2: Y(t), stroke: "var(--rule)", "stroke-width": 1 }), sv("text", { x: m.l - 8, y: Y(t) + 4, "text-anchor": "end" }, shortNum(t)));
  for (const t of xt) svg.append(sv("text", { x: X(t), y: h - m.b + 18, "text-anchor": "middle" }, shortNum(t)));
  svg.append(sv("text", { x: w - m.r, y: h - 5, "text-anchor": "end" }, xl));
  return { X, Y, w, h, m };
}
function badge(svg, x, y, i) { const g = sv("g", { transform: `translate(${x},${y})`, class: "b" + i }); g.append(sv("circle", { r: 9, fill: `var(--m${i % 4})`, stroke: "var(--bg)", "stroke-width": 2 }), sv("text", { y: 4.5, "text-anchor": "middle", style: "fill:#fff;font-weight:600;font-size:12px" }, LETTER[i])); svg.append(g); return g; }
const decades = (a, b) => { const out = []; for (let k = Math.ceil(Math.log10(a) - 1e-9); 10 ** k <= b * 1.0001; k++) out.push(10 ** k); return out.length > 6 ? out.filter((_, i) => i % 2 === 0) : out; };

function charts() {
  const s = S[K], P = s.P, live = s.runs.map((R, i) => [R, i]).filter(([R]) => R);
  if (!live.length) return;
  for (const [R] of live) if (!R._near) { let m = null; R._near = R.frames.map(f => { if (f.d != null) m = m === null ? f.d : Math.min(m, f.d); return m; }); }
  const words = {
    landscape: ["Height above the lowest point", "Best so far, against effort. Both axes are logarithmic; lower is better.", "Every step, by distance and height", "Left is close to the lowest point. A method that only goes down cannot cross a ridge to get further left."],
    maze: ["Steps left to the exit", "Closest the method has come, along the real corridors, against effort (logarithmic).", "What the compass says against the truth", "Down is closer as the crow flies, left is closer along the corridors. In a trap, the way left first goes up."],
    tsp: ["Length of the best tour", "Against effort (logarithmic). The dashed line is the best tour known.", "Tours visited, by likeness and length", "Left means sharing more roads with the best known tour. Good tours resemble each other, so the cloud slopes like a valley."],
    harvest: ["Value collected", "Best trip so far, against effort (logarithmic). The dashed line is the best trip known.", "Trips visited, by likeness and value missed", "Left means visiting mostly the same sites as the best known trip; down means less value left behind."],
  }[K];
  $("c1t").textContent = words[0]; $("c1s").textContent = words[1]; $("c2t").textContent = words[2]; $("c2s").textContent = words[3];

  const floor = P.kind === "landscape" ? Math.min(0, ...live.flatMap(([R]) => R.cost ?? 0)) : 0, low = Math.min(P.optimum ?? floor, floor);
  const value = (R, k) => { const f = R.frames[k]; if (K === "maze") return R._near[k]; if (f.b == null) return null; return K === "harvest" ? P.total - f.b : K === "landscape" ? Math.max(1e-6, f.b - low) : f.b; };
  const series = live.map(([R, i]) => [i, R.frames.map((f, k) => [Math.max(1, f.e), value(R, k)]).filter(p => p[1] != null), R]);
  const all = series.flatMap(([, pts]) => pts.map(p => p[1])).concat(P.reference != null && K !== "landscape" && K !== "maze" ? [K === "harvest" ? P.total - P.reference : P.reference] : []);
  if (!all.length) { $("chart1").replaceChildren(sv("text", { x: 12, y: 30 }, "No method has produced anything to measure yet.")); return valley(live); }
  let lo = Math.min(...all), hi = Math.max(...all), y, yt;
  if (K === "landscape") { lo = Math.max(1e-6, lo); hi = Math.max(hi, lo * 10); y = v => Math.log(v / lo) / Math.log(hi / lo); yt = decades(lo, hi); }
  else { if (K === "maze") lo = 0; if (K === "tsp") hi = Math.min(hi, lo * 2.6); const pad = (hi - lo) * .04 || 1; lo -= K === "maze" ? 0 : pad; hi += pad; y = v => Math.min(1, (v - lo) / (hi - lo)); yt = nice(lo, hi); }
  const x = e => Math.log(e) / Math.log(top_), A = axes($("chart1"), x, y, decades(1, top_), yt, unit()), svg = $("chart1");
  svg.setAttribute("aria-label", `${words[0]}: ${live.map(([R]) => `${R.title} ${R.score}`).join(", ")}`);
  if (P.reference != null && (K === "tsp" || K === "harvest")) { const v = K === "harvest" ? P.total - P.reference : P.reference; svg.append(sv("line", { x1: A.m.l, x2: A.w - A.m.r, y1: A.Y(v), y2: A.Y(v), stroke: "var(--ink)", "stroke-width": 1.5, "stroke-dasharray": "5 4" })); }
  const ends = [];
  for (const [i, pts] of series) {
    if (!pts.length) continue;
    let d = `M${A.X(pts[0][0])},${A.Y(pts[0][1])}`; for (const p of pts.slice(1)) d += `H${A.X(p[0]).toFixed(1)}V${A.Y(p[1]).toFixed(1)}`;
    svg.append(sv("path", { d, fill: "none", stroke: `var(--m${i % 4})`, "stroke-width": 2, "stroke-linejoin": "round" }));
    const e = pts[pts.length - 1]; ends.push({ i, x: A.X(e[0]) + 11, y: A.Y(e[1]) });
  }
  spread(ends, A); ends.forEach(e => badge(svg, e.x, e.y, e.i));
  const head = sv("line", { class: "head", y1: A.m.t, y2: A.h - A.m.b, stroke: "var(--ink)", "stroke-width": 1 }); head.dataset.a = A.m.l; head.dataset.b = A.w - A.m.r; svg.append(head);
  hover(svg, px => { const e = Math.exp(Math.max(0, Math.min(1, (px - A.m.l) / (A.w - A.m.l - A.m.r))) * Math.log(top_)); return `<b>${num(e)} ${esc(unit())}</b><br>` + series.map(([i, pts, R]) => { const p = pts.filter(q => q[0] <= e).pop(); return `${LETTER[i]} ${esc(R.title)}: ${p ? shortNum(+p[1].toPrecision(4)) : "nothing yet"}`; }).join("<br>"); });
  valley(live);
}
function spread(ends, A) { // keep the letters at the line ends apart
  ends.sort((a, b) => a.y - b.y);
  for (let r = 0; r < 8; r++) for (let i = 1; i < ends.length; i++) { const a = ends[i - 1], b = ends[i], gap = 19 - (b.y - a.y); if (gap > 0 && Math.abs(a.x - b.x) < 19) { a.y -= gap / 2; b.y += gap / 2; } }
  for (const e of ends) e.y = Math.max(A.m.t + 8, Math.min(A.h - A.m.b - 4, e.y));
}
let headDots = [];
function valley(live) {
  const all = live.flatMap(([R]) => R.frames.filter(f => f.d != null && f.h != null).map(f => [f.d, f.h])); headDots = [];
  const svg = $("chart2"); if (!all.length) { svg.replaceChildren(sv("text", { x: 12, y: 30 }, K === "maze" ? "The exit cannot be reached, so there is nothing to measure against." : "Nothing to show for these methods.")); return; }
  const sorted = all.map(p => p[1]).sort((a, b) => a - b), lo = K === "maze" ? 0 : Math.min(0, sorted[0]) < 0 ? sorted[0] : K === "tsp" ? sorted[0] * .97 : 0, hi = (K === "tsp" ? sorted[sorted.length * .98 | 0] : sorted[sorted.length - 1]) || 1, xm = Math.max(...all.map(p => p[0])) || 1;
  const root = K === "landscape", y = v => { const u = Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1))); return root ? Math.sqrt(u) : u; };
  const yt = root ? [0, .05, .25, .6, 1].map(u => +(lo + u * (hi - lo)).toPrecision(2)).filter(v => v <= hi) : nice(lo, hi);
  const xl = { landscape: "distance to the lowest point (share of the map)", maze: "true steps to the exit", tsp: "share of roads not in the best known tour", harvest: "difference from the best known set of sites" }[K];
  const A = axes(svg, v => v / xm, y, nice(0, xm), yt, xl);
  svg.setAttribute("aria-label", $("c2t").textContent);
  for (const [R, i] of live) {
    const pts = R.frames.map((f, k) => f.d != null && f.h != null ? [A.X(f.d), A.Y(f.h), k] : null).filter(Boolean); if (!pts.length) continue;
    const c = `var(--m${i % 4})`;
    // a line suggests a walk; methods that jump between unrelated solutions get dots only
    if (!["random", "genetic", "ants", "policy_gradient", "pso", "cma_es", "bfs", "dfs", "dijkstra", "astar", "greedy", "q_learning"].includes(R.method) && !(K === "maze" && ["hill_climb", "annealing"].includes(R.method))) svg.append(sv("path", { d: "M" + pts.map(p => p[0].toFixed(1) + "," + p[1].toFixed(1)).join("L"), fill: "none", stroke: c, "stroke-width": 1.5, "stroke-opacity": .6, "stroke-linejoin": "round" }));
    else { const g = sv("g", { fill: c, "fill-opacity": .5 }); pts.forEach(p => g.append(sv("circle", { cx: p[0].toFixed(1), cy: p[1].toFixed(1), r: 2 }))); svg.append(g); }
    headDots.push({ R, pts, g: badge(svg, pts[0][0], pts[0][1], i) });
  }
  hover(svg, (px, py) => { let near = null; for (const h of headDots) for (const p of h.pts) { const d = (p[0] - px) ** 2 + (p[1] - py) ** 2; if (d < 400 && (!near || d < near.d)) near = { d, h, p }; } if (!near) return ""; const f = near.h.R.frames[near.p[2]]; return `<b>${esc(near.h.R.title)}</b><br>after ${num(f.e)} ${esc(unit())}<br>${esc(f.n || "")}`; });
}
function heads(e) { for (const { R, pts, g } of headDots) { const k = frameAt(R, e); let p = pts[0]; for (const q of pts) { if (q[2] > k) break; p = q; } g.setAttribute("transform", `translate(${p[0]},${p[1]})`); } }
function hover(svg, text) {
  svg.onpointermove = ev => { const b = svg.getBoundingClientRect(), t = text(ev.clientX - b.left, ev.clientY - b.top), tip = $("tip"); tip.hidden = !t; if (!t) return; tip.innerHTML = t; tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, ev.clientX + 14) + "px"; tip.style.top = Math.max(8, ev.clientY - tip.offsetHeight - 10) + "px"; };
  svg.onpointerleave = () => $("tip").hidden = true;
}

function score() {
  $("score").replaceChildren(...S[K].runs.map((R, i) => {
    if (!R) return el("tr", {}, el("td", { textContent: "Working", colSpan: 5 }));
    const b = el("span", { className: "badge", textContent: LETTER[i] || i + 1 }); b.style.setProperty("--c", `var(--m${i % 4})`);
    const cells = [el("td", {}, b, R.title), el("td", { textContent: R.score }), el("td", { textContent: num(R.effort) }), el("td", { textContent: R.solvedAt ? num(R.solvedAt) : "Not reached" }), el("td", { textContent: R.reason[0].toUpperCase() + R.reason.slice(1) })];
    ["Method", "Result", "Effort used", "Good answer after", "Why it stopped"].forEach((t, k) => cells[k].dataset.l = t);
    return el("tr", {}, ...cells);
  }));
}

/* ---- averages over many seeds ---- */
function averages() {
  const rows = bench && bench[K]; $("averages").hidden = !rows; if (!rows) return;
  const surface = K === "landscape", cols = Object.keys(Object.values(rows)[0]), title = k => (REPLAY ? k : catalog.presets[K][k] || k);
  $("avt").textContent = surface ? "No method wins everywhere" : { maze: "Knowing the map beats learning it", tsp: "On tours, most serious methods end up close", harvest: "Greed costs about a quarter of the harvest" }[K];
  $("avs").textContent = surface ? `Share of ${bench.seeds} runs, each from a different random start, that reached the lowest point within 3,000 evaluations.`
    : { maze: `Average quality over ${bench.seeds} runs: shortest path divided by the path found, 0 if none. Below it, cells examined.`, tsp: `Average quality over ${bench.seeds} runs: best known length divided by the length found. Below it, evaluations used.`, harvest: `Average share of the best known harvest over ${bench.seeds} runs. Below it, evaluations used.` }[K];
  const dark = C.dark, table = $("matrix"); table.replaceChildren();
  const head = el("tr", {}, el("th", { textContent: "" }), ...cols.map(c => el("th", { textContent: title(c), scope: "col" })));
  const mean = r => Object.values(r).reduce((a, v) => a + (surface ? v : v[0]), 0);
  const body = Object.entries(rows).sort((a, b) => mean(b[1]) - mean(a[1])).map(([key, row]) => el("tr", {}, el("th", { textContent: (info(key)?.title || key), scope: "row" }), ...cols.map(c => {
    const q = surface ? row[c] : row[c][0], shade = surface ? q : Math.max(0, (q - .3) / .7), cell = el("td");
    cell.style.background = `color-mix(in oklab, var(--ink) ${Math.round(5 + 66 * shade)}%, var(--bg))`; cell.style.color = shade > .6 ? "var(--bg)" : "var(--ink)";
    cell.append(`${Math.round(100 * q)}%`); if (!surface) cell.append(el("br"), num(row[c][1])); return cell;
  })));
  table.append(el("thead", {}, head), el("tbody", {}, ...body));
  $("dimfig").hidden = !surface; document.querySelector(".avgrid").classList.toggle("one", !surface);
  if (surface) dimensions();
}
function dimensions() {
  const D = bench.dimension, dims = Object.keys(D.momentum).map(Number), all = Object.values(D).flatMap(r => Object.values(r).filter(Boolean)), lo = 50, hi = Math.max(...all) * 1.3;
  const svg = $("chart3"), A = axes(svg, v => Math.log2(v / 2) / 5 * .8, v => Math.log(v / lo) / Math.log(hi / lo), dims, [100, 1000].concat(hi > 5000 ? [5000] : []), "dimensions");
  const name = { momentum: "Momentum", cma_es: "CMA-ES", hill_climb: "Hill climbing", random: "Random" };
  svg.setAttribute("aria-label", "Evaluations needed by dimension for four methods");
  for (const [key, row] of Object.entries(D)) {
    const pts = dims.filter(d => row[d]).map(d => [A.X(d), A.Y(row[d])]), strong = key === "momentum", e = pts[pts.length - 1];
    svg.append(sv("path", { d: "M" + pts.join("L"), fill: "none", stroke: strong ? "var(--ink)" : "var(--soft)", "stroke-width": strong ? 3 : 1.75 }));
    pts.forEach(p => svg.append(sv("circle", { cx: p[0], cy: p[1], r: strong ? 4.5 : 3.5, fill: strong ? "var(--ink)" : "var(--soft)", stroke: "var(--bg)", "stroke-width": 1.5 })));
    svg.append(sv("text", { x: e[0] + 9, y: e[1] + 4, style: strong ? "fill:var(--ink);font-weight:600" : "" }, name[key]));
  }
  hover(svg, px => { const d = dims.reduce((a, b) => Math.abs(A.X(b) - px) < Math.abs(A.X(a) - px) ? b : a); return `<b>${d} dimensions</b><br>` + Object.entries(D).map(([k, r]) => `${name[k]}: ${r[d] ? num(r[d]) : "not reached"}`).join("<br>"); });
}

/* ---- editor ---- */
const Edit = { tool: null, drag: null };
const editable = () => { const s = S[K]; return s.draft || (s.draft = structuredClone(s.P.spec)); };
function commit(now) { // the drawing changed: remember it for undo, then solve once the hand rests
  const s = S[K];
  if (K !== "landscape" && s.spec.preset) Object.assign(s.draft, { title: { maze: "Your maze", tsp: "Your cities", harvest: "Your sites" }[K], hint: "" });
  s.spec = structuredClone(s.draft); $("preset").value = ""; clearTimeout(commit.wait); commit.wait = setTimeout(() => solve([0, 1, 2, 3], true), now ? 0 : 450);
}
function remember() { const s = S[K]; s.undo.push(JSON.stringify(editable())); if (s.undo.length > 60) s.undo.shift(); }
function undo() { const s = S[K]; if (!s.undo.length) return; s.draft = JSON.parse(s.undo.pop()); buildFields(); drawEditor(); commit(true); }
async function replace(ask) { // a whole new problem from the engine
  if (!Engine.ready) return say("The Python engine is still starting. Try again in a moment.");
  try { const P = await Engine.ask(ask); remember(); const s = S[K]; s.spec = P.spec; if (P.kind !== K) { const k = P.kind; S[k].undo.push(JSON.stringify(S[k].draft || S[k].P.spec)); S[k].draft = P.spec; S[k].spec = P.spec; S[k].P = P; S[k].runs = [null, null, null, null]; location.hash = TAB[k]; return; } s.draft = P.spec; buildFields(); drawEditor(); commit(true); }
  catch (e) { say(e.message[0].toUpperCase() + e.message.slice(1)); }
}
function buildEditor() {
  const s = S[K];
  $("preset").replaceChildren(el("option", { value: "", textContent: "My own", hidden: true }), ...Object.entries(catalog.presets[K]).map(([v, t]) => el("option", { value: v, textContent: t })));
  $("preset").value = s.spec.preset || "";
  $("budget").replaceChildren(...[...new Set([200, 1000, 3000, 5000, 10000, 20000, 40000, 100000, s.budget])].sort((a, b) => a - b).map(b => el("option", { value: b, textContent: num(b) }))); $("budget").value = s.budget; $("seed").value = s.seed;
  const sets = { landscape: [["start", "Move start"]], maze: [["#", "Wall"], [".", "Floor"], ["~", "Mud"], ["S", "Start"], ["E", "Exit"]], tsp: [["add", "Add or move"], ["cut", "Remove"]], harvest: [["add", "Add or move"], ["cut", "Remove"]] }[K];
  Edit.tool = sets[0][0];
  const seg = el("div", { className: "seg" });
  if (sets.length > 1) seg.append(...sets.map(([v, t]) => { const b = el("button", { textContent: t, ariaPressed: String(v === Edit.tool) }); b.onclick = () => { Edit.tool = v; [...seg.children].forEach(c => c.ariaPressed !== null && (c.ariaPressed = String(c === b))); }; return b; }));
  const back = el("button", { textContent: "Undo" }); back.onclick = undo; seg.append(back);
  $("tools").replaceChildren(seg); buildFields(); drawEditor();
}
function field(label, input) { return el("div", {}, el("label", { htmlFor: input.id, textContent: label }), input); }
function buildFields() {
  const d = editable(), box = $("fields"); box.replaceChildren();
  const size = (low, high, value) => el("input", { id: "size", type: "number", min: low, max: high, value });
  const random = (label, input, options) => { const b = el("button", { textContent: label }); b.onclick = () => replace({ op: "make", kind: K, size: +input.value || +input.min, seed: Math.floor(Math.random() * 1e6), options: options ? options() : {} }); return b; };
  const paste = (label, hint, text) => { const t = el("textarea", { id: "paste", value: text, spellcheck: false }), use = el("button", { textContent: "Use this" }); use.onclick = () => replace({ op: "parse", text: t.value }); return el("details", {}, el("summary", { textContent: label }), el("p", { className: "small", textContent: hint }), t, use); };
  if (K === "landscape") {
    const f = el("input", { id: "expr", value: d.expr || "", placeholder: "sin(3*x)*cos(3*y) + 0.1*(x^2+y^2)", spellcheck: false, autocomplete: "off" });
    const [a, b] = d.bounds || S[K].P.bounds, lo = el("input", { id: "low", type: "number", step: "any", value: a }), hi = el("input", { id: "high", type: "number", step: "any", value: b });
    const use = el("button", { textContent: "Use this formula" });
    use.onclick = () => { if (!f.value.trim()) return say("Type a formula in x and y first."); remember(); const L = +lo.value, H = +hi.value; S[K].draft = { kind: K, expr: f.value, bounds: [L, H], start: [L + .8 * (H - L), L + .75 * (H - L)] }; commit(true); };
    box.append(el("p", { className: "small", textContent: "Click the map to choose where the gradient methods and annealing start." }), field("Or your own function of x and y", f), el("div", { className: "pair" }, field("From", lo), field("To", hi)), use);
  } else if (K === "maze") {
    const n = size(9, 61, 31), loops = el("select", { id: "loops" }, ...[["0", "One path only"], ["0.08", "A few loops"], ["0.25", "Many loops"]].map(([v, t]) => el("option", { value: v, textContent: t }))); loops.value = "0.08";
    box.append(el("div", { className: "pair" }, field("Loops", loops), field("Width", n)), random("Random maze", n, () => ({ loops: +loops.value, mud: +loops.value > .1 ? .15 : 0 })), paste("Paste a maze as text", "# wall, . floor, ~ mud (costs 5), S start, E exit", d.text));
  } else {
    const n = size(5, K === "tsp" ? 80 : 70, d.points ? d.points.length : 20);
    if (K === "harvest") {
      const reach = el("input", { id: "reach", type: "range", min: .3, max: 5, step: .02, value: d.range_limit / span(d) }), v = el("input", { id: "value", type: "number", min: 1, max: 999, value: 25 });
      reach.onchange = () => { remember(); editable().range_limit = +reach.value * span(editable()); commit(true); };
      box.append(field("Battery range", reach), el("div", { className: "pair" }, field("Value of a new site", v), field("Sites", n)), random("Random sites", n));
    } else {
      const shape = el("select", { id: "shape" }, ...["scattered", "clusters", "ring"].map(t => el("option", { value: t, textContent: t[0].toUpperCase() + t.slice(1) })));
      box.append(el("div", { className: "pair" }, field("Layout", shape), field("Cities", n)), random("Random cities", n, () => ({ shape: shape.value })));
    }
    const text = (d.points || d.matrix).map((p, i) => [...(d.names ? [d.names[i]] : []), ...p, ...(d.values ? [d.values[i]] : [])].join(", ")).join("\n");
    box.append(paste("Paste as text", K === "tsp" ? "One per line: x, y or name, x, y. A square distance matrix works too." : "One per line: x, y, value", text));
  }
}
const span = d => { const xs = d.points.map(p => p[0]), ys = d.points.map(p => p[1]); return Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) || 1; };
function editorView() { // the draft in the shape the drawing functions expect
  const s = S[K], d = editable(), P = { ...s.P, spec: d };
  if (K === "maze") { const rows = d.text.split("\n"); P.width = rows[0].length; P.height = rows.length; }
  if (K === "tsp" || K === "harvest") { P.points = d.points || s.P.points; P.depot = d.depot; P.values = d.values; P.names = d.names; if (Edit.drag) P.box = Edit.drag.box; }
  return P;
}
function drawEditor() {
  if (REPLAY) return;
  const P = editorView(), c = $("draw"), [g, w, h] = fit(c, ratio(P)), ink = C.ink;
  if (K === "landscape") { const at = surfaceGround(g, w, h, S[K].P), d = editable(); dot(g, ...at(d.start || S[K].P.start), 7, ink, C.bg); }
  else if (K === "maze") mazeEnds(g, mazeGround(g, w, h, P), P);
  else {
    g.fillStyle = C.plane; g.fillRect(0, 0, w, h); const at = mapScale(P, w, h);
    P.points.forEach((p, i) => dot(g, ...at(p), P.values ? siteSize(P, P.values[i], w) : 4.5, ink, C.plane)); if (P.depot) { base(g, at(P.depot)); g.fillStyle = C.bg; const b = at(P.depot); g.fillRect(b[0] - 3, b[1] - 3, 6, 6); }
    names(g, w, P, at);
  }
}
{
  const c = $("draw"), where = ev => { const b = c.getBoundingClientRect(); return [ev.clientX - b.left, ev.clientY - b.top, b.width, b.height]; };
  const put = (ev, first) => {
    const [x, y, w, h] = where(ev), d = editable();
    if (K === "landscape") { const [a, b] = S[K].P.bounds; d.start = [a + Math.max(0, Math.min(1, x / w)) * (b - a), a + (1 - Math.max(0, Math.min(1, y / h))) * (b - a)]; }
    else if (K === "maze") {
      const rows = d.text.split("\n").map(r => [...r]), i = Math.floor(x / w * rows[0].length), j = Math.floor(y / h * rows.length); if (!rows[j] || rows[j][i] === undefined) return;
      const old = rows[j][i], t = Edit.tool; if (/[SEG]/i.test(old)) return;
      if (t === "S" || t === "E") for (const r of rows) for (let k = 0; k < r.length; k++) if ((t === "S" ? /s/i : /[eg]/i).test(r[k])) r[k] = ".";
      rows[j][i] = t; d.text = rows.map(r => r.join("")).join("\n");
    } else {
      if (!d.points) return say("This problem is only a distance matrix, so there is no map to edit.");
      const P = editorView(), at = mapScale(P, w, h);
      if (first) {
        const spots = d.depot ? [...d.points, d.depot] : d.points; let near = -1, best = 18; spots.forEach((p, i) => { const q = at(p), r = Math.hypot(q[0] - x, q[1] - y); if (r < best) { best = r; near = i; } });
        const xs = spots.map(p => p[0]), ys = spots.map(p => p[1]);
        Edit.drag = { i: near, box: [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)] };
        if (Edit.tool === "cut") { const least = K === "tsp" ? 5 : 4; if (near >= 0 && near < d.points.length) { if (d.points.length < least) return say(`Keep at least ${least - 1}.`); d.points.splice(near, 1); d.values?.splice(near, 1); d.names?.splice(near, 1); } return; }
        if (near < 0) { d.points.push(at.inverse(x, y).map(v => +v.toFixed(2))); d.values?.push(+$("value").value || 1); d.names?.push(`Stop ${d.points.length}`); Edit.drag.i = d.points.length - 1; }
      } else if (Edit.tool === "add" && Edit.drag) { const p = mapScale({ ...P, box: Edit.drag.box }, w, h).inverse(x, y).map(v => +v.toFixed(2)); if (Edit.drag.i === d.points.length) d.depot = p; else d.points[Edit.drag.i] = p; }
    }
    drawEditor();
  };
  let down = false;
  c.onpointerdown = ev => { down = true; c.setPointerCapture(ev.pointerId); say(""); remember(); put(ev, true); };
  c.onpointermove = ev => { if (down) put(ev, false); };
  c.onpointerup = c.onpointercancel = () => { if (!down) return; down = false; Edit.drag = null; drawEditor(); if (S[K].undo.at(-1) === JSON.stringify(editable())) S[K].undo.pop(); else commit(); };
}

/* ---- page ---- */
const KEY = {
  landscape: "Dark is low, × marks the lowest points. Line or dots: solutions tried. Diamond: best so far. Short arrow: the way down that the gradient reports.",
  maze: "Tinted cells have been examined, outlined ones are waiting. In methods that learn or settle, the tint is the value they hold for each cell. Dots are mud.",
  tsp: "Coloured line: the tour being looked at. Wide grey line: the best so far. Faint coloured lines: roads the method currently prefers.",
  harvest: "Circle area shows value, filled ones are collected, the square is the base. The battery bar shows how much of the range the trip uses.",
};
function about() { const P = S[K].P; $("title").textContent = P.title; $("hint").textContent = P.hint || ""; $("key").textContent = KEY[K]; }
function show(kind) {
  K = kind; job++; const s = S[K];
  document.querySelectorAll("#tabs a").forEach(a => KINDS[a.hash.slice(1)] === K ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  buildPanels(); if (!REPLAY) buildEditor(); say("");
  if (s.P) about(); top_ = longest(); restart(); refresh(); averages(); save();
  if (!REPLAY && s.runs.some(r => !r)) solve(s.runs.flatMap((r, i) => r ? [] : [i]), s.stale);
  s.stale = false;
}
const fromHash = () => KINDS[location.hash.slice(1)];

$("play").onclick = () => { if (clock >= 1) { clock = 0; shown = []; } playing = !playing; paint(); };
$("time").oninput = () => { playing = false; clock = $("time").value / 1000; paint(); };
const jump = way => { playing = false; const e = effortAt(clock), next = runs().filter(Boolean).map(R => R.frames[Math.max(0, Math.min(R.frames.length - 1, frameAt(R, e + 1e-6) + way))].e).filter(v => way > 0 ? v > e + 1e-6 : v < e - 1e-6); if (next.length) clock = Math.max(0, Math.min(1, Math.log(Math.max(1, way > 0 ? Math.min(...next) : Math.max(...next))) / Math.log(top_) + 1e-9)); paint(); };
$("back").onclick = () => jump(-1); $("ahead").onclick = () => jump(1);
$("preset").onchange = () => { const s = S[K]; remember(); s.draft = null; s.spec = { kind: K, preset: $("preset").value }; solve([0, 1, 2, 3], true).then(() => { if (s === S[K]) { s.draft = null; buildFields(); drawEditor(); } }); };
$("budget").onchange = () => { S[K].budget = +$("budget").value; solve(); };
$("seed").onchange = () => { S[K].seed = Math.max(0, Math.floor(+$("seed").value) || 0); solve(); };
$("run").onclick = () => { S[K].seed = Math.floor(Math.random() * 1e6); $("seed").value = S[K].seed; solve(); };
addEventListener("hashchange", () => { const k = fromHash(); if (k && k !== K) show(k); });
addEventListener("keydown", e => { if (e.key === " " && /^(BODY|A)$/.test(document.activeElement.tagName)) { e.preventDefault(); $("play").click(); } });
const redraw = () => { readColours(); if (S[K]?.P) { refresh(); drawEditor(); averages(); } };
new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
matchMedia("(prefers-color-scheme:dark)").addEventListener("change", redraw);
let width = 0; const sizes = new ResizeObserver(() => { if (Math.abs(innerWidth - width) > 1) { width = innerWidth; redraw(); } }); sizes.observe(document.body);
document.fonts?.ready.then(redraw);

(async () => {
  readColours();
  if (REPLAY) {
    K = REPLAY.problem.kind; document.body.classList.add("replay"); S[K] = { P: REPLAY.problem, runs: REPLAY.runs, methods: REPLAY.runs.map(r => r.method), params: {} };
    buildPanels(); REPLAY.runs.forEach((r, i) => panel(i).querySelector(".picture").textContent = r.picture);
    about(); top_ = longest(); refresh(); requestAnimationFrame(tick); return;
  }
  const hosted = document.querySelector("meta[name=engine]").content === "worker", get = async f => (await fetch(f)).json(), old = restore();
  const started = Engine.start();
  $("engine").textContent = "Starting Python";
  if (hosted) catalog = await get("catalog.json"); else { await started; catalog = await Engine.ask({ op: "catalog" }); }
  bench = await get("benchmark.json").catch(() => null);
  for (const k of Object.values(KINDS)) {
    const was = old.kinds?.[k], known = (was?.methods || []).every(m => catalog.methods[k].some(c => c.key === m)) && was?.methods?.length === 4;
    const first = { kind: k, preset: k === "landscape" ? "rastrigin" : Object.keys(catalog.presets[k])[0] };
    S[k] = { spec: was?.spec || first, methods: known ? was.methods : [...catalog.starters[k]], params: was?.params || {}, budget: was?.budget || catalog.budgets[k], seed: was?.seed || 0, runs: [null, null, null, null], undo: [] };
    const same = JSON.stringify([S[k].spec, S[k].methods, S[k].budget, S[k].seed]) === JSON.stringify([first, catalog.starters[k], catalog.budgets[k], 0]) && !Object.values(S[k].params).some(p => Object.keys(p).length);
    if (hosted) { const rec = await get(`start-${k}.json`); S[k].P = rec.problem; if (same) S[k].runs = rec.runs; else S[k].stale = true; } // recorded with the same solvers, so there is something to watch while Python loads
    else S[k].P = await Engine.ask({ op: "describe", problem: S[k].spec }).catch(async () => { S[k].spec = first; return Engine.ask({ op: "describe", problem: first }); });
  }
  requestAnimationFrame(tick);
  show(fromHash() || (KINDS[TAB[old.tab]] ? old.tab : "landscape"));
  try { await started; $("engine").textContent = "Ready"; if (solve.queued) solve(...solve.queued); }
  catch (e) { $("engine").textContent = "Playback only"; say(`The Python engine did not start (${e.message}). The recorded runs still play; to solve your own problems run “zto lab” from the repository.`); }
})();
