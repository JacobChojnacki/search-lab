"use strict";
/* The family tree of optimizers: who came from whom, what each one changed, and what our own runs say about it. */
const Tree = (() => {
  const T = { on: false, open, close, layout };
  let picked = "gd", built = false;
  const nodes = () => catalog.lineage.nodes, by = k => nodes().find(n => n.key === k);
  const kids = n => nodes().filter(c => c.parents.includes(n.key));
  const named = k => ({ low: "the spiral at a rate ten times too low", high: "the spiral at a rate ten times too high" })[k] || `“${catalog.presets.network[k] || k}”`;
  const runs = v => Math.round(v * 20);
  const LANES = { "one rate for all": "One step size for all weights", "a rate per weight": "A step size for every weight", "whole matrices": "Whole layers at once" };

  /* ---- what 20 runs per problem say about a pair ---- */
  function compare(child, parent) {
    const a = bench?.network?.[parent.lab], b = bench?.network?.[child.lab];
    if (!a || !b || parent.settings || child.settings) return null;
    const rows = Object.keys(b).filter(c => a[c]).map(c => ({ c, d: b[c][0] - a[c][0], fast: a[c][1] / b[c][1], both: a[c][0] >= .9 && b[c][0] >= .9 }));
    const up = rows.reduce((m, x) => x.d > m.d ? x : m, { d: -9 }), down = rows.reduce((m, x) => x.d < m.d ? x : m, { d: 9 });
    const quick = rows.filter(x => x.both).reduce((m, x) => Math.abs(Math.log(x.fast)) > Math.abs(Math.log(m.fast)) ? x : m, { fast: 1 });
    return { a, b, up, down, quick, weight: Math.max(up.d, -down.d, Math.abs(Math.log(quick.fast)) / 4) };
  }
  function evidence(node) {
    if (!node.parents.length || node.parents.includes("gd")) { // gradient descent against SGD, from the fair test's five runs
      const g = bench?.trial?.gd?.spiral, s = bench?.trial?.sgd?.spiral;
      return { pair: [by("gd"), by("sgd")], problem: "spiral", text: g && s ? [`With the same 30,000 examples, gradient descent took 187 steps and learned the spiral in ${g[0]} of 5 runs. SGD took 1,875 steps and learned it in ${s[0]} of 5.`] : [] };
    }
    const pairs = node.parents.map(by).map(p => ({ p, r: compare(node, p) })).filter(x => x.r);
    if (!pairs.length) return { pair: [by(node.parents[0]), node], problem: "spiral", text: [] };
    const { p, r } = pairs.reduce((m, x) => x.r.weight > m.r.weight ? x : m), out = []; let problem = null;
    if (r.up.d >= .15) { out.push(`On ${named(r.up.c)}, ${p.title} learned in ${runs(r.a[r.up.c][0])} of 20 runs and ${node.title} in ${runs(r.b[r.up.c][0])}.`); problem = r.up.c; }
    else if (r.quick.c && Math.abs(Math.log(r.quick.fast)) > Math.log(1.3)) {
      const c = r.quick.c, [f, s] = r.quick.fast > 1 ? [node, p] : [p, node], fx = f === node ? r.b : r.a, sx = f === node ? r.a : r.b;
      out.push(`Both learned ${named(c)} almost every time, but ${f.title} needed ${num(fx[c][1])} examples and ${s.title} ${num(sx[c][1])}.`); problem = c;
    } else out.push(`In our runs ${node.title} and ${p.title} did about equally well.`);
    if (r.down.d <= -.15) { out.push(`But on ${named(r.down.c)} it learned in ${runs(r.b[r.down.c][0])} of 20 runs, and ${p.title} in ${runs(r.a[r.down.c][0])}.`); problem = problem || r.down.c; }
    return { pair: [p, node], problem: problem || "spiral", text: out };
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
    $("treeintro").textContent = "Every optimizer answers one question. The slope says which way is down: how far should each weight step, and in exactly which direction? Each one below fixed a problem of the one before it, and sometimes brought a new one. Pick one to see what it changed, watch it race its parent, or start your own from its code.";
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
    picked = key; const n = by(key), ev = evidence(n), box = $("node"); mark(); save();
    const link = k => el("button", { className: "chip", textContent: by(k).title, onclick: () => pick(k, true) });
    const section = (head, ...body) => [el("h4", { textContent: head }), ...body];
    const older = new Set(n.parents.flatMap(k => [...lines(by(k).code)])), code = n.code || by("muon").code;
    const pre = el("pre"); (n.code || "").replace(/\n+$/, "").split("\n").forEach(l => pre.append(el("span", { className: older.size && l.trim() && !older.has(l.trim()) ? "new" : "", textContent: l || " " })));
    const [a, b] = ev.pair, other = a === n ? b : a;
    box.replaceChildren(
      el("h3", { textContent: n.title }),
      el("p", { className: "meta", textContent: `${n.year} · ${n.who}` }),
      el("p", { className: "short", textContent: n.short }),
      ...(n.parents.length || kids(n).length ? [el("p", { className: "links" }, ...(n.parents.length ? ["Comes from ", ...n.parents.map(link)] : []), ...(kids(n).length ? [n.parents.length ? " · Led to " : "Led to ", ...kids(n).map(n => link(n.key))] : []))] : []),
      ...section(n.parents.length ? "What it fixed" : "The idea", el("p", { textContent: n.fixed })),
      ...section("Picture it", el("p", { textContent: n.picture })),
      ...section("In our tests", ...ev.text.map(t => el("p", { textContent: t })), el("p", { className: "small", textContent: n.parents.length && !n.parents.includes("gd") ? "Learned means the loss fell below 0.1 within 30,000 examples. Each run starts from other first weights." : "Five runs, each from other first weights." })),
      ...section("Watch out", el("p", { textContent: n.careful })),
      ...section("It remembers", el("p", { textContent: n.remembers })),
      el("div", { className: "acts" },
        el("button", { className: "go", textContent: `Watch it against ${other.title}`, onclick: () => watch(ev) }),
        el("button", { textContent: n.code ? "Start your own from this" : "Start your own from Muon", onclick: () => startFrom(code, `Started from ${n.code ? n.title : "Muon"}. Change a line, press Run, then test it on all five problems.`) })),
      ...(n.code ? section(n.parents.length ? `The rule in code, new lines compared with ${n.parents.map(k => by(k).title).join(" and ")} marked` : "The rule in code", pre)
        : section("The rule", el("p", { textContent: "Momentum as in Muon; then every singular value s of the layer's momentum becomes s divided by the square root of s squared plus tau squared, where tau is the edge of the noise measured from the two halves of the batch. Far above the noise this is Muon, deep in it a plain SGD step. It needs more than the editor offers, so start from Muon." }))));
    if (tapped && $("treemap").classList.contains("list")) box.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }

  function open() {
    if (!catalog?.lineage) return;
    Game.close(); T.on = true; document.body.classList.add("reading"); $("tree").hidden = false;
    document.querySelectorAll("#tabs a").forEach(a => a.id === "treetab" ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (!built) build(); layout(); pick(by(picked) ? picked : "gd"); save();
  }
  function close() { if (!T.on) return; T.on = false; document.body.classList.remove("reading"); $("tree").hidden = true; }
  return T;
})();
