"use strict";
/* The game: a map under fog, one look per turn, and a real method searching next to you.
   A level is a recording made by the same solvers as everywhere else; only the player is live. */
const Game = (() => {
  const T = window.THREE, { W, paint: flat, matt, tube, light, drop, shoot, hit } = GL.kit, N = 110, SIZE = 512;
  const FOG = [["Light fog", 2.5], ["Normal", 1.6], ["Thick fog", .95]], SCALE = 150; // how far one look clears, and the metres on the depth scale
  const V = { az: -.42, tilt: .7, zoom: 1, sway: 0 };
  const G = { on: false, levels: null, tick, open, close, repaint, ready: () => { up = true; levels(); } };
  let P = null, index = 0, fog = 1, stars = {}, up = false;
  let looks = [], turn = 0, over = 0, ringAt = null, dirty = true, clean = true, ballFrom = 0, ballT = 1, last = 0, S = null, mine = null, busy = false, touched = false, cutAt = "";
  try { const k = JSON.parse(localStorage.getItem("search-lab-game")) || {}; stars = k.stars || {}; index = Math.min(4, Math.max(0, k.index | 0)); fog = FOG[k.fog] ? k.fog : 1; } catch { /* storage is optional */ }
  const keep = () => { try { localStorage.setItem("search-lab-game", JSON.stringify({ stars, index: Math.max(0, index), fog })); } catch { /* storage is optional */ } };

  /* ---- the map ---- */
  const clip = (v, a, b) => Math.max(a, Math.min(b, v)), smooth = u => { u = clip(u, 0, 1); return u * u * (3 - 2 * u); };
  const cell = v => clip(Math.floor((v - P.bounds[0]) / (P.bounds[1] - P.bounds[0]) * P.cells), 0, P.cells - 1), at = (i, j) => P.grid[clip(j, 0, P.cells - 1) * P.cells + clip(i, 0, P.cells - 1)];
  const depth = p => P.depth * (1 - at(cell(p[0]), cell(p[1])) / 999);
  function downhill(p) { // unit vector, or null where the ground is level
    const i = cell(p[0]), j = cell(p[1]), h = at(i, j), lesser = (a, b) => a * b <= 0 ? 0 : Math.abs(a) < Math.abs(b) ? a : b;
    const x = -lesser(at(i + 1, j) - h, h - at(i - 1, j)), y = -lesser(at(i, j + 1) - h, h - at(i, j - 1)), l = Math.hypot(x, y); return l ? [x / l, y / l] : null;
  }
  const crowd = t => P.path[t].p || [P.path[t].x], rivalNow = t => Math.max(...crowd(t).map(depth)), rivalBest = () => { let b = 0; for (let t = 0; t <= turn; t++) b = Math.max(b, rivalNow(t)); return b; };
  const best = () => looks.reduce((a, l) => l.d > (a?.d ?? -1) ? l : a, null);

  /* ---- a round ---- */
  function open() {
    Tree.close(); G.on = true; document.body.classList.add("playing"); $("arena").hidden = false;
    document.querySelectorAll("#tabs a").forEach(a => a.id === "gametab" ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (P) { levels(); repaint(); } else begin(G.levels[index], index); save();
  }
  function close() { if (!G.on) return; G.on = false; document.body.classList.remove("playing"); $("arena").hidden = true; }
  function begin(level, n) {
    P = level; index = n; looks = []; turn = 0; over = 0; ballT = 1; ringAt = null; clean = dirty = true; touched = false; Object.assign(V, { az: -.42, tilt: .7, sway: 0 });
    $("gtitle").textContent = P.title; $("gstory").textContent = P.story; $("rname").textContent = P.rivalName; $("end").hidden = true; $("floor").hidden = true; $("thick").hidden = false;
    $("tell").textContent = "Click the fog to look. Drag to turn the map."; $("next").textContent = n >= 0 && n < G.levels.length - 1 ? "Next level" : "New random map";
    build(); cutAt = ""; levels(); hud(); keep();
  }
  function look(p) {
    if (over || turn >= P.turns) return;
    const l = { x: p, d: depth(p), way: downhill(p), t: calm ? 1 : 0 }, had = best(); looks.push(l); turn++; ballFrom = turn - 1; ballT = calm ? 1 : 0; dirty = true;
    $("tell").textContent = [`${Math.round(l.d)} m deep.`, had && l.d > had.d + .5 && "Your best so far.", P.compass && (l.way ? "The arrow points downhill." : "Level ground, so no arrow.")].filter(Boolean).join(" "); hud();
    if (turn === P.turns) { const round = P; setTimeout(() => { if (P === round && turn === P.turns) reveal(); }, calm ? 0 : 1000); }
  }
  function reveal() {
    over = performance.now(); dirty = true; const you = best().d, it = rivalBest(), gap = you - it, share = you / P.depth, won = Math.abs(gap) < 2 ? 0 : Math.sign(gap), n = share >= .98 ? 3 : share >= .9 ? 2 : share >= .7 ? 1 : 0;
    $("verdict").textContent = won > 0 ? "You went deeper" : won < 0 ? `${P.rivalName} went deeper` : "Dead heat";
    $("stars").textContent = "★".repeat(n) + "☆".repeat(3 - n); $("stars").ariaLabel = `${n} of 3 stars`; $("lesson").textContent = P.lesson;
    $("tell").textContent = `The bottom was at ${P.depth} m, under the flag.`;
    if (index >= 0) { stars[index] = Math.max(stars[index] || 0, n); keep(); }
    $("end").hidden = false; $("thick").hidden = true; levels(); hud();
  }
  async function random() {
    if (!up || busy) return; busy = true; levels();
    try { const level = await Engine.ask({ op: "game", seed: Math.floor(Math.random() * 1e6) }); if (G.on) begin(level, -1); } catch (e) { $("tell").textContent = e.message; } finally { busy = false; levels(); }
  }

  /* ---- controls around the map ---- */
  function levels() {
    if (!G.levels || !P) return;
    $("levels").replaceChildren(...G.levels.map((l, i) => { const b = el("button", { onclick: () => begin(l, i), title: l.title, ariaLabel: `Level ${i + 1}, ${l.title}, ${stars[i] || 0} of 3 stars` }, `${i + 1} `, el("span", { textContent: "★".repeat(stars[i] || 0) }), el("span", { className: "open", textContent: "☆".repeat(3 - (stars[i] || 0)) })); b.setAttribute("aria-pressed", i === index); return b; }),
      Object.assign(el("button", { onclick: random, disabled: !up || busy, textContent: busy ? "Drawing a map" : up ? "Random map" : "Random map, once Python is up" }), {}));
    $("levels").lastChild.setAttribute("aria-pressed", index < 0); $("next").disabled = index < 0 || index === G.levels.length - 1 ? !up : false;
    $("thick").replaceChildren(...FOG.map(([name], i) => { const b = el("button", { textContent: name, onclick: () => { fog = i; keep(); levels(); dirty = true; } }); b.setAttribute("aria-pressed", i === fog); return b; }));
  }
  function hud() {
    const n = P.turns - turn; $("left").textContent = over ? "" : n; $("leftword").textContent = over ? `Found within ${P.turns} looks` : n === 1 ? "look left" : "looks left";
    for (const [bar, text, d] of [["mine", "minem", best()?.d ?? null], ["its", "itsm", rivalBest()]]) { const h = (d || 0) / SCALE * 100; $(bar).style.height = h + "%"; $(text).style.top = h + "%"; $(text).classList.toggle("in", h > 16); $(text).textContent = d === null ? "0 m" : `${Math.round(d)} m`; }
    $("floor").hidden = !over; $("floor").style.setProperty("--y", P.depth / SCALE); $("floor").textContent = `Bottom, ${P.depth} m`;
  }

  /* ---- the picture: ground and fog are one sheet whose height and colour fade between the two ---- */
  let cloud = null, cover = null, sheet = null;
  function build() {
    if (!cloud) { // soft noise: small random pictures stretched over one another
      cloud = document.createElement("canvas"); cloud.width = cloud.height = SIZE; const g = cloud.getContext("2d");
      for (const n of [5, 11, 23]) { const c = document.createElement("canvas"); c.width = c.height = n; const q = c.getContext("2d"), im = q.createImageData(n, n); for (let i = 0; i < n * n; i++) { im.data.fill(Math.random() * 255, i * 4, i * 4 + 3); im.data[i * 4 + 3] = n === 5 ? 255 : 105; } q.putImageData(im, 0, 0); g.imageSmoothingQuality = "high"; g.drawImage(c, -20, -20, SIZE + 40, SIZE + 40); }
      cover = document.createElement("canvas"); sheet = document.createElement("canvas"); cover.width = cover.height = sheet.width = sheet.height = SIZE;
    }
    if (S) { drop(S.scene); S = null; } if (!GL.ready()) return;
    const scene = new T.Scene(), geo = new T.PlaneGeometry(W, W, N, N).rotateX(-Math.PI / 2), map = new T.CanvasTexture(sheet); map.colorSpace = T.SRGBColorSpace; map.anisotropy = 8; light(scene, 1.35);
    const q = geo.attributes.position, land = new Float32Array(q.count), n = P.cells;
    for (let i = 0; i < q.count; i++) { const u = clip((q.getX(i) / W + .5) * n - .5, 0, n - 1.001), v = clip((.5 - q.getZ(i) / W) * n - .5, 0, n - 1.001), a = u | 0, b = v | 0, s = u - a, t = v - b; land[i] = (((at(a, b) * (1 - s) + at(a + 1, b) * s) * (1 - t) + (at(a, b + 1) * (1 - s) + at(a + 1, b + 1) * s) * t) / 999) ** 1.3; }
    const ground = new T.Mesh(geo, new T.MeshLambertMaterial({ map })); ground.frustumCulled = false; geo.boundingSphere = new T.Sphere(new T.Vector3(0, 1, 0), 9); geo.computeBoundingSphere = () => {};
    const rim = [...Array(4 * N)].map((_, k) => { const i = k % N, side = k / N | 0; return [i, i * (N + 1) + N, (N + 1) * (N + 1) - 1 - i, (N - i) * (N + 1)][side]; }), wall = new T.BufferGeometry();
    wall.setAttribute("position", new T.BufferAttribute(new Float32Array(rim.length * 6), 3)); const ix = []; rim.forEach((_, k) => { const a = k * 2, b = (k + 1) % rim.length * 2; ix.push(a, b, a + 1, b, b + 1, a + 1); }); wall.setIndex(ix);
    const skirt = new T.Mesh(wall, new T.MeshBasicMaterial({ color: new T.Color(C.dark ? "#30302e" : "#a9a9a2"), side: T.DoubleSide, toneMapped: false })); skirt.frustumCulled = false;
    const cast = new T.Group(); scene.add(ground, skirt, cast); S = { scene, kind: "game", size: [W, W], top: 2.4, view: V, ground, skirt, rim, land, open: new Float32Array(q.count), cast, dark: C.dark };
  }
  const xz = p => [((p[0] - P.bounds[0]) / (P.bounds[1] - P.bounds[0]) - .5) * W, (.5 - (p[1] - P.bounds[0]) / (P.bounds[1] - P.bounds[0])) * W];
  const holes = u => [...looks.map(l => [...xz(l.x), FOG[fog][1] * (.25 + .75 * smooth(l.t)), smooth(l.t * 1.6)]), ...(over ? [[...xz(P.optima[0]), u * 21, 1]] : [])];
  function clear(u) { // cut the holes into the picture and into the sheet
    const h = holes(u), g = cover.getContext("2d"), k = SIZE / W; g.globalCompositeOperation = "source-over"; g.globalAlpha = 1; g.fillStyle = C.dark ? "#73736d" : "#fbfbf8"; g.fillRect(0, 0, SIZE, SIZE); g.globalAlpha = C.dark ? .3 : .2; g.globalCompositeOperation = "multiply"; g.drawImage(cloud, 0, 0); g.globalAlpha = 1;
    g.globalCompositeOperation = "destination-out"; for (const [x, z, r, a] of h) { const X = (x + W / 2) * k, Y = (z + W / 2) * k, R = r * k, f = g.createRadialGradient(X, Y, 0, X, Y, R); f.addColorStop(0, `rgba(0,0,0,${a})`); f.addColorStop(.62, `rgba(0,0,0,${a})`); f.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = f; g.fillRect(X - R, Y - R, 2 * R, 2 * R); }
    const s = sheet.getContext("2d"); s.drawImage(relief(P), 0, 0, SIZE, SIZE); s.drawImage(cover, 0, 0);
    if (!S) return; S.ground.material.map.needsUpdate = true; const q = S.ground.geometry.attributes.position;
    for (let i = 0; i < q.count; i++) { let shut = 1; for (const [x, z, r, a] of h) { const d = Math.hypot(q.getX(i) - x, q.getZ(i) - z); if (d < r) shut *= 1 - a * smooth((r - d) / (r * .45)); } S.open[i] = 1 - shut; }
  }
  function swell(now, u) { // heights for this moment
    const q = S.ground.geometry.attributes.position, A = q.array, t = calm ? 0 : now / 1000, tall = 1.7 + 1.3 * smooth(u), up = 1.15;
    for (let i = 0, k = 0; i < q.count; i++, k += 3) { const o = S.open[i], x = A[k], z = A[k + 2], f = o === 1 ? 0 : up + .09 * (Math.sin(x * 1.3 + t * .7) + Math.sin(z * 1.1 - t * .55 + x * .6)); A[k + 1] = f * (1 - o) + S.land[i] * tall * o; }
    q.needsUpdate = true; S.ground.geometry.computeVertexNormals();
    const w = S.skirt.geometry.attributes.position, B = w.array; S.rim.forEach((r, i) => { B[i * 6] = B[i * 6 + 3] = A[r * 3]; B[i * 6 + 2] = B[i * 6 + 5] = A[r * 3 + 2]; B[i * 6 + 1] = A[r * 3 + 1]; B[i * 6 + 4] = -.35; }); w.needsUpdate = true;
  }
  const level = (x, z) => { const a = clip((x / W + .5) * N, 0, N - .001), b = clip((z / W + .5) * N, 0, N - .001), i = a | 0, j = b | 0, s = a - i, t = b - j, A = S.ground.geometry.attributes.position.array, y = (p, q) => A[(q * (N + 1) + p) * 3 + 1]; return (y(i, j) * (1 - s) + y(i + 1, j) * s) * (1 - t) + (y(i, j + 1) * (1 - s) + y(i + 1, j + 1) * s) * t; };
  const on = (p, lift = 0) => { const [x, z] = xz(p); return new T.Vector3(x, level(x, z) + lift, z); };
  const loop = (p, r, lift) => [...Array(48)].map((_, i) => { const [x, z] = xz(p), a = i / 48 * 6.2832, X = clip(x + Math.cos(a) * r, -W / 2, W / 2), Z = clip(z + Math.sin(a) * r, -W / 2, W / 2); return new T.Vector3(X, level(X, Z) + lift, Z); });
  function plate(text, p, top) { // a depth label that always faces the viewer
    const c = document.createElement("canvas"); c.width = 176; c.height = 80; const g = c.getContext("2d"); g.beginPath(); g.roundRect(5, 5, 166, 70, 14); g.fillStyle = top ? C.m[1] : C.bg; g.fill(); g.lineWidth = 6; g.strokeStyle = C.m[1]; g.stroke();
    g.fillStyle = top ? "#111110" : C.ink; g.font = '600 46px "Hanken Grotesk",sans-serif'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, 88, 43); const map = new T.CanvasTexture(c); map.colorSpace = T.SRGBColorSpace;
    const m = new T.Sprite(new T.SpriteMaterial({ map, depthTest: false, toneMapped: false })), k = innerWidth < 640 ? 1.5 : 1; m.position.copy(p); m.scale.set(1.1 * k, .5 * k, 1); m.renderOrder = top ? 12 : 10; return m;
  }
  const mean = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t), over1 = { depthTest: false, transparent: true };
  function people(u) { // pins, compass arrows, the rival and, at the end, the flag
    const cast = S.cast, blue = C.m[0], top = best(); drop(cast); cast.clear();
    for (const l of looks) {
      const foot = on(l.x), rise = .85 * smooth(l.t * 2), pole = new T.Mesh(new T.CylinderGeometry(.03, .03, rise || .01, 6), flat(C.m[1])); pole.position.copy(foot); pole.position.y += rise / 2; cast.add(pole);
      cast.add(plate(`${Math.round(l.d)} m`, foot.clone().add(new T.Vector3(0, rise + .15, 0)), l === top));
      if (P.compass && l.way && !over) { const s = new T.Shape([[.25, -.05], [.85, -.05], [.85, -.2], [1.25, 0], [.85, .2], [.85, .05], [.25, .05]].map(([x, y]) => new T.Vector2(x, y))), a = new T.Mesh(new T.ShapeGeometry(s).rotateX(-Math.PI / 2), flat(C.m[1], { ...over1, side: T.DoubleSide })); a.position.copy(foot); a.position.y += .12; a.rotation.y = Math.atan2(l.way[1], l.way[0]); a.renderOrder = 7; cast.add(a); }
      if (P.compass && !l.way && !over) { const t = tube(loop(l.x, .3, .06), .035, flat(C.m[1], over1), true); t.renderOrder = 7; cast.add(t); }
    }
    const a = P.path[ballFrom], b = P.path[turn], s = smooth(ballT);
    if (b.p) { const ball = new T.SphereGeometry(.1, 10, 8), paint = flat(blue, over1); b.p.forEach((p, i) => { const m = new T.Mesh(ball, paint); m.position.copy(on(mean(a.p?.[i] || a.x, p, s), .1)); m.renderOrder = 6; cast.add(m); }); }
    else {
      const now = mean(a.x, b.x, s), stops = [...P.path.slice(0, turn).map(q => q.x), now], pts = []; stops.forEach((p, i) => { if (i) { const q = stops[i - 1], n = Math.max(1, Math.ceil(Math.hypot(p[0] - q[0], p[1] - q[1]) * 5)); for (let j = 0; j < n; j++) pts.push(on(mean(q, p, j / n), .08)); } }); pts.push(on(now, .08));
      const t = tube(pts, .045, flat(blue, over1)); t.renderOrder = 5; cast.add(t); const m = new T.Mesh(new T.SphereGeometry(.23, 20, 14), matt(blue, { emissive: new T.Color(blue), emissiveIntensity: .4, ...over1 })); m.position.copy(on(now, .2)); m.renderOrder = 6; cast.add(m);
    }
    if (over) { const foot = on(P.optima[0]), h = 2.1 * smooth(u * 1.5 - .2) + .01, pole = new T.Mesh(new T.CylinderGeometry(.04, .04, h, 8), flat(C.ink, over1)), cloth = new T.Mesh(new T.BufferGeometry().setFromPoints([[0, h], [.8, h - .27], [0, h - .54]].map(([x, y]) => new T.Vector3(foot.x + x, foot.y + Math.max(0, y), foot.z))), flat(C.ink, { ...over1, side: T.DoubleSide })); pole.position.copy(foot); pole.position.y += h / 2; pole.renderOrder = cloth.renderOrder = 8; cast.add(pole, cloth); }
    else if (ringAt && turn < P.turns) { const t = tube(loop(ringAt, FOG[fog][1] * .8, .1), .03, flat(C.ink, { ...over1, opacity: .75 }), true); t.renderOrder = 4; cast.add(t); }
  }
  function map2d(g, w, h) { // without WebGL: the same fog, seen from above
    g.drawImage(sheet, 0, 0, w, h); const sc = surfaceScale(P, w, h), b = P.path[turn]; g.font = '600 14px "Hanken Grotesk",sans-serif'; g.textAlign = "center";
    line(g, P.path.slice(0, turn + 1).map(q => sc(q.x)), C.m[0], 3); for (const p of b.p || [b.x]) dot(g, ...sc(p), b.p ? 4 : 8, C.m[0], C.bg);
    for (const l of looks) { const [x, y] = sc(l.x); if (P.compass && l.way && !over) line(g, [[x, y], [x + l.way[0] * 26, y - l.way[1] * 26]], C.m[1], 4); dot(g, x, y, 6, C.m[1], C.bg); g.lineWidth = 4; g.strokeStyle = C.bg; g.strokeText(`${Math.round(l.d)} m`, x, y - 12); g.fillStyle = C.ink; g.fillText(`${Math.round(l.d)} m`, x, y - 12); }
    if (over) { const [x, y] = sc(P.optima[0]); line(g, [[x - 7, y - 7], [x + 7, y + 7]], C.ink, 3); line(g, [[x - 7, y + 7], [x + 7, y - 7]], C.ink, 3); }
    else if (ringAt) { const [x, y] = sc(ringAt); g.beginPath(); g.arc(x, y, FOG[fog][1] * .8 / W * w, 0, 7); g.strokeStyle = C.ink; g.lineWidth = 2; g.stroke(); }
  }
  function tick(now) {
    const dt = Math.min(.1, (now - last) / 1000); last = now; if (!G.on || !P || document.hidden) return;
    if (ballT < 1) { ballT = Math.min(1, ballT + dt / .7); dirty = true; } for (const l of looks) if (l.t < 1) { l.t = Math.min(1, l.t + dt / .7); dirty = true; }
    const u = !over ? 0 : calm ? 1 : clip((performance.now() - over) / 2600, 0, 1); if (over && clean) { dirty = true; if (u === 1) clean = false; }
    const waves = S && !calm; if (!dirty && !waves) return;
    if (over && !touched) { V.az = -.42 + 1.1 * smooth(u); V.tilt = .7 + .22 * smooth(u); V.sway = u < 1 || calm ? 0 : .2 * Math.sin((performance.now() - over - 2600) / 5200); }
    const canvas = $("fog"), [g, w, h] = fit(canvas, S ? innerWidth < 640 ? .95 : .62 : 1, !!S); const key = [looks.map(l => l.t), fog, u, C.dark, P.title, P.depth, !!S].join(); if (key !== cutAt) { cutAt = key; clear(u * u); } // moving the ring does not touch the fog
    if (S) { S.top = 2.1 + .7 * smooth(u); swell(now, u); people(u); shoot(g, w, h, S); } else map2d(g, w, h); dirty = false;
  }
  function repaint() { if (!P) return; if (!S || S.dark !== C.dark) { build(); cutAt = ""; } clean = dirty = true; tick(performance.now()); hud(); }

  /* ---- hands on the map ---- */
  G.hands = () => { // called once the page is up
    const box = $("fog"); let from = null;
    const where = ev => { const b = box.getBoundingClientRect(), u = (ev.clientX - b.left) / b.width, v = (ev.clientY - b.top) / b.height, [lo, hi] = P.bounds; if (!S) return [lo + u * (hi - lo), hi - v * (hi - lo)]; const p = hit(u, v, b.width, b.height, S, S.ground); return p && [lo + clip(p.x / W + .5, 0, .9999) * (hi - lo), lo + clip(.5 - p.z / W, 0, .9999) * (hi - lo)]; };
    box.addEventListener("pointerdown", ev => { from = { x: ev.clientX, y: ev.clientY, az: V.az + V.sway, tilt: V.tilt }; });
    box.addEventListener("pointermove", ev => { if (from || ev.pointerType === "touch" || !P || over) return; ringAt = where(ev) || null; dirty = true; });
    box.addEventListener("pointerleave", () => { ringAt = null; dirty = true; });
    addEventListener("pointermove", ev => { if (!from || !S) return; const dx = ev.clientX - from.x, dy = ev.clientY - from.y; if (!from.moved && Math.hypot(dx, dy) < 6) return; from.moved = touched = true; ringAt = null; V.sway = 0; V.az = from.az - dx * .008; V.tilt = clip(from.tilt - dy * .006, .08, 1.35); dirty = true; });
    addEventListener("pointercancel", () => from = null);
    addEventListener("pointerup", ev => { const f = from; from = null; if (!f || f.moved || ev.target !== box) return; const p = where(ev); if (p) look(p); });
    box.addEventListener("keydown", ev => { const way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[ev.key], [lo, hi] = P.bounds; if (way) { ringAt = (ringAt || [0, 0]).map((v, i) => clip(v + way[i] * .4, lo, hi - .001)); dirty = true; ev.preventDefault(); } else if (ev.key === "Enter" || ev.key === " ") { look(ringAt || [0, 0]); ev.preventDefault(); } });
    $("next").onclick = () => index >= 0 && index < G.levels.length - 1 ? begin(G.levels[index + 1], index + 1) : random();
    $("again").onclick = () => begin(P, index); $("tolab").onclick = () => toLab(P.spec);
  };
  Object.defineProperty(G, "state", { get: () => ({ P, looks, turn, over, you: best()?.d, it: P && rivalBest() }) }); G.look = look; G.start = n => begin(G.levels[n], n);
  return G;
})();
