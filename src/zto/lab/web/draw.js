"use strict";
/* Drawing the four kinds of problem. Every function draws frame k of a run; nothing here knows how a method works. */
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
let probe;
function resolve(name) { // canvas needs a plain colour, not light-dark()
  if (!probe) { probe = document.createElement("i"); probe.hidden = true; document.body.append(probe); }
  probe.style.color = `var(${name})`;
  return getComputedStyle(probe).color;
}
const alpha = (rgb, a) => rgb.replace(/rgba?\(([^,)]+),([^,)]+),([^,)]+).*/, `rgba($1,$2,$3,${a})`);
let C = {};
function readColours() {
  C = { bg: resolve("--bg"), ink: resolve("--ink"), soft: resolve("--soft"), rule: resolve("--rule"), plane: resolve("--plane"), wall: resolve("--wall"), m: [0, 1, 2, 3].map(i => resolve("--m" + i)) };
  C.dark = getComputedStyle(probe).color && C.bg !== "rgb(255, 255, 255)";
}

function fit(canvas, ratio, solid) { // size the backing store to the screen; ratio = height / width
  const w = canvas.clientWidth || 300, h = Math.round(w * ratio), dpr = Math.min(2, devicePixelRatio || 1);
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); canvas.style.height = h + "px";
  }
  const g = canvas.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0); if (!solid) g.clearRect(0, 0, w, h); g.lineJoin = g.lineCap = "round";
  return [g, w, h];
}
function dot(g, x, y, r, fill, ring) {
  g.beginPath(); g.arc(x, y, r, 0, 7);
  if (ring) { g.lineWidth = 4; g.strokeStyle = ring; g.stroke(); }
  g.fillStyle = fill; g.fill();
}
function line(g, pts, colour, width, close) {
  if (pts.length < 2) return;
  g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1]));
  if (close) g.closePath();
  g.strokeStyle = colour; g.lineWidth = width; g.stroke();
}
function diamond(g, x, y, r, fill, ring) {
  g.beginPath(); g.moveTo(x, y - r); g.lineTo(x + r, y); g.lineTo(x, y + r); g.lineTo(x - r, y); g.closePath();
  g.lineWidth = 3; g.strokeStyle = ring; g.stroke(); g.fillStyle = fill; g.fill();
}

/* ---- surface ---- */
function relief(P) { // shaded height map with contour lines, drawn once per problem and theme
  if (P._relief && P._reliefDark === C.dark) return P._relief;
  const n = P.cells, size = 400, c = document.createElement("canvas"); c.width = c.height = size;
  const g = c.getContext("2d"), im = g.createImageData(size, size), z = new Float32Array(size * size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = Math.max(0, Math.min(n - 1.001, (x + .5) / size * n - .5)), v = Math.max(0, Math.min(n - 1.001, (1 - (y + .5) / size) * n - .5));
    const i = u | 0, j = v | 0, a = u - i, b = v - j, G = P.grid;
    z[y * size + x] = (G[j * n + i] * (1 - a) + G[j * n + i + 1] * a) * (1 - b) + (G[(j + 1) * n + i] * (1 - a) + G[(j + 1) * n + i + 1] * a) * b;
  }
  const [low, high] = C.dark ? [14, 92] : [128, 246], step = 1000 / 13;
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const k = y * size + x, h = z[k], r = z[y * size + Math.min(size - 1, x + 1)], d = z[Math.min(size - 1, y + 1) * size + x];
    let s = low + (high - low) * h / 1000 + Math.max(-16, Math.min(16, (h - r + h - d) * .9));
    if ((h / step | 0) !== (r / step | 0) || (h / step | 0) !== (d / step | 0)) s += C.dark ? 26 : -30;
    im.data[k * 4] = s; im.data[k * 4 + 1] = s; im.data[k * 4 + 2] = s - 2; im.data[k * 4 + 3] = 255;
  }
  g.putImageData(im, 0, 0); P._relief = c; P._reliefDark = C.dark; return c;
}
function surfaceScale(P, w, h) { const [a, b] = P.bounds; return p => [(p[0] - a) / (b - a) * w, h - (p[1] - a) / (b - a) * h]; }
function surfaceGround(g, w, h, P) {
  g.drawImage(relief(P), 0, 0, w, h);
  const at = surfaceScale(P, w, h);
  for (const o of P.optima) { const [x, y] = at(o); line(g, [[x - 5, y - 5], [x + 5, y + 5]], C.ink, 2); line(g, [[x - 5, y + 5], [x + 5, y - 5]], C.ink, 2); }
  return at;
}
function drawSurface(g, w, h, P, R, k, colour) {
  const at = surfaceGround(g, w, h, P), F = R.frames, f = F[k], pts = carried(R, "p", k), crowd = pts !== null;
  if (crowd) for (const p of pts) { const [x, y] = at(p); dot(g, x, y, 2.6, colour, alpha(C.bg, .6)); }
  else {
    const trail = []; for (let i = 0; i <= k; i++) if (F[i].x) trail.push(at(F[i].x));
    if (R.method === "random") trail.forEach(p => dot(g, p[0], p[1], 2, colour));
    else { line(g, trail, alpha(C.bg, .75), 4.5); line(g, trail, colour, 2); }
  }
  const o = crowd && carried(R, "o", k);
  if (o) { // two-sigma contour, built in problem units so that it follows the map's stretch
    const ring = [];
    for (let a = 0; a < 6.3; a += .15) { const u = 2 * o[2] * Math.cos(a), v = 2 * o[3] * Math.sin(a); ring.push(at([o[0] + u * Math.cos(o[4]) - v * Math.sin(o[4]), o[1] + u * Math.sin(o[4]) + v * Math.cos(o[4])])); }
    line(g, ring, colour, 2, true);
  }
  const best = carried(R, "bx", k);
  if (f.x && !crowd) {
    const [x, y] = at(f.x);
    if (f.g) line(g, [[x, y], [x + f.g[0] * 22, y - f.g[1] * 22 * h / w]], C.ink, 2);
    dot(g, x, y, 5, colour, C.bg);
  }
  if (best) { const [x, y] = at(best); diamond(g, x, y, 6, C.bg, colour); }
}

/* ---- a network and its points ---- */
const SQUASH = { tanh: Math.tanh, relu: z => z > 0 ? z : 0, sigmoid: z => 1 / (1 + Math.exp(-z)) };
function netField(P, x, n) { // the answer of the network, 0 to 1, on a grid of n by n; the same arithmetic as in network.py
  const [lo, hi] = P.bounds, f = SQUASH[P.activation], S = P.sizes, out = new Float32Array(n * n);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    let h = [(lo + (hi - lo) * i / (n - 1)) * P.scale[0], (lo + (hi - lo) * j / (n - 1)) * P.scale[1]], at = 0;
    for (let l = 1; l < S.length; l++) { const next = new Array(S[l]); for (let q = 0; q < S[l]; q++) { let z = 0; for (let k = 0; k < h.length; k++) z += x[at++] * h[k]; z += x[at++]; next[q] = l < S.length - 1 ? f(z) : z; } h = next; }
    out[j * n + i] = 1 / (1 + Math.exp(-h[0]));
  }
  return out;
}
const netAt = (F, n, u, v) => { u = Math.max(0, Math.min(n - 1.001, u * (n - 1))); v = Math.max(0, Math.min(n - 1.001, v * (n - 1))); const i = u | 0, j = v | 0, s = u - i, t = v - j; return (F[j * n + i] * (1 - s) + F[j * n + i + 1] * s) * (1 - t) + (F[(j + 1) * n + i] * (1 - s) + F[(j + 1) * n + i + 1] * s) * t; };
function netBorder(F, n) { // where the answer is one half: a list of short pieces, in shares of the map
  const out = [], cut = (a, b, p, q) => { const t = (.5 - a) / (b - a); return [(p[0] + (q[0] - p[0]) * t) / (n - 1), (p[1] + (q[1] - p[1]) * t) / (n - 1)]; };
  for (let j = 0; j < n - 1; j++) for (let i = 0; i < n - 1; i++) {
    const c = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]], v = c.map(([a, b]) => F[b * n + a]), hit = [];
    for (let e = 0; e < 4; e++) { const a = v[e], b = v[(e + 1) % 4]; if ((a > .5) !== (b > .5)) hit.push(cut(a, b, c[e], c[(e + 1) % 4])); }
    for (let e = 0; e + 1 < hit.length; e += 2) out.push([hit[e], hit[e + 1]]);
  }
  return out;
}
const netTone = v => C.dark ? 40 + 90 * v : 118 + 100 * v;
function disagreement(g, w, h, fields, colour) { // share of the runs that differ from the majority, 0 to one half
  const n = 56, c = document.createElement("canvas"); c.width = c.height = n; const q = c.getContext("2d"), im = q.createImageData(n, n), rgb = colour.match(/\d+/g)?.slice(0, 3).map(Number) || [234, 111, 18];
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    const yes = fields.reduce((a, F) => a + (F[j * n + i] > .5), 0) / fields.length, d = 1 - Math.abs(2 * yes - 1), o = ((n - 1 - j) * n + i) * 4;
    im.data[o] = rgb[0]; im.data[o + 1] = rgb[1]; im.data[o + 2] = rgb[2]; im.data[o + 3] = Math.round(200 * d);
  }
  q.putImageData(im, 0, 0); g.imageSmoothingEnabled = true; g.drawImage(c, 0, 0, w, h);
}
function netPoints(g, w, h, P) {
  const [lo, hi] = P.bounds, r = Math.max(2.6, Math.min(4.6, w / 95));
  for (const [x, y, t] of P.test || []) { const X = (x - lo) / (hi - lo) * w, Y = (hi - y) / (hi - lo) * h; if (X < 0 || Y < 0 || X > w || Y > h) continue; g.beginPath(); g.arc(X, Y, r * .55, 0, 7); g.strokeStyle = t ? "#fff" : "#111110"; g.lineWidth = 1.2; g.globalAlpha = .55; g.stroke(); g.globalAlpha = 1; }
  for (const [x, y, t] of P.points) dot(g, (x - lo) / (hi - lo) * w, (hi - y) / (hi - lo) * h, r, t ? "#fff" : "#111110", t ? "#111110" : "#fff");
}
function drawNetwork(g, w, h, P, R, k, colour) {
  const n = 56, F = netField(P, R.frames[k].x, n), c = document.createElement("canvas"); c.width = c.height = n; const q = c.getContext("2d"), im = q.createImageData(n, n);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const o = ((n - 1 - j) * n + i) * 4; im.data.fill(netTone(F[j * n + i]), o, o + 3); im.data[o + 3] = 255; }
  q.putImageData(im, 0, 0); g.imageSmoothingEnabled = true; g.drawImage(c, 0, 0, w, h);
  for (const [a, b] of netBorder(F, n)) line(g, [a, b].map(p => [p[0] * w, (1 - p[1]) * h]), colour, 3);
  if (R._ens && k === R.frames.length - 1 || R._ens && !R.frames[k + 1]) disagreement(g, w, h, R._ens, colour);
  netPoints(g, w, h, P);
}

/* ---- maze ---- */
const LEVEL = {}; "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789".split("").forEach((c, i) => LEVEL[c] = i / 61);
const mazeText = P => (P.spec.text || "").replace(/\n/g, "");
function mazeGround(g, w, h, P, under) {
  const s = w / P.width, text = mazeText(P);
  g.fillStyle = C.bg; g.fillRect(0, 0, w, h);
  if (under) under(s);
  for (let i = 0; i < text.length; i++) {
    const x = i % P.width * s, y = (i / P.width | 0) * s;
    if (text[i] === "#") { g.fillStyle = C.wall; g.fillRect(x, y, s + .6, s + .6); }
    else if (text[i] === "~") { g.fillStyle = alpha(C.soft, .75); for (const [a, b] of [[.28, .3], [.7, .42], [.4, .74]]) { g.beginPath(); g.arc(x + a * s, y + b * s, Math.max(1, s * .1), 0, 7); g.fill(); } }
  }
  g.textAlign = "center"; g.textBaseline = "middle"; g.font = `600 ${Math.max(10, Math.min(20, s * .95))}px "Hanken Grotesk",sans-serif`;
  return s;
}
function mazeEnds(g, s, P) {
  for (const [i, t] of [[text => text.toUpperCase().indexOf("S"), "S"], [text => text.toUpperCase().search(/[EG]/), "E"]]) {
    const c = i(mazeText(P)); if (c < 0) continue;
    const x = (c % P.width + .5) * s, y = ((c / P.width | 0) + .5) * s, r = Math.max(7, s * .62);
    dot(g, x, y, r, t === "E" ? C.ink : C.bg, C.ink); g.fillStyle = t === "E" ? C.bg : C.ink; g.fillText(t, x, y + 1);
  }
}
function drawMaze(g, w, h, P, R, k, colour, bare) {
  const f = R.frames[k], field = carried(R, "w", k), W = P.width, mid = (i, s) => [(i % W + .5) * s, ((i / W | 0) + .5) * s];
  if (!R._order) { R._order = new Map(); R.frames.forEach((fr, i) => (fr.s || []).forEach(c => R._order.has(c) || R._order.set(c, i))); }
  const s = mazeGround(g, w, h, P, s => {
    if (field) for (let i = 0; i < field.length; i++) if (field[i] !== "-") { g.fillStyle = alpha(colour, .06 + .6 * LEVEL[field[i]]); g.fillRect(i % W * s, (i / W | 0) * s, s + .6, s + .6); }
    for (const [c, at] of R._order) if (at <= k) { g.fillStyle = alpha(colour, k - at < 6 ? .5 : .24); g.fillRect(c % W * s, (c / W | 0) * s, s + .6, s + .6); }
    for (const c of f.f || []) { g.strokeStyle = colour; g.lineWidth = 1.5; g.strokeRect(c % W * s + 1.5, (c / W | 0) * s + 1.5, s - 3, s - 3); }
  });
  const best = carried(R, "bx", k), last = k === R.frames.length - 1;
  if (best && !last && best[best.length - 1] === P.exit) line(g, best.map(i => mid(i, s)), alpha(C.ink, .3), Math.max(3, s * .5));
  if (f.x) {
    const pts = f.x.map(i => mid(i, s));
    line(g, pts, alpha(C.bg, .8), Math.max(4, s * .42)); line(g, pts, colour, Math.max(2, s * .24));
    const [x, y] = pts[pts.length - 1]; dot(g, x, y, Math.max(3.5, s * .3), colour, C.bg);
  }
  if (!bare) mazeEnds(g, s, P);
}

/* ---- round trip and harvest ---- */
function mapScale(P, w, h) {
  const all = P.depot ? [...P.points, P.depot] : P.points, xs = all.map(p => p[0]), ys = all.map(p => p[1]), pad = 16;
  const box = P.box || [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const s = Math.min((w - 2 * pad) / (box[1] - box[0] || 1), (h - 2 * pad) / (box[3] - box[2] || 1));
  const ox = (w - s * (box[1] - box[0])) / 2 - s * box[0], oy = (h - s * (box[3] - box[2])) / 2 - s * box[2];
  const to = p => [p[0] * s + ox, p[1] * s + oy]; to.inverse = (x, y) => [(x - ox) / s, (y - oy) / s]; return to;
}
function names(g, w, P, at) { // each name goes to the first free side of its dot, or is left out
  if (!P.names || w < 290 || P.names.length > 24) return;
  g.font = '12px "Hanken Grotesk",sans-serif'; g.textBaseline = "middle"; g.textAlign = "left";
  const taken = P.points.map(p => { const [x, y] = at(p); return [x - 4, y - 4, 8, 8]; }), clash = r => taken.some(t => r[0] < t[0] + t[2] && t[0] < r[0] + r[2] && r[1] < t[1] + t[3] && t[1] < r[1] + r[3]);
  P.points.forEach((p, i) => {
    const [x, y] = at(p), n = P.names[i], l = g.measureText(n).width;
    const free = [[x + 7, y - 6], [x - l - 7, y - 6], [x - l / 2, y - 19], [x - l / 2, y + 7]].map(q => [...q, l, 12]).find(r => r[0] > 0 && r[0] + l < w && r[1] > 0 && !clash(r));
    if (!free) return; taken.push(free); g.lineWidth = 3; g.strokeStyle = C.plane; g.strokeText(n, free[0], free[1] + 6); g.fillStyle = C.ink; g.fillText(n, free[0], free[1] + 6);
  });
}
function scent(g, R, k, at, nodes, colour) {
  for (const [i, j, v] of carried(R, "ph", k) || []) line(g, [at(nodes[i]), at(nodes[j])], alpha(colour, .08 + v / 170), 1 + v / 22);
}
function drawTour(g, w, h, P, R, k, colour) {
  g.fillStyle = C.plane; g.fillRect(0, 0, w, h);
  const at = mapScale(P, w, h), f = R.frames[k], pts = t => t.map(i => at(P.points[i])), last = k === R.frames.length - 1, best = carried(R, "bx", k);
  if (!last && best && !f.r) line(g, pts(best), alpha(C.soft, .38), 7, true);
  if (!last) scent(g, R, k, at, P.points, colour);
  if (f.r) line(g, f.r.map(at), colour, 5, true);
  else if (f.x) line(g, pts(f.x), colour, 2.2, !f.open);
  for (const p of P.points) dot(g, ...at(p), Math.max(2, Math.min(3.6, w / 85)), C.ink, C.plane);
  names(g, w, P, at);
}
function siteSize(P, v, w) { return (3 + 9 * Math.sqrt(v / Math.max(...P.values))) * Math.max(.55, Math.min(1, w / 330)); }
function drawHarvest(g, w, h, P, R, k, colour) {
  g.fillStyle = C.plane; g.fillRect(0, 0, w, h);
  const at = mapScale(P, w, h), f = R.frames[k], got = f.x ? f.x.t : [], nodes = [...P.points, P.depot], last = k === R.frames.length - 1, full = new Set(got);
  if (!last) scent(g, R, k, at, nodes, colour);
  line(g, [P.depot, ...got.map(i => P.points[i])].map(at), colour, 2.2, got.length > 1);
  P.points.forEach((p, i) => { const [x, y] = at(p), r = siteSize(P, P.values[i], w); dot(g, x, y, r, full.has(i) ? colour : C.bg, C.plane); if (!full.has(i)) { g.beginPath(); g.arc(x, y, r, 0, 7); g.strokeStyle = C.soft; g.lineWidth = 1.5; g.stroke(); } });
  base(g, at(P.depot));
}
function base(g, [x, y]) { g.fillStyle = C.ink; g.strokeStyle = C.plane; g.lineWidth = 3; g.strokeRect(x - 7, y - 7, 14, 14); g.fillRect(x - 7, y - 7, 14, 14); }

/* the latest value of a key at or before frame k: big drawing data is only stored when it changed */
function carried(R, key, k) {
  R._carry = R._carry || {};
  if (!R._carry[key]) { let at = -1; R._carry[key] = R.frames.map((f, i) => at = f[key] !== undefined ? i : at); }
  const i = R._carry[key][k]; return i < 0 ? null : R.frames[i][key];
}
/* ---- the city from above, for the editor and for browsers without WebGL ---- */
function townMap(g, w, h, d, picked) {
  const s = w / 100, t = h / 100; g.fillStyle = C.plane; g.fillRect(0, 0, w, h); g.textAlign = "center"; g.textBaseline = "middle";
  d.buildings.forEach((b, i) => {
    g.fillStyle = alpha(C.ink, .12 + .7 * Math.min(1, b[4] / 50)); g.fillRect(b[0] * s, b[1] * t, b[2] * s, b[3] * t);
    if (i === picked) { g.strokeStyle = C.ink; g.lineWidth = 2.5; g.strokeRect(b[0] * s, b[1] * t, b[2] * s, b[3] * t); }
    if (!b[5] && !(b[4] < 20 && d.buildings.some(q => q[5] && q[0] === b[0] && q[1] === b[1])) && b[2] * s > 22 && b[3] * t > 14) { g.fillStyle = b[4] > 24 ? C.bg : C.ink; g.font = '600 12px "Hanken Grotesk",sans-serif'; g.fillText(Math.round(b[4]), (b[0] + b[2] / 2) * s, (b[1] + b[3] / 2) * t + 1); }
  });
  for (const [p, name] of [[d.start, "S"], [d.goal, "E"]]) { dot(g, p[0] * s, p[1] * t, 10, name === "E" ? C.ink : C.bg, C.ink); g.font = '600 13px "Hanken Grotesk",sans-serif'; g.fillStyle = name === "E" ? C.bg : C.ink; g.fillText(name, p[0] * s, p[1] * t + 1); }
}
function drawFlight(g, w, h, P, R, k, colour) {
  townMap(g, w, h, P); const f = R.frames[k], path = f.x || carried(R, "bx", k); if (path) line(g, path.map(p => [p[0] * w / 100, p[1] * h / 100]), colour, 3);
}
const DRAW = { network: drawNetwork, flight: drawFlight, landscape: drawSurface, maze: drawMaze, tsp: drawTour, harvest: drawHarvest };
const ratio = P => P.kind === "network" ? .85 : P.kind === "maze" ? Math.min(.8, P.height / P.width) : P.kind === "landscape" ? (innerWidth < 641 ? .95 : .68) : innerWidth < 641 ? .95 : .64;
