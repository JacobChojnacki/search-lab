"use strict";
/* The editor for the user's own method: a textarea with the same text, coloured in greys, drawn underneath. */
const Code = (() => {
  const G = { open: false, show, fill, hands, failed, learn, verdict };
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
  function changed() { S[K].code = $("source").value; wrong = 0; $("example").value = ""; dress(); save(); }
  function fill() {
    const list = catalog.examples[K], code = S[K].code;
    $("example").replaceChildren(el("option", { value: "", textContent: "My own", hidden: true }), ...list.map(([t], i) => el("option", { value: i, textContent: t })));
    const at = list.findIndex(e => e[1] === code); $("example").value = at < 0 ? "" : at;
    $("source").value = code; wrong = 0; dress(); say(""); $("printed").hidden = true; $("source").scrollTop = 0;
    $("words").tBodies[0].replaceChildren(...catalog.words[K].map(([w, price, what]) => el("tr", {}, el("td", {}, el("code", { textContent: w }), el("span", { textContent: what })), el("td", { textContent: price || "free" }))));
    lay();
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
    const all = s.runs.filter(r => r && r.cost != null), slack = Math.abs(R.cost) * 2e-3 + 1e-3, ahead = R.cost == null ? all.length : all.filter(r => r !== R && r.cost < R.cost - slack).length;
    say(`${R.score}, after ${num(R.effort)} ${R.effort === 1 ? unit().replace("evaluations", "evaluation") : unit()}. ${ahead === 0 && all.length > 1 ? "Nobody here did better." : `${["Nobody", "One", "Two", "Three"][ahead]} of the others did better.`}`);
  }
  function run() {
    if (!Engine.ready) return say("Python is still starting. Try again in a moment.");
    const s = S[K]; let slots = s.methods.flatMap((m, i) => m === "own" ? [i] : []);
    if (!slots.length) { slots = [1]; s.methods[1] = "own"; s.params[1] = {}; s.lab = null; labs(); buildPanels(); } // orange, as in the game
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
    $("example").onchange = () => { const code = catalog.examples[K][$("example").value][1], pick = $("example").value; t.select(); type(code); $("example").value = pick; t.setSelectionRange(0, 0); t.scrollTop = 0; run(); };
    $("runcode").onclick = run; document.querySelector("[data-code]").onclick = () => show(true); document.querySelector("[data-problem]").onclick = () => show(false);
  }
  return G;
})();
