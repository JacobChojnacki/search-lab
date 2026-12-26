"use strict";
/* The editor for the user's own method: a textarea with the same text, coloured in greys, drawn underneath. */
const Code = (() => {
  const G = { open: false, show, fill, hands, failed, learn, verdict };
  const TRIAL = ["spiral", "moons", "island", "squeezed", "deep"], SHORT = { spiral: "Spiral", moons: "Moons", island: "Island", squeezed: "Out of scale", deep: "Deep" };
  const SEEDS = 5, YARDSTICKS = ["sgd", "momentum", "adam", "adamw", "muon"];
  let trial = null;
  const PARTS = /(#[^\n]*)|("""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|[fr]?"(?:\\.|[^"\\\n])*"?|[fr]?'(?:\\.|[^'\\\n])*'?)|\b(def|return|while|for|in|if|elif|else|and|or|not|import|from|as|lambda|True|False|None|break|continue|pass|try|except|finally|raise|with|class|yield|global|nonlocal|is)\b/g;
  let wrong = 0;
  function dress() { // the visible text; line by line, so that a wrong line can be marked
    let html = "", last = 0; const text = $("source").value;
    for (const m of text.matchAll(PARTS)) { html += esc(text.slice(last, m.index)); last = m.index + m[0].length; const tag = m[3] ? "b" : "i"; html += m[0].split("\n").map(t => `<${tag}>${esc(t)}</${tag}>`).join("\n"); }
    html += esc(text.slice(last));
    $("ink").innerHTML = html.split("\n").map((l, i) => `<span class="${i + 1 === wrong ? "bad" : ""}">${l || " "}</span>`).join(""); slide();
  }
  const slide = () => { $("ink").scrollTop = $("source").scrollTop; $("ink").scrollLeft = $("source").scrollLeft; };
  const type = text => { const t = $("source"); t.focus(); if (!document.execCommand("insertText", false, text)) { t.setRangeText(text, t.selectionStart, t.selectionEnd, "end"); changed(); } }; // keeps the browser's own undo
  function changed() { S[K].code = $("source").value; wrong = 0; $("example").value = ""; dress(); save(); $("trialout").classList.add("old"); }
  function fill() {
    const list = catalog.examples[K], code = S[K].code;
    $("example").replaceChildren(el("option", { value: "", textContent: "My own", hidden: true }), ...list.map(([t], i) => el("option", { value: i, textContent: t })));
    const at = list.findIndex(e => e[1] === code); $("example").value = at < 0 ? "" : at;
    $("source").value = code; wrong = 0; dress(); say(S[K].codeNote || ""); S[K].codeNote = null; $("printed").hidden = true; $("source").scrollTop = 0;
    $("words").tBodies[0].replaceChildren(...catalog.words[K].map(([w, price, what]) => el("tr", {}, el("td", {}, el("code", { textContent: w }), el("span", { textContent: what })), el("td", { textContent: price || "free" }))));
    $("trialbtn").hidden = K !== "network"; if (trial) trial.stop = true; $("trialout").replaceChildren(); $("trialout").classList.remove("old");
    const ex = K === "network" && S[K].exercise && catalog.lineage.nodes.find(n => n.key === S[K].exercise);
    $("checkbtn").hidden = !ex; if (ex) $("checkbtn").textContent = `Check against ${ex.title}`; $("checkout").replaceChildren();
    lay();
  }

  /* ---- a fair test: the same five problems, first weights and batches as the numbers of the built-in optimizers ---- */
  async function test() {
    if (trial) { trial.stop = true; return; }
    if (!Engine.ready) return say("Python is still starting. Try again in a moment.");
    const mine = trial = { stop: false }, code = S[K].code, got = {}, out = $("trialout"); let done = 0;
    $("trialbtn").textContent = "Stop the test"; out.classList.remove("old");
    try {
      for (const p of TRIAL) { // the five first weights of one problem go out together, one per free Python
        if (mine.stop || K !== "network") throw null;
        out.textContent = `${catalog.presets.network[p]}: ${done} of ${TRIAL.length * SEEDS} runs done`;
        got[p] = await Promise.all(Array.from({ length: SEEDS }, async (_, seed) => {
          const R = await Engine.run({ op: "solve", problem: { kind: "network", preset: p }, method: "own", source: code, budget: catalog.budgets.network, seed, params: {} });
          done++; out.textContent = `${catalog.presets.network[p]}: ${done} of ${TRIAL.length * SEEDS} runs done`; return R.solvedAt;
        }));
      }
      report(got);
    } catch (e) { if (e) { failed(e.message); out.textContent = ""; } else out.textContent = "The test was stopped."; }
    finally { if (trial === mine) trial = null; $("trialbtn").textContent = "Test it on all five problems"; }
  }
  function report(got) {
    const mid = v => { const s = [...v].sort((a, b) => a - b); return s.length % 2 ? s[s.length >> 1] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2; };
    const rows = [["Your method", Object.fromEntries(TRIAL.map(p => [p, [got[p].filter(v => v != null).length, mid(got[p].map(v => v ?? catalog.budgets.network))]]))]]
      .concat(YARDSTICKS.filter(k => bench?.trial?.[k]).map(k => [catalog.lineage.nodes.find(n => n.key === k).title, bench.trial[k]]));
    const total = r => TRIAL.reduce((a, p) => a + r[p][0], 0), all = TRIAL.length * SEEDS, [me, ...them] = rows.map(([, r]) => total(r));
    const best = Math.max(...them), names = rows.slice(1).filter(([, r]) => total(r) === best).map(([n]) => n);
    const head = el("tr", {}, el("th", { textContent: "" }), ...TRIAL.map(p => el("th", { textContent: SHORT[p] })), el("th", { textContent: "All" }));
    const body = rows.map(([name, r], i) => el("tr", { className: i ? "" : "me" }, el("th", { textContent: name, scope: "row" }),
      ...TRIAL.map(p => el("td", {}, `${r[p][0]}/${SEEDS}`, el("small", { textContent: r[p][0] ? num(r[p][1]) : "" }))), el("td", { textContent: `${total(r)}/${all}` })));
    $("trialout").replaceChildren(
      el("p", { className: "verdict", textContent: `Your method learned in ${me} of ${all} runs. ${me > best ? `That is more than any of the optimizers below; the best of them, ${names.join(" and ")}, learned in ${best}.` : me === best ? `As many as the best below: ${names.join(" and ")}.` : `The best below, ${names.join(" and ")}, learned in ${best}.`}` }),
      el("div", { className: "scroll" }, el("table", { className: "trial" }, el("thead", {}, head), el("tbody", {}, ...body))),
      el("p", { className: "small", textContent: `Learned: loss below 0.1 within ${num(catalog.budgets.network)} examples. Small numbers: examples it took, the middle of the five runs. Same first weights and batches for every optimizer, your arguments at their defaults.` }));
  }
  /* ---- an exercise: does the code train exactly like an optimizer of the tree? ---- */
  async function check() {
    if (!Engine.ready) return say("Python is still starting. Try again in a moment.");
    const key = S[K].exercise, out = $("checkout"); out.textContent = "Training both, four times…";
    try {
      const R = await Engine.ask({ op: "check", source: S[K].code, key });
      const row = R.rows.at(-1), fmt = c => c == null ? "nothing" : (+c).toPrecision(6);
      out.replaceChildren(R.same
        ? (Tree.passed(key), el("p", { className: "verdict right", textContent: `Exact match: your code trains like ${R.title}, step for step (the same loss after ${R.rows.map(r => num(r.examples)).join(", ")} examples).` }))
        : el("p", { className: "verdict wrong", textContent: `${R.rows.length > 1 ? `The same until ${num(R.rows.at(-2).examples)} examples, then` : "Already after 64 examples"} the losses part: yours ${fmt(row.mine)}, ${R.title} ${fmt(row.theirs)}. Compare your lines with the rule on ${R.title}'s card.` }),
        el("p", { className: "small", textContent: `Both on Two moons, the same first weights and batches. Settings given to your code: ${Object.entries(R.settings).map(([k, v]) => `${k} = ${v}`).join(", ") || "none"}.` }));
    } catch (e) { out.textContent = ""; failed(e.message); }
  }
  function lay() { $("editor").hidden = G.open; $("coder").hidden = !G.open; document.querySelector(".top").classList.toggle("coding", G.open); }
  function show(on) {
    if (G.open === on) { if (on) $("source").focus({ preventScroll: true }); return; }
    G.open = on; lay(); save(); redraw(); if (on) { dress(); if (innerWidth <= 1100) $("coder").scrollIntoView({ behavior: calm ? "auto" : "smooth" }); }
  }
  function say(text, bad) { $("codesays").textContent = text; $("codesays").classList.toggle("bad", !!bad); }
  function failed(message) { wrong = +/^Line (\d+)/.exec(message)?.[1] || 0; say(message, true); $("printed").hidden = true; dress(); }
  function learn(R, i) { // what the engine found in the code: sliders, first line of the description, printed text
    const m = info("own"), params = JSON.stringify(R.knobs); if (m.picture !== R.picture || JSON.stringify(m.params) !== params) { m.picture = R.picture; m.params = R.knobs; knobs(i); }
    wrong = 0; dress(); $("printed").textContent = R.printed; $("printed").hidden = !R.printed;
  }
  function verdict() {
    const s = S[K], i = s.methods.indexOf("own"), R = s.runs[i]; if (!R) return;
    const all = s.runs.filter(r => r && r.cost != null), slack = Math.max(1e-3, tie(R.cost)), ahead = R.cost == null ? all.length : all.filter(r => r !== R && r.cost < R.cost - slack).length;
    say(`${R.score}, after ${num(R.effort)} ${R.effort === 1 ? unit().replace("evaluations", "evaluation") : unit()}. ${ahead === 0 && all.length > 1 ? "Nobody here did better." : `${["Nobody", "One", "Two", "Three"][ahead]} of the others did better.`}`);
  }
  function run() {
    if (!Engine.ready) return say("Python is still starting. Try again in a moment.");
    const s = S[K]; let slots = s.methods.flatMap((m, i) => m === "own" ? [i] : []);
    if (!slots.length) { slots = [1]; s.methods[1] = "own"; s.params[1] = {}; s.lab = s.note = null; labs(); buildPanels(); } // orange, as in the game
    for (const i of slots) { s.runs[i] = null; s.failed[i] = null; } say("Running"); refresh(); solve(slots);
  }
  function hands() {
    const t = $("source"); let free = false; t.oninput = changed; t.onscroll = slide;
    t.onkeydown = ev => {
      const line = t.value.slice(t.value.lastIndexOf("\n", t.selectionStart - 1) + 1, t.selectionStart);
      if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); run(); }
      else if (ev.key === "Enter" && !ev.isComposing) { ev.preventDefault(); type("\n" + /^ */.exec(line)[0] + (/:\s*$/.test(line) ? "    " : "")); }
      else if (ev.key === "Tab" && !free && !ev.shiftKey && t.selectionStart === t.selectionEnd) { ev.preventDefault(); type(" ".repeat(4 - line.length % 4)); }
      else if (ev.key === "Backspace" && t.selectionStart === t.selectionEnd && /^( {4})+$/.test(line)) { ev.preventDefault(); t.setSelectionRange(t.selectionStart - 4, t.selectionStart); document.execCommand("delete") || type(""); }
      free = ev.key === "Escape";
    };
    $("example").onchange = () => { S[K].exercise = null; $("checkbtn").hidden = true; $("checkout").replaceChildren(); const code = catalog.examples[K][$("example").value][1], pick = $("example").value; t.select(); type(code); $("example").value = pick; t.setSelectionRange(0, 0); t.scrollTop = 0; run(); };
    $("runcode").onclick = run; $("trialbtn").onclick = test; $("checkbtn").onclick = check; document.querySelector("[data-code]").onclick = () => show(true); document.querySelector("[data-problem]").onclick = () => show(false);
  }
  return G;
})();
