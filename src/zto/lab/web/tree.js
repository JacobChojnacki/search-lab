"use strict";
/* The family tree of optimizers: who came from whom, what each one changed, and what our own runs say about it. */
const Tree = (() => {
  const T = { on: false, open, close, layout, tick: now => tick(now) };
  let picked = "gd", built = false;
  const nodes = () => catalog.lineage.nodes, by = k => nodes().find(n => n.key === k);
  const kids = n => nodes().filter(c => c.parents.includes(n.key));
  const named = k => ({ low: "the spiral at a rate ten times too low", high: "the spiral at a rate ten times too high" })[k] || `“${catalog.presets.network[k] || k}”`;
  const runs = v => Math.round(v * 20);
  const LANES = { "one rate for all": "One step size for all weights", "a rate per weight": "A step size for every weight", "whole matrices": "Whole layers at once" };

  /* ---- one sentence of evidence, for the pair and problem shown ---- */
  function evidence(n) {
    const v = by(n.versus), at = n.stage, a = bench?.network?.[v.lab]?.[at], b = bench?.network?.[n.lab]?.[at];
    const say = (who1, x, who2, y, of) => `Over ${of} runs on this problem, ${who1} learned it in ${x} and ${who2} in ${y}.`;
    let text;
    if (a && b && !v.settings && !n.settings) {
      if (Math.abs(b[0] - a[0]) >= .15) text = say(v.title, runs(a[0]), n.title, runs(b[0]), 20);
      else if (a[0] >= .9 && b[0] >= .9 && Math.abs(Math.log(a[1] / b[1])) > Math.log(1.3)) { const [f, fx, s2, sx] = a[1] > b[1] ? [n, b, v, a] : [v, a, n, b]; text = `Over 20 runs both learned it; ${f.title} needed ${num(fx[1])} examples, ${s2.title} ${num(sx[1])}.`; }
      else text = `Over 20 runs on this problem the two did about equally well.`;
    } else if (bench?.trial?.[v.key]?.[at] && bench?.trial?.[n.key]?.[at]) text = say(v.title, bench.trial[v.key][at][0], n.title, bench.trial[n.key][at][0], 5);
    else { const r = film?.runs; text = r ? `In this run ${v.title} ends at ${r[`${v.key}@${at}`].score.toLowerCase()} and ${n.title} at ${r[`${n.key}@${at}`].score.toLowerCase()}.` : ""; }
    return { pair: [v, n], problem: at, text: text ? [`${text} Learned: loss below 0.1.`] : [] };
  }

  /* ---- the two trainings, played side by side ---- */
  let film = null, loading = null, show = null, clock = 0, last = 0, held = false, drawn = "";
  const SPAN = 7, REST = 1.6; // seconds of training, then a pause on the result
  async function reel() { if (film || loading) return loading; loading = fetch("tree.json").then(r => r.json()).then(d => film = d).catch(() => null); return loading; }
  function play(n) {
    show = null; drawn = ""; clock = 0;
    if (!film) { reel().then(() => { if (picked === n.key && T.on) { play(n); pick(n.key); } }); return; }
    const P = film.problems[n.stage], a = film.runs[`${n.versus}@${n.stage}`], b = film.runs[`${n.key}@${n.stage}`];
    if (!P || !a || !b) return;
    const top = Math.max(...[a, b].map(r => r.frames.at(-1).e));
    show = { P, runs: [a, b], top, names: [by(n.versus).title, n.title] };
  }
  const reached = u => Math.exp(u * Math.log(show.top / 50)) * 50; // examples seen at playback point u: slow at first, as in the lab
  const at = (R, e) => { let k = 0; while (k + 1 < R.frames.length && R.frames[k + 1].e <= e) k++; return k; };
  function tick(now) {
    const dt = Math.min(.1, (now - last) / 1000); last = now; if (!show || document.hidden) return;
    if (!held) clock = calm ? SPAN : (clock + dt) % (SPAN + REST);
    const e = reached(Math.min(1, clock / SPAN)), ks = show.runs.map(R => at(R, e)), key = ks.join() + (held ? "h" : "") + C.dark;
    if (key === drawn) return; drawn = key;
    document.querySelectorAll("#reel canvas.sheet").forEach((cv, i) => {
      const [g, w, h] = fit(cv, 1), R = show.runs[i], f = R.frames[ks[i]];
      drawNetwork(g, w, h, show.P, R, ks[i], C.m[i]);
      cv.parentElement.querySelector(".now").textContent = `${f.c >= 100 ? "loss far too high" : `loss ${+f.c.toPrecision(2)}`}${f.ok != null ? `, ${Math.round(100 * f.ok)}% right` : ""}`;
    });
    curve(e, ks);
    $("reelclock").textContent = `${num(e)} examples seen`;
  }
  function curve(e, ks) { // loss of both against examples seen, both axes logarithmic
    const cv = $("reelcurve"), [g, w, h] = fit(cv, .3), lo = 1e-4, hi = 1, x0 = 50, pad = 4;
    const X = v => pad + Math.log(Math.max(x0, v) / x0) / Math.log(show.top / x0) * (w - 2 * pad), Y = v => pad + Math.log(hi / Math.min(hi, Math.max(lo, v))) / Math.log(hi / lo) * (h - 2 * pad);
    g.fillStyle = C.plane; g.fillRect(0, 0, w, h); g.strokeStyle = C.rule; g.lineWidth = 1;
    for (const v of [1e-1, 1e-2, 1e-3]) { g.beginPath(); g.moveTo(0, Y(v)); g.lineTo(w, Y(v)); g.stroke(); }
    g.fillStyle = C.soft; g.font = '12px "Hanken Grotesk",sans-serif'; g.fillText("loss 0.1", 6, Y(.1) - 4);
    show.runs.forEach((R, i) => line(g, R.frames.slice(0, ks[i] + 1).map(f => [X(f.e), Y(f.c)]), C.m[i], 2.5));
    line(g, [[X(e), 0], [X(e), h]], C.ink, 1);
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
    $("treeintro").textContent = "Click an optimizer to watch it train, next to the one it improved on. Each fixed a problem of an older one.";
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
  const lines = code => new Set((code || "").split("\n").map(l => l.trim()).filter(Boolean));
  function pick(key, tapped) {
    picked = key; const n = by(key), ev = evidence(n), box = $("node"), v = by(n.versus); mark(); save();
    const link = k => el("button", { className: "chip", textContent: by(k).title, onclick: () => pick(k, true) });
    const older = new Set(n.parents.flatMap(k => [...lines(by(k).code)])), code = n.code || by("muon").code;
    const pre = el("pre"); (n.code || "").replace(/\n+$/, "").split("\n").forEach(l => pre.append(el("span", { className: older.size && l.trim() && !older.has(l.trim()) ? "new" : "", textContent: l || " " })));
    const screen = (who, i) => el("figure", { className: "screen" }, el("figcaption", {}, el("i", { style: `background:var(--m${i})` }), who), el("canvas", { className: "sheet", ariaLabel: `${who} training` }), el("p", { className: "now" }));
    box.replaceChildren(
      el("h3", { textContent: n.title }),
      el("p", { className: "meta", textContent: `${n.year} · ${n.who}` }),
      el("p", { className: "short", textContent: n.short }),
      el("div", { id: "reel", title: "Click to pause", onclick: () => { held = !held; drawn = ""; } },
        el("div", { className: "pair" }, screen(v.title, 0), screen(n.title, 1)),
        el("canvas", { id: "reelcurve", ariaLabel: "Loss of both against examples seen" }),
        el("p", { className: "small" }, el("span", { id: "reelclock" }), ` · on “${catalog.presets.network[n.stage]}”. Pale: the network says light. Dark: it says dark. The line is where it cannot decide. Click to pause.`)),
      el("p", { className: "picture", textContent: n.picture }),
      ...ev.text.map(t => el("p", { className: "small", textContent: t })),
      el("div", { className: "acts" },
        el("button", { className: "go", textContent: "Open both in the lab", onclick: () => watch(ev) }),
        el("button", { textContent: n.code ? "Start your own from this" : "Start your own from Muon", onclick: () => startFrom(code, `Started from ${n.code ? n.title : "Muon"}. Change a line, press Run, then test it on all five problems.`) })),
      el("details", { className: "more" }, el("summary", { textContent: n.parents.length ? "Why it exists, what to watch out for, its code" : "The idea, what to watch out for, its code" }),
        ...(n.parents.length || kids(n).length ? [el("p", { className: "links" }, ...(n.parents.length ? ["Comes from ", ...n.parents.map(link)] : []), ...(kids(n).length ? [n.parents.length ? " · Led to " : "Led to ", ...kids(n).map(c => link(c.key))] : []))] : []),
        el("h4", { textContent: n.parents.length ? "What it fixed" : "The idea" }), el("p", { textContent: n.fixed }),
        el("h4", { textContent: "Watch out" }), el("p", { textContent: n.careful }),
        el("h4", { textContent: "It remembers" }), el("p", { textContent: n.remembers }),
        ...(n.code ? [el("h4", { textContent: n.parents.length ? `The rule in code, new lines compared with ${n.parents.map(k => by(k).title).join(" and ")} marked` : "The rule in code" }), pre]
          : [el("h4", { textContent: "The rule" }), el("p", { textContent: "Momentum as in Muon; then every singular value s of the layer's momentum becomes s divided by the square root of s squared plus tau squared, where tau is the edge of the noise measured from the two halves of the batch. Far above the noise this is Muon, deep in it a plain SGD step." })])));
    held = false; play(n);
    if (tapped && $("treemap").classList.contains("list")) box.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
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
