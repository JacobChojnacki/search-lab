"use strict";
/* Learning aids for the equations: a card for every symbol you point at or tap, a sheet that walks through where an
   equation comes from (one step at a time, with a picture you can play with), a question to check yourself, and a
   small deck that brings the questions back after 1, 3, 7 and 21 days. */
const Learn = (() => {
  const CODE = { g: "g", gi: "g", m: "m", mi: "m", s: "s", si: "s", d: "D", di: "D", S: "S", Si: "S", w: "w", wi: "w", G: "G", M: "M" };
  const TONE = { g: "g", G: "g", m: "m", M: "m", s: "s", D: "d", S: "S", w: "w" }; // the six that carry a colour everywhere
  const css = name => { // a colour variable as the canvas can use it: light-dark() and var() resolved by the browser
    const probe = el("span", { style: `color:var(${name})` }); document.body.append(probe); const c = getComputedStyle(probe).color; probe.remove(); return c;
  };
  // what a letter means where it stands: the derivation of the nearest [data-cast], else the glossary
  const meanings = key => Object.fromEntries((catalog.lineage.derive[key]?.cast || []).map(([c, ...info]) => [c, info]));
  const contextOf = node => node.closest?.("[data-cast]")?.dataset.cast;
  const meaning = (node, t) => meanings(contextOf(node))[t] || catalog.lineage.symbols[t];

  /* ---- symbols: colour, a dotted line, and a card ---- */
  function decorate(root, castKey) { // castKey: the derivation whose meanings hold here (a lab method's letters differ)
    if (castKey) root.dataset.cast = castKey;
    const lab = (contextOf(root) || "").startsWith("lab:");
    root.querySelectorAll("mi, mo").forEach(e => {
      const t = e.textContent.trim(), info = meaning(e, t);
      if (!info || (e.tagName.toLowerCase() === "mo" && t !== "∇")) return;
      e.dataset.symbol = t; e.classList.add("symbol"); if (TONE[t] && !lab) e.classList.add("sym", `sym-${TONE[t]}`);
      e.setAttribute("tabindex", "0"); e.setAttribute("role", "button"); e.setAttribute("aria-label", `${t}: ${info[0]}`);
    });
    root.querySelectorAll(".line [data-sym]").forEach(e => { const k = CODE[e.textContent]; if (k) { e.dataset.symbol = k; e.classList.add("symbol"); } });
  }
  let tip = null, hideTimer = 0, showTimer = 0, anchor = null, shownAt = 0;
  function card(node) {
    const symbol = node.dataset.symbol, [name, says, code, shape] = meaning(node, symbol), tone = !(contextOf(node) || "").startsWith("lab:") && TONE[symbol];
    return [el("div", { className: "tiphead" }, el("span", { className: `tipsym ${tone ? "sym-" + tone : ""}`, textContent: symbol }), el("b", { textContent: name })),
      el("p", { textContent: says }),
      el("dl", {}, ...(code ? [el("dt", { textContent: "In code" }), el("dd", {}, el("code", { textContent: code }))] : []), ...(shape ? [el("dt", { textContent: "Size" }), el("dd", { textContent: shape })] : []))];
  }
  function show(target) {
    clearTimeout(hideTimer); if (!tip) { tip = el("div", { className: "symtip", role: "tooltip", id: "symtip" }); tip.onpointerenter = () => clearTimeout(hideTimer); tip.onpointerleave = () => hide(); }
    (target.closest("dialog") || document.body).append(tip);
    anchor = target; shownAt = Date.now(); tip.replaceChildren(...card(target)); tip.hidden = false; target.setAttribute("aria-describedby", "symtip");
    const r = target.getBoundingClientRect(), w = Math.min(300, innerWidth - 16); tip.style.width = `${w}px`;
    const left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)), below = r.bottom + 10 + tip.offsetHeight < innerHeight;
    Object.assign(tip.style, { left: `${left}px`, top: `${below ? r.bottom + 8 : r.top - tip.offsetHeight - 8}px` });
    tip.classList.toggle("above", !below); tip.style.setProperty("--arrow", `${r.left + r.width / 2 - left}px`);
  }
  function hide(now) { clearTimeout(showTimer); const go = () => { if (tip) tip.hidden = true; anchor?.removeAttribute("aria-describedby"); anchor = null; }; if (now) go(); else hideTimer = setTimeout(go, 160); }
  document.addEventListener("pointerover", e => { const t = e.target.closest?.("[data-symbol]"); if (!t || e.pointerType !== "mouse") return; clearTimeout(showTimer); showTimer = setTimeout(() => show(t), 120); });
  document.addEventListener("pointerout", e => { if (e.target.closest?.("[data-symbol]") && e.pointerType === "mouse") hide(); });
  document.addEventListener("click", e => { const t = e.target.closest?.("[data-symbol]"); if (t) { e.stopPropagation(); anchor === t && !tip?.hidden && Date.now() - shownAt > 400 ? hide(true) : show(t); } else if (!e.target.closest?.(".symtip")) hide(true); }, true);
  document.addEventListener("focusin", e => { const t = e.target.closest?.("[data-symbol]"); if (t) show(t); });
  document.addEventListener("focusout", e => { if (e.target.closest?.("[data-symbol]")) hide(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && tip && !tip.hidden) { hide(true); e.stopPropagation(); } }, true);
  addEventListener("scroll", () => hide(true), true);

  /* ---- the sheet: where an equation comes from ---- */
  let sheet = null;
  function dialog() {
    if (sheet) return sheet;
    sheet = el("dialog", { className: "sheet", ariaLabelledby: "sheettitle" });
    sheet.addEventListener("click", e => { if (e.target === sheet) close(); }); // a click on the dimmed page closes it
    sheet.addEventListener("close", () => { hide(true); sheet.returnTo?.focus?.(); });
    sheet.addEventListener("keydown", e => {
      if (e.target.closest("input, button.opt")) return;
      if (e.key === "ArrowRight" && sheet.querySelector(".next")?.textContent !== "Done") { sheet.querySelector(".next:not([hidden])")?.click(); e.preventDefault(); }
      if (e.key === "ArrowLeft") { sheet.querySelector(".back:not([disabled])")?.click(); e.preventDefault(); }
    });
    document.body.append(sheet); return sheet;
  }
  function close() { if (sheet?.open) sheet.close(); }
  const html = (tag, text, cls) => { const e = el(tag, cls ? { className: cls } : {}); e.innerHTML = text; return e; }; // our own HTML, built from derive.py

  function open(key, context) {
    const d = catalog.lineage.derive[key]; if (!d) return;
    const box = dialog(); box.returnTo = document.activeElement; box.dataset.cast = key;
    const pages = d.steps.map((s, k) => ({ s, k })).concat([{ end: true }]);
    let at = 0, all = false;
    const stage = el("div", { className: "stage", ariaLive: "polite" }), bar = el("div", { className: "progress", role: "progressbar", ariaValuemin: "1", ariaValuemax: String(pages.length) });
    const back = el("button", { className: "back", textContent: "← Back" }), next = el("button", { className: "next go", textContent: "Next →" }), count = el("span", { className: "count" });
    const whole = el("button", { className: "whole", ariaPressed: "false", textContent: "All steps" });
    const page = p => {
      if (p.end) return endPage(key, d);
      const [eq, note] = p.s, out = el("section", { className: "page" }, el("p", { className: "stepno", textContent: `Step ${p.k + 1} of ${d.steps.length}` }));
      if (eq) out.append(html("div", eq, "bigeq"));
      out.append(html("p", note, "note"));
      if (d.viz && d.viz[1] === p.k) out.append(viz(d.viz[0]));
      return out;
    };
    const draw = () => {
      stage.replaceChildren(...(all ? pages.map(page) : [page(pages[at])]));
      bar.replaceChildren(...pages.map((_, k) => el("button", { className: k < at || all ? "done" : k === at ? "now" : "", ariaLabel: k === pages.length - 1 ? "The picture and a question" : `Step ${k + 1}`, onclick: () => { at = k; all = false; draw(); } })));
      bar.ariaValuenow = String(at + 1);
      const last = at === pages.length - 1; back.disabled = all || at === 0; next.hidden = all; next.textContent = last ? "Done" : "Next →"; next.classList.toggle("go", !last);
      count.textContent = all ? "" : `${at + 1} / ${pages.length}`; whole.ariaPressed = String(all); whole.textContent = all ? "One at a time" : "All steps";
      decorate(stage); stage.scrollTop = 0; stage.querySelectorAll(".page").forEach(e => e.classList.add("in"));
    };
    back.onclick = () => { at--; draw(); }; next.onclick = () => { if (at === pages.length - 1) return close(); at++; draw(); at === pages.length - 1 ? stage.querySelector(".opt")?.focus() : next.focus(); };
    whole.onclick = () => { all = !all; draw(); };
    const chips = el("div", { className: "cast", hidden: !d.cast.length, ariaLabel: "The symbols in this derivation" }, el("span", { className: "castlabel", textContent: "Meet the symbols" }),
      ...d.cast.map(([c, name]) => { const b = el("button", { className: "castchip" }, html("span", `<math><mi>${c}</mi></math>`, "castsym"), el("span", { textContent: name })); return b; }));
    box.replaceChildren(
      el("header", {}, el("div", {}, el("p", { className: "kicker", textContent: context ? `Where it comes from · ${context}` : "Where it comes from" }), html("h3", d.title, "")), el("button", { className: "x", ariaLabel: "Close", textContent: "×", onclick: close })),
      chips, bar, stage,
      el("footer", {}, back, count, whole, next));
    box.querySelector("h3").id = "sheettitle"; decorate(chips);
    chips.querySelectorAll(".castchip").forEach(b => { const s = b.querySelector("[data-symbol]"); if (s) { s.removeAttribute("tabindex"); s.removeAttribute("role"); b.dataset.symbol = s.dataset.symbol; } });
    draw(); if (!box.open) box.showModal(); next.focus();
  }

  /* ---- the last page: a picture, a line to remember, a question ---- */
  function endPage(key, d, review) {
    const q = d.quiz, order = shuffle(q.options.map((_, k) => k)), say = el("div", { className: "verdict", ariaLive: "polite" });
    const opts = el("div", { className: "opts" }, ...order.map(k => {
      const b = html("button", q.options[k], "opt"); b.dataset.k = k;
      b.onclick = () => {
        const right = k === q.answer; opts.querySelectorAll(".opt").forEach(o => { o.disabled = true; o.classList.toggle("right", +o.dataset.k === q.answer); }); if (!right) b.classList.add("wrong");
        say.replaceChildren(el("b", { textContent: right ? "Right. " : "Not quite. " }), html("span", q.why)); decorate(say); remember(key, right); review?.(right);
      };
      return b;
    }));
    const out = el("section", { className: "page endpage" });
    if (!review) out.append(el("div", { className: "keep" }, el("p", { className: "pic" }, el("span", { className: "label", textContent: "Picture it" }), d.picture),
      el("p", { className: "hook" }, el("span", { className: "label", textContent: "Remember it as" }), d.hook)));
    out.append(el("div", { className: "quiz" }, el("span", { className: "label", textContent: review ? "From your deck" : "Check yourself" }), html("p", q.q, "q"), opts, say));
    return out;
  }
  const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  /* ---- the deck: questions come back after 1, 3, 7 and 21 days (Leitner boxes) ---- */
  const DECK = "search-lab-deck", DAYS = [0, 1, 3, 7, 21], DAY = 864e5;
  const deck = () => { try { return JSON.parse(localStorage.getItem(DECK)) || {}; } catch { return {}; } };
  function remember(key, right) {
    const all = deck(), box = right ? Math.min(4, (all[key]?.box ?? 0) + 1) : 0;
    all[key] = { box, due: Date.now() + DAYS[box] * DAY - (box ? 0 : -6e5) }; // wrong: back in ten minutes
    try { localStorage.setItem(DECK, JSON.stringify(all)); } catch { /* optional */ }
    for (const f of listeners) f();
  }
  const listeners = [];
  const due = () => Object.entries(deck()).filter(([k, c]) => c.due <= Date.now() && catalog.lineage.derive[k]).map(([k]) => k);
  function reviewButton() { // "Review: 3 due", beside the intro of the optimizers page
    const b = el("button", { className: "reviewbtn" }), paint = () => { const n = due().length, size = Object.keys(deck()).length; b.hidden = !size; b.replaceChildren(el("span", { textContent: "Review" }), el("b", { textContent: n ? `${n} due` : "all done" })); b.classList.toggle("due", !!n); };
    b.onclick = () => review(); listeners.push(paint); paint(); return b;
  }
  function review() {
    const list = shuffle(due()), box = dialog(); box.returnTo = document.activeElement; delete box.dataset.cast; let at = 0, right = 0;
    const stage = el("div", { className: "stage" }), next = el("button", { className: "next go", textContent: "Next card →", hidden: true }), count = el("span", { className: "count" });
    const draw = () => {
      if (at >= list.length) { stage.replaceChildren(el("section", { className: "page in done" }, el("p", { className: "big", textContent: list.length ? `${right} of ${list.length} right.` : "Nothing is due." }), el("p", { className: "note", textContent: "Cards you got right come back later: after 1, 3, 7, then 21 days. The ones you missed come back in ten minutes." }))); next.hidden = true; count.textContent = ""; return; }
      const key = list[at], d = catalog.lineage.derive[key]; stage.dataset.cast = key;
      const p = endPage(key, d, ok => { right += ok; next.hidden = false; next.focus(); });
      p.prepend(html("p", d.title, "stepno"), el("button", { className: "link", textContent: "Open the derivation", onclick: () => open(key) }));
      stage.replaceChildren(p); p.classList.add("in"); decorate(stage); next.hidden = true; count.textContent = `${at + 1} / ${list.length}`;
    };
    next.onclick = () => { at++; draw(); };
    box.replaceChildren(el("header", {}, el("div", {}, el("p", { className: "kicker", textContent: "Spaced review" }), el("h3", { id: "sheettitle", textContent: "Your deck" })), el("button", { className: "x", ariaLabel: "Close", textContent: "×", onclick: close })), stage, el("footer", {}, count, next));
    draw(); if (!box.open) box.showModal();
  }

  /* ---- pictures you can play with ---- */
  function viz(spec) {
    const [name, ...args] = spec.split(":"), host = el("figure", { className: "viz" }), cap = el("figcaption");
    const cv = el("canvas"); host.append(cv);
    const paper = (h = 190) => { const w = cv.clientWidth || 480, dpr = Math.min(2, devicePixelRatio || 1); cv.width = w * dpr; cv.height = h * dpr; cv.style.height = `${h}px`; const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h); g.font = '12px "Hanken Grotesk",system-ui,sans-serif'; return [g, w, h]; };
    const C = { g: css("--sy-g"), m: css("--sy-m"), s: css("--sy-s"), d: css("--sy-d"), S: css("--sy-S"), ink: css("--ink"), soft: css("--soft"), rule: css("--rule"), plane: css("--plane") };
    const controls = el("div", { className: "vizctl" });
    const slide = (label, min, max, step, value, on) => { const id = `v${Math.random().toString(36).slice(2, 8)}`, out = el("output"), i = el("input", { type: "range", id, min, max, step, value }); const go = () => { out.textContent = on(+i.value); }; i.oninput = go; controls.append(el("label", { htmlFor: id }, label), i, out); return go; };
    const toggle = (labels, on) => { const seg = el("div", { className: "seg" }); let k = 0; const bs = labels.map((t, j) => el("button", { textContent: t, ariaPressed: String(j === 0), onclick: () => { k = j; bs.forEach((b, i) => b.ariaPressed = String(i === j)); on(k); } })); seg.append(...bs); controls.append(seg); return () => k; };
    const line = (g, pts, color, width = 2, dash) => { g.beginPath(); g.setLineDash(dash || []); pts.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.strokeStyle = color; g.lineWidth = width; g.stroke(); g.setLineDash([]); };
    const dot = (g, x, y, r, color) => { g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = color; g.fill(); };
    const text = (g, t, x, y, color, align = "left") => { g.fillStyle = color || C.soft; g.textAlign = align; g.fillText(t, x, y); };
    const rng = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const gauss = r => Math.sqrt(-2 * Math.log(r() || 1e-9)) * Math.cos(2 * Math.PI * r());
    let redraw = () => {};
    const W = {
      tangent() {
        const L = w => .6 + .25 * Math.sin(1.6 * w) + .06 * w * w, dL = w => .4 * Math.cos(1.6 * w) + .12 * w;
        let at = -1.2; const go = slide("Where you stand, w", -3, 3, .01, at, v => { at = v; redraw(); const g = dL(v); cap.textContent = `Slope g = ${g.toFixed(2)}: the loss ${g > 0 ? "rises to the right, so the step goes left" : "falls to the right, so the step goes right"}. The dashed line is the tilted plane of step 3.`; return v.toFixed(2); });
        redraw = () => { const [g, w, h] = paper(), X = v => 20 + (v + 3) / 6 * (w - 40), Y = v => h - 18 - (v - .1) / 1.6 * (h - 36);
          line(g, Array.from({ length: 121 }, (_, i) => { const v = -3 + i / 20; return [X(v), Y(L(v))]; }), C.soft, 2);
          const s = dL(at); line(g, [[X(at - 1), Y(L(at) - s)], [X(at + 1), Y(L(at) + s)]], C.g, 2, [5, 4]);
          const len = Math.max(-1.4, Math.min(1.4, -s * 1.4)); line(g, [[X(at), Y(L(at))], [X(at + len), Y(L(at))]], C.d, 3); dot(g, X(at + len), Y(L(at)), 4, C.d); text(g, "−g", X(at + len), Y(L(at)) - 8, C.d, "center");
          dot(g, X(at), Y(L(at)), 6, C.ink); text(g, "loss L(w)", 22, 16); };
        go();
      },
      batch() {
        const r = rng(7), pool = Array.from({ length: 400 }, () => 1 + 2 * gauss(r)), sizes = [1, 2, 4, 8, 16, 32, 64, 128]; let B = 16;
        const go = slide("Batch size |B|", 0, 7, 1, 4, v => { B = sizes[v]; redraw(); return String(B); });
        redraw = () => { const [g, w, h] = paper(170), X = v => 20 + (v + 4) / 10 * (w - 40), q = rng(B * 13 + 1), est = [];
          for (let k = 0; k < 70; k++) { let s = 0; for (let j = 0; j < B; j++) s += pool[Math.floor(q() * pool.length)]; est.push(s / B); }
          const sd = 2 / Math.sqrt(B); g.fillStyle = C.plane; g.fillRect(X(1 - sd), 18, X(1 + sd) - X(1 - sd), h - 40);
          line(g, [[X(1), 14], [X(1), h - 20]], C.g, 2); text(g, "full slope", X(1) + 5, 26, C.g);
          est.forEach((v, k) => dot(g, X(v), 30 + (k * 37 % 100) / 100 * (h - 60), 3.2, C.soft));
          text(g, "slope estimates from 70 batches", 20, h - 6); cap.textContent = `|B| = ${B}: the estimates scatter about ±${sd.toFixed(2)} around the full slope. Four times the batch, half the scatter.`; };
        go();
      },
      valley() {
        const h4 = 4; let eta = .2;
        const go = slide("Learning rate η", .02, .6, .01, eta, v => { eta = v; redraw(); const f = 1 - eta * h4; cap.textContent = `Each step multiplies the distance to the bottom by 1 − ηh = ${f.toFixed(2)}: ${Math.abs(f) < 1 ? (f < 0 ? "it zig-zags but gets there" : "it walks straight down") : "every step overshoots further: it flies off"}. The limit is η = 2/h = 0.5.`; return v.toFixed(2); });
        redraw = () => { const [g, w, h] = paper(), X = v => w / 2 + v / 2.2 * (w / 2 - 20), Y = v => h - 16 - Math.min(v, 12) / 12 * (h - 30);
          line(g, Array.from({ length: 101 }, (_, i) => { const v = -2.2 + i * .044; return [X(v), Y(2 * v * v)]; }), C.soft, 2);
          let p = 1.4; const pts = [[X(p), Y(2 * p * p)]]; for (let k = 0; k < 14; k++) { p -= eta * h4 * p; if (Math.abs(p) > 2.5) break; pts.push([X(p), Y(2 * p * p)]); }
          line(g, pts, C.d, 1.5); pts.forEach(([x, y], k) => dot(g, x, y, k ? 3.5 : 5, k ? C.d : C.ink)); text(g, "L = 2w², so h = 4", 20, 16); };
        go();
      },
      geometric() {
        const avg = args[0] === "avg"; let beta = +(args[1] || .9);
        const go = slide("β, the share kept", 0, .999, .001, beta, v => { beta = v; redraw(); const n = 1 / (1 - beta); cap.textContent = avg ? `β = ${beta.toFixed(3)}: the weights add up to 1, and the memory reaches back about 1/(1 − β) = ${n.toFixed(0)} steps.` : `β = ${beta.toFixed(3)}: a slope from 10 steps ago still counts ${Math.pow(beta, 10).toFixed(2)}; a steady slope adds up to 1/(1 − β) = ${n.toFixed(1)} times one step.`; return beta.toFixed(3); });
        redraw = () => { const [g, w, h] = paper(160), K = Math.min(3000, Math.max(40, Math.ceil(3 / (1 - beta)))), bw = (w - 40) / K, top = avg ? 1 - beta : 1;
          for (let k = 0; k < K; k++) { const v = (avg ? (1 - beta) : 1) * Math.pow(beta, k) / top, x = w - 20 - (k + 1) * bw; g.fillStyle = C.m; g.globalAlpha = .85; g.fillRect(x, h - 24 - v * (h - 44), Math.max(1, bw - (bw > 3 ? 1 : 0)), v * (h - 44)); }
          g.globalAlpha = 1; text(g, "now", w - 20, h - 8, C.soft, "right"); text(g, `${K} steps ago`, 20, h - 8); text(g, "how much each past slope counts", 20, 14); };
        go();
      },
      odometer() {
        let drop = true; toggle(["Slopes shrink 10× at step 150", "Slopes stay the same"], k => { drop = !k; redraw(); });
        redraw = () => { const [g, w, h] = paper(), T = 300, X = t => 30 + t / T * (w - 50), Y = v => h - 20 - Math.min(v, 1.2) / 1.2 * (h - 40); let sa = 0, sr = 0; const A = [], R = [];
          for (let t = 1; t <= T; t++) { const gt = drop && t > 150 ? .1 : 1; sa += gt * gt; sr = t === 1 ? gt * gt : .9 * sr + .1 * gt * gt; A.push([X(t), Y(gt / Math.sqrt(sa))]); R.push([X(t), Y(gt / Math.sqrt(sr))]); }
          line(g, [[X(0), Y(1)], [X(T), Y(1)]], C.rule, 1, [3, 3]); line(g, A, C.s, 2.5); line(g, R, C.m, 2.5);
          text(g, "Adagrad", A[40][0], A[40][1] - 8, C.s); text(g, "RMSprop", X(200), Y(1) - 8, C.m); text(g, "step size for one weight", 30, 14); text(g, "step", w - 20, h - 6, C.soft, "right");
          cap.textContent = drop ? "When the slopes get ten times smaller, RMSprop's step is back to its size within a few steps; Adagrad's sum remembers the loud past and steps a hundredth as far." : "With steady slopes Adagrad's step still falls like 1/√t; RMSprop's stays put."; };
        redraw();
      },
      bias() {
        const raw = t => (1 - Math.pow(.9, t)) / Math.sqrt(1 - Math.pow(.999, t)); let at = 1;
        const go = slide("Step t", 0, 3.7, .01, 0, v => { at = Math.max(1, Math.round(Math.pow(10, v))); redraw(); cap.textContent = `Step ${at}: without the correction the step is ${raw(at).toFixed(2)} times its intended size; corrected it is exactly 1 for a steady slope.`; return String(at); });
        redraw = () => { const [g, w, h] = paper(), X = t => 30 + Math.log10(t) / 3.7 * (w - 50), Y = v => h - 22 - v / 7.5 * (h - 42);
          line(g, Array.from({ length: 371 }, (_, i) => { const t = Math.pow(10, i / 100); return [X(t), Y(raw(t))]; }), C.m, 2.5); line(g, [[X(1), Y(1)], [X(5000), Y(1)]], C.d, 2.5);
          dot(g, X(at), Y(raw(at)), 5, C.ink); text(g, "uncorrected m / √s", X(12), Y(6.9), C.m); text(g, "corrected", X(1500), Y(1) - 8, C.d);
          for (const t of [1, 10, 100, 1000]) text(g, String(t), X(t), h - 6, C.soft, "center"); text(g, "step size, for a slope that never changes", 30, 14); };
        go();
      },
      decay() {
        let k = 0; toggle(["Through the slope (Adam + L2)", "Outside the slope (AdamW)"], j => { k = j; redraw(); });
        redraw = () => { const [g, w, h] = paper(150), vals = k ? [.01, .01] : [.0001, .1], top = .1, bw = (w - 160) / 1;
          ["loud weight, S = 10", "quiet weight, S = 0.1"].forEach((t, i) => { const y = 34 + i * 52, len = Math.max(2, vals[i] / top * bw); text(g, t, 20, y + 14, C.ink); g.fillStyle = C.S; g.fillRect(150, y, len, 22); text(g, `${vals[i]} per step`, 156 + len, y + 15, C.soft); });
          text(g, "how much the weight w = 1 is pulled back (η = 0.1, λ = 0.1)", 20, 14);
          cap.textContent = k ? "Decoupled: both weights shrink by the same 1% per step, whatever their history." : "Divided by S: the loud weight is pulled back a thousand times less than the quiet one."; };
        redraw();
      },
      sign() {
        const gs = [.001, .004, .02, .06, .2, .5, 1, 2, 5, -.3]; let k = 0; toggle(["SGD: step η·g", "Lion: step η·sign"], j => { k = j; redraw(); });
        redraw = () => { const [g, w, h] = paper(170), mid = h / 2 + 6, bw = (w - 40) / gs.length, top = k ? 1 : 5;
          line(g, [[20, mid], [w - 20, mid]], C.rule, 1); gs.forEach((v, i) => { const s = k ? Math.sign(v) : v, len = s / top * (h / 2 - 30); g.fillStyle = C.d; g.fillRect(20 + i * bw + 4, len > 0 ? mid - len : mid, bw - 8, Math.max(1, Math.abs(len))); text(g, String(v), 20 + i * bw + bw / 2, h - 6, C.soft, "center"); });
          text(g, "step of ten weights; below each, its slope", 20, 14);
          cap.textContent = k ? "Every weight moves exactly η, up or down: the whispering slopes (0.001) move as far as the loud ones." : "With SGD the step follows the slope: the weights with slopes of 0.001 hardly move."; };
        redraw();
      },
      average() {
        const r = rng(3), Z = [[2.2, 1.1]]; for (let t = 0; t < 400; t++) { const [x, y] = Z[t]; Z.push([x - .2 * (x + .9 * gauss(r)), y - .2 * (8 * y + 2.5 * gauss(r))]); }
        const Wv = []; let ax = 0, ay = 0; Z.forEach(([x, y], t) => { ax += (x - ax) / (t + 1); ay += (y - ay) / (t + 1); Wv.push([ax, ay]); });
        let n = 120; const go = slide("Steps", 1, 400, 1, n, v => { n = v; redraw(); const dz = Math.hypot(...Z[n]), dw = Math.hypot(...Wv[n]); cap.textContent = `After ${n} steps with a constant rate, z (thin) is still ${dz.toFixed(2)} from the bottom; its average w (thick) is ${dw.toFixed(2)} away.`; return String(v); });
        redraw = () => { const [g, w, h] = paper(200), X = v => w / 2 + v / 2.6 * (w / 2 - 20), Y = v => h / 2 - v / 1.3 * (h / 2 - 16);
          for (const c of [.3, 1, 2, 3.4]) { g.beginPath(); g.ellipse(w / 2, h / 2, c / 2.6 * (w / 2 - 20), c / Math.sqrt(8) / 1.3 * (h / 2 - 16), 0, 0, 7); g.strokeStyle = C.rule; g.lineWidth = 1; g.stroke(); }
          line(g, Z.slice(0, n + 1).map(([x, y]) => [X(x), Y(y)]), C.m, 1); line(g, Wv.slice(0, n + 1).map(([x, y]) => [X(x), Y(y)]), C.d, 3);
          dot(g, X(Z[n][0]), Y(Z[n][1]), 4, C.m); dot(g, X(Wv[n][0]), Y(Wv[n][1]), 5, C.d); dot(g, X(0), Y(0), 3, C.ink); text(g, "z", X(Z[n][0]) + 6, Y(Z[n][1]), C.m); text(g, "w", X(Wv[n][0]) + 7, Y(Wv[n][1]) + 4, C.d); };
        go();
      },
      singular() {
        if (args[0] === "shampoo") { // L^-p G R^-p: each stretch σ becomes σ^(1 - 4p)
          const s0 = [1, .7, .4, .2, .08, .03, .01]; let pw = 0;
          const go = slide("Power p on each side", 0, .25, .01, 0, v => { pw = v; redraw(); return v.toFixed(2); });
          redraw = () => { const [g, w, h] = paper(180), s = s0.map(v => v ** (1 - 4 * pw)), bw = (w - 40) / s.length, Y = v => h - 24 - v / 1.15 * (h - 44);
            s.forEach((v, i) => { g.fillStyle = C.d; g.fillRect(20 + i * bw + 6, Y(v), bw - 12, Y(0) - Y(v)); text(g, v.toFixed(2), 20 + i * bw + bw / 2, Y(v) - 4, C.ink, "center"); });
            text(g, "the stretches σ of one layer's slopes, after L^(-p) G R^(-p)", 20, 14);
            cap.textContent = pw < .25 ? `p = ${pw.toFixed(2)}: each σ becomes σ^${(1 - 4 * pw).toFixed(2)}. Slide to 1/4.` : "p = 1/4 on each side: every σ becomes σ⁰ = 1, exactly Muon's U Vᵀ."; };
          return go();
        }
        const p = s => 3.4445 * s - 4.775 * s ** 3 + 2.0315 * s ** 5, s0 = [1, .7, .4, .2, .08, .03, .01]; let n = 0;
        const go = slide("Newton–Schulz steps", 0, 5, 1, 0, v => { n = v; redraw(); return String(v); });
        redraw = () => { const [g, w, h] = paper(180), s = s0.map(v => { for (let k = 0; k < n; k++) v = p(v); return v; }), bw = (w - 40) / s.length, Y = v => h - 24 - v / 1.3 * (h - 44);
          g.fillStyle = C.plane; g.fillRect(20, Y(1.2), w - 40, Y(.7) - Y(1.2)); text(g, "0.7 to 1.2", w - 22, Y(1.2) - 4, C.soft, "right");
          s.forEach((v, i) => { g.fillStyle = C.d; g.fillRect(20 + i * bw + 6, Y(v), bw - 12, Y(0) - Y(v)); text(g, v.toFixed(2), 20 + i * bw + bw / 2, Y(v) - 4, C.ink, "center"); });
          text(g, "the seven stretches σ of one layer's direction", 20, 14);
          cap.textContent = n ? `After ${n} step${n > 1 ? "s" : ""} of aσ + bσ³ + cσ⁵: ${n < 5 ? "the small ones are catching up" : "every direction is about the same length"}.` : "Before: one direction is a hundred times longer than another. Move the slider."; };
        go();
      },
      lookahead() { // a ball rolling into a valley: heavy ball against Nesterov
        let beta = .9;
        const go = slide("β, the speed kept", .5, .97, .01, beta, v => { beta = v; redraw(); return v.toFixed(2); });
        redraw = () => { const [g, w, h] = paper(200), T = 70, run = ahead => { let x = 1.5, m = 0; const out = [x]; for (let t = 0; t < T; t++) { const s = 4 * x; m = beta * m + s; x -= .05 * (ahead ? s + beta * m : m); out.push(x); } return out; };
          const a = run(false), b = run(true), X = t => 24 + t / T * (w - 40), Y = v => h / 2 - v / 1.6 * (h / 2 - 18);
          line(g, [[X(0), Y(0)], [X(T), Y(0)]], C.rule, 1, [3, 3]); text(g, "the bottom", X(T), Y(0) - 6, C.soft, "right");
          line(g, a.map((v, t) => [X(t), Y(v)]), C.m, 2.5); line(g, b.map((v, t) => [X(t), Y(v)]), C.d, 2.5);
          text(g, "position of the weight, step by step", 24, 14); text(g, "Momentum", X(6), Y(Math.min(...a.slice(0, 20))) + 16, C.m); text(g, "Nesterov", X(30), Y(b[30]) - 10, C.d);
          const over = r => Math.max(0, -Math.min(...r)); cap.textContent = `β = ${beta.toFixed(2)}: Momentum overshoots the bottom by ${over(a).toFixed(2)}, Nesterov by ${over(b).toFixed(2)}: it brakes earlier because it already counts the next step's slope.`; };
        go();
      },
      kronecker() {
        let n = 3; const sizes = [8, 16, 32, 64, 128, 256, 512, 1024];
        const go = slide("Layer of n × n weights, n =", 0, 7, 1, n, v => { n = sizes[v]; redraw(); return String(n); });
        redraw = () => { const [g, w, h] = paper(170), rows = [["Adagrad: one number per weight", n * n, C.s], ["Full matrix: every pair of weights", n ** 4, C.g], ["Shampoo: L and R", 2 * n * n, C.d]], top = Math.log10(1024 ** 4) + .5;
          rows.forEach(([t, v, c], i) => { const y = 26 + i * 46, len = Math.log10(v) / top * (w - 210); text(g, t, 20, y + 4, C.ink); g.fillStyle = c; g.fillRect(20, y + 10, Math.max(2, len), 16); text(g, v >= 1e6 ? `${(v / 1e6).toPrecision(3)} million numbers` : `${v.toLocaleString("en")} numbers`, 28 + len, y + 23, C.soft); });
          cap.textContent = `For a ${n} × ${n} layer, the full matrix would need ${(n ** 4).toExponential(1).replace("e+", " × 10^")} numbers; Shampoo's two keep ${(2 * n * n).toLocaleString("en")}, only twice Adagrad.`; };
        go();
      },
      rmsbars() {
        const shapes = [[8, 3], [8, 8], [64, 64], [512, 2048]]; let k = 0; toggle(["U Vᵀ alone", "times 0.2 √max(r, c)"], j => { k = j; redraw(); });
        redraw = () => { const [g, w, h] = paper(170), bw = (w - 40) / shapes.length, Y = v => h - 26 - v / .62 * (h - 50);
          shapes.forEach(([r, c], i) => { const v = k ? .2 : 1 / Math.sqrt(Math.max(r, c)), x = 20 + i * bw + 10; g.fillStyle = C.d; g.fillRect(x, Y(v), bw - 20, Y(0) - Y(v)); text(g, v.toFixed(3), x + (bw - 20) / 2, Y(v) - 4, C.ink, "center"); text(g, `${r} × ${c}`, x + (bw - 20) / 2, h - 8, C.soft, "center"); });
          text(g, "typical size of one weight's step, per layer shape", 20, 14);
          cap.textContent = k ? "Scaled: every layer steps about 0.2 per weight, as a typical AdamW step does." : "Alone, a big layer's steps are tiny: 1/√max(r, c), from 0.35 down to 0.02."; };
        redraw();
      },
      curse() {
        let d = 3;
        const go = slide("Directions d", 1, 10, 1, d, v => { d = v; redraw(); const q = .1 ** d, p = 1 - Math.pow(1 - q, 3000); cap.textContent = `d = ${d}: one guess in ${(10 ** d).toLocaleString("en")} is good. With 3,000 guesses the chance of at least one hit is ${(100 * p).toFixed(p > .999 ? 0 : 1)}%.`; return String(v); });
        redraw = () => { const [g, w, h] = paper(170), X = v => 24 + v / 10 * (w - 48);
          for (let k = 1; k <= 10; k++) { g.fillStyle = k === d ? C.g : C.plane; g.fillRect(X(k - 1) + 3, h - 26 - k / 10 * (h - 60), X(1) - X(0) - 6, k / 10 * (h - 60)); text(g, String(k), X(k - .5), h - 8, C.soft, "center"); }
          const budget = Math.log10(3000) / 10 * (h - 60); line(g, [[24, h - 26 - budget], [w - 24, h - 26 - budget]], C.ink, 1.5, [5, 4]); text(g, "3,000 guesses", w - 24, h - 30 - budget, C.ink, "right");
          text(g, "guesses needed for one hit (each step up: ten times more)", 24, 14); };
        go();
      },
      metropolis() {
        let T = 1;
        const go = slide("Temperature T", .05, 5, .05, T, v => { T = v; redraw(); cap.textContent = `T = ${T.toFixed(2)}: a step worse by 1 passes ${(100 * Math.exp(-1 / T)).toFixed(0)}% of the time, worse by 3 passes ${(100 * Math.exp(-3 / T)).toFixed(1)}%.`; return v.toFixed(2); });
        redraw = () => { const [g, w, h] = paper(), X = v => 30 + v / 5 * (w - 50), Y = v => h - 22 - v * (h - 44);
          line(g, [[X(0), Y(1)], [X(5), Y(1)]], C.rule, 1, [3, 3]); line(g, Array.from({ length: 101 }, (_, i) => { const v = i / 20; return [X(v), Y(Math.exp(-v / T))]; }), C.g, 2.5);
          for (const v of [1, 3]) dot(g, X(v), Y(Math.exp(-v / T)), 5, C.ink);
          text(g, "chance a worse step is accepted", 30, 14); text(g, "how much worse, Δf", w - 20, h - 6, C.soft, "right"); text(g, "1", X(1), h - 6, C.soft, "center"); text(g, "3", X(3), h - 6, C.soft, "center"); };
        go();
      },
      twoopt() {
        const P = [[.15, .3], [.5, .12], [.85, .3], [.85, .72], [.5, .88], [.15, .72]], before = [0, 1, 3, 2, 4, 5], after = [0, 1, 2, 3, 4, 5]; let k = 0;
        toggle(["With a crossing", "After one 2-opt swap"], j => { k = j; redraw(); });
        redraw = () => { const [g, w, h] = paper(200), X = v => 20 + v * (w - 40), Y = v => 10 + v * (h - 20), tour = k ? after : before, len = tour.reduce((a, c, i) => a + Math.hypot(P[c][0] - P[tour[(i + 1) % 6]][0], (P[c][1] - P[tour[(i + 1) % 6]][1]) * .6), 0);
          line(g, [...tour, tour[0]].map(c => [X(P[c][0]), Y(P[c][1])]), k ? C.d : C.g, 2.5); P.forEach(([x, y]) => dot(g, X(x), Y(y), 6, C.ink));
          cap.textContent = k ? `Uncrossed: the two crossing roads were replaced by two that do not cross, and the tour is shorter (${len.toFixed(2)}).` : `Two roads cross in the middle. Tour length ${len.toFixed(2)}.`; };
        redraw();
      },
      pheromone() {
        let rho = .1;
        const go = slide("Evaporation ρ", .02, .5, .01, rho, v => { rho = v; redraw(); cap.textContent = `ρ = ${rho.toFixed(2)}: an abandoned road loses half its scent in ${(Math.log(2) / -Math.log(1 - rho)).toFixed(1)} rounds; a road on every best tour climbs towards 1.`; return v.toFixed(2); });
        redraw = () => { const [g, w, h] = paper(), T = 60, X = t => 30 + t / T * (w - 50), Y = v => h - 22 - v * (h - 44); let a = .1, b = 1; const A = [[X(0), Y(a)]], B = [[X(0), Y(b)]];
          for (let t = 1; t <= T; t++) { a = (1 - rho) * a + rho; b = (1 - rho) * b; A.push([X(t), Y(a)]); B.push([X(t), Y(b)]); }
          line(g, [[X(0), Y(1)], [X(T), Y(1)]], C.rule, 1, [3, 3]); line(g, A, C.d, 2.5); line(g, B, C.g, 2.5);
          text(g, "on the best tour", X(T), Y(a) + 16, C.d, "right"); text(g, "abandoned", X(8), Y(B[8][1] ? (1 - rho) ** 8 : 0) - 8, C.g); text(g, "scent on a road, round by round", 30, 14); };
        go();
      },
      softmax() {
        const base = [.5, 0, -.5, -1]; let a = 1;
        const go = slide("Score θ of road A", -3, 3, .1, a, v => { a = v; redraw(); return v.toFixed(1); });
        redraw = () => { const [g, w, h] = paper(170), th = [a, ...base.slice(1)], e = th.map(Math.exp), z = e.reduce((p, q) => p + q, 0), p = e.map(v => v / z), bw = (w - 40) / 4, Y = v => h - 26 - v * (h - 50);
          p.forEach((v, i) => { const x = 20 + i * bw + 12; g.fillStyle = i ? C.soft : C.d; g.fillRect(x, Y(v), bw - 24, Y(0) - Y(v)); text(g, `${(100 * v).toFixed(0)}%`, x + (bw - 24) / 2, Y(v) - 4, C.ink, "center"); text(g, `road ${"ABCD"[i]}, θ = ${th[i].toFixed(1)}`, x + (bw - 24) / 2, h - 8, C.soft, "center"); });
          text(g, "chance of each next road", 20, 14); cap.textContent = `Raising one score takes chance from all the others: the chances always add up to 100%. A gets ${(100 * p[0]).toFixed(0)}%.`; };
        go();
      },
      gate() {
        const s0 = [3, 1.6, .8, .35, .15, .06]; let tau = .5;
        const go = slide("Noise level τ", 0, 2, .01, tau, v => { tau = v; redraw(); return v.toFixed(2); });
        redraw = () => { const [g, w, h] = paper(180), bw = (w - 40) / s0.length, Y = v => h - 24 - v / 1.15 * (h - 44);
          s0.forEach((v, i) => { const x = 20 + i * bw + 6, out = tau ? v / Math.sqrt(v * v + tau * tau) : 1; g.strokeStyle = C.rule; g.strokeRect(x, Y(1), bw - 12, Y(0) - Y(1)); g.fillStyle = C.d; g.fillRect(x, Y(out), bw - 12, Y(0) - Y(out)); text(g, `σ = ${v}`, x + (bw - 12) / 2, h - 6, C.soft, "center"); });
          text(g, "after the gate (filled) and in Muon (outline)", 20, 14);
          cap.textContent = tau ? `τ = ${tau.toFixed(2)}: directions louder than the noise pass almost at full length; those below it stay short instead of being turned up to 1.` : "τ = 0: the gate is open, every direction is set to 1, exactly as Muon does."; };
        go();
      },
    };
    host.append(controls, cap);
    requestAnimationFrame(() => (W[name] || (() => {}))());
    host.redraw = () => redraw();
    return host;
  }
  addEventListener("resize", () => document.querySelectorAll(".viz").forEach(v => v.redraw?.()));

  return { decorate, open, close, review, reviewButton };
})();
