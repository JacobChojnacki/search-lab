"use strict";
/* The family tree of optimizers: who came from whom, what each one changed, and what our own runs say about it. */
const Tree = (() => {
  const T = { on: false, open: (k, part) => open(k, part), close, passed: k => remember("ex", k, true), parts: (n, picture) => parts(n, picture), layout, tick: now => tick(now), ruleBox: (rows, label, context, castKey) => ruleBox(rows, label, context, castKey), node: k => by(k), goto: k => { picked = k; location.hash = "#optimizers"; } };
  let picked = "gd", built = false, tab = "overview"; // the card's tab stays when you pick another optimizer, to compare like with like
  const nodes = () => catalog.lineage.nodes, by = k => nodes().find(n => n.key === k);
  const kids = n => nodes().filter(c => c.parents.includes(n.key));
  const named = k => ({ low: "the spiral at a rate ten times too low", high: "the spiral at a rate ten times too high" })[k] || `“${catalog.presets.network[k] || k}”`;
  const runs = v => Math.round(v * 20);
  const LANES = { "one rate for all": "One step size for all weights", "a rate per weight": "A step size for every weight", "whole matrices": "Whole layers at once" };

  /* ---- what our own runs say about the pair: bars, fewer words ---- */
  function evidence(n) {
    const v = by(n.versus), at = n.stage, a = bench?.network?.[v.lab]?.[at], b = bench?.network?.[n.lab]?.[at];
    const pair = [v, n], out = { pair, problem: at, title: "", rows: [], text: "" };
    const tv = bench?.test?.[v.key]?.[at], tn = bench?.test?.[n.key]?.[at];
    if (tv && tn) { // few noisy points: what counts is the loss on points the training never saw
      const top = Math.max(tv[1], tn[1]); out.title = "Loss on held-out points at the end, middle of 20 runs (shorter is better)";
      out.rows = [[v, tv], [n, tn]].map(([who, r]) => ({ who, frac: r[1] / top, label: `${r[1]} (training: ${r[0]})` })); return out;
    }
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
    if (HELD.has(n.stage)) { const end = r => [...r.frames].reverse().find(f => f.t != null); const a = end(R[0]), b = end(R[1]); return `In this run, on the training points ${n.title} ends at ${+b.c.toPrecision(2)} and ${v.title} at ${+a.c.toPrecision(2)}; on the held-out points ${n.title} ends at ${+b.t.toPrecision(2)} and ${v.title} at ${+a.t.toPrecision(2)}.`; }
    const when = r => r.frames.find(f => f.c < .1)?.e, end = r => r.frames.at(-1).c, t = R.map(when), say = c => c >= 100 ? "far too high" : +c.toPrecision(2);
    if (t[0] && t[1]) return `In this run both get below loss 0.1: ${n.title} after ${num(t[1])} examples, ${v.title} after ${num(t[0])}.`;
    if (t[1]) return `In this run ${n.title} gets below loss 0.1 after ${num(t[1])} examples; ${v.title} does not (it ends at ${say(end(R[0]))}).`;
    if (t[0]) return `In this run ${v.title} gets below loss 0.1 after ${num(t[0])} examples; ${n.title} does not (it ends at ${say(end(R[1]))}).`;
    return `In this run neither gets below loss 0.1: ${n.title} ends at ${say(end(R[1]))}, ${v.title} at ${say(end(R[0]))}.`;
  }

  /* ---- the two trainings, rolling down the real loss of the network ---- */
  let film = null, loading = null, show = null, clock = 0, last = 0, held = false, drawn = "", turned = false, guess = null, asking = false;
  const guessed = {}; // key: the answer given, so a card asks only once
  const PROGRESS = "search-lab-progress";
  const progress = () => { try { return JSON.parse(localStorage.getItem(PROGRESS)) || { ex: {}, guess: {} }; } catch { return { ex: {}, guess: {} }; } };
  const remember = (part, key, value) => { const p = progress(); (p[part] ||= {})[key] = value; try { localStorage.setItem(PROGRESS, JSON.stringify(p)); } catch { /* optional */ } if (built) { mark(); tally(); } };
  const HELD = new Set(["few"]); // problems where the loss on held-out points is the point of the story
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
    show = { P, H, S, held: HELD.has(n.stage), runs: [a, b], top: Math.max(a.frames.at(-1).e, b.frames.at(-1).e), bands: [film.bands?.[`${n.versus}@${n.stage}`], film.bands?.[`${n.key}@${n.stage}`]] };
    guess = guessed[n.key] || null; asking = !guess; if (asking) $("reel")?.before(ask(n));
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
    if (!$("hill").offsetParent) { drawn = ""; return; } // its tab is not open
    if (!held && !asking) { const was = clock; clock = calm ? SPAN : (clock + dt) % (SPAN + REST); if (was < SPAN && clock >= SPAN || calm && guess && !guess.told) reveal(); }
    if (!turned && !calm) V.sway = .35 * Math.sin(now / 4200);
    const e = reached(Math.min(1, clock / SPAN)), ks = show.runs.map(R => at(R, e)), key = ks.join() + C.dark;
    const cv = $("hill"), [g, w, h] = fit(cv, innerWidth < 640 ? .85 : .72, !!show.S);
    if (show.S) { if (key !== drawn) cast(ks); GL.kit.shoot(g, w, h, show.S); } else flat(g, w, h, ks);
    if (key === drawn) return; drawn = key;
    show.runs.forEach((R, i) => { const f = R.frames[ks[i]]; $(`now${i}`).textContent = `loss ${f.c >= 100 ? "far too high" : f.c < 1e-4 ? "below 0.0001" : +f.c.toPrecision(2)}${f.ok != null ? `, ${Math.round(100 * f.ok)}% right` : ""}`; });
    curve(e, ks); $("reelclock").textContent = `${num(e)} examples seen`;
    cv.ariaLabel = `After ${num(e)} examples: ` + show.runs.map((R, i) => `${by(i ? picked : by(picked).versus).title} at loss ${+R.frames[ks[i]].c.toPrecision(2)}`).join(", ");
  }
  function curve(e, ks) { // loss of both against examples seen, both axes logarithmic; shaded: the middle half of 20 runs
    const cv = $("reelcurve"), [g, w, h] = fit(cv, .3), lo = 1e-4, hi = 2, x0 = 50, pad = 4;
    const X = v => pad + Math.log(Math.max(x0, v) / x0) / Math.log(show.top / x0) * (w - 2 * pad), Y = v => pad + Math.log(hi / Math.min(hi, Math.max(lo, v))) / Math.log(hi / lo) * (h - 2 * pad);
    g.fillStyle = C.plane; g.fillRect(0, 0, w, h); g.strokeStyle = C.rule; g.lineWidth = 1;
    for (const v of [1, 1e-1, 1e-2, 1e-3]) { g.beginPath(); g.moveTo(0, Y(v)); g.lineTo(w, Y(v)); g.stroke(); }
    g.fillStyle = C.soft; g.font = '12px "Hanken Grotesk",sans-serif'; g.fillText("loss 0.1", 6, Y(.1) - 4);
    show.bands.forEach((B, i) => { // the band of 20 runs, drawn behind
      if (!B) return; const keep = B.e.map((v, k) => k).filter(k => B.e[k] <= show.top);
      g.beginPath(); keep.forEach((k, j) => j ? g.lineTo(X(B.e[k]), Y(B.c[0][k])) : g.moveTo(X(B.e[k]), Y(B.c[0][k]))); [...keep].reverse().forEach(k => g.lineTo(X(B.e[k]), Y(B.c[2][k]))); g.closePath();
      g.fillStyle = alpha(C.m[i], .18); g.fill();
    });
    show.runs.forEach((R, i) => {
      const upto = R.frames.slice(0, ks[i] + 1);
      if (show.held && upto.every(f => f.t != null)) { g.setLineDash([5, 4]); line(g, upto.map(f => [X(f.e), Y(f.t)]), C.m[i], 2); g.setLineDash([]); }
      line(g, upto.map(f => [X(f.e), Y(f.c)]), C.m[i], 2.5);
    });
    line(g, [[X(e), 0], [X(e), h]], C.ink, 1);
  }
  function ask(n) { // before the animation: a guess, then the run tells (predict, observe, explain)
    const v = by(n.versus), heldOut = HELD.has(n.stage);
    const q = heldOut ? "Before you watch: which one ends with the lower loss on the held-out points?" : "Before you watch: which one gets below loss 0.1 first?";
    const box = el("div", { className: "guess", id: "guess", role: "status", ariaLive: "polite" }, el("p", { textContent: q }));
    const choose = who => { guessed[n.key] = guess = { who, told: false, n }; asking = false; clock = 0; box.replaceChildren(el("p", { className: "small", textContent: `Your guess: ${who}. Watch.` })); };
    box.append(el("div", { className: "acts" }, ...[v.title, n.title, heldOut ? "About the same" : "Neither, in this run"].map((t, i) => el("button", { textContent: t, className: i === 1 ? "" : "", onclick: () => choose(t) }))),
      el("button", { className: "link", textContent: "Just play", onclick: () => { guessed[n.key] = guess = { who: null, told: true, n }; asking = false; box.replaceChildren(el("p", { className: "small", textContent: watching(n) })); } }));
    return box;
  }
  function truth(n) { // what the recorded run says, in the words of the guess
    const v = by(n.versus), R = [film.runs[`${v.key}@${n.stage}`], film.runs[`${n.key}@${n.stage}`]];
    if (HELD.has(n.stage)) {
      const end = r => [...r.frames].reverse().find(f => f.t != null).t, a = end(R[0]), b = end(R[1]);
      return Math.abs(a - b) < .1 * Math.max(a, b) ? "About the same" : a < b ? v.title : n.title;
    }
    const when = r => r.frames.find(f => f.c < .1)?.e ?? Infinity, a = when(R[0]), b = when(R[1]);
    return a === Infinity && b === Infinity ? "Neither, in this run" : a <= b ? v.title : n.title;
  }
  function reveal() {
    const box = $("guess"); if (!guess || guess.told || !box || !show) return; guess.told = true;
    const right = truth(guess.n), ok = right === guess.who; remember("guess", guess.n.key, ok);
    box.replaceChildren(el("p", { className: ok ? "right" : "wrong", textContent: `${ok ? "Right" : "Not this time"}: ${right === "About the same" || right.startsWith("Neither") ? right.toLowerCase() : right}. ${watching(guess.n)}` }));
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
      b.dataset.key = n.key; b.firstChild.dataset.year = n.year; box.append(b);
    }
    const L = catalog.lineage, intro = $("treeintro");
    const q = (n, title, text) => el("li", {}, el("span", { className: "qn", textContent: n }), el("b", { textContent: title }), el("span", {}, ...text));
    intro.replaceChildren(
      el("p", { className: "lead", textContent: "Every optimizer answers three questions, then takes the same step. Each one below changed one answer, to fix a problem of an older one." }),
      el("ol", { className: "three" },
        q("1", "Which slope?", ["All examples, or a small random batch."]),
        q("2", "Which way?", ["The slope now, a remembered speed, or a look ahead: the direction ", math(L.glossary.find(x => x[1] === "direction")[0]), "."]),
        q("3", "How far, for each weight?", ["The same for all, scaled by its own history, or equal for every direction of a layer: the scale ", math(L.glossary.find(x => x[1] === "scale")[0]), "."])),
      el("div", { className: "introrow" }, Learn.reviewButton(), el("div", { className: "templ" }, el("span", { className: "small", textContent: "The step they all take:" }), math(L.template)),
      el("details", { className: "words" }, el("summary", { textContent: "The words used here, and a word on scale" }),
        el("dl", {}, ...L.glossary.flatMap(([sym, word, meaning]) => [el("dt", {}, math(sym), ` ${word}`), el("dd", { textContent: meaning })])),
        el("p", { className: "scale", textContent: "These networks have 33 to 337 weights. Optimizers such as AdamW and Muon were made for models with millions or billions, where the differences can be larger or smaller than here." }))),
      el("p", { className: "small", id: "tally" }));
    Learn.decorate(intro);
    tally();
    $("viewtree").onclick = () => view(false); $("viewtable").onclick = () => view(true);
    $("lecture").onclick = () => lecture(!document.body.classList.contains("lecture"));
    addEventListener("keydown", ev => { // in lecture mode the arrows walk the tree in the order it grew
      if (!T.on || !document.body.classList.contains("lecture") || ev.target.closest?.("input,textarea,select,[role=tablist]")) return;
      const order = nodes().slice().sort((a, b) => a.year - b.year), k = order.findIndex(n => n.key === picked);
      if (ev.key === "ArrowRight" && k < order.length - 1) pick(order[k + 1].key); else if (ev.key === "ArrowLeft" && k > 0) pick(order[k - 1].key); else if (ev.key === "Escape") lecture(false); else return;
      ev.preventDefault();
    });
    built = true;
  }
  function layout() {
    if (!built || !T.on) return;
    const box = $("treemap"), wide = box.clientWidth >= 560, fam = catalog.lineage.families, order = nodes().slice().sort((a, b) => a.year - b.year);
    box.classList.toggle("list", !wide);
    const svg = box.querySelector("svg"); svg.replaceChildren();
    const buttons = [...box.querySelectorAll(".tnode")], at = {};
    if (!wide) { box.style.height = ""; order.forEach(n => box.append(buttons.find(b => b.dataset.key === n.key))); mark(); return strip(); }
    const lane = box.clientWidth / fam.length, top = 34, row = 60, w = lane - 18;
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
  function tally() {
    const p = progress(), ex = nodes().filter(n => n.exercise).length, done = Object.keys(p.ex).length, right = Object.values(p.guess).filter(Boolean).length, asked = Object.keys(p.guess).length;
    const box = $("tally"); if (box) box.textContent = done || asked ? `Your progress: ${done} of ${ex} exercises done, ${right} of ${asked} guesses right.` : "";
  }
  function strip() { // the picked chip, scrolled to the middle of the strip
    const box = $("treemap"), b = box.querySelector(`.tnode[data-key="${picked}"]`); if (!b || !box.classList.contains("list")) return;
    box.scrollTo({ left: b.offsetLeft - box.clientWidth / 2 + b.offsetWidth / 2, behavior: calm ? "auto" : "smooth" });
  }
  function mark() {
    const p = progress();
    document.querySelectorAll(".tnode").forEach(b => { b.setAttribute("aria-pressed", b.dataset.key === picked); b.classList.toggle("done", !!p.ex[b.dataset.key]); b.classList.toggle("guessed", !!p.guess[b.dataset.key]); });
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
  /* ---- in real code: the PyTorch line, what it keeps per weight ---- */
  function pytorch(n) {
    if (!n.torch) return [];
    const pre = el("pre", { className: "torch", textContent: n.torch }), copy = el("button", { textContent: "Copy" });
    copy.onclick = () => navigator.clipboard?.writeText(n.torch).then(() => { copy.textContent = "Copied"; setTimeout(() => copy.textContent = "Copy", 1500); });
    const mem = n.state == null ? "It keeps two matrices per layer and their roots: how much depends on the layer's shape." :
      `It keeps ${n.state === 0 ? "nothing" : n.state === 1 ? "one number" : `${n.state} numbers`} per weight: for a 30-million-weight model, such as a 3D U-Net, that is ${n.state * 120} MB in 32-bit floats, on top of 120 MB of weights and 120 MB of gradients.`;
    return [section("In PyTorch", el("div", { className: "torchbox" }, pre, copy), el("p", { className: "small", textContent: [n.torch_note, mem].filter(Boolean).join(" ") }))];
  }
  function rangeTest(n) { // Smith 2017, run live: the rate grows from 1/10,000 of the setting to ten times it
    if (n.key === "schedule_free" || n.key === "gd") return [];
    const out = el("div", { className: "rangeout" }), go = el("button", { textContent: "Run the range test" });
    go.onclick = async () => {
      if (!Engine.ready) return out.replaceChildren(el("p", { className: "small", textContent: "Python is still starting. Try again in a moment." }));
      go.disabled = true; out.replaceChildren(el("p", { className: "small", textContent: "Training once, with a rate that grows…" }));
      try {
        const budget = 3000, R = await Engine.ask({ op: "solve", problem: { kind: "network", preset: n.stage }, method: n.lab, budget, seed: 0, params: { ...(n.settings || {}), schedule: "range test" } });
        const rate = catalog.methods.network.find(m => m.key === n.lab).params.find(p => p.name === "rate").default * (n.settings?.rate ? n.settings.rate / catalog.methods.network.find(m => m.key === n.lab).params.find(p => p.name === "rate").default : 1);
        const pts = R.frames.filter(f => f.h != null).map(f => [rate * 1e-4 * 1e5 ** Math.min(1, f.e / budget), f.c]);
        const cs = pts.map(p => p[1]).filter(c => c > 0), W = 520, H = 170, pad = [44, 12, 12, 30], x0 = rate * 1e-4, x1 = rate * 10, lo = Math.min(...cs) / 1.5, hi = Math.min(10, Math.max(...cs) * 1.5);
        const X = v => pad[0] + Math.log(v / x0) / Math.log(x1 / x0) * (W - pad[0] - pad[1]), Y = c => pad[2] + Math.log(hi / Math.min(hi, Math.max(lo, c))) / Math.log(hi / lo) * (H - pad[2] - pad[3]);
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "sweep");
        const add = (tag, at, text) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(at)) e.setAttribute(k, v); if (text) e.textContent = text; svg.append(e); };
        for (const c of [10, 3, 1, .3, .1, .03, .01, .003, .001, 3e-4, 1e-4].filter(c => c >= lo && c <= hi).filter((c, i, all) => all.length <= 5 || [10, 1, .1, .01, .001, 1e-4].includes(c))) { add("line", { x1: pad[0], x2: W - pad[1], y1: Y(c), y2: Y(c), class: "grid" }); add("text", { x: pad[0] - 6, y: Y(c) + 4, "text-anchor": "end" }, String(c)); }
        for (let k = -4; k <= 1; k++) add("text", { x: X(rate * 10 ** k), y: H - 10, "text-anchor": "middle" }, k === 0 ? "setting" : `×10${k < 0 ? "⁻" : ""}${"⁰¹²³⁴"[Math.abs(k)]}`);
        add("line", { x1: X(rate), x2: X(rate), y1: pad[2], y2: H - pad[3], class: "mark" });
        add("polyline", { points: pts.map(p => `${X(p[0])},${Y(p[1])}`).join(" "), fill: "none", stroke: "var(--m1)", "stroke-width": 2.5 });
        const best = pts.reduce((a, p) => p[1] < a[1] ? p : a, pts[0]);
        out.replaceChildren(svg, el("p", { className: "small", textContent: `The loss is lowest at a rate of about ${best[0].toPrecision(2)} (the setting is ${rate}). A common rule: take a rate a few times below that, where the loss still falls steadily.` }));
      } catch (e) { out.replaceChildren(el("p", { className: "small", textContent: e.message })); }
      go.disabled = false;
    };
    return [section("Find a learning rate yourself", el("p", { className: "small", textContent: `The range test (Smith 2017): train once on “${catalog.presets.network[n.stage]}” while the rate grows from a ten-thousandth of the setting to ten times it, and see where the loss is lowest and where it blows up.` }), go, out)];
  }
  function sharpChart(n) {
    const sh = film?.sharpness; if (!sh || !["gd", "sgd"].includes(n.key)) return [];
    const W = 520, H = 180, pad = [40, 12, 12, 30], steps = 500, top = 9, X = t => pad[0] + t / steps * (W - pad[0] - pad[1]), Y = v => pad[2] + (1 - Math.max(0, Math.min(top, v)) / top) * (H - pad[2] - pad[3]);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "sweep");
    const add = (tag, at, text) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(at)) e.setAttribute(k, v); if (text) e.textContent = text; svg.append(e); };
    for (const v of [0, 2, 4, 6, 8]) { add("line", { x1: pad[0], x2: W - pad[1], y1: Y(v), y2: Y(v), class: "grid" }); add("text", { x: pad[0] - 6, y: Y(v) + 4, "text-anchor": "end" }, String(v)); }
    for (const t of [0, 100, 200, 300, 400, 500]) add("text", { x: X(t), y: H - 10, "text-anchor": "middle" }, t ? String(t) : "step 0");
    Object.entries(sh).forEach(([rate, rows], i) => {
      add("line", { x1: pad[0], x2: W - pad[1], y1: Y(2 / rate), y2: Y(2 / rate), stroke: `var(--m${i})`, "stroke-dasharray": "5 4" });
      add("text", { x: W - pad[1] - 4, y: Y(2 / rate) - 4, "text-anchor": "end", style: `fill:var(--m${i})` }, `2 / ${rate}`);
      add("polyline", { points: rows.map(r => `${X(r[0])},${Y(r[2])}`).join(" "), fill: "none", stroke: `var(--m${i})`, "stroke-width": 2.5 });
    });
    return [section("The edge of stability", el("p", { className: "small", textContent: "Full-batch gradient descent on the spiral at two rates: the steepest curvature of the loss (the top eigenvalue of the Hessian), step by step. It climbs until it reaches 2 divided by the rate (dashed) and goes no higher: a step that long would overshoot any steeper valley, so training pushes back to flatter ground. The slower rate hovers on its line; the faster one is thrown back below it (Cohen et al. 2021)." }), svg)];
  }
  function parts(n, picture = true) { // the shared middle of a card, for the lab's "How they work" too
    return [el("dl", { className: "fixes pfp" },
        ...(n.problem ? [el("dt", {}, dot(0), "Problem"), el("dd", { textContent: n.problem })] : []),
        el("dt", {}, dot(1), "Fix"), el("dd", { className: "fix", textContent: n.fix }),
        el("dt", {}, "Price"), el("dd", { textContent: n.price + (n.note ? ` ${n.note}` : "") }),
        ...(picture ? [el("dt", {}, "Picture it"), el("dd", { className: "picture", textContent: n.picture })] : [])),
      ...(n.myth ? [el("p", { className: "myth", textContent: n.myth })] : [])];
  }

  /* ---- the learning rate: final loss against the rate, five runs each ----*/
  function sweep(n) {
    const v = by(n.versus), at = ["spiral", "squeezed"].includes(n.stage) ? n.stage : "spiral", rows = [v, n].map(o => bench?.sweep?.[o.key]?.[at]);
    if (!rows[0] || !rows[1]) return [];
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), W = 520, H = 190, pad = [44, 12, 14, 30];
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "sweep"); svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `Final loss against the learning rate for ${v.title} and ${n.title}`);
    const lo = 1e-4, hi = 3, X = k => pad[0] + k / 6 * (W - pad[0] - pad[1]), Y = c => pad[2] + Math.log(hi / Math.min(hi, Math.max(lo, c))) / Math.log(hi / lo) * (H - pad[2] - pad[3]);
    const add = (tag, at, text) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, val] of Object.entries(at)) e.setAttribute(k, val); if (text) e.textContent = text; svg.append(e); return e; };
    for (const c of [1, 1e-1, 1e-2, 1e-3]) { add("line", { x1: pad[0], x2: W - pad[1], y1: Y(c), y2: Y(c), class: "grid" }); add("text", { x: pad[0] - 6, y: Y(c) + 4, "text-anchor": "end" }, c >= .1 ? String(c) : c.toExponential(0)); }
    ["÷30", "÷10", "÷3", "default", "×3", "×10", "×30"].forEach((t, k) => add("text", { x: X(k), y: H - 10, "text-anchor": "middle" }, t));
    add("line", { x1: X(3), x2: X(3), y1: pad[2], y2: H - pad[3], class: "mark" });
    rows.forEach((row, i) => {
      add("polyline", { points: row.map((r, k) => `${X(k)},${Y(r[2])}`).join(" "), fill: "none", stroke: `var(--m${i})`, "stroke-width": 2.5 });
      row.forEach((r, k) => add("circle", { cx: X(k), cy: Y(r[2]), r: 3.5, fill: `var(--m${i})` }));
    });
    return [el("p", { className: "small", textContent: `Final loss on “${catalog.presets.network[at]}” at seven learning rates, middle of 5 runs (lower is better). A wide valley means the rate is easy to choose; the dashed line is the default.` }), svg];
  }
  function spectrumChart() {
    const sp = film?.spectrum; if (!sp) return [];
    const row = (name, i, vals) => el("div", { className: "spec" }, el("span", { textContent: name }), el("i", {}, ...vals.map(v => el("b", { style: `height:${Math.max(2, 100 * v)}%;background:var(--m${i})`, title: v.toFixed(2) }))));
    return [el("p", { className: "small", textContent: "How long each direction of one hidden layer's step is, longest first (after 150 steps on “Deep and fading”). AdamW's step is one strong direction and little else; Muon's are all of similar length." }),
      el("div", { className: "specs" }, row("AdamW", 0, sp.adamw), row("Muon", 1, sp.muon))];
  }
  function byHand(n) {
    const B = n.byhand; if (!B) return [];
    const head = el("tr", {}, ...B.cols.map(c => el("th", { textContent: c }))), body = el("tbody"); let shown = 0;
    const rows = B.rows.map(r => el("tr", {}, ...B.cols.map(c => { const td = el("td", { textContent: c === "t" || c === "g" ? r[c] : "?" }); td.dataset.v = r[c]; return td; })));
    body.append(...rows);
    const next = el("button", { textContent: "Show the next row" });
    next.onclick = () => { rows[shown].querySelectorAll("td").forEach(td => td.textContent = td.dataset.v); shown++; if (shown === rows.length) next.remove(); };
    return [section("Work it out by hand",
      el("p", { className: "small", textContent: `One weight, three slopes. Given: ${B.given}. Fill in each row, then check it.` }),
      el("div", { className: "formulas" }, ...B.formula.map(f => math(f))),
      el("div", { className: "scroll" }, el("table", { className: "byhand" }, el("thead", {}, head), body)), next)];
  }
  function exercise(n) {
    if (!n.exercise) return [];
    const from = by(n.exercise), hint = n.change ? `${n.change[0]}  →  ${n.change[1]}` : "";
    return [section("Try it yourself",
      el("p", { textContent: `Start from ${from.title}'s code and change it until it trains exactly like ${n.title}: the same loss after 64, 256, 1,024 and 4,000 examples, to nine digits.` }),
      ...(hint ? [el("p", { className: "small" }, "Hint, the one change: ", el("code", { textContent: hint }))] : []),
      el("div", { className: "acts" }, el("button", { className: "go", textContent: `Start: ${from.title} → ${n.title}`, onclick: () => startFrom(from.code, `Exercise: turn ${from.title} into ${n.title}. Change the code, then press “Check against ${n.title}”.`, n.key) })))];
  }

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
  function rule(n) { return ruleBox(n.rule, n.code ? "Python, as in the editor" : "Python", n.title); }
  function ruleBox(rows, label, context, castKey) { // equations on the left, the Python that does each one on the right, a note under both
    const box = el("div", { className: "rule" });
    box.append(el("span", { className: "head", textContent: "Math" }), el("span", { className: "head", textContent: label }));
    const told = new Set(); // each derivation is offered once per box, under the first row that needs it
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
      if (!r.was && r.dk && !told.has(r.dk) && catalog.lineage.derive?.[r.dk]) {
        told.add(r.dk);
        why.append(el("button", { className: "dbtn", textContent: "Where does this come from?", onclick: () => Learn.open(r.dk, context) }));
      }
    });
    tagMath(box); link(box);
    if ((castKey || "").startsWith("lab:")) box.querySelectorAll(".sym").forEach(e => e.classList.remove("sym-g", "sym-m", "sym-s", "sym-d", "sym-S", "sym-w")); // letters mean other things there
    Learn.decorate(box, castKey);
    return box;
  }

  function pick(key, tapped) {
    picked = key; const n = by(key), ev = evidence(n), box = $("node"), v = by(n.versus); mark(); strip(); save();
    if (!$("treetable").hidden) view(false);
    const link = k => el("button", { className: "chip", textContent: by(k).title, onclick: () => pick(k, true) });
    const from = n.parents.map(k => by(k).title).join(" and "), cd = n.code && changes(n), full = n.code || by("muon").code;
    const H = film?.hills?.[key], who = (name, i) => el("span", { className: "who" }, dot(i), el("b", { textContent: name }), el("span", { id: `now${i}` }));
    const hillcv = el("canvas", { id: "hill", ariaLabel: `${v.title} and ${n.title} rolling down the loss of the network` }); hands(hillcv);
    const out = cd ? cd.d.filter(r => r[0] === "-").length : 0, inn = cd ? cd.d.filter(r => r[0] === "+").length : 0;
    const swatch = (cls, text) => el("span", { className: `key ${cls}`, textContent: text });
    const others = nodes().filter(o => o.key !== n.key).sort((p, q) => p.year - q.year);
    const pickOther = el("select", { ariaLabel: "Compare with another optimizer" }, el("option", { value: "", textContent: "Compare with…" }), ...others.map(o => el("option", { value: o.key, textContent: o.title })));
    pickOther.onchange = () => { if (pickOther.value) watch({ ...ev, pair: [by(pickOther.value), n] }); };
    const watchPart = section(`Watch them train on “${catalog.presets.network[n.stage]}”`,
        el("div", { id: "reel" },
          el("div", { className: "legend" }, who(v.title, 0), who(n.title, 1)),
          hillcv,
          el("canvas", { id: "reelcurve", ariaLabel: "Loss of both against examples seen" }),
          el("p", { className: "small" }, el("span", { id: "reelclock" }), H ? `. Height = loss, on a flat slice through all ${H.weights} weights that holds ${Math.round(100 * H.share)}% of their movement. Curves: this run; shaded: the middle half of 20 runs${HELD.has(n.stage) ? "; dashed: loss on held-out points" : ""}. ${GL.ready() ? "Drag to turn, click" : "Click"} to pause.` : ""),
          el("button", { className: "link", textContent: "Save the curve as PNG", onclick: () => Object.assign(document.createElement("a"), { href: $("reelcurve").toDataURL("image/png"), download: `${key}-loss.png` }).click() })),
        ...bars(ev),
        el("div", { className: "acts" }, el("button", { textContent: "Open both in the lab", onclick: () => watch(ev) }), pickOther));
    const wholeCode = el("details", { className: "more" }, el("summary", { textContent: cd ? `The whole code, and every line that differs from ${cd.o.title}` : "The whole code" }),
        ...(cd ? [el("p", { className: "small legend2" }, el("span", { className: "del key" }, `− ${out} line${out === 1 ? "" : "s"} of ${cd.o.title}`), el("span", { className: "add key" }, `+ ${inn} new line${inn === 1 ? "" : "s"}`))] : []),
        ...(n.code ? [codeBlock(cd ? cd.d : n.code.replace(/\n+$/, "").split("\n").map(t => [" ", t]))]
          : [el("p", { className: "small", textContent: "Not in the editor: it needs matrix roots or singular values. Start from Muon instead." })]),
        el("div", { className: "acts" }, el("button", { textContent: n.code ? "Start your own from this" : "Start your own from Muon", onclick: () => startFrom(full, `Started from ${n.code ? n.title : "Muon"}. Change a line, press Run, then test it on all five problems.`) })));
    const TABS = [ // what you do with the card: watch it, read its rule, practise, tune it, use it
      ["overview", "Overview", [watchPart, section(n.problem ? "What it fixes" : "What it does", ...parts(n))]],
      ["rule", "The rule", [section("Equations next to the code",
        el("p", { className: "small template" }, "Every optimizer steps ", math(catalog.lineage.template), n.parents.length ? ". Marked in both columns:" : ". This one sets the direction and the scale."),
        ...(n.parents.length ? [el("p", { className: "small template" }, swatch("old", "before"), " → ", swatch("new", `what ${n.title} does instead`))] : []),
        rule(n),
        el("p", { className: "small", textContent: "Point at or tap a symbol to see what it is: it lights up in both columns." }),
        ...(n.key === "muon" || n.key === "shampoo" ? spectrumChart() : [])), wholeCode]],
      ["practice", "Practice", [...byHand(n), ...exercise(n)]],
      ["tune", "Learning rate", [...(bench?.sweep ? [section("How touchy is the learning rate?", ...sweep(n))] : []), ...rangeTest(n), ...sharpChart(n)]],
      ["code", "In PyTorch", pytorch(n)],
    ].filter(t => t[2].length);
    if (!TABS.some(t => t[0] === tab)) tab = "overview";
    const bar = el("div", { className: "ctabs", role: "tablist", ariaLabel: `About ${n.title}` });
    const panes = TABS.map(([id, , kids]) => el("div", { className: "cpane", id: `pane-${id}`, role: "tabpanel", ariaLabelledby: `tab-${id}`, hidden: id !== tab }, ...kids));
    const go = (id, focus) => {
      tab = id; drawn = "";
      bar.querySelectorAll("[role=tab]").forEach(b => { const on = b.dataset.id === id; b.ariaSelected = String(on); b.tabIndex = on ? 0 : -1; if (on && focus) b.focus(); });
      panes.forEach(p => p.hidden = p.id !== `pane-${id}`);
      if (T.on) history.replaceState(null, "", `#optimizers/${key}${id === "overview" ? "" : "/" + id}`);
    };
    TABS.forEach(([id, label]) => { const b = el("button", { role: "tab", id: `tab-${id}`, textContent: label, ariaSelected: String(id === tab), tabIndex: id === tab ? 0 : -1 }); b.dataset.id = id; b.setAttribute("aria-controls", `pane-${id}`); b.onclick = () => go(id); bar.append(b); });
    bar.onkeydown = e => { // arrow keys move between the tabs
      const ids = TABS.map(t => t[0]), k = ids.indexOf(tab), to = { ArrowRight: k + 1, ArrowLeft: k - 1, Home: 0, End: ids.length - 1 }[e.key];
      if (to == null) return; e.preventDefault(); go(ids[(to + ids.length) % ids.length], true);
    };
    box.replaceChildren(
      el("header", {},
        el("h3", { textContent: n.title }),
        el("p", { className: "meta", textContent: `${n.year} · ${n.who}` }),
        el("p", { className: "short", textContent: n.short }),
        ...(n.parents.length || kids(n).length ? [el("p", { className: "links" }, ...(n.parents.length ? ["Comes from ", ...n.parents.map(link)] : []), ...(kids(n).length ? [n.parents.length ? " · Led to " : "Led to ", ...kids(n).map(c => link(c.key))] : []))] : [])),
      bar, ...panes);
    go(tab);
    Learn.decorate(box); held = false; play(n);
    if (tapped && $("treemap").classList.contains("list") && box.getBoundingClientRect().top < 0) box.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }
  const math = html => { const s = el("span", { className: "mathin" }); s.innerHTML = html; return s; }; // our own MathML, from lineage.py

  /* ---- the same eleven side by side: which slope, which direction, what scale, what it remembers, the one change ---- */
  function table() { // the same optimizers side by side, each answer in symbols and in words
    const head = ["Optimizer", "Slope measured on", "Which way: D", "How far: S", "Remembers", "What changed"];
    const t = el("table", { className: "compare" }, el("thead", {}, el("tr", {}, ...head.map(h => el("th", { textContent: h })))));
    const body = el("tbody"), both = (html, words) => { const td = el("td", { className: "both" }), m = el("div", { className: "m" }); m.innerHTML = html; td.append(m, el("div", { className: "w", textContent: words })); return td; };
    for (const n of nodes().slice().sort((a, b) => a.year - b.year)) {
      const tr = el("tr", { tabIndex: 0, onclick: () => pick(n.key, true), onkeydown: e => { if (e.key === "Enter") pick(n.key, true); } });
      const change = el("td", { className: "change" }, el("p", { textContent: n.words.change }), ...(n.change ? [el("div", { className: "codechange" }, el("code", { className: "tok-old", textContent: n.change[0] }), el("span", { textContent: " → " }), el("code", { className: "tok-new", textContent: n.change[1] }))] : []));
      tr.append(el("th", {}, el("b", { textContent: n.title }), el("span", { textContent: String(n.year) })), el("td", { textContent: n.table.slope }), both(n.table.D, n.words.D), both(n.table.S, n.words.S),
        el("td", {}, el("div", { textContent: n.table.memory }), el("div", { className: "w num", textContent: n.state == null ? "varies with the layers" : `${n.state * 120} MB for 30M weights` })), change);
      body.append(tr);
    }
    t.append(body);
    const key = el("div", { className: "tablekey" },
      el("p", {}, "Every optimizer takes the same step ", math(catalog.lineage.template), ". It only chooses two things for each weight:"),
      el("div", { className: "keyrow" },
        el("div", {}, el("b", {}, math('<math><mi>D</mi></math>'), " which way"), el("span", { textContent: "the slope now (g), a remembered speed (m), or only its sign" })),
        el("div", {}, el("b", {}, math('<math><mi>S</mi></math>'), " how far"), el("span", { textContent: "1 for everyone, or each weight's own history of slopes (√s), so loud weights step short" }))),
      el("p", { className: "small", textContent: `Read down a column to see one question answered ${nodes().length} ways. Point at a symbol to see what it is; click a row for its card.` }));
    $("treetable").replaceChildren(el("div", { className: "tablehead" }, key, el("button", { textContent: "Print this table", onclick: () => print() })), el("div", { className: "scroll" }, t));
    Learn.decorate($("treetable"));
  }
  function lecture(on) {
    document.body.classList.toggle("lecture", on); $("lecture").ariaPressed = String(on); $("lecture").textContent = on ? "← → next card · Esc to leave" : "Lecture mode";
    if (on) { view(false); document.documentElement.requestFullscreen?.().catch(() => {}); $("node").scrollIntoView({ block: "start" }); }
    else if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
    layout(); drawn = "";
  }
  function view(asTable) {
    $("treetable").hidden = !asTable; document.querySelector(".treebody").hidden = asTable;
    $("viewtree").ariaPressed = String(!asTable); $("viewtable").ariaPressed = String(asTable);
    if (asTable) table(); else layout();
  }

  function open(key, part) {
    if (key && catalog?.lineage?.nodes.some(n => n.key === key)) picked = key;
    if (part) tab = part;
    if (!catalog?.lineage) return;
    Game.close(); T.on = true; document.body.classList.add("reading"); $("tree").hidden = false;
    document.querySelectorAll("#tabs a").forEach(a => a.id === "treetab" ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (!built) build(); reel(); layout(); pick(by(picked) ? picked : "gd"); save();
  }
  function close() { if (!T.on) return; T.on = false; document.body.classList.remove("reading"); $("tree").hidden = true; }
  return T;
})();
