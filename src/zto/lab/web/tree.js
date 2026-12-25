"use strict";
/* The family tree of optimizers: who came from whom, what each one changed, and what our own runs say about it. */
const Tree = (() => {
  const T = { on: false, open, close, layout, tick: now => tick(now), ruleBox: (rows, label) => ruleBox(rows, label), node: k => by(k), goto: k => { picked = k; location.hash = "#optimizers"; } };
  let picked = "gd", built = false;
  const nodes = () => catalog.lineage.nodes, by = k => nodes().find(n => n.key === k);
  const kids = n => nodes().filter(c => c.parents.includes(n.key));
  const named = k => ({ low: "the spiral at a rate ten times too low", high: "the spiral at a rate ten times too high" })[k] || `“${catalog.presets.network[k] || k}”`;
  const runs = v => Math.round(v * 20);
  const LANES = { "one rate for all": "One step size for all weights", "a rate per weight": "A step size for every weight", "whole matrices": "Whole layers at once" };

  /* ---- what our own runs say about the pair: bars, fewer words ---- */
  function evidence(n) {
    const v = by(n.versus), at = n.stage, a = bench?.network?.[v.lab]?.[at], b = bench?.network?.[n.lab]?.[at];
    const pair = [v, n], out = { pair, problem: at, title: "", rows: [], text: "" };
    if (a && b && !v.settings && !n.settings) {
      if (Math.abs(b[0] - a[0]) >= .15 || !(a[0] >= .9 && b[0] >= .9 && Math.abs(Math.log(a[1] / b[1])) > Math.log(1.3))) {
        out.title = "Runs out of 20 that learned it (loss below 0.1)";
        out.rows = [[v, runs(a[0]), 20], [n, runs(b[0]), 20]].map(([who, x, of]) => ({ who, frac: x / of, label: `${x}/${of}` }));
      } else {
        out.title = "Examples needed to learn it, over 20 runs (shorter is better)";
        const top = Math.max(a[1], b[1]); out.rows = [[v, a[1]], [n, b[1]]].map(([who, x]) => ({ who, frac: x / top, label: num(x) }));
      }
    } else if (bench?.trial?.[v.key]?.[at] && bench?.trial?.[n.key]?.[at]) {
      out.title = "Runs out of 5 that learned it (loss below 0.1)";
      out.rows = [v, n].map(who => ({ who, frac: bench.trial[who.key][at][0] / 5, label: `${bench.trial[who.key][at][0]}/5` }));
    } else if (film?.runs) out.text = `In this run ${v.title} ends at ${film.runs[`${v.key}@${at}`].score.toLowerCase()} and ${n.title} at ${film.runs[`${n.key}@${at}`].score.toLowerCase()}.`;
    return out;
  }
  function bars(ev) {
    if (!ev.rows.length) return ev.text ? [el("p", { className: "result", textContent: ev.text })] : [];
    return [el("div", { className: "bars" }, el("p", { className: "small", textContent: ev.title }),
      ...ev.rows.map((r, i) => el("div", { className: "bar" }, el("span", { textContent: r.who.title }),
        el("i", {}, el("b", { style: `width:${Math.max(2, 100 * r.frac)}%;background:var(--m${i})` })), el("span", { textContent: r.label }))))];
  }
  function watching(n) { // one honest sentence about the animation, from the recorded runs themselves
    const v = by(n.versus), R = [film?.runs?.[`${v.key}@${n.stage}`], film?.runs?.[`${n.key}@${n.stage}`]];
    if (!R[0] || !R[1]) return "";
    const when = r => r.frames.find(f => f.c < .1)?.e, end = r => r.frames.at(-1).c, t = R.map(when), say = c => c >= 100 ? "far too high" : +c.toPrecision(2);
    if (t[0] && t[1]) return `In this run both get below loss 0.1: ${n.title} after ${num(t[1])} examples, ${v.title} after ${num(t[0])}.`;
    if (t[1]) return `In this run ${n.title} gets below loss 0.1 after ${num(t[1])} examples; ${v.title} does not (it ends at ${say(end(R[0]))}).`;
    if (t[0]) return `In this run ${v.title} gets below loss 0.1 after ${num(t[0])} examples; ${n.title} does not (it ends at ${say(end(R[1]))}).`;
    return `In this run neither gets below loss 0.1: ${n.title} ends at ${say(end(R[1]))}, ${v.title} at ${say(end(R[0]))}.`;
  }

  /* ---- the two trainings, rolling down the real loss of the network ---- */
  let film = null, loading = null, show = null, clock = 0, last = 0, held = false, drawn = "", turned = false;
  const SPAN = 8, REST = 2; // seconds of training, then a pause on the result
  const V = { az: -.5, tilt: .9, zoom: 1, sway: 0 };
  async function reel() { if (film || loading) return loading; loading = fetch("tree.json").then(r => r.json()).then(d => film = d).catch(() => null); return loading; }
  function play(n) {
    if (show?.S) GL.kit.drop(show.S.scene);
    show = null; drawn = ""; clock = 0; turned = false; Object.assign(V, { az: -.5, tilt: .9, sway: 0 });
    if (!film) { reel().then(() => { if (picked === n.key && T.on) pick(n.key); }); return; }
    const H = film.hills[n.key], a = film.runs[`${n.versus}@${n.stage}`], b = film.runs[`${n.key}@${n.stage}`];
    if (!H || !a || !b) return;
    const P = { cells: H.cells, grid: H.grid, bounds: [0, 1], optima: [] }, S = GL.ready() ? GL.kit.terrain(P) : null;
    if (S) Object.assign(S, { kind: "tree", top: 2.7, view: V, cast: new THREE.Group() }), S.scene.add(S.cast);
    show = { P, H, S, runs: [a, b], top: Math.max(a.frames.at(-1).e, b.frames.at(-1).e) };
  }
  const reached = u => Math.exp(u * Math.log(show.top / 50)) * 50; // examples seen at playback point u: slow at first, as in the lab
  const at = (R, e) => { let k = 0; while (k + 1 < R.frames.length && R.frames[k + 1].e <= e) k++; return k; };
  function cast(ks) { // both paths up to now, draped over the sheet, a ball at the head of each, a ring at the start
    const { S, H } = show, T3 = THREE, kit = GL.kit, G = S.cast; kit.drop(G); G.clear();
    const see = colour => ({ depthTest: false, transparent: true, opacity: .4 });
    H.paths.forEach((path, i) => {
      const c = C.m[i], pts = [], upto = path.slice(0, ks[i] + 1);
      upto.forEach((p, j) => { const q = upto[j - 1]; if (q) { const n = Math.min(20, Math.ceil(Math.hypot(p[0] - q[0], p[1] - q[1]) * 60)); for (let s = 1; s < n; s++) pts.push(S.at([q[0] + (p[0] - q[0]) * s / n, q[1] + (p[1] - q[1]) * s / n], .06)); } pts.push(S.at(p, .06)); });
      const t = kit.tube(pts, .05, kit.paint(c)); G.add(t); if (t.isMesh) { const g = kit.tube(pts, .05, kit.paint(c, see(c))); g.renderOrder = 5; G.add(g); }
      const head = upto.at(-1), ball = new T3.Mesh(new T3.SphereGeometry(.24, 20, 14), kit.matt(c, { emissive: new T3.Color(c), emissiveIntensity: .4 }));
      ball.position.copy(S.at(head, .22)); G.add(ball); const ghost = ball.clone(); ghost.material = kit.paint(c, see(c)); ghost.renderOrder = 6; G.add(ghost);
    });
    const ring = new T3.Mesh(new T3.TorusGeometry(.32, .045, 10, 40).rotateX(Math.PI / 2), kit.paint(C.ink)); ring.position.copy(S.at(H.paths[0][0], .04)); G.add(ring);
  }
  function flat(g, w, h, ks) { // without WebGL: the same hill from above
    const { P, H } = show; g.drawImage(relief(P), 0, 0, w, h); const xy = p => [p[0] * w, (1 - p[1]) * h];
    H.paths.forEach((path, i) => { const pts = path.slice(0, ks[i] + 1).map(xy); line(g, pts, alpha(C.bg, .8), 5); line(g, pts, C.m[i], 2.5); dot(g, ...pts.at(-1), 6, C.m[i], C.bg); });
    g.beginPath(); g.arc(...xy(H.paths[0][0]), 8, 0, 7); g.strokeStyle = C.ink; g.lineWidth = 2.5; g.stroke();
  }
  function tick(now) {
    const dt = Math.min(.1, (now - last) / 1000); last = now; if (!show || document.hidden || !$("hill")) return;
    if (!held) clock = calm ? SPAN : (clock + dt) % (SPAN + REST);
    if (!turned && !calm) V.sway = .35 * Math.sin(now / 4200);
    const e = reached(Math.min(1, clock / SPAN)), ks = show.runs.map(R => at(R, e)), key = ks.join() + C.dark;
    const cv = $("hill"), [g, w, h] = fit(cv, innerWidth < 640 ? .85 : .72, !!show.S);
    if (show.S) { if (key !== drawn) cast(ks); GL.kit.shoot(g, w, h, show.S); } else flat(g, w, h, ks);
    if (key === drawn) return; drawn = key;
    show.runs.forEach((R, i) => { const f = R.frames[ks[i]]; $(`now${i}`).textContent = `loss ${f.c >= 100 ? "far too high" : f.c < 1e-4 ? "below 0.0001" : +f.c.toPrecision(2)}${f.ok != null ? `, ${Math.round(100 * f.ok)}% right` : ""}`; });
    curve(e, ks); $("reelclock").textContent = `${num(e)} examples seen`;
  }
  function curve(e, ks) { // loss of both against examples seen, both axes logarithmic
    const cv = $("reelcurve"), [g, w, h] = fit(cv, .26), lo = 1e-4, hi = 1, x0 = 50, pad = 4;
    const X = v => pad + Math.log(Math.max(x0, v) / x0) / Math.log(show.top / x0) * (w - 2 * pad), Y = v => pad + Math.log(hi / Math.min(hi, Math.max(lo, v))) / Math.log(hi / lo) * (h - 2 * pad);
    g.fillStyle = C.plane; g.fillRect(0, 0, w, h); g.strokeStyle = C.rule; g.lineWidth = 1;
    for (const v of [1e-1, 1e-2, 1e-3]) { g.beginPath(); g.moveTo(0, Y(v)); g.lineTo(w, Y(v)); g.stroke(); }
    g.fillStyle = C.soft; g.font = '12px "Hanken Grotesk",sans-serif'; g.fillText("loss 0.1", 6, Y(.1) - 4);
    show.runs.forEach((R, i) => line(g, R.frames.slice(0, ks[i] + 1).map(f => [X(f.e), Y(f.c)]), C.m[i], 2.5));
    line(g, [[X(e), 0], [X(e), h]], C.ink, 1);
  }
  function hands(cv) { // drag turns the hill, a click without dragging pauses
    let from = null;
    cv.addEventListener("pointerdown", ev => { from = { x: ev.clientX, y: ev.clientY, az: V.az + V.sway, tilt: V.tilt, moved: false }; cv.setPointerCapture(ev.pointerId); });
    cv.addEventListener("pointermove", ev => { if (!from) return; const dx = ev.clientX - from.x, dy = ev.clientY - from.y; if (!from.moved && Math.hypot(dx, dy) < 6) return; from.moved = turned = true; V.sway = 0; V.az = from.az - dx * .008; V.tilt = Math.max(.15, Math.min(1.35, from.tilt - dy * .006)); });
    cv.addEventListener("pointerup", () => { if (from && !from.moved) { held = !held; drawn = ""; } from = null; });
    cv.addEventListener("pointercancel", () => from = null);
  }

  /* ---- buttons that lead into the lab ---- */
  function watch(ev) {
    const [a, b] = ev.pair, wrong = { low: .1, high: 10 }[ev.problem], first = wrong || 1, second = wrong ? 1 : 3;
    const rate = n => catalog.methods.network.find(m => m.key === n.lab)?.params.find(q => q.name === "rate")?.default ?? 1;
    const set = (n, k) => ({ ...(n.settings || {}), ...(k === 1 ? {} : { rate: +(rate(n) * k).toPrecision(3) }) });
    const at = k => k === 1 ? "their usual rates" : k === 3 ? "three times their usual rates" : k > 1 ? "ten times their usual rates" : "a tenth of their usual rates";
    watchLab(wrong ? "spiral" : ev.problem, [a.lab, b.lab, a.lab, b.lab], [set(a, first), set(b, first), set(a, second), set(b, second)],
      `${a.title} (A and C) against ${b.title} (B and D). A and B run at ${at(first)}, C and D at ${at(second)}.`);
  }

  /* ---- the page ---- */
  function build() {
    const box = $("treemap"); box.replaceChildren();
    box.append(document.createElementNS("http://www.w3.org/2000/svg", "svg"));
    catalog.lineage.families.forEach(f => box.append(el("p", { className: "tlane", textContent: LANES[f] || f })));
    for (const n of nodes()) {
      const b = el("button", { className: "tnode", onclick: () => pick(n.key, true) }, el("b", { textContent: n.title }), el("span", { textContent: `${n.year} · ${n.short}` }));
      b.dataset.key = n.key; box.append(b);
    }
    const L = catalog.lineage, intro = $("treeintro");
    intro.replaceChildren(
      el("p", { className: "lead", textContent: "Every optimizer answers three questions. Each one below changed one answer, to fix a problem of an older one." }),
      el("ol", { className: "three" },
        el("li", {}, el("b", { textContent: "Which slope? " }), "All examples, or a small random batch."),
        el("li", {}, el("b", { textContent: "Which way? " }), "The slope now, a remembered speed, or a look ahead: the direction ", math(L.glossary.find(x => x[1] === "direction")[0]), "."),
        el("li", {}, el("b", { textContent: "How far, for each weight? " }), "The same for all, scaled by the weight's own history, or equal for every direction of a layer: the scale ", math(L.glossary.find(x => x[1] === "scale")[0]), ".")),
      el("div", { className: "templ" }, el("span", { className: "small", textContent: "Then they all take the same step:" }), math(L.template)),
      el("details", { className: "words" }, el("summary", { textContent: "The words used here" }),
        el("dl", {}, ...L.glossary.flatMap(([sym, word, meaning]) => [el("dt", {}, math(sym), ` ${word}`), el("dd", { textContent: meaning })]))),
      el("p", { className: "small", textContent: "Click an optimizer to watch it train next to the one it improved on." }));
    $("viewtree").onclick = () => view(false); $("viewtable").onclick = () => view(true);
    built = true;
  }
  function layout() {
    if (!built || !T.on) return;
    const box = $("treemap"), wide = box.clientWidth >= 560, fam = catalog.lineage.families, order = nodes().slice().sort((a, b) => a.year - b.year);
    box.classList.toggle("list", !wide);
    const svg = box.querySelector("svg"); svg.replaceChildren();
    const buttons = [...box.querySelectorAll(".tnode")], at = {};
    if (!wide) { box.style.height = ""; order.forEach(n => box.append(buttons.find(b => b.dataset.key === n.key))); return mark(); }
    const lane = box.clientWidth / fam.length, top = 34, row = 70, w = lane - 18;
    box.querySelectorAll(".tlane").forEach((p, i) => { p.style.left = `${i * lane}px`; p.style.width = `${w}px`; });
    order.forEach((n, i) => {
      const b = buttons.find(x => x.dataset.key === n.key), x = fam.indexOf(n.family) * lane, y = top + i * row;
      Object.assign(b.style, { left: `${x}px`, top: `${y}px`, width: `${w}px` }); at[n.key] = { x: x + w / 2, top: y, bottom: y + b.offsetHeight };
    });
    box.style.height = `${top + order.length * row}px`;
    svg.setAttribute("viewBox", `0 0 ${box.clientWidth} ${top + order.length * row}`);
    for (const n of nodes()) for (const p of n.parents) {
      const a = at[p], b = at[n.key], bend = Math.max(24, (b.top - a.bottom) / 2);
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", `M${a.x},${a.bottom} C${a.x},${a.bottom + bend} ${b.x},${b.top - bend} ${b.x},${b.top}`);
      path.dataset.from = p; path.dataset.to = n.key; svg.append(path);
    }
    mark();
  }
  function mark() {
    document.querySelectorAll(".tnode").forEach(b => b.setAttribute("aria-pressed", b.dataset.key === picked));
    const n = by(picked); document.querySelectorAll("#treemap path").forEach(p => p.classList.toggle("near", p.dataset.to === picked || p.dataset.from === picked && kids(n).some(c => c.key === p.dataset.to)));
  }
  /* ---- the code: a line diff against the nearest older optimizer, unchanged stretches folded ---- */
  function diff(a, b) { // longest common subsequence of lines: [kind, line], kind " " kept, "-" gone, "+" new
    const A = a.replace(/\n+$/, "").split("\n"), B = b.replace(/\n+$/, "").split("\n"), same = (x, y) => x.trim() === y.trim();
    const L = Array.from({ length: A.length + 1 }, () => new Int16Array(B.length + 1));
    for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) L[i][j] = same(A[i], B[j]) ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    const out = []; let i = 0, j = 0;
    while (i < A.length || j < B.length) {
      if (i < A.length && j < B.length && same(A[i], B[j])) { out.push([" ", B[j]]); i++; j++; }
      else if (i < A.length && (j >= B.length || L[i + 1][j] >= L[i][j + 1])) out.push(["-", A[i++]]);
      else out.push(["+", B[j++]]);
    }
    return out;
  }
  function changes(n) { // the older optimizer whose code is closest, and the diff against it
    const older = [...new Set([...n.parents, n.versus])].map(by).filter(o => o?.code && o.year < n.year);
    return older.map(o => ({ o, d: diff(o.code, n.code) })).sort((x, y) => x.d.filter(r => r[0] !== " ").length - y.d.filter(r => r[0] !== " ").length)[0];
  }
  function codeBlock(rows) {
    const pre = el("pre", { className: "diff" }), any = rows.some(q => q[0] !== " "), near = rows.map((r, k) => !any || rows.slice(Math.max(0, k - 1), k + 2).some(q => q[0] !== " "));
    for (let k = 0; k < rows.length;) { let e = k; while (e < rows.length && !near[e]) e++; if (e - k < 3) for (let q = k; q < e; q++) near[q] = true; k = Math.max(e, k + 1); } // fold only three lines or more
    const line = ([k, t]) => el("span", { className: { "+": "add", "-": "del", " ": "" }[k], textContent: t || " " }, ), mark = (e, k) => (e.dataset.k = { "+": "+", "-": "−", " ": "" }[k], e);
    for (let k = 0; k < rows.length;) {
      if (near[k]) { pre.append(mark(line(rows[k]), rows[k][0])); k++; continue; }
      const from = k; while (k < rows.length && !near[k]) k++;
      const hidden = rows.slice(from, k), fold = el("button", { className: "fold", textContent: `⋯ ${hidden.length} unchanged line${hidden.length > 1 ? "s" : ""}` });
      fold.onclick = () => fold.replaceWith(...hidden.map(r => mark(line(r), r[0]))); pre.append(fold);
    }
    return pre;
  }

  /* ---- the card for one optimizer ---- */
  const section = (title, ...kids) => el("section", {}, el("h4", { textContent: title }), ...kids);
  const dot = i => el("i", { className: "dot", style: `background:var(--m${i})` });
  /* ---- the rule: equations beside the code, the change marked in both, symbols linked ---- */
  const SYM = { g: "g", gi: "g", m: "m", mi: "m", M: "m", s: "s", si: "s", d: "d", di: "d", D: "d", S: "S", Si: "S", w: "w", wi: "w", W: "w", G: "g" };
  const tokens = t => t.match(/\n|[ \t]+|\w+|[^\w\s]/g) || [];
  function lcsMarks(a, b) { // which tokens of a and of b are not shared (whitespace never counts as a change)
    const n = a.length, m = b.length, L = Array.from({ length: n + 1 }, () => new Int16Array(m + 1));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    const ka = new Array(n).fill(true), kb = new Array(m).fill(true); let i = 0, j = 0;
    while (i < n && j < m) { if (a[i] === b[j]) { ka[i++] = kb[j++] = false; } else if (L[i + 1][j] >= L[i][j + 1]) i++; else j++; }
    const words = x => x.filter(t => t.trim()).length, shared = L[0][0] - a.filter((t, k) => !t.trim() && !ka[k]).length;
    if (shared < .5 * Math.max(words(a), words(b))) { ka.fill(true); kb.fill(true); } // two different statements: mark them whole
    a.forEach((t, k) => { if (!t.trim()) ka[k] = false; }); b.forEach((t, k) => { if (!t.trim()) kb[k] = false; });
    return [ka, kb];
  }
  function code(text, marks, kind) { // a code cell: one span per line (long lines wrap with a hanging indent), tokens tagged
    let toks = tokens(text || "—");
    if ((text || "").includes("⟦")) { // the change marked by hand, between ⟦ and ⟧
      toks = []; marks = [];
      text.split(/(⟦[^⟧]*⟧)/).forEach(part => { const on = part.startsWith("⟦"); for (const t of tokens(on ? part.slice(1, -1) : part)) { toks.push(t); marks.push(on && !!t.trim()); } });
    }
    const pre = el("pre", { className: "line" }); let line = el("span");
    toks.forEach((t, k) => {
      if (t === "\n") { pre.append(line); line = el("span"); return; }
      const sym = SYM[t], cls = [marks?.[k] ? kind : "", sym ? `sym sym-${sym}` : ""].filter(Boolean).join(" ");
      if (!cls) { line.append(t); return; }
      const e = el("span", { className: cls, textContent: t }); if (sym) e.dataset.sym = sym; line.append(e);
    });
    pre.append(line); return pre;
  }
  function tagMath(box) { box.querySelectorAll("mi").forEach(mi => { const sym = SYM[mi.textContent]; if (sym) { mi.classList.add("sym", `sym-${sym}`); mi.dataset.sym = sym; } }); }
  function link(box) { // pointing at a symbol lights it up everywhere in this rule, in the equations and in the code
    const lit = sym => box.querySelectorAll(".sym").forEach(e => e.classList.toggle("lit", e.dataset.sym === sym));
    box.addEventListener("pointerover", ev => { const t = ev.target.closest?.("[data-sym]"); lit(t ? t.dataset.sym : null); });
    box.addEventListener("pointerleave", () => lit(null));
  }
  function rule(n) { return ruleBox(n.rule, n.code ? "Python, as in the editor" : "Python"); }
  function ruleBox(rows, label) { // equations on the left, the Python that does each one on the right, a note under both
    const box = el("div", { className: "rule" });
    box.append(el("span", { className: "head", textContent: "Math" }), el("span", { className: "head", textContent: label }));
    rows.forEach((r, k) => {
      const prev = rows[k - 1], next = rows[k + 1], was = r.was ? " was" : "";
      let marks = null, kind = r.was ? "tok-old" : "tok-new";
      const bare = t => (t || "").replace(/[⟦⟧]/g, "");
      if ((r.code || "").includes("⟦")) { /* marked by hand */ } else
      if (r.was && next?.code && r.code) [marks] = lcsMarks(tokens(r.code), tokens(bare(next.code)));
      else if (prev?.was && prev.code && r.code) [, marks] = lcsMarks(tokens(bare(prev.code)), tokens(r.code));
      else if (/^<math[^>]*><mrow class="new">/.test(r.eq) && r.eq.endsWith("</mrow></math>") && r.code) marks = tokens(r.code).map(t => !!t.trim());
      const eq = el("div", { className: "eq" + was }), why = el("div", { className: "why" + was });
      eq.innerHTML = r.eq; why.innerHTML = (r.was ? "Before: " : "") + r.why; // our own HTML, built from lineage.py
      const c = code(r.code, marks, kind); if (r.was) c.classList.add("was"); if (!r.code) c.classList.add("none");
      box.append(eq, c, why);
    });
    tagMath(box); link(box);
    return box;
  }

  function pick(key, tapped) {
    picked = key; const n = by(key), ev = evidence(n), box = $("node"), v = by(n.versus); mark(); save();
    if (!$("treetable").hidden) view(false);
    const link = k => el("button", { className: "chip", textContent: by(k).title, onclick: () => pick(k, true) });
    const from = n.parents.map(k => by(k).title).join(" and "), cd = n.code && changes(n), full = n.code || by("muon").code;
    const H = film?.hills?.[key], who = (name, i) => el("span", { className: "who" }, dot(i), el("b", { textContent: name }), el("span", { id: `now${i}` }));
    const hillcv = el("canvas", { id: "hill", ariaLabel: `${v.title} and ${n.title} rolling down the loss of the network` }); hands(hillcv);
    const out = cd ? cd.d.filter(r => r[0] === "-").length : 0, inn = cd ? cd.d.filter(r => r[0] === "+").length : 0;
    const swatch = (cls, text) => el("span", { className: `key ${cls}`, textContent: text });
    box.replaceChildren(
      el("header", {},
        el("h3", { textContent: n.title }),
        el("p", { className: "meta", textContent: `${n.year} · ${n.who}` }),
        el("p", { className: "short", textContent: n.short }),
        ...(n.parents.length || kids(n).length ? [el("p", { className: "links" }, ...(n.parents.length ? ["Comes from ", ...n.parents.map(link)] : []), ...(kids(n).length ? [n.parents.length ? " · Led to " : "Led to ", ...kids(n).map(c => link(c.key))] : []))] : [])),
      section(n.problem ? "What it fixes" : "What it does", el("dl", { className: "fixes pfp" },
        ...(n.problem ? [el("dt", {}, dot(0), "Problem"), el("dd", { textContent: n.problem })] : []),
        el("dt", {}, dot(1), "Fix"), el("dd", { className: "fix", textContent: n.fix }),
        el("dt", {}, "Price"), el("dd", { textContent: n.price + (n.note ? ` ${n.note}` : "") }),
        el("dt", {}, "Picture it"), el("dd", { className: "picture", textContent: n.picture }))),
      section("The rule",
        el("p", { className: "small template" }, "Every optimizer steps ", math(catalog.lineage.template), n.parents.length ? ". Marked in both columns:" : ". This one sets the direction and the scale."),
        ...(n.parents.length ? [el("p", { className: "small template" }, swatch("old", "before"), " → ", swatch("new", `what ${n.title} does instead`))] : []),
        rule(n),
        el("p", { className: "small", textContent: "Point at a symbol to see it in both columns." })),
      section(`Watch them train on “${catalog.presets.network[n.stage]}”`,
        el("div", { id: "reel" },
          el("div", { className: "legend" }, who(v.title, 0), who(n.title, 1)),
          hillcv,
          el("canvas", { id: "reelcurve", ariaLabel: "Loss of both against examples seen" }),
          el("p", { className: "small" }, el("span", { id: "reelclock" }), H ? `. Height = loss. A flat slice through all ${H.weights} weights, holding ${Math.round(100 * H.share)}% of their movement. ${GL.ready() ? "Drag to turn, click" : "Click"} to pause.` : "")),
        ...(film ? [el("p", { className: "result", textContent: watching(n) })] : []),
        ...bars(ev),
        el("div", { className: "acts" }, el("button", { className: "go", textContent: "Open both in the lab", onclick: () => watch(ev) }))),
      el("details", { className: "more" }, el("summary", { textContent: cd ? `The whole code, and every line that differs from ${cd.o.title}` : "The whole code" }),
        ...(cd ? [el("p", { className: "small legend2" }, el("span", { className: "del key" }, `− ${out} line${out === 1 ? "" : "s"} of ${cd.o.title}`), el("span", { className: "add key" }, `+ ${inn} new line${inn === 1 ? "" : "s"}`))] : []),
        ...(n.code ? [codeBlock(cd ? cd.d : n.code.replace(/\n+$/, "").split("\n").map(t => [" ", t]))]
          : [el("p", { className: "small", textContent: "Not in the editor: it needs the layer's singular values. Start from Muon instead and add the gate." })]),
        el("div", { className: "acts" }, el("button", { textContent: n.code ? "Start your own from this" : "Start your own from Muon", onclick: () => startFrom(full, `Started from ${n.code ? n.title : "Muon"}. Change a line, press Run, then test it on all five problems.`) }))));
    held = false; play(n);
    if (tapped && $("treemap").classList.contains("list")) box.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }
  const math = html => { const s = el("span", { className: "mathin" }); s.innerHTML = html; return s; }; // our own MathML, from lineage.py

  /* ---- the same eleven side by side: which slope, which direction, what scale, what it remembers, the one change ---- */
  function table() {
    const head = ["Optimizer", "Slope from", "Direction D", "Scale S", "Memory per weight", "The one change in code"];
    const t = el("table", { className: "compare" }, el("thead", {}, el("tr", {}, ...head.map(h => el("th", { textContent: h })))));
    const body = el("tbody");
    for (const n of nodes().slice().sort((a, b) => a.year - b.year)) {
      const tr = el("tr", { tabIndex: 0, onclick: () => pick(n.key, true), onkeydown: e => { if (e.key === "Enter") pick(n.key, true); } });
      const cell = html => { const td = el("td"); td.innerHTML = html; return td; };
      const change = n.change ? el("td", { className: "change" }, el("code", { className: "tok-old", textContent: n.change[0] }), el("span", { textContent: " → " }), el("code", { className: "tok-new", textContent: n.change[1] })) : el("td", { textContent: "the start" });
      tr.append(el("th", {}, el("b", { textContent: n.title }), el("span", { textContent: ` ${n.year}` })), el("td", { textContent: n.table.slope }), cell(n.table.D), cell(n.table.S), el("td", { textContent: n.table.memory }), change);
      body.append(tr);
    }
    t.append(body);
    $("treetable").replaceChildren(el("p", { className: "small", textContent: "Read down a column to see one question answered eleven ways. Click a row for its card." }), el("div", { className: "scroll" }, t));
  }
  function view(asTable) {
    $("treetable").hidden = !asTable; document.querySelector(".treebody").hidden = asTable;
    $("viewtree").ariaPressed = String(!asTable); $("viewtable").ariaPressed = String(asTable);
    if (asTable) table(); else layout();
  }

  function open() {
    if (!catalog?.lineage) return;
    Game.close(); T.on = true; document.body.classList.add("reading"); $("tree").hidden = false;
    document.querySelectorAll("#tabs a").forEach(a => a.id === "treetab" ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (!built) build(); reel(); layout(); pick(by(picked) ? picked : "gd"); save();
  }
  function close() { if (!T.on) return; T.on = false; document.body.classList.remove("reading"); $("tree").hidden = true; }
  return T;
})();
