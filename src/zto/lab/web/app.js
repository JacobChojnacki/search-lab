"use strict";
const $ = id => document.getElementById(id), REPLAY = window.REPLAY;
const esc = t => String(t).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const KINDS = { surface: "landscape", network: "network", flight: "flight", maze: "maze", tour: "tsp", harvest: "harvest" }, TAB = Object.fromEntries(Object.entries(KINDS).map(e => e.reverse()));
const LETTER = "ABCD", calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
const narrow = matchMedia("(max-width:900px)");
{ // the web font loads without holding up the first paint; it is switched on once it is here
  const font = document.querySelector("link[data-font]");
  if (font) { const on = () => { font.media = "all"; }; if (font.sheet) on(); else font.addEventListener("load", on); }
} // phones and narrow windows: some parts fold away

/* ---- engine: the Python solvers, reached over HTTP (local lab) or inside a worker (hosted page) ---- */
const Engine = { // a few Pythons side by side on the hosted page, so the four panels train at the same time
  ready: false, pool: [], queue: [],
  size() { // one per spare core, at most four, fewer where memory is short; the local server runs one at a time anyway
    const cores = navigator.hardwareConcurrency || 2, memory = navigator.deviceMemory || 4;
    return Math.max(1, Math.min(4, cores - 1, Math.floor(memory / 2)));
  },
  async start() {
    if (document.querySelector("meta[name=engine]").content === "server") {
      this.send = async m => (await fetch("api", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(m) })).json();
    } else {
      this.send = m => new Promise(done => { this.queue.push({ m, done }); this.next(); });
      await this.spawn(true);
      for (let n = 1; n < this.size(); n++) this.spawn(false).catch(() => {}); // the others start once the first is up
    }
    this.ready = true;
  },
  spawn(first) { // one Python in a worker; it says when it is up, then answers requests one at a time
    const w = { worker: new Worker("worker.js", { type: "module" }), busy: null, up: false };
    return new Promise((up, down) => {
      w.worker.onmessage = ({ data }) => {
        if (data.status) { if (first) status(data.status, "loading"); }
        else if (data.ready) { w.up = true; this.pool.push(w); up(w); this.next(); }
        else if (data.failed) down(new Error(data.failed));
        else { const job = w.busy; w.busy = null; job.done(JSON.parse(data.answer)); this.next(); }
      };
      w.worker.onerror = e => down(new Error(e.message || "the Python engine did not load"));
    });
  },
  next() { // hand the oldest request to a Python that is free
    for (const w of this.pool) {
      if (!this.queue.length) return;
      if (!w.busy) { w.busy = this.queue.shift(); w.worker.postMessage({ ask: JSON.stringify(w.busy.m) }); }
    }
  },
  /* code of the user's own can sit in one endless calculation; in the browser the way out is a fresh Python */
  async run(m) {
    if (!this.pool.length) return this.ask(m);
    let bell; const late = new Promise((_, no) => { bell = setTimeout(() => no(new Error("One single step of the code never ended, so Python was started again. Look for a huge number or an endless range.")), 15000 + 4 * (m.budget || 0)); });
    try { return await Promise.race([this.ask(m), late]); }
    catch (e) {
      if (/never ended/.test(e.message)) { // stop every Python and start again: the stuck one cannot be told apart from the outside
        this.ready = false; for (const w of this.pool) { w.worker.terminate(); w.busy?.done({ error: "stopped" }); }
        for (const q of this.queue) q.done({ error: "stopped" });
        this.pool = []; this.queue = []; await this.start();
      }
      throw e;
    }
    finally { clearTimeout(bell); }
  },
  async ask(m) { const a = await this.send(m); if (a.error) throw new Error(a.error); return a.ok; },
};

function status(text, state) { // the Python engine: a pill in the header, with a moving bar while it loads
  const e = $("engine"); e.dataset.state = state; e.replaceChildren(el("i"), el("span", { textContent: text }));
  document.body.classList.toggle("pyloading", state === "loading" && !Engine.ready);
  if (state === "ready") setTimeout(() => { if (e.dataset.state === "ready") e.dataset.state = "idle"; }, 2500);
}
/* ---- state ---- */
let K = "landscape", catalog = null, bench = null, job = 0;
const S = {}; // per kind: { spec, P, methods, params, budget, seed, runs, undo }
let moving = false, stageSeen = true;
let clock = 0, playing = !calm, lastTick = 0, top_ = 1, shown = [];
const runs = () => S[K].runs, longest = () => Math.max(2, ...runs().filter(Boolean).map(r => r.effort));
const from_ = () => K === "network" ? Math.min(100, top_ / 2) : 1; // the first steps of a training show nothing
const effortAt = u => u >= 1 ? top_ : from_() * Math.exp(u * Math.log(top_ / from_())); // exp(log(x)) can land just below x
const frameAt = (R, e) => { let a = 0, b = R.frames.length - 1; while (a < b) { const m = (a + b + 1) >> 1; R.frames[m].e <= e ? a = m : b = m - 1; } return a; };
const info = key => catalog.methods[K].find(m => m.key === key);
const num = v => Math.round(v).toLocaleString("en-US");
const unit = () => S[K].P.unit;
const setting = i => { const own = S[K].params[i] || {}, m = catalog && info(S[K].methods[i]); return !m ? "" : m.params.filter(p => own[p.name] !== undefined && own[p.name] !== p.default).map(p => `${p.label.toLowerCase()} ${own[p.name]}`).join(", "); };
const label = (R, i) => R.title + (setting(i) ? `, ${setting(i)}` : "");
const solid = () => K === "flight" || (K !== "tsp" && K !== "harvest" && !S[K].flat); // drawn in 3D?

function save() {
  const keep = { tab: Game.on ? "game" : Tree.on ? "optimizers" : K, kinds: Object.fromEntries(Object.entries(S).map(([k, s]) => [k, { spec: s.spec, methods: s.methods, params: s.params, budget: s.budget, seed: s.seed, flat: s.flat, code: s.code }])), coding: Code.open };
  try { localStorage.setItem("search-lab-2", JSON.stringify(keep)); } catch { /* storage is optional */ }
}
function restore() { try { return JSON.parse(localStorage.getItem("search-lab-2")) || {}; } catch { return {}; } }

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
    pick.onchange = () => { s.methods[i] = pick.value; s.params[i] = {}; s.runs[i] = null; s.failed[i] = null; s.lab = s.note = null; labs(); knobs(i); if (pick.value === "own") Code.show(true); solve([i]); };
    const card = el("article", { className: "panel" });
    card.style.setProperty("--c", `var(--m${i % 4})`);
    const head = el("header"); head.append(el("span", { className: "badge", textContent: LETTER[i] || i + 1 }), pick, el("span", { className: "set" }));
    card.append(head, el("canvas", { ariaLabel: "Search in progress" }), el("div", { className: "gauge", hidden: K !== "harvest" && K !== "network" }), el("div", { className: "now" }),
      el("p", { className: "note" }), el("p", { className: "picture" }),
      el("div", { className: "ptools" },
        el("details", {}, el("summary", { textContent: "Settings" }), el("div", { className: "knobs" })),
        ...(REPLAY ? [] : [el("button", { className: "how guidebtn", title: "Its idea, and its rule as equations beside the Python", onclick: () => { guidePick = i; guide(); $("guide").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" }); } }, "How it works")]),
        ...(REPLAY || K !== "network" ? [] : [el("button", { className: "how", title: "Train the same method from 8 other first weights and shade where their answers differ", onclick: () => ensemble(i) }, el("span", { className: "long", textContent: "8 runs: where unsure?" }), el("span", { className: "short", textContent: "8 runs" }))])));
    return card;
  }));
  for (let i = 0; i < many; i++) if (!REPLAY) knobs(i); else panel(i).querySelector("select").disabled = true;
}
const panel = i => $("panels").children[i];
async function ensemble(i) { // the same method from 8 first weights: where their answers differ, the network does not know
  const s = S[K], R = s.runs[i], note = panel(i).querySelector(".note"); if (!R || !Engine.ready) return say("Wait until this run has finished and Python is ready.");
  const fields = [], spec = s.draft || s.spec; let done = 0;
  note.textContent = "Training 8 runs…"; note.classList.add("over");
  await Promise.all(Array.from({ length: 8 }, async (_, k) => { // as many at once as there are Pythons
    const r = await Engine.run({ op: "solve", problem: spec, method: s.methods[i], source: s.methods[i] === "own" ? s.code : undefined, budget: s.budget, seed: s.seed + k + 1, params: s.params[i] });
    const x = [...r.frames].reverse().find(f => f.x)?.x; if (x) fields[k] = netField(s.P, x, 56);
    note.textContent = `Training 8 runs: ${++done} done…`;
  }));
  if (s.runs[i] !== R) return; // the panel changed meanwhile
  R._ens = fields.filter(Boolean); note.textContent = "Flat map, shaded where the 8 runs disagree: there the network does not know. Pale: all 8 agree.";
  if (!s.flat) { s.flat = true; about(); shown = []; } refresh();
}
/* ---- how the four methods work: their idea, and their rule as equations beside the Python that does it ---- */
let guidePick = 0;
function guide() {
  const box = $("gcard"); if (!box || REPLAY || !catalog?.guide) return;
  const s = S[K]; guidePick = Math.min(guidePick, s.methods.length - 1);
  $("gtabs").replaceChildren(...s.methods.map((key, i) => {
    const b = el("button", { role: "tab", ariaSelected: String(i === guidePick) }, el("span", { className: "badge", textContent: LETTER[i] || i + 1 }), el("span", { textContent: info(key).title }));
    b.style.setProperty("--c", `var(--m${i % 4})`); b.onclick = () => { guidePick = i; guide(); }; return b;
  }));
  const key = s.methods[guidePick], m = info(key);
  if (key === "own") return box.replaceChildren(el("p", { textContent: "Your own code: open “Your method” to read and change it." }));
  let g = catalog.guide[K]?.[key];
  if (!g) return box.replaceChildren(el("p", { className: "small", textContent: "No explanation for this method yet." }));
  const tree = g.tree && Tree.node(g.tree), net = tree && !g.rule;
  if (net) g = { problem: tree.problem, fix: tree.fix, price: tree.price + (tree.note ? ` ${tree.note}` : ""), rule: tree.rule, tree: g.tree };
  const from = net && tree.parents.length ? tree.parents.map(k => Tree.node(k).title).join(" and ") : "", dot = i => el("i", { className: "dot", style: `background:var(--m${i})` });
  box.replaceChildren(
    el("header", {}, el("h3", { textContent: m.title }), el("p", { className: "picture", textContent: net ? tree.picture : m.picture }),
      ...(catalog.families?.[m.family] ? [el("p", { className: "small", textContent: catalog.families[m.family] })] : [])),
    ...(net ? Tree.parts(tree, false) : [el("dl", { className: "fixes pfp" },
      ...(g.problem ? [el("dt", {}, dot(0), "Problem"), el("dd", { textContent: g.problem })] : []),
      el("dt", {}, dot(1), "Fix"), el("dd", { className: "fix", textContent: g.fix }),
      el("dt", { textContent: "Price" }), el("dd", { textContent: g.price }))]),
    el("h4", { textContent: "The rule" }),
    ...(from ? [el("p", { className: "small" }, el("span", { className: "key old", textContent: `what ${from} did` }), " → ", el("span", { className: "key new", textContent: `what ${m.title} does instead` }))] : []),
    Tree.ruleBox(g.rule, net ? "Python, as in the editor" : g.tree ? "Python, as in the editor (x for w)" : "Python sketch: the core lines", m.title, g.cast),
    el("p", { className: "small", textContent: "Point at or tap a symbol to see what it is: it lights up in both columns." }),
    ...(g.tree ? [el("p", {}, el("button", { textContent: `Where ${Tree.node(g.tree).title} comes from, and what it fixed`, onclick: () => Tree.goto(g.tree) }))] : []));
}
function knobs(i) {
  const s = S[K], key = s.methods[i], box = panel(i).querySelector(".knobs"), m = info(key), own = s.params[i];
  panel(i).querySelector("details").hidden = !m.params.length;
  panel(i).querySelector(".picture").textContent = m.picture; guide();
  box.replaceChildren(...m.params.map(p => {
    const id = `knob-${i}-${p.name}`, value = own[p.name] ?? p.default, row = el("div", { className: "knob" });
    row.append(el("label", { htmlFor: id, textContent: p.label }));
    if (p.choices.length) {
      const pick = el("select", { id }); pick.append(...p.choices.map(c => el("option", { value: c, textContent: c }))); pick.value = value;
      pick.onchange = () => { own[p.name] = pick.value; solve([i]); }; row.append(pick); return row;
    }
    const fwd = v => p.log ? Math.log(v / p.low) / Math.log(p.high / p.low) : (v - p.low) / (p.high - p.low), inv = u => p.log ? p.low * (p.high / p.low) ** u : p.low + u * (p.high - p.low);
    const out = el("output"), bar = el("input", { id, type: "range", min: 0, max: 1, step: .005, value: fwd(value) });
    const tell = v => out.textContent = p.integer ? Math.round(v) : +v.toPrecision(2); tell(value);
    bar.oninput = () => tell(inv(+bar.value));
    bar.onchange = () => { const v = inv(+bar.value); own[p.name] = p.integer ? Math.round(v) : +v.toPrecision(3); solve([i]); };
    row.append(out, bar); return row;
  }));
}

/* ---- solving ---- */
const empty = s => s.runs.flatMap((r, i) => r || s.failed[i] ? [] : [i]); // a method that failed waits until its code changes
async function solve(which = [0, 1, 2, 3], describe = false) {
  save(); if (REPLAY) return;
  const mine = ++job, s = S[K], kind = K;
  if (!Engine.ready) { say("The Python engine is still starting. Your change runs as soon as it is up."); solve.queued = [which, describe || solve.queued?.[1]]; return; }
  say(""); status("Solving", "loading");
  try {
    if (describe) { const P = await Engine.ask({ op: "describe", problem: s.spec }); if (mine !== job) return; s.P = P; s.failed = []; s.runs = [null, null, null, null]; which = [0, 1, 2, 3]; about(); if (s.fresh) { s.fresh = false; s.draft = null; buildFields(); } drawEditor(); }
    // slots left empty by a run that was overtaken are filled as well
    which = [...new Set([...which, ...empty(s)])];
    const one = async i => { // all four go out together, each shown as soon as it is back
      const own = s.methods[i] === "own", ask = { op: "solve", problem: s.spec, method: s.methods[i], budget: s.budget, seed: s.seed, params: s.params[i] }; let R;
      if (own) {
        ask.source = s.code;
        try { R = await Engine.run(ask); } catch (e) { if (mine !== job || kind !== K) return; s.runs[i] = null; s.failed[i] = e.message; Code.failed(e.message); refresh(); return; }
      } else R = await Engine.ask(ask);
      if (mine !== job || kind !== K) return;
      s.failed[i] = null; if (own) Code.learn(R, i);
      s.runs[i] = R; top_ = longest(); restart(); refresh();
    };
    await Promise.all([...which.filter(i => s.methods[i] === "own"), ...which.filter(i => s.methods[i] !== "own")].map(one)); // your code first in the queue
    status("Ready", "idle"); Code.verdict();
  } catch (e) { if (mine === job) { say(e.message[0].toUpperCase() + e.message.slice(1)); status("Ready", "idle"); } }
}
function say(text) { $("message").textContent = text; }
function restart() { clock = calm ? 1 : 0; playing = !calm; shown = []; }
function refresh() { shown = []; charts(); score(); paint(); }

/* ---- playback ---- */
function tick(now) {
  if (Tree.on) { lastTick = now; Tree.tick(now); return requestAnimationFrame(tick); }
  if (Game.on || !S[K]) { lastTick = now; Game.tick(now); return requestAnimationFrame(tick); }
  const dt = Math.min(.1, (now - lastTick) / 1000); lastTick = now;
  const live = runs().some(Boolean), space = live && solid() && !document.hidden && stageSeen;
  if (playing && live) { clock = Math.min(1, clock + dt * +$("speed").value / 11); if (clock >= 1) { playing = false; shown = []; } }
  if (space && !calm && !GL.touched) GL.view.sway = .22 * Math.sin(now / 5200);
  moving = space && (GL.turning || (!calm && (!GL.touched || GL.flying())));
  if (playing || moving || GL.turning) paint(); GL.turning = false;
  requestAnimationFrame(tick);
}
function paint() {
  const s = S[K]; if (Game.on || Tree.on || !s || !s.P) return;
  const e = effortAt(clock);
  $("play").classList.toggle("paused", !playing); $("play").ariaLabel = playing ? "Pause" : "Play";
  $("time").value = clock * 1000; $("spent").textContent = `${num(e)} ${e === 1 ? unit().replace(/s$/, "").replace(/ies$/, "y") : unit()}`;
  [...$("panels").children].forEach((card, i) => {
    const R = s.runs[i], canvas = card.querySelector("canvas"), tag = R ? frameAt(R, e) : -1;
    if (shown[i] === tag) { if (moving) stage3d(canvas, s.P, R, tag, i); return; } shown[i] = tag;
    card.querySelector(".set").textContent = setting(i);
    const [g, w, h] = fit(canvas, solid() && innerWidth > 640 ? .6 : ratio(s.P), solid()), now = card.querySelector(".now"), note = card.querySelector(".note");
    if (!R) { g.fillStyle = C.plane; g.fillRect(0, 0, w, h); const bad = s.failed[i]; now.textContent = bad ? "Stopped by an error" : "Working"; note.textContent = bad || ""; note.classList.toggle("over", !!bad); return; }
    stage3d(canvas, s.P, R, tag, i) || DRAW[K](g, w, h, s.P, R, tag, C.m[i % 4]);
    const f = R.frames[tag], over = tag === R.frames.length - 1;
    const won = clock >= 1 && winner() === i, left = el("span", { textContent: over && !(K === "network" && s.P.measures) ? R.score : figure(f, R, tag) });
    if (won) left.append(el("span", { className: "won", textContent: "Best of the four" }));
    now.replaceChildren(left, el("span", { textContent: over ? `${num(R.effort)} used` : "" }));
    note.classList.toggle("over", over); note.textContent = f.n ? f.n[0].toUpperCase() + f.n.slice(1) : "";
    if (K === "network") {
      const u = carried(R, "u", tag); card.querySelector(".gauge").innerHTML = (u || S[K].P.sizes.slice(1).map(() => 0)).map((v, l, all) => `<span>${l === all.length - 1 ? "Output" : `Layer ${l + 1}`}</span><i><b style="width:${v ? Math.max(0, Math.min(100, (Math.log10(v) + 5) * 20)) : 0}%"></b></i>`).join("");
    }
    if (K === "harvest") {
      const v = f.x || { v: 0, l: 0 };
      card.querySelector(".gauge").innerHTML = `<span>Collected</span><i><b style="width:${100 * v.v / s.P.total}%"></b></i><span>Battery</span><i class="batt"><b style="width:${100 * v.l}%"></b></i>`;
    }
  });
  document.querySelectorAll(".head").forEach(line => { const x = line.dataset; const u = +x.a + clock * (x.b - x.a); line.setAttribute("x1", u); line.setAttribute("x2", u); });
  heads(e);
}
function stage3d(canvas, P, R, k, i) { // false when this panel is drawn flat
  if (!solid() || !GL.ready()) return false;
  GL.draw(canvas.getContext("2d"), canvas.clientWidth, canvas.clientHeight, K, P, R, k, C.m[i % 4], i, performance.now() / 1000); return true;
}
const tie = cost => K === "landscape" ? 1e-3 : K === "network" ? .01 : Math.abs(cost) * 2e-3 + 1e-6; // closer than this is equally good
function winner() { // the best valid result; between equals, the one that got there first
  const all = runs().map((R, i) => ({ R, i })).filter(q => q.R && q.R.cost != null && !/^(No way|Hits)/.test(q.R.score)); if (!all.length || runs().some((R, i) => !R && !S[K].failed?.[i])) return -1;
  const low = Math.min(...all.map(q => q.R.cost)), slack = tie(low), first = q => q.R.solvedAt ?? q.R.effort;
  const near = all.filter(q => q.R.cost <= low + slack).sort((a, b) => first(a) - first(b)); return near.length > 1 && first(near[0]) === first(near[1]) ? -1 : near[0].i;
}
function figure(f, R, k) {
  if (K === "maze") { const near = R._near[k]; return near === 0 ? `Exit found, path ${f.b ?? ""}` : near == null ? "Exit not reached yet" : `${num(near)} steps left at best`; }
  if (f.b == null) return "Building the first solution";
  if (K === "network") { const m = f.m || carriedM(R, k); return `Loss ${f.c >= 100 ? "far too high" : f.c < 1e-4 ? "below 0.0001" : +f.c.toPrecision(2)}${m ? `, held-out Dice ${m.dice}, ${m.of != null ? `found ${m.found} of ${m.of} positives` : `recall ${Math.round(100 * m.recall)}%`}` : f.ok != null ? `, ${Math.round(100 * f.ok)}% right` : ""}`; }
  if (K === "harvest") return `Best ${num(S[K].P.total - f.b)} of ${num(S[K].P.total)}`;
  return K === "tsp" || K === "flight" ? `Best ${f.b >= 100 ? num(f.b) : f.b.toFixed(1)}${K === "flight" ? " m" : ""}` : `Best ${f.b.toPrecision(3)}`;
}

const carriedM = (R, k) => { for (let j = k; j >= 0; j--) if (R.frames[j].m) return R.frames[j].m; return null; }; // the last report before frame k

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
    network: P.measures ? ["Loss over all points", "Solid: the training points. Dashed: the held-out points, which the training never sees. Both axes are logarithmic; lower is better.", "Does the network mean what it says?", "Held-out points in ten bins of confidence. An honest network is right 90% of the time when it says 90%: on the diagonal. Number: the calibration error now, and after temperature scaling."] :
      ["Loss over all points", P.test ? "Measured now and then for this chart, against examples seen; dashed: held-out points. Both axes are logarithmic; lower is better." : "Measured now and then for this chart, against examples seen. Both axes are logarithmic; lower is better.", "How far the weights travelled", "All methods start on the left, from the same random weights. A line that runs level goes far without learning; one that drops early found something good close by."],
    maze: ["Steps left to the exit", "Closest the method has come, along the real corridors, against effort (logarithmic).", "What the compass says against the truth", "Down is closer as the crow flies, left is closer along the corridors. In a trap, the way left first goes up."],
    flight: ["Cost of the best flight", "Metres flown plus climbing, with a heavy price for every metre inside a building. The dashed line is the best flight known.", "Flights tried, by distance from the best one", "Left is close to the best known path. A flight stuck in a wall sits high up and cannot move left without a jump."],
    tsp: ["Length of the best tour", "Against effort (logarithmic). The dashed line is the best tour known.", "Tours visited, by likeness and length", "Left means sharing more roads with the best known tour. Good tours resemble each other, so the cloud slopes like a valley."],
    harvest: ["Value collected", "Best trip so far, against effort (logarithmic). The dashed line is the best trip known.", "Trips visited, by likeness and value missed", "Left means visiting mostly the same sites as the best known trip; down means less value left behind."],
  }[K];
  $("c1t").textContent = words[0]; $("c1s").textContent = words[1]; $("c2t").textContent = words[2]; $("c2s").textContent = words[3];

  const floor = P.kind === "landscape" ? Math.min(0, ...live.flatMap(([R]) => R.cost ?? 0)) : 0, low = Math.min(P.optimum ?? floor, floor);
  const value = (R, k) => { const f = R.frames[k]; if (K === "maze") return R._near[k]; if (f.b == null) return null; return K === "harvest" ? P.total - f.b : K === "landscape" ? Math.max(1e-6, f.b - low) : K === "network" ? Math.max(1e-5, f.c) : f.b; };
  const series = live.map(([R, i]) => [i, R.frames.map((f, k) => [Math.max(from_(), f.e), value(R, k)]).filter(p => p[1] != null), R]);
  const all = series.flatMap(([, pts]) => pts.map(p => p[1])).concat(P.reference != null && K !== "landscape" && K !== "maze" ? [K === "harvest" ? P.total - P.reference : P.reference] : []);
  if (!all.length) { $("chart1").replaceChildren(sv("text", { x: 12, y: 30 }, "No method has produced anything to measure yet.")); return valley(live); }
  let lo = Math.min(...all), hi = Math.max(...all), y, yt;
  if (K === "landscape" || K === "network") { lo = Math.max(1e-6, lo); if (K === "network") hi = Math.min(hi, 5); hi = Math.max(hi, lo * 10); y = v => Math.min(1, Math.log(v / lo) / Math.log(hi / lo)); yt = decades(lo, hi); }
  else { if (K === "maze") lo = 0; if (K === "tsp" || K === "flight") hi = Math.min(hi, lo * 2.6); const pad = (hi - lo) * .04 || 1; lo -= K === "maze" ? 0 : pad; hi += pad; y = v => Math.min(1, (v - lo) / (hi - lo)); yt = nice(lo, hi); }
  const x = e => Math.log(e / from_()) / Math.log(top_ / from_()), A = axes($("chart1"), x, y, decades(from_(), top_), yt, unit()), svg = $("chart1");
  svg.setAttribute("aria-label", `${words[0]}: ${live.map(([R]) => `${R.title} ${R.score}`).join(", ")}`);
  if (P.reference != null && (K === "tsp" || K === "harvest" || K === "flight")) { const v = K === "harvest" ? P.total - P.reference : P.reference; svg.append(sv("line", { x1: A.m.l, x2: A.w - A.m.r, y1: A.Y(v), y2: A.Y(v), stroke: "var(--ink)", "stroke-width": 1.5, "stroke-dasharray": "5 4" })); }
  const ends = [];
  for (const [i, pts] of series) {
    if (!pts.length) continue;
    let d = `M${A.X(pts[0][0])},${A.Y(pts[0][1])}`; for (const p of pts.slice(1)) d += `H${A.X(p[0]).toFixed(1)}V${A.Y(p[1]).toFixed(1)}`;
    svg.append(sv("path", { d, fill: "none", stroke: `var(--m${i % 4})`, "stroke-width": 2, "stroke-linejoin": "round" }));
    const R = series.find(q => q[0] === i)[2], held = K === "network" && P.test ? R.frames.filter(f => f.t != null).map(f => [Math.max(from_(), f.e), Math.max(1e-5, f.t)]) : [];
    if (held.length > 1) { let t = `M${A.X(held[0][0])},${A.Y(held[0][1])}`; for (const q of held.slice(1)) t += `L${A.X(q[0]).toFixed(1)},${A.Y(q[1]).toFixed(1)}`; svg.append(sv("path", { d: t, fill: "none", stroke: `var(--m${i % 4})`, "stroke-width": 1.5, "stroke-dasharray": "5 4", opacity: .9 })); }
    const e = pts[pts.length - 1]; ends.push({ i, x: A.X(e[0]) + 11, y: A.Y(e[1]) });
  }
  spread(ends, A); ends.forEach(e => badge(svg, e.x, e.y, e.i));
  const head = sv("line", { class: "head", y1: A.m.t, y2: A.h - A.m.b, stroke: "var(--ink)", "stroke-width": 1 }); head.dataset.a = A.m.l; head.dataset.b = A.w - A.m.r; svg.append(head);
  hover(svg, px => { const e = effortAt(Math.max(0, Math.min(1, (px - A.m.l) / (A.w - A.m.l - A.m.r)))); return `<b>${num(e)} ${esc(unit())}</b><br>` + series.map(([i, pts, R]) => { const p = pts.filter(q => q[0] <= e).pop(); return `${LETTER[i]} ${esc(label(R, i))}: ${p ? shortNum(+p[1].toPrecision(4)) : "nothing yet"}`; }).join("<br>"); });
  valley(live);
}
function spread(ends, A) { // keep the letters at the line ends apart
  ends.sort((a, b) => a.y - b.y);
  for (let r = 0; r < 8; r++) for (let i = 1; i < ends.length; i++) { const a = ends[i - 1], b = ends[i], gap = 19 - (b.y - a.y); if (gap > 0 && Math.abs(a.x - b.x) < 19) { a.y -= gap / 2; b.y += gap / 2; } }
  for (const e of ends) e.y = Math.max(A.m.t + 8, Math.min(A.h - A.m.b - 4, e.y));
}
let headDots = [];
function reliability(live) { // confidence against share right, on the held-out points, at the end of each run
  const rows = [], svg = $("chart2"), A = axes(svg, v => (v - .5) / .5, v => v, [.5, .6, .7, .8, .9, 1], [0, .25, .5, .75, 1], "confidence the network states"); headDots = [];
  svg.setAttribute("aria-label", $("c2t").textContent);
  svg.append(sv("line", { x1: A.X(.5), y1: A.Y(.5), x2: A.X(1), y2: A.Y(1), stroke: "var(--soft)", "stroke-dasharray": "4 4" }));
  live.forEach(([R, i], n) => {
    const m = [...R.frames].reverse().find(f => f.m?.bins)?.m; if (!m) return rows.push(el("li", {}, el("b", { textContent: LETTER[i], style: `color:var(--m${i % 4})` }), ` ${R.title}: stopped before the end, no calibration measured`));
    // a bin with only a few points says little: it is drawn, but small and not joined
    const pts = m.bins.filter(b => b[2]).map(b => [A.X(b[0]), A.Y(b[1]), b[2]]), c = `var(--m${i % 4})`, solid = pts.filter(p => p[2] >= 5);
    if (solid.length > 1) svg.append(sv("polyline", { points: solid.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" "), fill: "none", stroke: c, "stroke-width": 2, "stroke-opacity": .8 }));
    pts.forEach(p => svg.append(sv("circle", { cx: p[0], cy: p[1], r: 2 + Math.sqrt(p[2]) * .6, fill: c, "fill-opacity": p[2] >= 5 ? .7 : .25, stroke: "var(--bg)", "stroke-width": 1.5 })));
    rows.push(el("li", {}, el("b", { textContent: LETTER[i], style: `color:var(--m${i % 4})` }), ` ${R.title}: ${m.ece} → ${m.eceT} after dividing by T = ${m.temp}`));
  });
  let key = svg.parentNode.querySelector(".ecekey"); if (!key) { key = el("ul", { className: "ecekey" }); svg.after(key); }
  key.replaceChildren(el("li", { className: "small", textContent: "Calibration error (ECE), as is → after temperature scaling:" }), ...rows);
}
function valley(live) {
  if (K === "network" && S[K].P.measures) return reliability(live);
  $("chart2").parentNode.querySelector(".ecekey")?.remove();
  const all = live.flatMap(([R]) => R.frames.filter(f => f.d != null && f.h != null).map(f => [f.d, f.h])); headDots = [];
  const svg = $("chart2"); if (!all.length) { svg.replaceChildren(sv("text", { x: 12, y: 30 }, K === "maze" ? "The exit cannot be reached, so there is nothing to measure against." : "Nothing to show for these methods.")); return; }
  const sorted = all.map(p => p[1]).sort((a, b) => a - b), lo = K === "maze" ? 0 : Math.min(0, sorted[0]) < 0 ? sorted[0] : K === "tsp" || K === "flight" ? sorted[0] * .97 : 0, hi = (K === "tsp" || K === "flight" ? sorted[sorted.length * .9 | 0] : K === "network" ? Math.min(2, sorted.at(-1)) : sorted[sorted.length - 1]) || 1, xm = Math.max(...all.map(p => p[0])) || 1;
  const root = K === "landscape" || K === "network", y = v => { const u = Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1))); return root ? Math.sqrt(u) : u; };
  const yt = root ? [0, .05, .25, .6, 1].map(u => +(lo + u * (hi - lo)).toPrecision(2)).filter(v => v <= hi) : nice(lo, hi);
  const xl = { landscape: "distance to the lowest point (share of the map)", network: "distance from the first weights", flight: "average distance from the best known path (m)", maze: "true steps to the exit", tsp: "share of roads not in the best known tour", harvest: "difference from the best known set of sites" }[K];
  const A = axes(svg, v => v / xm, y, nice(0, xm), yt, xl);
  svg.setAttribute("aria-label", $("c2t").textContent);
  for (const [R, i] of live) {
    const pts = R.frames.map((f, k) => f.d != null && f.h != null ? [A.X(f.d), A.Y(f.h), k] : null).filter(Boolean); if (!pts.length) continue;
    const c = `var(--m${i % 4})`;
    // a line suggests a walk; methods that jump between unrelated solutions get dots only
    if (!["random", "genetic", "ants", "policy_gradient", "pso", "cma_es", "bfs", "dfs", "dijkstra", "astar", "greedy", "q_learning", "tree", "tree_polish", "multistart"].includes(R.method) && !(R.method === "own" && R.frames.some(f => f.p || f.s)) && !(K === "maze" && ["hill_climb", "annealing"].includes(R.method))) svg.append(sv("path", { d: "M" + pts.map(p => p[0].toFixed(1) + "," + p[1].toFixed(1)).join("L"), fill: "none", stroke: c, "stroke-width": 1.5, "stroke-opacity": .6, "stroke-linejoin": "round" }));
    else { const g = sv("g", { fill: c, "fill-opacity": .5 }); pts.forEach(p => g.append(sv("circle", { cx: p[0].toFixed(1), cy: p[1].toFixed(1), r: 2 }))); svg.append(g); }
    headDots.push({ R, pts, g: badge(svg, pts[0][0], pts[0][1], i) });
  }
  hover(svg, (px, py) => { let near = null; for (const h of headDots) for (const p of h.pts) { const d = (p[0] - px) ** 2 + (p[1] - py) ** 2; if (d < 400 && (!near || d < near.d)) near = { d, h, p }; } if (!near) return ""; const f = near.h.R.frames[near.p[2]]; return `<b>${esc(near.h.R.title)}</b><br>after ${num(f.e)} ${esc(unit())}<br>${esc(f.n || "")}`; });
}
function heads(e) { for (const { R, pts, g } of headDots) { const k = frameAt(R, e); let p = pts[0]; for (const q of pts) { if (q[2] > k) break; p = q; } g.setAttribute("transform", `translate(${p[0]},${p[1]})`); } }
function saveChart(svg, name, png) { // the chart with its colours written in, as SVG or PNG
  const css = getComputedStyle(document.documentElement), copy = svg.cloneNode(true), [w, h] = [svg.clientWidth || 600, svg.clientHeight || 300];
  copy.setAttribute("xmlns", NS); copy.setAttribute("width", w); copy.setAttribute("height", h);
  const fill = v => v && v.includes("var(") ? v.replace(/var\((--[\w-]+)\)/g, (_, n) => css.getPropertyValue(n).trim()) : v;
  copy.querySelectorAll("*").forEach(e => { for (const a of ["stroke", "fill", "style"]) if (e.getAttribute(a)) e.setAttribute(a, fill(e.getAttribute(a))); if (e.tagName === "text" && !e.getAttribute("fill")) e.setAttribute("fill", css.getPropertyValue("--soft").trim()); });
  copy.insertBefore(sv("rect", { width: w, height: h, fill: css.getPropertyValue("--bg").trim() }), copy.firstChild); copy.setAttribute("font-family", "Hanken Grotesk, system-ui, sans-serif"); copy.setAttribute("font-size", "12");
  const text = new XMLSerializer().serializeToString(copy), down = (url, ext) => Object.assign(document.createElement("a"), { href: url, download: `${name}.${ext}` }).click();
  if (!png) return down(URL.createObjectURL(new Blob([text], { type: "image/svg+xml" })), "svg");
  const img = new Image(); img.onload = () => { const c = document.createElement("canvas"); c.width = w * 2; c.height = h * 2; const g = c.getContext("2d"); g.scale(2, 2); g.drawImage(img, 0, 0); down(c.toDataURL("image/png"), "png"); };
  img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(text);
}
document.querySelectorAll(".charts figure").forEach((fig, i) => fig.querySelector("figcaption").append(el("span", { className: "saves" },
  el("button", { className: "link", textContent: "PNG", onclick: () => saveChart(fig.querySelector("svg"), `${TAB[K]}-${i ? "second" : "progress"}-chart`, true) }),
  el("button", { className: "link", textContent: "SVG", onclick: () => saveChart(fig.querySelector("svg"), `${TAB[K]}-${i ? "second" : "progress"}-chart`, false) }))));
function hover(svg, text) {
  svg.onpointermove = ev => { const b = svg.getBoundingClientRect(), t = text(ev.clientX - b.left, ev.clientY - b.top), tip = $("tip"); tip.hidden = !t; if (!t) return; tip.innerHTML = t; tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, ev.clientX + 14) + "px"; tip.style.top = Math.max(8, ev.clientY - tip.offsetHeight - 10) + "px"; };
  svg.onpointerleave = () => $("tip").hidden = true;
}

function score() {
  $("score").replaceChildren(...S[K].runs.map((R, i) => {
    if (!R) return el("tr", {}, el("td", { textContent: S[K].failed?.[i] ? `My method: ${S[K].failed[i]}` : "Working", colSpan: 5 }));
    const b = el("span", { className: "badge", textContent: LETTER[i] || i + 1 }); b.style.setProperty("--c", `var(--m${i % 4})`);
    const cells = [el("td", {}, b, label(R, i)), el("td", { textContent: R.score }), el("td", { textContent: num(R.effort) }), el("td", { textContent: R.solvedAt ? num(R.solvedAt) : "Not reached" }), el("td", { textContent: R.reason[0].toUpperCase() + R.reason.slice(1) })];
    ["Method", "Result", "Effort used", "Good answer after", "Why it stopped"].forEach((t, k) => cells[k].dataset.l = t);
    return el("tr", {}, ...cells);
  }));
}

/* ---- averages over many seeds ---- */
function averages() {
  const rows = bench && bench[K]; $("averages").hidden = !rows; if (!rows) return;
  const surface = K === "landscape", cols = Object.keys(Object.values(rows)[0]), title = k => ({ low: "Spiral, rate 10 times too low", high: "Spiral, rate 10 times too high" })[k] || (REPLAY ? k : catalog.presets[K][k] || k);
  $("avt").textContent = surface ? "No method wins everywhere" : { network: "With the right rate they all learn. The rate is the hard part", flight: "One finds the way, the other shapes it", maze: "Knowing the map beats learning it", tsp: "On tours, most serious methods end up close", harvest: "Greed costs about a quarter of the harvest" }[K];
  $("avs").textContent = surface ? `Share of ${bench.seeds} runs, each from a different random start, that reached the lowest point within 3,000 evaluations.`
    : { network: `Share of ${bench.seeds} runs, each from other first weights, that brought the loss below 0.1 within 30,000 examples. Below it, the examples that took (median). Each optimizer keeps one rate for all five problems, chosen in a separate sweep.`, flight: `Average quality over ${bench.seeds} runs: cost of the best known flight divided by the cost found, 0 if it hits a building. Below it, evaluations used.`, maze: `Average quality over ${bench.seeds} runs: shortest path divided by the path found, 0 if none. Below it, cells examined.`, tsp: `Average quality over ${bench.seeds} runs: best known length divided by the length found. Below it, evaluations used.`, harvest: `Average share of the best known harvest over ${bench.seeds} runs. Below it, evaluations used.` }[K];
  const dark = C.dark, table = $("matrix"); table.replaceChildren();
  const head = el("tr", {}, el("th", { textContent: "" }), ...cols.map(c => el("th", { textContent: title(c), scope: "col" })));
  const mean = r => Object.values(r).reduce((a, v) => a + (surface ? v : v[0]), 0);
  const body = Object.entries(rows).sort((a, b) => mean(b[1]) - mean(a[1])).map(([key, row]) => el("tr", {}, el("th", { textContent: (info(key)?.title || key), scope: "row" }), ...cols.map(c => {
    if (row[c] === undefined) return el("td"); // not measured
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
function commit(now) { S[K].lab = S[K].note = null; labs(); // the drawing changed: remember it for undo, then solve once the hand rests
  const s = S[K];
  if (K !== "landscape" && s.spec.preset) Object.assign(s.draft, { title: { network: "Your points", flight: "Your city", maze: "Your maze", tsp: "Your cities", harvest: "Your sites" }[K], hint: "" });
  s.spec = structuredClone(s.draft); $("preset").value = ""; clearTimeout(commit.wait); commit.wait = setTimeout(() => solve([0, 1, 2, 3], true), now ? 0 : 450);
}
function remember() { const s = S[K]; s.undo.push(JSON.stringify(editable())); if (s.undo.length > 60) s.undo.shift(); }
function undo() { const s = S[K]; if (!s.undo.length) return; s.draft = JSON.parse(s.undo.pop()); buildFields(); drawEditor(); commit(true); }
async function replace(ask) { // a whole new problem from the engine
  if (!Engine.ready) return say("The Python engine is still starting. Try again in a moment.");
  status("Building", "loading");
  try { const P = await Engine.ask(ask); remember(); const s = S[K]; s.spec = P.spec; if (P.kind !== K) { const k = P.kind; S[k].undo.push(JSON.stringify(S[k].draft || S[k].P.spec)); S[k].draft = P.spec; S[k].spec = P.spec; S[k].P = P; S[k].runs = [null, null, null, null]; location.hash = TAB[k]; return; } s.draft = P.spec; buildFields(); drawEditor(); commit(true); }
  catch (e) { say(e.message[0].toUpperCase() + e.message.slice(1)); status("Ready", "idle"); }
}
function buildEditor() {
  const s = S[K];
  $("preset").replaceChildren(el("option", { value: "", textContent: "My own", hidden: true }), ...Object.entries(catalog.presets[K]).map(([v, t]) => el("option", { value: v, textContent: t })));
  $("preset").value = s.spec.preset || "";
  $("budget").replaceChildren(...[...new Set([200, 1000, 3000, 5000, 10000, 20000, 40000, 100000, s.budget])].sort((a, b) => a - b).map(b => el("option", { value: b, textContent: num(b) }))); $("budget").value = s.budget; $("seed").value = s.seed;
  const sets = { network: [["1", "Light"], ["0", "Dark"], ["cut", "Remove"]], flight: [["add", "Add or move"], ["cut", "Remove"]], landscape: [["start", "Move start"]], maze: [["#", "Wall"], [".", "Floor"], ["~", "Mud"], ["S", "Start"], ["E", "Exit"]], tsp: [["add", "Add or move"], ["cut", "Remove"]], harvest: [["add", "Add or move"], ["cut", "Remove"]] }[K];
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
  } else if (K === "network") {
    const pick = (id, options, value, set) => { const s = el("select", { id }, ...options.map(([v, t]) => el("option", { value: v, textContent: t }))); if (![...s.options].some(o => o.value === value)) s.prepend(el("option", { value, textContent: value.replaceAll(",", ", ") })); s.value = value; if (set) s.onchange = () => { remember(); set(s.value); commit(true); }; return s; };
    const hidden = pick("hidden", [["3", "3"], ["8", "8"], ["8,8", "8, 8"], ["16,16", "16, 16"], ["6,6,6,6", "6, 6, 6, 6"]], d.hidden?.join() || S[K].P.sizes.slice(1, -1).join(), v => editable().hidden = v.split(",").map(Number));
    const act = pick("act", [["tanh", "tanh"], ["relu", "ReLU"], ["sigmoid", "sigmoid"]], d.activation || S[K].P.activation, v => editable().activation = v), form = pick("form", [["spiral", "Spiral"], ["moons", "Two moons"], ["island", "Island"]], "spiral"), n = size(20, 400, 160);
    const loss = pick("loss", [["cross-entropy", "Cross-entropy"], ["focal", "Focal"], ["dice", "Dice alone"], ["dice + cross-entropy", "Dice + cross-entropy"]], d.loss || S[K].P.loss || "cross-entropy", v => editable().loss = v);
    box.append(el("p", { className: "small", textContent: "Draw points of either kind, then watch the network learn them." }), el("div", { className: "pair" }, field("Hidden layers", hidden), field("Activation", act)), el("div", { className: "pair" }, field("Loss", loss), el("div")), el("div", { className: "pair" }, field("Shape", form), field("Points", n)),
      random("Random points", n, () => ({ shape: form.value, hidden: hidden.value.split(",").map(Number), activation: act.value })));
  } else if (K === "maze") {
    const n = size(9, 61, 31), loops = el("select", { id: "loops" }, ...[["0", "One path only"], ["0.08", "A few loops"], ["0.25", "Many loops"]].map(([v, t]) => el("option", { value: v, textContent: t }))); loops.value = "0.08";
    box.append(el("div", { className: "pair" }, field("Loops", loops), field("Width", n)), random("Random maze", n, () => ({ loops: +loops.value, mud: +loops.value > .1 ? .15 : 0 })), paste("Paste a maze as text", "# wall, . floor, ~ mud (costs 5), S start, E exit", d.text));
  } else if (K === "flight") {
    const n = size(2, 7, 5), tall = el("input", { id: "tall", type: "range", min: 4, max: 50, step: 1, value: Edit.tall || 25 }), out = el("output", { textContent: `${tall.value} m` });
    tall.oninput = () => { Edit.tall = +tall.value; out.textContent = `${tall.value} m`; const b = d.buildings[Edit.picked]; if (b && !b[5]) { b[4] = Edit.tall; drawEditor(); } };
    tall.onchange = () => { if (d.buildings[Edit.picked]) commit(); };
    const knob = el("div", { className: "knob" }); knob.append(el("label", { htmlFor: "tall", textContent: "Height of the marked or next building" }), out, tall);
    box.append(el("p", { className: "small", textContent: "Seen from above. Drag on free ground to raise a building, drag a building, S or E to move it. Buildings of 50 m reach the ceiling." }), knob, field("Blocks per side", n), random("Random city", n),
      paste("Paste buildings as text", "One per line: x, y, width, depth, height. The city is 100 by 100 m and 50 m high.", d.buildings.map(b => b.join(", ")).join("\n")));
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
  if (K === "network") P.points = d.points;
  if (K === "maze") { const rows = d.text.split("\n"); P.width = rows[0].length; P.height = rows.length; }
  if (K === "tsp" || K === "harvest") { P.points = d.points || s.P.points; P.depot = d.depot; P.values = d.values; P.names = d.names; if (Edit.drag) P.box = Edit.drag.box; }
  return P;
}
function drawEditor() {
  if (REPLAY) return;
  const P = editorView(), c = $("draw"), [g, w, h] = fit(c, ratio(P)), ink = C.ink;
  if (K === "landscape") { const at = surfaceGround(g, w, h, S[K].P), d = editable(); dot(g, ...at(d.start || S[K].P.start), 7, ink, C.bg); }
  else if (K === "flight") townMap(g, w, h, editable(), Edit.picked);
  else if (K === "network") { g.fillStyle = C.plane; g.fillRect(0, 0, w, h); netPoints(g, w, h, P); }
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
    else if (K === "network") {
      delete d.test; // the held-out points belonged to the preset, not to these points
      const [lo, hi] = S[K].P.bounds, p = [lo + Math.max(0, Math.min(1, x / w)) * (hi - lo), hi - Math.max(0, Math.min(1, y / h)) * (hi - lo)], far = q => Math.hypot(q[0] - p[0], q[1] - p[1]) / (hi - lo);
      if (Edit.tool === "cut") { const keep = d.points.filter(q => far(q) > .035); if (keep.length >= 4 && new Set(keep.map(q => q[2])).size === 2) d.points = keep; else say("Keep at least four points, some of each kind."); }
      else if (d.points.length < 600 && (first || d.points.every(q => far(q) > .03))) d.points.push([+p[0].toFixed(3), +p[1].toFixed(3), +Edit.tool]);
    }
    else if (K === "maze") {
      const rows = d.text.split("\n").map(r => [...r]), i = Math.floor(x / w * rows[0].length), j = Math.floor(y / h * rows.length); if (!rows[j] || rows[j][i] === undefined) return;
      const old = rows[j][i], t = Edit.tool; if (/[SEG]/i.test(old)) return;
      if (t === "S" || t === "E") for (const r of rows) for (let k = 0; k < r.length; k++) if ((t === "S" ? /s/i : /[eg]/i).test(r[k])) r[k] = ".";
      rows[j][i] = t; d.text = rows.map(r => r.join("")).join("\n");
    } else if (K === "flight") {
      const px = x / w * 100, py = y / h * 100, B = d.buildings, snap = v => Math.round(v);
      if (first) {
        const end = ["start", "goal"].find(e => Math.hypot(d[e][0] - px, d[e][1] - py) < 5), hit = B.findLastIndex(b => px > b[0] && px < b[0] + b[2] && py > b[1] && py < b[1] + b[3]);
        if (Edit.tool === "cut") { if (hit >= 0) B.splice(hit, 1); Edit.picked = -1; Edit.drag = {}; }
        else if (end) Edit.drag = { end };
        else if (hit >= 0) { Edit.picked = hit; Edit.tall = B[hit][4]; $("tall").value = B[hit][4]; Edit.drag = { i: hit, dx: px - B[hit][0], dy: py - B[hit][1] }; }
        else { B.push([snap(px), snap(py), 1, 1, +$("tall").value, 0]); Edit.picked = B.length - 1; Edit.drag = { i: Edit.picked, from: [snap(px), snap(py)] }; }
      } else if (Edit.drag?.end) { d[Edit.drag.end][0] = Math.max(1, Math.min(99, snap(px))); d[Edit.drag.end][1] = Math.max(1, Math.min(99, snap(py))); }
      else if (Edit.drag?.from) { const [a, b] = Edit.drag.from, q = Math.max(0, Math.min(100, snap(px))), t = Math.max(0, Math.min(100, snap(py))), m = B[Edit.drag.i]; m[0] = Math.min(a, q); m[1] = Math.min(b, t); m[2] = Math.max(1, Math.abs(q - a)); m[3] = Math.max(1, Math.abs(t - b)); }
      else if (Edit.drag?.i >= 0) { const m = B[Edit.drag.i]; m[0] = Math.max(0, Math.min(100 - m[2], snap(px - Edit.drag.dx))); m[1] = Math.max(0, Math.min(100 - m[3], snap(py - Edit.drag.dy))); }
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
  c.onpointerup = c.onpointercancel = () => { if (!down) return; down = false; if (Edit.drag?.from) { const B = editable().buildings, b = B.at(-1); if (b[2] < 3 || b[3] < 3) { B.pop(); Edit.picked = -1; } } Edit.drag = null; drawEditor(); if (S[K].undo.at(-1) === JSON.stringify(editable())) S[K].undo.pop(); else commit(); };
}

/* ---- page ---- */
const KEY = {
  network: ["The sheet is the answer of the network: high where it says light, low where it says dark, and the coloured line is where it cannot decide. Bars: how far the weights of each layer move per step, on a logarithmic scale.", "Pale means the network says light, grey means dark, and the coloured line is where it cannot decide. Bars: how far the weights of each layer move per step, on a logarithmic scale."],
  landscape: ["Dark and deep is good, the flag marks the lowest point. Balls and lines: solutions tried. The small diamond hovers over the best one so far.", "Dark is low, × marks the lowest points. Line or dots: solutions tried. Diamond: best so far. Short arrow: the way down that the gradient reports."],
  flight: ["Coloured line: the flight being looked at, with black beads where it is inside a building. Pale walls reach the ceiling. Cubes: air already searched. Thin branches: the growing tree. The ring is the goal."],
  maze: Array(2).fill("Tinted cells have been examined, outlined ones are waiting. In methods that learn or settle, the tint is the value they hold for each cell. Dots are mud."),
  tsp: ["Coloured line: the tour being looked at. Wide grey line: the best so far. Faint coloured lines: roads the method currently prefers."],
  harvest: ["Circle area shows value, filled ones are collected, the square is the base. The battery bar shows how much of the range the trip uses."],
};
const TOUCH = { landscape: "Click a panel to drop the ball there.", maze: "Click a panel to add or remove a wall." };
/* one-click experiments: a problem, four methods and what to look for */
const LABS = {
  network: [
    ["Inputs out of scale", "One coordinate reaches the network fifty times smaller. Compare the bars and the losses: with one rate for all weights the small input is hardly heard, with a rate per weight it does not matter.", "squeezed", ["sgd", "momentum", "rmsprop", "adam"]],
    ["A slope that fades", "Look at the bars. With SGD each layer closer to the input moves less, with Adam all of them move about as far. That does not decide the race, though: try a few seeds and watch the momentum.", "deep", ["sgd", "momentum", "rmsprop", "adam"]],
    ["Batch of 1, 8, 32 or 128", "The same SGD and the same number of examples: many shaky steps, or a few steady ones. With a batch of 1, some seeds shake the network to pieces.", "spiral", ["sgd", "sgd", "sgd", "sgd"], [{ rate: .3, batch: 1 }, { rate: .3, batch: 8 }, { rate: .3, batch: 32 }, { rate: .3, batch: 128 }]],
    ["Muon with and without a gate", "Our own experiment. Muon turns every direction of a layer up to the same loudness, noise included; the gate turns up only what stands above the measured noise. At a fitting rate (A, B) the two end about level over many seeds. At three times that rate (C, D) the gate ends lower, but above A.", "noisy", ["muon", "noise_muon", "muon", "noise_muon"], [{ rate: .1 }, { rate: .1 }, { rate: .3 }, { rate: .3 }]],
    ["Adam at four rates", "From far too low to far too high, ten times more each. Nothing else you can choose matters as much.", "spiral", ["adam", "adam", "adam", "adam"], [{ rate: .001 }, { rate: .01 }, { rate: .1 }, { rate: 1 }]],
    ["Small lesion", "One point in 25 is positive, as with lesion voxels. Watch held-out Dice and recall in the panels, not the loss: a network can be 96% right and miss the lesion. Then try the focal loss under “Your problem”: it turns down the points the network already gets right, so the few lesion points count for more.", "lesion", ["sgd", "adam", "adamw", "muon"]],
    ["Dice + cross-entropy", "Soft Dice counts the lesion and the healthy tissue as equally important. Alone it gets stuck here: every optimizer settles on “healthy everywhere”, because its slope vanishes once the outputs saturate (switch the loss to “Dice alone” to see it). Added to cross-entropy, as nnU-Net trains, it finds the lesion, except Adam at its default rate (B), which falls into the same trap in most runs; at a third of the rate (C) it did not in any.", "lesion_dice", ["sgd", "adam", "adam", "muon"], [{}, {}, { rate: 0.03 }, {}]],
    ["Learning the wrong labels", "15% of the training labels are flipped, as when annotators disagree; the held-out labels are clean. Look at the calibration chart: all four are less sure than they should be on clean labels (above the diagonal), and dividing by a temperature below 1 fixes most of it. Weight decay (B) does not help here.", "flipped", ["adam", "adamw", "sgd", "lion"], [{}, { decay: 0.1 }, {}, {}]],
    ["Another scanner", "Held-out points from a different scanner: the same shapes, larger and shifted. The training loss goes to zero for everybody; the held-out loss tells who learned a shape that survives the move.", "scanner", ["sgd", "adam", "adamw", "muon"]],
    ["Real data: breast cancer", "569 real cases (Wolberg et al., UCI, CC BY 4.0), squeezed to two numbers. Malignant is light; 169 cases are held out. Watch calibration: a confident model is not always a right one.", "cancer", ["sgd", "adam", "adamw", "muon"]],
    ["Batch of 2, as in 3D MRI", "A 3D scan leaves room in memory for a batch of 1 or 2. Adam with batch 2 (A) is a lottery: in half of our runs it stalled near a loss of 0.1 (change the seed under “Your problem” to see). Adding up the slopes of 8 such batches before each step (B) trains exactly like a batch of 16, every time; clipping each slope to length 1 (C) reached the bottom in every run. SGD with batch 2 (D) copes at a lower rate.", "spiral", ["adam", "adam", "adam", "sgd"], [{ batch: 2 }, { batch: 2, accumulate: 8 }, { batch: 2, clip: 1 }, { batch: 2, rate: 0.3 }]],
    ["A falling rate", "The same Adam and SGD with a constant rate (A, B), and with a short warmup followed by a rate that falls like a cosine to zero (C, D). The falling rate lets them settle at the end instead of rattling around the bottom.", "spiral", ["adam", "sgd", "adam", "sgd"], [{}, {}, { schedule: "warmup + cosine" }, { schedule: "warmup + cosine" }]],
    ["Three new ones", "Lion keeps only the sign, Schedule-Free AdamW averages its own path, Shampoo is Adagrad for whole layers. Against AdamW, on the deep network where slopes fade.", "deep", ["adamw", "lion", "schedule_free", "shampoo"]],
    ["Look ahead or not", "Momentum with its Nesterov version, Adam with its Nesterov version. The difference is real, and small.", "spiral", ["momentum", "nesterov", "adam", "nadam"]],
  ],
  landscape: [
    ["Four learning rates", "The same method four times: too timid, safe, rattling between the walls but fastest, and one notch too far.", "bowl", ["gradient", "gradient", "gradient", "gradient"], [{ rate: .3 }, { rate: 6 }, { rate: 19 }, { rate: 24 }]],
    ["No slope at all", "On flat steps the gradient is exactly zero. Methods that only compare heights do not mind.", "terraces", ["gradient", "adam", "annealing", "cma_es"]],
    ["One start or many", "The cure for false valleys that everybody can afford: start again somewhere else.", "rastrigin", ["gradient", "bfgs", "multistart", "genetic"]],
  ],
  flight: [
    ["Stuck in the wall", "Gradient methods push against the wall for ever. The opening is a few metres to the side.", "window", ["gradient", "adam", "annealing", "tree_polish"]],
    ["Fill, grow or guess", "Three ways to find a hole: search every cube, grow a tree, or send out a swarm.", "window", ["astar", "tree", "pso", "multistart"]],
    ["Bend twice", "Two gaps on opposite sides: a wrong first turn cannot be repaired by small steps.", "slalom", ["bfgs", "multistart", "astar", "tree_polish"]],
  ],
  maze: [
    ["Fewest steps or cheapest", "Breadth-first and greedy walk straight into the mud, which costs five times as much. Dijkstra and A* go around.", "swamp", ["bfs", "greedy", "dijkstra", "astar"]],
    ["Known map or learned map", "A* can look at any cell. Ants and Q-learning have to walk there first.", "labyrinth", ["astar", "dfs", "ants", "q_learning"]],
  ],
  tsp: [
    ["Four starting heats", "Annealing four times, from almost frozen to far too hot. The surprise: over 24 seeds the averages differ by only about one per cent, because all of them end up cold.", "clusters", ["annealing", "annealing", "annealing", "annealing"], [{ heat: .05 }, { heat: .3 }, {}, { heat: 20 }]],
    ["Two opposite ideas", "A greedy tourist who never looks back, against a rubber band that starts with the whole picture.", "italy", ["nearest", "elastic_net", "two_opt", "ants"]],
    ["No map, only distances", "The course matrix: random numbers, different in each direction. Untangling crossings makes no sense here.", "course", ["nearest", "two_opt", "annealing", "ants"]],
  ],
  harvest: [
    ["Two tables, two rules", "Ants and the policy gradient keep the same table of odds. One adds scent, the other follows a derivative.", "sites", ["ants", "policy_gradient", "greedy_value", "random"]],
    ["A longer battery", "With more range the greedy rule catches up, but not all the way.", "long", ["greedy_value", "hill_climb", "annealing", "ants"]],
  ],
};
const GROUPS = { network: [["Why they differ", ["Inputs out of scale", "A slope that fades", "Look ahead or not", "Muon with and without a gate", "Three new ones"]],
  ["Rates and batches", ["Adam at four rates", "A falling rate", "Batch of 1, 8, 32 or 128", "Batch of 2, as in 3D MRI"]],
  ["Medical data", ["Small lesion", "Dice + cross-entropy", "Learning the wrong labels", "Another scanner", "Real data: breast cancer"]]] };
function labs() {
  if (REPLAY) return $("labs").replaceChildren();
  const button = n => {
    const [title, , preset, methods, params] = LABS[K][n], b = el("button", { textContent: title, ariaPressed: String(S[K].lab === n) });
    b.onclick = () => { const s = S[K]; s.lab = n; s.note = null; s.draft = null; s.spec = { kind: K, preset }; s.methods = [...methods]; s.params = structuredClone(params || [{}, {}, {}, {}]); s.budget = catalog.budgets[K]; s.failed = []; buildPanels(); labs(); $("budget").value = s.budget; $("preset").value = preset; solve([0, 1, 2, 3], true).then(() => { if (s === S[K] && s.P.spec) { s.draft = null; buildFields(); drawEditor(); } }); };
    return b;
  };
  const sets = GROUPS[K] || [["Experiments", LABS[K].map(l => l[0])]], index = t => LABS[K].findIndex(l => l[0] === t), on = S[K].lab != null ? LABS[K][S[K].lab][0] : "";
  const box = el("details", { className: "labsbox", open: !narrow.matches || labs.opened }, el("summary", {}, el("b", { textContent: "Experiments" }), el("span", { textContent: on ? ` · ${on}` : ` · ${LABS[K].length} ready to run` })));
  box.ontoggle = () => { labs.opened = box.open; };
  $("labs").replaceChildren(box); box.append(...sets.map(([name, titles]) => el("div", { className: "lgroup", role: "group", ariaLabel: name }, el("span", { textContent: name }), el("div", { className: "lrow" }, ...titles.map(index).filter(n => n >= 0).map(button)))),
    el("div", { className: "lgroup own" }, el("span", { textContent: "Your own" }), el("div", { className: "lrow" }, el("button", { className: "ownbtn", textContent: "Write your own method", onclick: () => Code.show(true) }))));
}
function about() { const P = S[K].P, lab = S[K].lab != null && LABS[K][S[K].lab]; $("title").textContent = P.title; $("hint").textContent = S[K].note || (lab && lab[1]) || P.hint || ""; $("hint").classList.toggle("callout", !!(S[K].note || lab)); $("labname").textContent = lab ? (lab[0] === P.title ? "Experiment" : `Experiment: ${lab[0]}`) : S[K].note ? "From the family tree" : "";  const flat = !solid() || !GL.ready(); $("key").textContent = [KEY[K][flat ? 1 : 0] || KEY[K][0], !flat && "Drag a panel to turn all four.", !REPLAY && TOUCH[K]].filter(Boolean).join(" "); $("flat").hidden = !(K === "landscape" || K === "maze" || K === "network"); $("flat").textContent = S[K].flat ? "3D" : "2D"; $("flat").ariaLabel = S[K].flat ? "Show in 3D" : "Show flat"; }
function show(kind) {
  if (!S[kind].P) { S[kind].loading?.then(() => show(kind)); return; } // its recorded start is still on the way
  Game.close(); Tree.close();
  K = kind; job++; const s = S[K];
  document.querySelectorAll("#tabs a").forEach(a => a.id === "labtab" ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  document.querySelectorAll("#terrains a").forEach(a => KINDS[a.hash.slice(1)] === K ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"));
  buildPanels(); labs(); if (!REPLAY) { buildEditor(); Code.fill(); } say("");
  if (s.P) about(); top_ = longest(); restart(); refresh(); averages(); save();
  if (!REPLAY && (s.stale || empty(s).length)) solve(empty(s), s.stale);
  s.stale = false;
}
const fromHash = () => KINDS[location.hash.slice(1)];

$("play").onclick = () => { if (clock >= 1) { clock = 0; shown = []; } playing = !playing; paint(); };
$("time").oninput = () => { playing = false; clock = $("time").value / 1000; paint(); };
const jump = way => { playing = false; const e = effortAt(clock), next = runs().filter(Boolean).map(R => R.frames[Math.max(0, Math.min(R.frames.length - 1, frameAt(R, e + 1e-6) + way))].e).filter(v => way > 0 ? v > e + 1e-6 : v < e - 1e-6); if (next.length) clock = Math.max(0, Math.min(1, Math.log(Math.max(from_(), way > 0 ? Math.min(...next) : Math.max(...next)) / from_()) / Math.log(top_ / from_()) + 1e-9)); paint(); };
$("back").onclick = () => jump(-1); $("ahead").onclick = () => jump(1);
$("preset").onchange = () => { const s = S[K]; remember(); s.lab = s.note = null; labs(); s.draft = null; s.spec = { kind: K, preset: $("preset").value }; solve([0, 1, 2, 3], true).then(() => { if (s === S[K]) { s.draft = null; buildFields(); drawEditor(); } }); };
$("flat").onclick = () => { S[K].flat = !S[K].flat; about(); shown = []; paint(); save(); };
{ // turning and clicking the panels; one camera serves all of them
  const box = $("panels"); let from = null;
  box.addEventListener("pointerdown", ev => { if (ev.target.tagName !== "CANVAS") return; from = { x: ev.clientX, y: ev.clientY, az: GL.view.az, tilt: GL.view.tilt, moved: false, c: ev.target }; });
  addEventListener("pointermove", ev => {
    if (!from || !solid()) return; const dx = ev.clientX - from.x, dy = ev.clientY - from.y; if (!from.moved && Math.hypot(dx, dy) < 6) return;
    if (!from.moved) { from.moved = true; if (!GL.touched) { GL.touched = true; from.az += GL.view.sway; GL.view.sway = 0; } }
    GL.view.az = from.az - dx * .008; GL.view.tilt = Math.max(.12, Math.min(1.4, from.tilt - dy * .006)); GL.turning = true;
  });
  addEventListener("pointercancel", () => from = null);
  addEventListener("pointerup", ev => { const f = from; from = null; if (!f || f.moved || REPLAY || !TOUCH[K]) return; const b = f.c.getBoundingClientRect(); press((ev.clientX - b.left) / b.width, (ev.clientY - b.top) / b.height, b); });
  function press(u, v, b) {
    const at = solid() && GL.ready() ? GL.pick(u, v, b.width, b.height) : [u, v]; if (!at) return; remember(); const d = editable();
    if (K === "landscape") { const [lo, hi] = S[K].P.bounds; d.start = [lo + at[0] * (hi - lo), lo + (1 - at[1]) * (hi - lo)]; }
    else { const rows = d.text.split("\n").map(r => [...r]), j = at[1] * rows.length | 0, i = at[0] * rows[0].length | 0, old = rows[j][i]; if (/[SEG]/i.test(old)) return; rows[j][i] = old === "#" ? "." : "#"; d.text = rows.map(r => r.join("")).join("\n"); }
    drawEditor(); commit();
  }
  new IntersectionObserver(e => stageSeen = e[0].isIntersecting).observe(box);
}
$("budget").onchange = () => { S[K].budget = +$("budget").value; solve(); };
$("seed").onchange = () => { S[K].seed = Math.max(0, Math.floor(+$("seed").value) || 0); solve(); };
$("run").onclick = () => { S[K].seed = Math.floor(Math.random() * 1e6); $("seed").value = S[K].seed; solve(); };
const b64 = text => btoa(String.fromCharCode(...new TextEncoder().encode(text))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64 = code => new TextDecoder().decode(Uint8Array.from(atob(code.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0)));
function shareLink() { // the problem, the four methods and their settings, the effort and the seed, in the address
  const s = S[K], spec = s.draft || s.spec, own = s.methods.includes("own");
  const state = { k: K, spec, m: s.methods, p: s.params, b: s.budget, s: s.seed, ...(own ? { c: s.code } : {}) };
  const url = `${location.href.split("#")[0]}#${TAB[K]}?x=${b64(JSON.stringify(state))}`;
  (navigator.clipboard?.writeText(url) || Promise.reject()).then(() => say("Link copied: it opens this experiment, with these methods, settings and seed."), () => prompt("Copy this link:", url));
}
function readShared() {
  const at = location.hash.indexOf("?x="); if (at < 0) return null;
  try { const st = JSON.parse(unb64(location.hash.slice(at + 3))); return KINDS[TAB[st.k]] ? st : null; } catch { return null; } finally { history.replaceState(null, "", location.hash.slice(0, at)); }
}
$("share").onclick = shareLink;
// on a phone the problem editor folds away under one button, so the four panels come first
function fold(shut) { $("editor").classList.toggle("folded", shut && narrow.matches); $("fold").ariaExpanded = String(!shut); }
$("hint").onclick = () => $("hint").classList.toggle("full"); // on a phone a long experiment text opens with a tap
$("fold").onclick = () => fold(!$("editor").classList.contains("folded")); fold(true); narrow.addEventListener("change", () => fold(true));
function openHome() { Game.close(); Tree.close(); document.body.classList.add("home"); document.querySelectorAll("#tabs a").forEach(a => a.removeAttribute("aria-current")); $("home").hidden = false; if (location.hash !== "#home") history.replaceState(null, "", "#home"); }
function closeHome() { document.body.classList.remove("home"); $("home").hidden = true; }
function route() { // the game is a page of its own; the six worlds share the lab
  if (location.hash === "#home") { if (route.ready) openHome(); return true; }
  closeHome();
  if (location.hash === "#game") { if (Game.levels) Game.open(); return true; }
  if (location.hash.startsWith("#optimizers")) { if (route.ready) Tree.open(...location.hash.split("/").slice(1, 3)); return true; }
  if (location.hash === "#lab") { history.replaceState(null, "", `#${TAB[K]}`); if (route.ready) show(K); return true; }
  const k = fromHash(); if (k && route.ready && (k !== K || Game.on || Tree.on)) show(k); return !!k;
}
addEventListener("hashchange", route);
function watchLab(preset, methods, params, note) { // the family tree sends a pair of optimizers to race
  const s = S.network; s.lab = s.note = null; s.note = note; s.draft = null; s.spec = { kind: "network", preset }; s.methods = [...methods];
  s.params = params.map(p => ({ ...p })); s.budget = catalog.budgets.network; s.failed = []; s.runs = [null, null, null, null]; s.stale = true;
  if (location.hash === "#network") show("network"); else location.hash = "network";
}
function startFrom(code, note, exercise) { // and code to start one's own from; an exercise names the optimizer to match
  const s = S.network; s.code = code; s.codeNote = note; s.exercise = exercise || null; Code.open = true;
  if (location.hash === "#network") show("network"); else location.hash = "network";
}
function toLab(spec) { // a game map becomes an ordinary surface
  const s = S.landscape; if (!s?.P) return;
  s.undo.push(JSON.stringify(s.draft || s.P.spec)); s.spec = spec; s.draft = null; s.lab = s.note = null; s.runs = [null, null, null, null]; s.failed = []; s.stale = s.fresh = true; location.hash = "surface";
}
addEventListener("keydown", e => { if (!Game.on && !Tree.on && e.key === " " && /^(BODY|A)$/.test(document.activeElement.tagName)) { e.preventDefault(); $("play").click(); } });
const redraw = () => { readColours(); if (Tree.on) Tree.layout(); else if (Game.on) Game.repaint(); else if (S[K]?.P) { refresh(); drawEditor(); averages(); } };
new MutationObserver(redraw).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
matchMedia("(prefers-color-scheme:dark)").addEventListener("change", redraw);
let width = 0; const sizes = new ResizeObserver(() => { if (Math.abs(innerWidth - width) > 1) { width = innerWidth; redraw(); } }); sizes.observe(document.body);
document.fonts?.ready.then(redraw);

(async () => {
  readColours();
  if (REPLAY) {
    K = REPLAY.problem.kind; document.body.classList.add("replay"); S[K] = { P: REPLAY.problem, runs: REPLAY.runs, methods: REPLAY.runs.map(r => r.method), params: REPLAY.runs.map(() => ({})), flat: false };
    buildPanels(); REPLAY.runs.forEach((r, i) => panel(i).querySelector(".picture").textContent = r.picture);
    about(); top_ = longest(); refresh(); requestAnimationFrame(tick); return;
  }
  const hosted = document.querySelector("meta[name=engine]").content === "worker", get = async f => (await fetch(f)).json(), old = restore();
  const home = !location.hash && !old.tab; // a first visit starts at the three doors, before anything has loaded
  if (home || location.hash === "#home") { document.body.classList.add("home"); $("home").hidden = false; if (!location.hash) history.replaceState(null, "", "#home"); }
  const started = Engine.start();
  status("Starting Python", "loading");
  if (hosted) catalog = await get("catalog.json"); else { await started; catalog = await Engine.ask({ op: "catalog" }); }
  const played = await (hosted ? get("game.json") : Engine.ask({ op: "game" })).catch(() => null); // the five levels are recorded, so the game does not wait for Python
  if (played) { Game.levels = played.levels; Game.hands(); } else $("gametab").hidden = true;
  requestAnimationFrame(tick);
  const shared = readShared(); // an experiment someone sent as a link
  if (shared) (old.kinds ||= {})[shared.k] = { spec: shared.spec, methods: shared.m, params: shared.p, budget: shared.b, seed: shared.s, code: shared.c ?? old.kinds?.[shared.k]?.code };
  const reading = location.hash.startsWith("#optimizers") || (!location.hash && old.tab === "optimizers");
  if (played && !reading && !home && location.hash !== "#home" && (location.hash === "#game" || (!fromHash() && location.hash !== "#lab" && (!old.tab || old.tab === "game")))) Game.open();
  for (const list of Object.values(catalog.methods)) list.unshift({ key: "own", title: "My method", family: "your own", picture: "Your own code.", params: [] });
  Code.open = !!old.coding; Code.hands();
  bench = await get("benchmark.json").catch(() => null);
  for (const k of Object.values(KINDS)) {
    const was = old.kinds?.[k], known = (was?.methods || []).every(m => catalog.methods[k].some(c => c.key === m)) && was?.methods?.length === 4;
    const first = { kind: k, preset: k === "landscape" ? "rastrigin" : Object.keys(catalog.presets[k])[0] };
    S[k] = { spec: was?.spec || first, methods: known ? was.methods : [...catalog.starters[k]], params: Array.isArray(was?.params) && known ? was.params : [{}, {}, {}, {}], budget: was?.budget || catalog.budgets[k], seed: was?.seed || 0, runs: [null, null, null, null], undo: [], failed: [], flat: !!was?.flat, code: typeof was?.code === "string" ? was.code : catalog.examples[k][0][1] };
    const same = JSON.stringify([S[k].spec, S[k].methods, S[k].budget, S[k].seed]) === JSON.stringify([first, catalog.starters[k], catalog.budgets[k], 0]) && !S[k].params.some(p => Object.keys(p).length);
    if (hosted) { // recorded with the same solvers, so there is something to watch while Python loads; all six download at once
      S[k].loading = get(`start-${k}.json`).then(rec => { S[k].P = rec.problem; if (same) S[k].runs = rec.runs; else S[k].stale = true; });
    } else S[k].P = await Engine.ask({ op: "describe", problem: S[k].spec }).catch(async () => { S[k].spec = first; return Engine.ask({ op: "describe", problem: first }); });
  }
  const first = fromHash() || (KINDS[TAB[old.tab]] ? old.tab : reading ? "network" : "landscape");
  if (hosted) await S[KINDS[first] || first].loading; // only the world shown first is waited for
  route.ready = true; document.body.classList.remove("booting");
  if (!Game.on || fromHash()) show(fromHash() || (KINDS[TAB[old.tab]] ? old.tab : reading ? "network" : "landscape"));
  if (reading) Tree.open(...location.hash.split("/").slice(1, 3));
  if (location.hash === "#home") openHome();
  try { await started; status("Ready", "ready"); document.body.classList.remove("booting"); Game.ready(); if (solve.queued) solve(...solve.queued); }
  catch (e) { status("Playback only", "failed"); document.body.classList.remove("booting"); say(`The Python engine did not start (${e.message}). The recorded runs still play; to solve your own problems run “zto lab” from the repository.`); }
})();
