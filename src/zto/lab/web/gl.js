"use strict";
/* 3D views. One WebGL renderer draws every panel in turn and copies the picture into the panel's own canvas, so four
   panels share one camera and one context. A stage is what stays put (ground, city, walls); a cast is what moves. */
const GL = (() => {
  const T = window.THREE, W = 10; // every world is 10 units wide
  const view = { az: -.42, tilt: .95, zoom: 1, sway: 0 };
  let R = null, dead = !T, stage = null, casts = [];
  const camera = T && new T.PerspectiveCamera(30, 1, .1, 200), ray = T && new T.Raycaster();

  function ready() {
    if (R || dead) return !dead;
    try { R = new T.WebGLRenderer({ antialias: true, alpha: true }); R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; R.shadowMap.autoUpdate = false; }
    catch { dead = true; }
    return !dead;
  }
  const paint = (css, more) => new T.MeshBasicMaterial({ color: new T.Color(css.replace(/rgba\(([^,]+,[^,]+,[^,]+),.*/, "rgb($1)")), toneMapped: false, ...more });
  const matt = (css, more) => new T.MeshLambertMaterial({ color: new T.Color(css), ...more });
  const drop = o => o.traverse(n => { n.geometry?.dispose(); for (const m of [n.material].flat()) if (m) { m.map?.dispose(); m.dispose(); } });

  /* a round line through points: rings of six corners, joined */
  function tube(points, r, material, closed) {
    const p = points.filter((a, i) => !i || a.distanceToSquared(points[i - 1]) > 1e-8); if (closed && p.length > 2) p.push(p[0].clone()); if (p.length < 2) return new T.Group();
    const sides = 6, at = [], ix = [], up = new T.Vector3(0, 1, 0), t = new T.Vector3(), n = new T.Vector3(), b = new T.Vector3();
    p.forEach((a, i) => {
      t.subVectors(p[Math.min(p.length - 1, i + 1)], p[Math.max(0, i - 1)]); if (t.lengthSq() < 1e-12) t.set(1, 0, 0); t.normalize();
      n.crossVectors(t, Math.abs(t.y) > .95 ? new T.Vector3(1, 0, 0) : up).normalize(); b.crossVectors(t, n);
      for (let s = 0; s < sides; s++) { const c = Math.cos(s / sides * 6.2832) * r, d = Math.sin(s / sides * 6.2832) * r; at.push(a.x + n.x * c + b.x * d, a.y + n.y * c + b.y * d, a.z + n.z * c + b.z * d); }
      if (i) for (let s = 0; s < sides; s++) { const u = (i - 1) * sides + s, v = (i - 1) * sides + (s + 1) % sides; ix.push(u, v, u + sides, v, v + sides, u + sides); }
    });
    const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(at, 3)); g.setIndex(ix); material.side = T.DoubleSide;
    return new T.Mesh(g, material);
  }
  function many(geometry, points, material) { const m = new T.InstancedMesh(geometry, material, points.length), M = new T.Matrix4(); points.forEach((p, i) => m.setMatrixAt(i, M.makeTranslation(p.x, p.y, p.z))); m.frustumCulled = false; return m; }
  /* the same thing again, faintly, through whatever stands in front of it: nothing gets lost in a valley */
  function ghost(o) { const m = o.material.clone(); Object.assign(m, { depthTest: false, transparent: true, opacity: .28 }); const g = o.clone(); g.material = m; g.geometry = o.geometry.clone(); g.renderOrder = 5; return g; }
  function sign(text, p, size, solid) { // a round letter that always faces the viewer
    const c = document.createElement("canvas"); c.width = c.height = 96; const g = c.getContext("2d"); g.beginPath(); g.arc(48, 48, 42, 0, 7); g.fillStyle = solid ? C.ink : C.bg; g.fill(); g.lineWidth = 7; g.strokeStyle = C.ink; g.stroke();
    g.fillStyle = solid ? C.bg : C.ink; g.font = '600 54px "Hanken Grotesk",sans-serif'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, 48, 52);
    const map = new T.CanvasTexture(c); map.colorSpace = T.SRGBColorSpace; const m = new T.Sprite(new T.SpriteMaterial({ map, depthTest: false, toneMapped: false })); m.position.copy(p); m.scale.set(size, size, 1); m.renderOrder = 9; return m;
  }
  const ball = (p, r, material) => { const m = new T.Mesh(new T.SphereGeometry(r, 20, 14), material); m.position.copy(p); return m; };

  /* ---- stages ---- */
  function light(scene, strength) {
    scene.add(new T.HemisphereLight(0xffffff, 0xa8a8a0, C.dark ? 1.5 : 1.75));
    const sun = new T.DirectionalLight(0xffffff, strength); sun.position.set(-5, 11, 4); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: 1, far: 30 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .02; scene.add(sun);
  }
  function terrain(P) {
    const scene = new T.Scene(), n = P.cells, [a, b] = P.bounds, tall = 2.6, S = { scene, low: tall * .32, size: [W, W] };
    light(scene, 1.35);
    S.high = (x, y) => { const u = Math.max(0, Math.min(n - 1.001, (x - a) / (b - a) * n - .5)), v = Math.max(0, Math.min(n - 1.001, (y - a) / (b - a) * n - .5)), i = u | 0, j = v | 0, s = u - i, t = v - j, G = P.grid; return (((G[j * n + i] * (1 - s) + G[j * n + i + 1] * s) * (1 - t) + (G[(j + 1) * n + i] * (1 - s) + G[(j + 1) * n + i + 1] * s) * t) / 999) ** 1.8 * tall; };
    S.at = (p, lift = .05) => new T.Vector3(((p[0] - a) / (b - a) - .5) * W, S.high(p[0], p[1]) + lift, (.5 - (p[1] - a) / (b - a)) * W);
    const m = 150, geo = new T.PlaneGeometry(W, W, m, m); geo.rotateX(-Math.PI / 2);
    const q = geo.attributes.position; for (let i = 0; i < q.count; i++) q.setY(i, S.high((q.getX(i) / W + .5) * (b - a) + a, (.5 - q.getZ(i) / W) * (b - a) + a));
    geo.computeVertexNormals();
    const map = new T.CanvasTexture(relief(P)); map.colorSpace = T.SRGBColorSpace; map.anisotropy = 8;
    S.pick = new T.Mesh(geo, new T.MeshLambertMaterial({ map })); scene.add(S.pick);
    // a skirt turns the sheet into a block, like an architect's model
    const side = [], k = 80, base = -.35;
    for (const f of [t => [t, .5], t => [.5, -t], t => [-t, -.5], t => [-.5, t]]) for (let i = 0; i < k; i++) {
      const c = [i / k - .5, (i + 1) / k - .5].map(f).map(([x, z]) => [x * W, S.high((x + .5) * (b - a) + a, (.5 - z) * (b - a) + a), z * W]);
      const [A, B] = c; side.push(A[0], base, A[2], B[0], base, B[2], B[0], B[1], B[2], A[0], base, A[2], B[0], B[1], B[2], A[0], A[1], A[2]);
    }
    const skirt = new T.BufferGeometry(); skirt.setAttribute("position", new T.Float32BufferAttribute(side, 3)); skirt.computeVertexNormals(); scene.add(new T.Mesh(skirt, matt(C.dark ? "#3a3a38" : "#b9b9b2", { side: T.DoubleSide })));
    for (const o of P.optima) { const foot = S.at(o, 0), pole = new T.Mesh(new T.CylinderGeometry(.03, .03, 1.9, 8), paint(C.ink)); pole.position.copy(foot); pole.position.y += .95; const flag = new T.Mesh(new T.BufferGeometry().setFromPoints([[0, 1.9], [.75, 1.65], [0, 1.4]].map(([x, y]) => new T.Vector3(foot.x + x, foot.y + y, foot.z))), paint(C.ink, { side: T.DoubleSide })); scene.add(pole, ghost(pole), flag); }
    return S;
  }
  function town(P) {
    const scene = new T.Scene(), s = W / P.size, S = { scene, low: 1.5, size: [W, W], at: p => new T.Vector3(p[0] * s - W / 2, p[2] * s, p[1] * s - W / 2) };
    light(scene, 1.7);
    const ground = new T.Mesh(new T.BoxGeometry(W, .2, W), matt(C.dark ? "#4a4a47" : "#dcdcd6")); ground.position.y = -.1; ground.receiveShadow = true; scene.add(ground);
    for (const b of P.buildings) {
      const [x, y, w, d, h, z] = b, wall = z + h >= P.ceiling - .5 && w * d > 60, geo = new T.BoxGeometry(w * s, h * s, d * s);
      const m = new T.Mesh(geo, matt(C.dark ? "#8b8b85" : "#f6f6f2", wall ? { transparent: true, opacity: .42, depthWrite: false } : {}));
      m.position.set((x + w / 2) * s - W / 2, (z + h / 2) * s, (y + d / 2) * s - W / 2); m.castShadow = !wall; m.receiveShadow = true;
      const edge = new T.LineSegments(new T.EdgesGeometry(geo), new T.LineBasicMaterial({ color: new T.Color(C.dark ? "#1a1a19" : "#8d8d86") })); edge.position.copy(m.position); scene.add(m, edge);
    }
    for (const [p, end] of [[P.start, 0], [P.goal, 1]]) {
      const v = S.at(p), pole = new T.Mesh(new T.CylinderGeometry(.02, .02, v.y, 6), paint(C.ink)); pole.position.set(v.x, v.y / 2, v.z);
      const mark = end ? new T.Mesh(new T.TorusGeometry(.3, .05, 10, 32), paint(C.ink)) : ball(v, .15, paint(C.ink)); mark.position.copy(v); if (end) mark.rotation.y = Math.PI / 2; scene.add(pole, mark, sign(end ? "E" : "S", new T.Vector3(v.x, v.y + .8, v.z), .8, end));
    }
    return S;
  }
  function labyrinth(P) {
    const scene = new T.Scene(), s = W / Math.max(P.width, P.height * 1.35), w = P.width * s, d = P.height * s, S = { scene, low: 0, size: [w, d], cell: s };
    light(scene, 1.6);
    S.at = i => new T.Vector3((i % P.width + .5) * s - w / 2, .02, ((i / P.width | 0) + .5) * s - d / 2);
    const text = mazeText(P), spots = []; for (let i = 0; i < text.length; i++) if (text[i] === "#") { const p = S.at(i); p.y = s * .4; spots.push(p); }
    const walls = many(new T.BoxGeometry(s, s * .8, s), spots, matt(C.dark ? "#0d0d0d" : "#3b3b38")); walls.castShadow = walls.receiveShadow = true; scene.add(walls);
    S.pick = new T.Mesh(new T.PlaneGeometry(w, d).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ visible: false })); const shade = new T.Mesh(new T.PlaneGeometry(w, d).rotateX(-Math.PI / 2), new T.ShadowMaterial({ opacity: .22 })); shade.position.y = .01; shade.receiveShadow = true;
    const up = i => { const p = S.at(i); p.y = s * 1.5; return p; }; scene.add(S.pick, shade, sign("S", up(P.start), Math.max(.6, s * 1.6), 0), sign("E", up(P.exit), Math.max(.6, s * 1.6), 1));
    return S;
  }
  function table(P) { // the base under the sheet that a network bends
    const scene = new T.Scene(); light(scene, 1.5); const base = new T.Mesh(new T.BoxGeometry(W, .3, W), matt(C.dark ? "#3a3a38" : "#b9b9b2")); base.position.y = -.2; scene.add(base);
    return { scene, size: [W, W], top: 2.6 };
  }
  const BUILD = { network: table, landscape: terrain, flight: town, maze: labyrinth };
  function set(kind, P) {
    if (stage && stage.P === P && stage.dark === C.dark && stage.spec === P.spec) return stage;
    if (stage) { drop(stage.scene); casts.forEach(c => c && drop(c.group)); casts = []; }
    stage = BUILD[kind](P); Object.assign(stage, { P, kind, dark: C.dark, spec: P.spec }); R.shadowMap.needsUpdate = true; return stage;
  }

  /* ---- casts: what run R looks like at frame k ---- */
  function surfaceCast(G, S, P, R, k, colour) {
    const F = R.frames, f = F[k], crowd = carried(R, "p", k), best = carried(R, "bx", k);
    if (crowd) for (const see of [{}, { depthTest: false, transparent: true, opacity: .35 }]) G.add(many(new T.SphereGeometry(.09, 10, 8), crowd.map(p => S.at(p, .08)), paint(colour, see)));
    else {
      const trail = []; for (let i = 0; i <= k; i++) if (F[i].x) trail.push(F[i].x);
      if (R.method === "random") G.add(many(new T.SphereGeometry(.06, 8, 6), trail.map(p => S.at(p)), paint(colour)));
      else { // drape each step over the hills instead of cutting through them
        const pts = []; trail.forEach((p, i) => { const q = trail[i - 1]; if (q) { const n = Math.min(24, Math.ceil(Math.hypot(p[0] - q[0], p[1] - q[1]) / (P.bounds[1] - P.bounds[0]) * 60)); for (let j = 1; j < n; j++) pts.push(S.at([q[0] + (p[0] - q[0]) * j / n, q[1] + (p[1] - q[1]) * j / n], .06)); } pts.push(S.at(p, .06)); });
        const t = tube(pts, .045, paint(colour)); G.add(t); if (t.isMesh) G.add(ghost(t));
      }
      if (f.x) { const b = ball(S.at(f.x, .2), .2, matt(colour, { emissive: new T.Color(colour), emissiveIntensity: .4 })); G.add(b, ghost(b)); }
    }
    const o = crowd && carried(R, "o", k);
    if (o) { const ring = []; for (let a = 0; a < 6.28; a += .1) { const u = 2 * o[2] * Math.cos(a), v = 2 * o[3] * Math.sin(a), p = [o[0] + u * Math.cos(o[4]) - v * Math.sin(o[4]), o[1] + u * Math.sin(o[4]) + v * Math.cos(o[4])]; ring.push(S.at(p.map(q => Math.max(P.bounds[0], Math.min(P.bounds[1], q))), .06)); } G.add(tube(ring, .03, paint(colour), true)); }
    if (best) { const d = new T.Mesh(new T.OctahedronGeometry(.19), paint(colour, { depthTest: false, transparent: true })); d.renderOrder = 6; d.position.copy(S.at(best, .95)); G.add(d, tube([S.at(best, .02), S.at(best, .85)], .02, paint(colour))); }
  }
  const inside = (P, p) => P.buildings.some(([x, y, w, d, h, z]) => p[0] > x && p[0] < x + w && p[1] > y && p[1] < y + d && p[2] > z && p[2] < z + h);
  function flightCast(G, S, P, R, k, colour) {
    const F = R.frames, f = F[k], last = k === F.length - 1, crowd = carried(R, "p", k), best = carried(R, "bx", k), now = f.x || best;
    if (crowd && !last) for (const path of crowd) G.add(tube(path.map(S.at), .018, paint(colour, { transparent: true, opacity: .5, depthWrite: false })));
    const cubes = []; for (let i = 0; i <= k; i++) if (F[i].v) cubes.push(...F[i].v);
    if (cubes.length) { const e = (F.find(q => q.cube)?.cube || 4) * W / P.size * .62; G.add(many(new T.BoxGeometry(e, e, e), cubes.map(S.at), paint(colour, { transparent: true, opacity: last ? .05 : .13, depthWrite: false }))); }
    const nodes = new Map([[0, { p: P.start }]]); let grown = false; // replay the tree up to this frame; a round starts over when node 1 comes back
    for (let i = 0; i <= k; i++) for (const e of F[i].tr || []) { if (e.length > 2 && e[0] === 1 && nodes.has(1)) { nodes.clear(); nodes.set(0, { p: P.start }); } if (e.length > 2) nodes.set(e[0], { up: e[1], p: e.slice(2) }); else if (nodes.has(e[0])) nodes.get(e[0]).up = e[1]; grown = true; }
    if (grown) { const seg = []; for (const v of nodes.values()) if (v.up !== undefined && nodes.has(v.up)) seg.push(S.at(nodes.get(v.up).p), S.at(v.p)); G.add(new T.LineSegments(new T.BufferGeometry().setFromPoints(seg), new T.LineBasicMaterial({ color: new T.Color(colour), transparent: true, opacity: last ? .3 : .75 }))); }
    if (best && !last && best !== now) G.add(tube(best.map(S.at), .03, paint(C.ink, { transparent: true, opacity: .35 })));
    if (now) {
      const t = tube(now.map(S.at), .065, paint(colour)); G.add(t); if (t.isMesh) { const g = ghost(t); g.material.opacity = .42; G.add(g); } // seen through the towers
      const hit = now.filter(p => inside(P, p)); if (hit.length) G.add(many(new T.SphereGeometry(.13, 10, 8), hit.map(S.at), paint(C.ink)));
      if (last && R.score !== "Hits a building") { const d = drone(colour); d.userData.path = now.map(S.at); G.add(d); G.userData.drone = d; }
    }
  }
  function drone(colour) {
    const d = new T.Group(), dark = paint(C.ink); const body = ball(new T.Vector3(), .11, paint(colour)); d.add(body, ghost(body));
    for (const [x, z] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) { const arm = tube([new T.Vector3(), new T.Vector3(x * .2, .04, z * .2)], .018, dark), disc = new T.Mesh(new T.CylinderGeometry(.12, .12, .012, 20), paint(C.ink, { transparent: true, opacity: .55 })); disc.position.set(x * .2, .07, z * .2); d.add(arm, disc); }
    return d;
  }
  function mazeCast(G, S, P, R, k, colour) {
    const c = document.createElement("canvas"), e = Math.max(16, Math.min(34, 1100 / P.width | 0)); c.width = P.width * e; c.height = P.height * e;
    drawMaze(c.getContext("2d"), c.width, c.height, P, R, k, colour, true);
    const map = new T.CanvasTexture(c); map.colorSpace = T.SRGBColorSpace; map.anisotropy = 8;
    const floor = new T.Mesh(new T.PlaneGeometry(...S.size).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ map, toneMapped: false })); G.add(floor);
    const f = R.frames[k]; if (f.x) { const p = S.at(f.x[f.x.length - 1]); p.y = S.cell * .4; G.add(ball(p, S.cell * .38, matt(colour, { emissive: new T.Color(colour), emissiveIntensity: .4 }))); }
  }
  function networkCast(G, S, P, R, k, colour) { // height = how sure the network is that a point is light
    const n = 73, F = netField(P, R.frames[k].x, n), tall = 2.2, [lo, hi] = P.bounds, high = (u, v) => .05 + netAt(F, n, u, v) * tall;
    const geo = new T.PlaneGeometry(W, W, n - 1, n - 1).rotateX(-Math.PI / 2), q = geo.attributes.position, tint = new Float32Array(q.count * 3), shade = new T.Color();
    for (let i = 0; i < q.count; i++) { const v = F[(n - 1 - (i / n | 0)) * n + i % n], t = Math.round(netTone(v)); q.setY(i, .05 + v * tall); shade.set(`rgb(${t},${t},${t})`).toArray(tint, i * 3); }
    geo.setAttribute("color", new T.BufferAttribute(tint, 3)); geo.computeVertexNormals(); G.add(new T.Mesh(geo, new T.MeshLambertMaterial({ vertexColors: true, side: T.DoubleSide })));
    const side = []; for (const f of [t => [t, 0], t => [1, t], t => [1 - t, 1], t => [0, 1 - t]]) for (let i = 0; i < n - 1; i++) { const [A, B] = [i, i + 1].map(j => { const [u, v] = f(j / (n - 1)); return [(u - .5) * W, high(u, v), (.5 - v) * W]; }); side.push(A[0], -.05, A[2], B[0], -.05, B[2], B[0], B[1], B[2], A[0], -.05, A[2], B[0], B[1], B[2], A[0], A[1], A[2]); }
    const wall = new T.BufferGeometry(); wall.setAttribute("position", new T.Float32BufferAttribute(side, 3)); wall.computeVertexNormals(); G.add(new T.Mesh(wall, matt(C.dark ? "#3a3a38" : "#b9b9b2", { side: T.DoubleSide })));
    const edge = []; for (const [a, b] of netBorder(F, n)) for (let t = 0; t < 1; t += .25) { const u = a[0] + (b[0] - a[0]) * t, v = a[1] + (b[1] - a[1]) * t; edge.push(new T.Vector3((u - .5) * W, high(u, v) + .03, (.5 - v) * W)); }
    if (edge.length) G.add(many(new T.SphereGeometry(.055, 6, 5), edge, paint(colour)));
    for (const kind of [0, 1]) G.add(many(new T.SphereGeometry(.12, 12, 9), P.points.filter(p => p[2] === kind).map(p => { const u = (p[0] - lo) / (hi - lo), v = (p[1] - lo) / (hi - lo); return new T.Vector3((u - .5) * W, high(u, v) + .1, (.5 - v) * W); }), matt(kind ? "#ffffff" : "#151514", kind ? { emissive: new T.Color("#ffffff"), emissiveIntensity: .25 } : {})));
  }
  const CAST = { network: networkCast, landscape: surfaceCast, flight: flightCast, maze: mazeCast };

  /* ---- camera and drawing ---- */
  let framed = "", far = 20, look = null;
  function place(az, tilt) { camera.position.set(Math.sin(tilt) * Math.sin(az), Math.cos(tilt), Math.sin(tilt) * Math.cos(az)).multiplyScalar(far / view.zoom).add(look); camera.lookAt(look); camera.updateMatrixWorld(); camera.updateProjectionMatrix(); }
  function aim(w, h, S) { // move back or closer until the whole block just fits, then sway around that point
    const v0 = S.view || view, tilt = S.kind === "maze" ? Math.min(v0.tilt, .8) : v0.tilt, key = [w, h, v0.az, tilt, S.kind, S.size, S.top].join(); camera.aspect = w / h;
    if (framed !== key) {
      const [x, z] = S.size.map(v => v / 2), top = S.top || (S.kind === "maze" ? .5 : S.kind === "flight" ? 4.4 : 2.1), low = S.kind === "maze" ? 0 : -.3, corners = []; for (const i of [-x, x]) for (const j of [low, top]) for (const k of [-z, z]) corners.push([i, j, k]);
      look = new T.Vector3(0, .5, 0); far = 24; const v = new T.Vector3(), up = new T.Vector3();
      for (let n = 0; n < 7; n++) {
        place(v0.az, tilt); let wide = 0, hi = -9, lo = 9; for (const c of corners) { v.set(...c).project(camera); wide = Math.max(wide, Math.abs(v.x)); hi = Math.max(hi, v.y); lo = Math.min(lo, v.y); }
        look.addScaledVector(up.setFromMatrixColumn(camera.matrixWorld, 1), (hi + lo) / 2 * far * Math.tan(T.MathUtils.degToRad(15))); far *= Math.max(wide / .95, (hi - lo) / 2 / .95);
      }
      framed = key;
    }
    place(v0.az + v0.sway, tilt);
  }
  function draw(g, w, h, kind, P, run, k, colour, i, seconds) {
    const S = set(kind, P); let c = casts[i];
    if (!c || c.run !== run || c.k !== k || c.colour !== colour) { if (c) drop(c.group); c = casts[i] = { run, k, colour, group: new T.Group() }; if (run) CAST[kind](c.group, S, P, run, k, colour); }
    const d = c.group.userData.drone;
    if (d) { const p = d.userData.path, u = (seconds / 4.5 % 1) * (p.length - 1), a = u | 0, q = p[a].clone().lerp(p[Math.min(p.length - 1, a + 1)], u - a); q.y += .12; d.position.copy(q); }
    S.scene.add(c.group);
    shoot(g, w, h, S); S.scene.remove(c.group);
  }
  function shoot(g, w, h, S) {
    const dpr = Math.min(2, devicePixelRatio || 1), W2 = Math.round(w * dpr), H2 = Math.round(h * dpr); if (!W2 || !H2) return; // a hidden panel
    if (R.domElement.width !== W2 || R.domElement.height !== H2) R.setSize(W2, H2, false);
    aim(w, h, S); R.setClearColor(0, 0); R.render(S.scene, camera);
    g.fillStyle = C.plane; g.fillRect(0, 0, w, h); g.drawImage(R.domElement, 0, 0, w, h);
  }
  function hit(u, v, w, h, S, mesh) { aim(w, h, S); ray.setFromCamera(new T.Vector2(u * 2 - 1, 1 - v * 2), camera); return ray.intersectObject(mesh)[0]?.point; }
  function pick(u, v, w, h) { // where a click on a panel lands: a point of the surface, or a cell of the maze
    if (!stage?.pick) return null; aim(w, h, stage); camera.updateMatrixWorld(); ray.setFromCamera(new T.Vector2(u * 2 - 1, 1 - v * 2), camera);
    const hit = ray.intersectObject(stage.pick)[0]; if (!hit) return null; const x = hit.point.x / stage.size[0] + .5, z = hit.point.z / stage.size[1] + .5;
    return [Math.min(.9999, Math.max(0, x)), Math.min(.9999, Math.max(0, z))];
  }
  return { ready, draw, pick, view, kit: { W, paint, matt, tube, light, drop, shoot, hit, terrain }, flying: () => casts.some(c => c?.group.userData.drone) };
})();
