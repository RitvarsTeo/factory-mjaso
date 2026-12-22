/* Type C cargo tank, cut along the centre line. Plain three.js (r128), no loaded assets.
   Axes: x along the ship, y up, z towards the viewer. The section plane is z = 0. */
(() => {
'use strict';
const T = THREE, PI = Math.PI, V = (x, y, z) => new T.Vector3(x, y, z);

/* ---------- main sizes ---------- */
const R = 2.6, HL = 4.4;                         // tank inner radius, half length of the cylinder
const S1 = R + .08, F1 = S1 + .26, C1 = F1 + .035; // outside of steel, insulation, cladding
const CUT = { clad: -2.7, foam: -1.95, steel: -1.2 }; // where each layer is peeled back
const DX = 2.4, DR = 1.25, LID = 4.8;            // dome: position, inner radius, cover height
const SR = .55, SY = -3.05;                      // sump
const DECK = 3.5, TT = -3.9, KEEL = -5, SIDE = -4.9, HE = 8.2;

/* ---------- renderer ---------- */
const canvas = document.getElementById('gl');
const ren = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
ren.outputEncoding = T.sRGBEncoding;
ren.toneMapping = T.ACESFilmicToneMapping;
ren.toneMappingExposure = .98;
ren.shadowMap.enabled = true;
ren.shadowMap.type = T.PCFSoftShadowMap;
ren.shadowMap.autoUpdate = false;
const scene = new T.Scene();
const cam = new T.PerspectiveCamera(30, 1, 1, 120);

/* studio light: soft boxes baked once into an environment map */
(() => {
  const s = new T.Scene();
  const box = (c, w, h, d, x, y, z) => {
    const m = new T.Mesh(new T.BoxGeometry(w, h, d), new T.MeshBasicMaterial({ color: new T.Color(c, c, c * 1.04), side: T.DoubleSide }));
    m.position.set(x, y, z); s.add(m);
  };
  box(.27, 40, 24, 40, 0, 6, 0);
  box(.16, 39, .2, 39, 0, -5, 0);
  box(7, 16, .2, 5, -4, 17, 4);
  box(5, .2, 9, 12, 19, 7, 6);
  box(3, .2, 10, 8, -19, 6, 8);
  box(4, 14, 5, .2, 3, 9, 19);
  const g = new T.PMREMGenerator(ren);
  scene.environment = g.fromScene(s, .03).texture;
  g.dispose();
})();
scene.add(new T.HemisphereLight(0xffffff, 0x8a94a0, .2));
const sun = new T.DirectionalLight(0xfff4e6, 2.5);
sun.position.set(-7, 13, 13); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 11, bottom: -11, near: 2, far: 40 });
sun.shadow.bias = -.0006; sun.shadow.normalBias = .03; sun.shadow.radius = 3;
scene.add(sun);

/* ---------- procedural surface maps ---------- */
function noiseTex(size, draw, rep) {
  const c = document.createElement('canvas'); c.width = c.height = size;
  draw(c.getContext('2d'), size);
  const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(rep, rep); t.anisotropy = 4;
  return t;
}
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const foamTex = noiseTex(256, (g, n) => {
  g.fillStyle = '#999'; g.fillRect(0, 0, n, n);
  for (let i = 0; i < 2600; i++) { const v = 90 + rnd() * 130 | 0; g.fillStyle = `rgba(${v},${v},${v},.5)`; g.beginPath(); g.arc(rnd() * n, rnd() * n, 1 + rnd() * 3, 0, 7); g.fill(); }
}, 1.2);
const steelTex = noiseTex(256, (g, n) => {
  g.fillStyle = '#c4c4c4'; g.fillRect(0, 0, n, n);
  for (let i = 0; i < 900; i++) { const v = 165 + rnd() * 80 | 0; g.fillStyle = `rgba(${v},${v},${v},.3)`; g.fillRect(rnd() * n, rnd() * n, 20 + rnd() * 90, 1); }
}, .5);

// soft blotches that repeat without a seam: every spot is drawn again across the edges
const wearTex = noiseTex(512, (g, n) => {
  g.fillStyle = '#8a8a8a'; g.fillRect(0, 0, n, n);
  for (let i = 0; i < 700; i++) {
    const v = rnd() < .5 ? 20 : 240, r = 5 + rnd() * rnd() * 80, x = rnd() * n, y = rnd() * n;
    for (const a of [-n, 0, n]) for (const b of [-n, 0, n]) {
      if (x + a + r < 0 || x + a - r > n || y + b + r < 0 || y + b - r > n) continue;
      const q = g.createRadialGradient(x + a, y + b, 0, x + a, y + b, r); q.addColorStop(0, `rgba(${v},${v},${v},.16)`); q.addColorStop(1, `rgba(${v},${v},${v},0)`);
      g.fillStyle = q; g.fillRect(x + a - r, y + b - r, 2 * r, 2 * r);
    }
  }
}, 1);

/* ---------- materials ---------- */
const col = h => new T.Color(h).convertSRGBToLinear();
const std = (c, metalness, roughness, o) => new T.MeshStandardMaterial(Object.assign({ color: col(c), metalness, roughness }, o));
/* cuts openings where the dome and the sump meet the tank, so no boolean geometry is needed */
const SHADE = `
uniform sampler2D uWear;
float occl(vec3 p, vec3 n){
  vec3 d=vec3(clamp(p.x,-4.4,4.4),0.,0.)-p; float L=length(d);
  if (L<2.64) return mix(.42,1.,smoothstep(-2.8,.5,p.z));
  if (p.y>3.44) return n.y>.5 ? 1. : mix(.6,1.,smoothstep(0.,.6,p.y-3.5));
  if (p.y<-3.93) return mix(.22,1.,smoothstep(-2.,3.6,p.z));
  float o=1.-.8*max(dot(n,d/L),0.)*8.8/(L*L);
  o*=mix(.5,1.,smoothstep(-5.,.8,p.z));
  return o*(n.y<0. ? mix(.5,1.,smoothstep(-3.2,.5,p.y)) : 1.); }`;
function holed(m, dome, sump, inTank, fade) {
  m.onBeforeCompile = s => {
    s.uniforms.uWear = { value: wearTex };
    if (fade) s.uniforms.uGone = fade;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vP, vN;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvP = position; vN = normal;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vP, vN;' + SHADE + (fade ? '\nuniform float uGone;' : ''))
      .replace('#include <color_fragment>', '#include <color_fragment>\nfloat wear = texture2D(uWear, vec2(vP.x + vP.z * .73, vP.y + vP.z * .68) * .11).r; diffuseColor.rgb *= mix(.80, 1.08, wear);')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = clamp(roughnessFactor * mix(1.25, .85, wear), .05, 1.);')
      .replace('#include <aomap_fragment>', '#include <aomap_fragment>\nfloat oc = occl(vP, normalize(vN)); reflectedLight.indirectDiffuse *= oc; reflectedLight.indirectSpecular *= oc; reflectedLight.directDiffuse *= mix(1., oc, .35);')
      .replace('#include <clipping_planes_fragment>', `
        float ax = length(vP.xz - vec2(${DX.toFixed(2)}, 0.));
        ${dome ? `if (vP.y > 0. && vP.y < 3.2 && ax < ${dome.toFixed(3)}) discard; if (vP.y < 0. && ax < ${sump.toFixed(3)}) discard;` : ''}
        ${inTank ? `if (length(vP.yz) < ${inTank.toFixed(3)}) discard;` : ''}
        ${fade ? 'if (fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(.06711056, .00583715)))) < uGone) discard;' : ''}`);
  };
  m.customProgramCacheKey = () => [dome, sump, inTank, !!fade].join();
  return m;
}
const gone = { value: 1 };
const LAYER = {
  steel: () => std('#c3c9ce', .8, .42, { roughnessMap: steelTex }),
  foam: () => std('#e3c478', 0, .95, { bumpMap: foamTex, bumpScale: .02 }),
  clad: () => std('#ccd3d8', .7, .33),
  steelCut: () => std('#24406e', .1, .55),
  foamCut: () => std('#f0d896', 0, 1, { bumpMap: foamTex, bumpScale: .015 })
};
const M = {
  // tank layers, dome/sump layers, and the same again for the removable front
  tSteel: holed(LAYER.steel(), DR, SR), tFoam: holed(LAYER.foam(), DR + .07, SR + .06), tClad: holed(LAYER.clad(), DR + .29, SR + .26),
  tSteelCut: holed(LAYER.steelCut(), DR, SR), tFoamCut: holed(LAYER.foamCut(), DR + .07, SR + .06), tCladCut: holed(LAYER.steelCut(), DR + .29, SR + .26),
  dSteel: holed(LAYER.steel(), 0, 0, R), dFoam: holed(LAYER.foam(), 0, 0, S1), dClad: holed(LAYER.clad(), 0, 0, F1),
  dSteelCut: holed(LAYER.steelCut(), 0, 0, R), dFoamCut: holed(LAYER.foamCut(), 0, 0, S1), dCladCut: holed(LAYER.steelCut(), 0, 0, F1),
  tank: std('#c3c9ce', .8, .4), cut: std('#24406e', .1, .55),
  pipe: std('#d3d8dc', .9, .24), flange: std('#aab2b9', .9, .34), bolt: std('#7d868e', .9, .4),
  hold: std('#bcc3c3', .05, .58), hull: std('#7d2723', .05, .55), hullCut: std('#24406e', .1, .6),
  deck: std('#6b382f', .02, .7), wood: std('#a9713a', 0, .72, { bumpMap: steelTex, bumpScale: .01 }),
  saddle: std('#8d99a5', .15, .5), motor: std('#2a5a94', .3, .42), relief: std('#c2452f', .2, .42),
  rubber: std('#1f2429', 0, .85), mast: std('#eef0f0', .05, .45), rail: std('#e0b02c', .05, .5), dark: std('#39424b', .5, .45), brass: std('#c79a3a', .9, .3)
};
for (const k of ['tSteel', 'tFoam', 'tClad', 'dSteel', 'dFoam', 'dClad', 'hullCut']) M[k].side = T.DoubleSide;
for (const k in M) if (!/^[td](Steel|Foam|Clad)/.test(k)) holed(M[k], 0, 0, 0);
const COVER = {};
for (const [k, l, a] of [['Steel', 'steel', [DR, SR]], ['Foam', 'foam', [DR + .07, SR + .06]], ['Clad', 'clad', [DR + .29, SR + .26]]]) {
  const inT = { steel: R, foam: S1, clad: F1 }[l];
  COVER['t' + k] = holed(LAYER[l](), a[0], a[1], 0, gone);
  COVER['d' + k] = holed(LAYER[l](), 0, 0, inT, gone);
  COVER['t' + k + 'Cut'] = holed(l === 'foam' ? LAYER.foamCut() : LAYER.steelCut(), a[0], a[1], 0, gone);
  COVER['d' + k + 'Cut'] = holed(l === 'foam' ? LAYER.foamCut() : LAYER.steelCut(), 0, 0, inT, gone);
}

/* ---------- geometry tools: everything static ends up as one mesh per material ---------- */
let bin = {};
const put = (k, g, m) => { if (m) g.applyMatrix4(m); (bin[k] = bin[k] || []).push(g); return g; };
const mat = (x, y, z, rx = 0, ry = 0, rz = 0) => new T.Matrix4().makeRotationFromEuler(new T.Euler(rx, ry, rz)).setPosition(x, y, z);
const box = (k, w, h, d, x, y, z, rx, ry, rz) => put(k, new T.BoxGeometry(w, h, d), mat(x, y, z, rx, ry, rz));
const AX = { x: [0, 0, PI / 2], y: [0, 0, 0], z: [PI / 2, 0, 0] };
const cyl = (k, r, h, x, y, z, ax = 'y', seg = 28, r2 = r) => put(k, new T.CylinderGeometry(r2, r, h, seg), mat(x, y, z, ...AX[ax]));
const extr = (k, shape, depth, m, cs = 24) => put(k, new T.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: cs }), m);

function flush(mats, parent, cast = true) {
  const out = {};
  for (const k in bin) {
    let nv = 0, ni = 0;
    for (const g of bin[k]) { nv += g.attributes.position.count; ni += g.index ? g.index.count : g.attributes.position.count; }
    const p = new Float32Array(nv * 3), n = new Float32Array(nv * 3), u = new Float32Array(nv * 2), ix = new Uint32Array(ni);
    let o = 0, q = 0;
    for (const g of bin[k]) {
      const c = g.attributes.position.count;
      p.set(g.attributes.position.array, o * 3); n.set(g.attributes.normal.array, o * 3); u.set(g.attributes.uv.array, o * 2);
      if (g.index) for (let i = 0; i < g.index.count; i++) ix[q++] = g.index.array[i] + o; else for (let i = 0; i < c; i++) ix[q++] = i + o;
      o += c;
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('normal', new T.BufferAttribute(n, 3));
    g.setAttribute('uv', new T.BufferAttribute(u, 2)); g.setIndex(new T.BufferAttribute(ix, 1));
    const m = out[k] = new T.Mesh(g, mats[k]);
    m.castShadow = cast; m.receiveShadow = true; m.matrixAutoUpdate = false;
    parent.add(m);
  }
  bin = {};
  return out;
}

/* Turns a closed profile about the x axis (tank) or a vertical axis (dome, pump).
   runs: smooth pieces of the profile, each point [along, radius, normal along, normal out].
   Angles PI..2PI are the half behind the section plane; the cut faces go to capKey. */
function revolve(key, capKey, runs, a0, a1, o = {}) {
  const seg = o.seg || 48, vert = o.axis === 'y', cx = o.x || 0, cy = o.y || 0, cz = o.z || 0;
  const place = (u, r, a) => vert ? [cx + r * Math.cos(a), cy + u, cz + r * Math.sin(a)] : [cx + u, cy + r * Math.cos(a), cz + r * Math.sin(a)];
  const dir = (nu, nr, a) => vert ? [nr * Math.cos(a), nu, nr * Math.sin(a)] : [nu, nr * Math.cos(a), nr * Math.sin(a)];
  const P = [], N = [], U = [], I = [];
  const tri = (a, b, c) => {
    const g = i => [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]], A = g(a), B = g(b), C = g(c);
    const e = B.map((v, i) => v - A[i]), f = C.map((v, i) => v - A[i]);
    const n = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]];
    if (Math.hypot(...n) < 1e-10) return;
    let d = 0; for (const i of [a, b, c]) d += n[0] * N[i * 3] + n[1] * N[i * 3 + 1] + n[2] * N[i * 3 + 2];
    d >= 0 ? I.push(a, b, c) : I.push(a, c, b);
  };
  for (const run of runs) {
    const base = P.length / 3; let len = 0;
    run.forEach((q, i) => {
      if (i) len += Math.hypot(q[0] - run[i - 1][0], q[1] - run[i - 1][1]);
      for (let j = 0; j <= seg; j++) {
        const a = a0 + (a1 - a0) * j / seg;
        P.push(...place(q[0], q[1], a)); N.push(...dir(q[2], q[3], a)); U.push(len, a * Math.max(q[1], .3));
      }
    });
    for (let i = 0; i < run.length - 1; i++) for (let j = 0; j < seg; j++) {
      const a = base + i * (seg + 1) + j, b = a + seg + 1;
      tri(a, b, a + 1); tri(a + 1, b, b + 1);
    }
  }
  const geo = (p, n, u, i) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(n, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(u, 2)); g.setIndex(i); return g; };
  put(key, geo(P.slice(), N.slice(), U.slice(), I.slice()));
  if (!capKey) return;
  const pts = [];
  for (const run of runs) for (const q of run) { const l = pts[pts.length - 1]; if (!l || Math.hypot(l.x - q[0], l.y - q[1]) > 1e-5) pts.push(new T.Vector2(q[0], q[1])); }
  if (pts[0].distanceTo(pts[pts.length - 1]) < 1e-5) pts.pop();
  const faces = T.ShapeUtils.triangulateShape(pts, []);
  for (const [a, s] of [[a0, -1], [a1, 1]]) {
    P.length = N.length = U.length = I.length = 0;
    const d = vert ? [-Math.sin(a) * s, 0, Math.cos(a) * s] : [0, -Math.sin(a) * s, Math.cos(a) * s];
    for (const q of pts) { P.push(...place(q.x, q.y, a)); N.push(...d); U.push(q.x, q.y); }
    for (const f of faces) tri(...f);
    put(capKey, geo(P.slice(), N.slice(), U.slice(), I.slice()));
  }
}
/* one shell layer of the tank; xa / xb = null means it runs to the end of that head */
function shell(r0, r1, xa, xb) {
  const n = 22, L = [], out = [], inn = [];
  if (xa === null) for (let i = 0; i <= n; i++) L.push(i / n * PI / 2);
  const end = (r, s, list, flip) => {
    const pts = L0 => { for (let i = 0; i <= n; i++) { const t = i / n * PI / 2; L0.push([s * (HL + r * Math.cos(t)), r * Math.sin(t), s * Math.cos(t) * flip, Math.sin(t) * flip]); } };
    const a = []; pts(a); return a;
  };
  const line = (r, flip) => {
    const l = xa === null ? end(r, -1, 0, flip) : [[xa, r, 0, flip]];
    const e = xb === null ? end(r, 1, 0, flip).reverse() : [[xb, r, 0, flip]];
    return l.concat(e);
  };
  const runs = [line(r1, 1)];
  if (xb !== null) runs.push([[xb, r1, 1, 0], [xb, r0, 1, 0]]);
  runs.push(line(r0, -1).reverse());
  if (xa !== null) runs.push([[xa, r0, -1, 0], [xa, r1, -1, 0]]);
  return runs;
}
const ring = (u0, u1, r0, r1) => [[[u0, r1, 0, 1], [u1, r1, 0, 1]], [[u1, r1, 1, 0], [u1, r0, 1, 0]], [[u1, r0, 0, -1], [u0, r0, 0, -1]], [[u0, r0, -1, 0], [u0, r1, -1, 0]]];
const cup = (top, bot, r0, r1, t) => [[[top, r1, 0, 1], [bot - t, r1, 0, 1]], [[bot - t, r1, -1, 0], [bot - t, 0, -1, 0]], [[bot, 0, 1, 0], [bot, r0, 1, 0]], [[bot, r0, 0, -1], [top, r0, 0, -1]], [[top, r0, 1, 0], [top, r1, 1, 0]]];

/* pipe along a polyline with rounded bends; returns the geometry so flow can reuse the path */
function pipePts(pts, bend) {
  const o = [pts[0].clone()];
  for (let i = 1; i < pts.length - 1; i++) {
    const a = pts[i - 1], b = pts[i], c = pts[i + 1];
    const d1 = a.clone().sub(b), d2 = c.clone().sub(b), f = Math.min(bend, d1.length() * .49, d2.length() * .49);
    const p = b.clone().addScaledVector(d1.normalize(), f), q = b.clone().addScaledVector(d2.normalize(), f);
    for (let j = 0; j <= 8; j++) { const t = j / 8, s = 1 - t; o.push(p.clone().multiplyScalar(s * s).addScaledVector(b, 2 * s * t).addScaledVector(q, t * t)); }
  }
  o.push(pts[pts.length - 1].clone());
  return o;
}
function tube(pts, r, bend = r * 2.6, seg = 18) {
  const p = pipePts(pts, bend), P = [], N = [], U = [], I = []; let len = 0, n = null;
  p.forEach((c, i) => {
    const t = p[Math.min(i + 1, p.length - 1)].clone().sub(p[Math.max(i - 1, 0)]).normalize();
    if (!n) n = Math.abs(t.y) < .9 ? V(0, 1, 0) : V(1, 0, 0);
    n = n.clone().addScaledVector(t, -n.dot(t)).normalize();
    const b = t.clone().cross(n);
    if (i) len += c.distanceTo(p[i - 1]);
    for (let j = 0; j <= seg; j++) {
      const a = j / seg * 2 * PI, d = n.clone().multiplyScalar(Math.cos(a)).addScaledVector(b, Math.sin(a));
      P.push(c.x + d.x * r, c.y + d.y * r, c.z + d.z * r); N.push(d.x, d.y, d.z); U.push(len, j / seg);
      if (i && j) { const k = i * (seg + 1) + j; I.push(k - seg - 2, k, k - 1, k - seg - 2, k - seg - 1, k); }
    }
  });
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(N, 3));
  g.setAttribute('uv', new T.Float32BufferAttribute(U, 2)); g.setIndex(I);
  return g;
}
const pipe = (k, pts, r, bend) => put(k, tube(pts, r, bend));
function flange(x, y, z, r, ax) {
  const o = { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] }[ax], e = .035;
  for (const s of [-1, 1]) cyl('flange', r * 1.75, .055, x + o[0] * e * s, y + o[1] * e * s, z + o[2] * e * s, ax, 28);
  const n = 8, br = r * 1.42;
  for (let i = 0; i < n; i++) {
    const a = (i + .5) / n * 2 * PI, c = Math.cos(a) * br, s = Math.sin(a) * br;
    const q = ax === 'x' ? [x, y + c, z + s] : ax === 'y' ? [x + c, y, z + s] : [x + c, y + s, z];
    cyl('bolt', r * .15, .2, ...q, ax, 6);
  }
}
/* gate valve on a pipe that runs along x */
function valve(x, y, z, r) {
  put('motor', new T.SphereGeometry(r * 1.6, 24, 16), mat(x, y, z));
  flange(x - r * 2, y, z, r, 'x'); flange(x + r * 2, y, z, r, 'x');
  cyl('motor', r * 1.05, r * 3.2, x, y + r * 1.8, z, 'x', 24);
  cyl('motor', r * .8, r * 2.4, x, y + r * 2, z); cyl('flange', r * 1.2, r * .3, x, y + r * 2.4, z);
  cyl('bolt', r * .2, r * 4, x, y + r * 4, z, 'y', 10);
  put('relief', new T.TorusGeometry(r * 1.5, r * .16, 10, 36), mat(x, y + r * 5.2, z, PI / 2));
  for (let i = 0; i < 3; i++) box('relief', r * 3, r * .16, r * .16, x, y + r * 5.2, z, 0, i * PI / 3, 0);
}

/* ---------- tank: the half behind the section, and the left end still wearing its layers ---------- */
const B0 = PI, B1 = 2 * PI;
revolve('tSteel', 'tSteelCut', shell(R, S1, null, null), B0, B1);
revolve('tFoam', 'tFoamCut', shell(S1, F1, null, null), B0, B1);
revolve('tClad', 'tCladCut', shell(F1, C1, null, null), B0, B1);
revolve('tSteel', null, shell(R, S1, null, CUT.steel), 0, PI);
revolve('tFoam', null, shell(S1, F1, null, CUT.foam), 0, PI);
revolve('tClad', null, shell(F1, C1, null, CUT.clad), 0, PI);
// the peeled edge of the steel reads as a cut face
revolve('cut', null, [[[CUT.steel + .004, S1, 1, 0], [CUT.steel + .004, R, 1, 0]]], 0, PI);
revolve('cut', null, [[[CUT.clad + .004, C1, 1, 0], [CUT.clad + .004, F1, 1, 0]]], 0, PI);
// cladding straps
for (let x = -4.4; x <= CUT.clad; x += .8) revolve('flange', null, ring(x - .035, x + .035, C1, C1 + .014), 0, PI);
// weld seams inside and on the bared steel
for (const x of [-2.9, -1.45, .8, 4.4, -4.4]) revolve('flange', null, ring(x - .02, x + .02, R - .008, R + .01), B0, B1);
revolve('flange', null, ring(-1.6, -1.56, S1, S1 + .012), 0, PI);

/* dome and sump, built from the same three layers */
function domeSump(a0, a1) {
  const o = { axis: 'y', x: DX, seg: 40 };
  revolve('dSteel', 'dSteelCut', ring(2, LID - .12, DR, DR + .07), a0, a1, o);
  revolve('dFoam', 'dFoamCut', ring(2.2, LID - .3, DR + .07, DR + .29), a0, a1, o);
  revolve('dClad', 'dCladCut', ring(2.2, LID - .27, DR + .29, DR + .32), a0, a1, o);
  revolve('dSteel', 'dSteelCut', cup(-2.3, SY, SR, SR + .06, .06), a0, a1, o);
  revolve('dFoam', 'dFoamCut', cup(-2.4, SY - .06, SR + .06, SR + .24, .18), a0, a1, o);
  revolve('dClad', 'dCladCut', cup(-2.5, SY - .24, SR + .24, SR + .27, .03), a0, a1, o);
}
domeSump(B0, B1);
revolve('flange', 'cut', ring(LID - .2, LID - .1, DR + .07, DR + .36), B0, B1, { axis: 'y', x: DX });
revolve('tank', 'cut', [[[LID - .1, 0, -1, 0], [LID - .1, DR + .36, -1, 0]], [[LID - .1, DR + .36, 0, 1], [LID, DR + .36, 0, 1]], [[LID, DR + .36, 1, 0], [LID, 0, 1, 0]]], B0, B1, { axis: 'y', x: DX });
for (let i = 0; i <= 18; i++) { const a = PI + (i + .5) / 19 * PI; cyl('bolt', .045, .3, DX + 1.5 * Math.cos(a), LID - .08, 1.5 * Math.sin(a), 'y', 6); }

/* stiffening rings over the saddles, and the swash bulkhead */
for (const [x, a0] of [[-3.9, 0], [3.9, B0]]) {
  revolve('tank', a0 ? 'cut' : null, ring(x - .035, x + .035, 2.3, R), a0, B1, { seg: 72 });
  revolve('tank', a0 ? 'cut' : null, ring(x - .16, x + .16, 2.26, 2.3), a0, B1, { seg: 72 });
}
{
  const s = new T.Shape(); s.absarc(0, 0, R - .01, -PI / 2, PI / 2, false); s.closePath();
  for (const [r, n] of [[.55, 2], [1.15, 4], [1.75, 6], [2.25, 8]]) for (let i = 0; i < n; i++) {
    const a = -PI / 2 + (i + .5) / n * PI, h = new T.Path(); h.absarc(r * Math.cos(a), r * Math.sin(a), .16, 0, 2 * PI, true); s.holes.push(h);
  }
  extr('tank', s, .06, mat(-.1, 0, 0, 0, PI / 2, 0), 40);        // shape +x becomes -z
  box('cut', .064, 2 * R - .02, .012, -.07, 0, .002);
  for (const y of [-1.45, .02, 1.45]) box('tank', .16, .05, Math.sqrt(R * R - y * y) - .03, .03, y, -Math.sqrt(R * R - y * y) / 2);
}

/* ---------- inside the tank ---------- */
const PX = DX, PZ = -.09;
// pump column, opened towards the viewer so the shaft shows
revolve('pipe', 'cut', ring(-2.35, LID, .15, .185), B0, B1, { axis: 'y', x: PX, z: PZ, seg: 24 });
for (const y of [-1.2, .2, 1.6, 3]) {
  revolve('flange', 'cut', ring(y - .05, y + .05, .185, .3), B0, B1, { axis: 'y', x: PX, z: PZ, seg: 24 });
  revolve('brass', 'cut', ring(y - .04, y + .04, .045, .075), B0, B1, { axis: 'y', x: PX, z: PZ, seg: 16 });
}
// pump bowls and suction bell
revolve('motor', 'cut', [[[-2.3, .185, 0, 1], [-2.42, .33, .3, .95], [-2.66, .33, -.3, .95], [-2.72, .24, 0, 1], [-2.78, .33, .3, .95], [-2.9, .36, -.7, .7]], [[-2.9, .36, -1, 0], [-2.9, .3, -1, 0]], [[-2.9, .3, 0, -1], [-2.76, .28, 0, -1], [-2.72, .19, 0, -1], [-2.66, .28, 0, -1], [-2.42, .28, 0, -1], [-2.3, .15, 0, -1]], [[-2.3, .15, 1, 0], [-2.3, .185, 1, 0]]], B0, B1, { axis: 'y', x: PX, z: PZ, seg: 32 });
// filling pipe, level gauge pipe, sensors
const FILL = [V(2.98, 3.95, -2.1), V(2.98, 5.05, -2.1), V(2.98, 5.05, -.78), V(2.98, -2.1, -.78)];
pipe('pipe', FILL, .11); cyl('pipe', .16, .16, 2.98, -2.1, -.78, 'y', 24, .11);
const GX = 1.9, GZ = -.3;
cyl('pipe', .06, LID + 2.3, GX, (LID - 2.3) / 2, GZ, 'y', 16);
for (let y = -2.1; y < 4.2; y += .42) cyl('dark', .022, .13, GX, y, GZ, 'z', 10);
flange(GX, LID + .09, GZ, .09, 'y'); cyl('pipe', .07, .24, GX, LID + .26, GZ, 'y', 24); cyl('flange', .1, .05, GX, LID + .38, GZ, 'y', 6);
cyl('motor', .15, .3, GX, LID + .55, GZ, 'y', 32); cyl('motor', .17, .05, GX, LID + .72, GZ, 'y', 32); cyl('motor', .14, .05, GX, LID + .765, GZ, 'y', 32, .09);
cyl('motor', .11, .12, GX, LID + .55, GZ + .17, 'z', 28); cyl('flange', .115, .025, GX, LID + .55, GZ + .235, 'z', 28); cyl('dark', .085, .03, GX, LID + .55, GZ + .24, 'z', 28);
cyl('brass', .035, .12, GX - .2, LID + .5, GZ, 'x', 6); pipe('rubber', [V(GX - .25, LID + .5, GZ), V(GX - .42, LID + .5, GZ), V(GX - .42, LID + .03, GZ - .1)], .02, .12);
pipe('pipe', [V(3.55, LID, -.25), V(3.55, 2, -.25), V(3.62, -1.8, -.25)], .028, .2);
for (const y of [2.15, .1, -1.75]) cyl('relief', .06, .16, 3.6, y, -.25, 'y', 14);
// tank ladder
for (const s of [-.17, .17]) box('tank', .05, 6.7, .03, 2.3 + s, 1.05, -1.02);
for (let y = -2.2; y < 4.35; y += .28) cyl('tank', .016, .34, 2.3, y, -1.02, 'x', 8);
// spray line
const SPY = 2.12, SPZ = -.42, SPX = 1.45;
const SPRAY = [V(.6, 3.95, -3.35), V(.6, 5.08, -3.35), V(.6, 5.08, -.3), V(SPX, 5.08, -.3), V(SPX, SPY, -.3 - .12)];
pipe('pipe', SPRAY, .06, .16);
cyl('pipe', .055, 9.4, .6, SPY, SPZ, 'x', 16);
const NOZ = []; for (let x = -3.8; x < 5.3; x += .7) { NOZ.push(x); cyl('brass', .03, .1, x, SPY - .08, SPZ, 'y', 12, .02); cyl('brass', .05, .04, x, SPY - .14, SPZ, 'y', 12, .03); }
for (const x of [-2.4, .3, 3, 4.6]) box('tank', .04, R - SPY - .1, .04, x, (R + SPY) / 2 - .06, SPZ);

/* ---------- on the dome and on deck ---------- */
// discharge head and electric motor
cyl('flange', .36, .07, PX, LID + .035, PZ, 'y', 32); cyl('pipe', .25, .42, PX, LID + .25, PZ, 'y', 32);
cyl('flange', .33, .07, PX, LID + .49, PZ, 'y', 32); cyl('dark', .16, .22, PX, LID + .62, PZ, 'y', 20);
cyl('flange', .36, .07, PX, LID + .76, PZ, 'y', 32); cyl('motor', .29, .86, PX, LID + 1.22, PZ, 'y', 32);
for (let i = 0; i < 26; i++) { const a = i / 26 * 2 * PI; box('motor', .07, .74, .016, PX + .32 * Math.cos(a), LID + 1.2, PZ + .32 * Math.sin(a), 0, -a, 0); }
cyl('motor', .36, .16, PX, LID + 1.7, PZ, 'y', 32, .3); box('dark', .2, .24, .16, PX + .38, LID + 1.25, PZ);
const DIS = [V(PX, LID + .25, PZ - .15), V(PX, LID + .25, -2.1), V(PX, 3.95, -2.1)];
pipe('pipe', DIS, .14); flange(PX, LID + .25, -.75, .14, 'z'); flange(PX, 4.5, -2.1, .14, 'y'); flange(2.98, 4.5, -2.1, .11, 'y');
flange(2.98, LID + .06, -.78, .11, 'y'); flange(SPX, LID + .06, -.32, .06, 'y');
// vapour connection
const VAPD = [V(3.32, LID - .3, -.42), V(3.32, LID + .62, -.42), V(3.32, LID + .62, -2.75), V(3.32, 3.95, -2.75)];
pipe('pipe', VAPD, .13); flange(3.32, LID + .07, -.42, .13, 'y'); flange(3.32, 4.6, -2.75, .13, 'y');
// deck lines
const LINES = { liq: [-2.1, .15], vap: [-2.75, .15], cond: [-3.35, .08] };
for (const [z, r] of Object.values(LINES)) {
  cyl('pipe', r, 2 * HE, 0, 3.95, z, 'x', 24);
  for (const x of [-6.6, -1.6, 7.2]) flange(x, 3.95, z, r, 'x');
}
valve(5.3, 3.95, -2.1, .15); valve(6.1, 3.95, -2.75, .15); valve(4.7, 3.95, -3.35, .08);
for (let x = -7.6; x <= 7.8; x += 2.2) { box('saddle', .1, .3, 1.75, x, 3.65, -2.72); box('saddle', .3, .03, 1.85, x, 3.555, -2.72); }
// relief valves and vent mast
const PRV = [[1.5, -.78], [2.0, -1.02]], HY = 5.75, MX = -1.4, MZ = -3.95, MTOP = 8;
for (const [x, z] of PRV) {
  cyl('pipe', .09, .4, x, LID + .2, z); flange(x, LID + .4, z, .09, 'y');
  cyl('relief', .13, .3, x, LID + .6, z, 'y', 24, .17); cyl('relief', .17, .22, x, LID + .86, z, 'y', 24);
  cyl('flange', .21, .06, x, LID + 1, z); cyl('relief', .12, .46, x, LID + 1.26, z, 'y', 24, .1); cyl('relief', .06, .12, x, LID + 1.54, z, 'y', 16);
  pipe('pipe', [V(x, LID + .86, z - .1), V(x, LID + .86, -1.6)], .09); flange(x, LID + .86, z - .28, .09, 'z');
}
const VENT = [V(2.12, LID + .86, -1.6), V(MX, LID + .86, -1.6), V(MX, LID + .86, MZ + .1)];
pipe('pipe', VENT, .13, .3); flange(MX, LID + .86, MZ + .42, .13, 'z');
cyl('mast', .2, MTOP - DECK - .4, MX, (MTOP + DECK) / 2 - .2, MZ, 'y', 28, .16); cyl('flange', .36, .06, MX, DECK + .05, MZ);
cyl('mast', .2, .3, MX, MTOP - .1, MZ, 'y', 28, .3); cyl('dark', .24, .02, MX, MTOP + .05, MZ);
for (const a of [.4, 2.5, 4.6]) { const e = V(MX + 1.1 * Math.cos(a), DECK, MZ + .9 * Math.sin(a)); pipe('mast', [e, V(MX, 6.4, MZ)], .025); }

/* ---------- hull around the hold ---------- */
function plateNotched(k, y, t) {                       // deck with a half-round opening for the dome
  const s = new T.Shape(); s.moveTo(-HE, 0); s.lineTo(DX - 1.85, 0); s.absarc(DX, 0, 1.85, PI, 0, true); s.lineTo(HE, 0); s.lineTo(HE, -SIDE); s.lineTo(-HE, -SIDE); s.closePath();
  extr(k, s, t, mat(0, y, 0, -PI / 2, 0, 0), 48);
}
plateNotched('deck', DECK - .07, .07);
box('hullCut', DX - 1.85 + HE, .075, .012, (DX - 1.85 - HE) / 2, DECK - .035, .004); box('hullCut', HE - DX - 1.85, .075, .012, (HE + DX + 1.85) / 2, DECK - .035, .004);
revolve('deck', 'hullCut', ring(DECK - .3, DECK + .24, 1.78, 1.85), B0, B1, { axis: 'y', x: DX, seg: 48 });
// flexible seal between deck and dome
for (const [c, w] of [[1.755, .062], [1.655, .062]]) {
  const o = [], q = []; for (let i = 0; i <= 14; i++) { const t = i / 14 * PI, e = Math.cos(t), f = Math.sin(t); o.push([DECK + .16 + (w + .02) * 1.7 * f, c + (w + .02) * e, f, e]); q.unshift([DECK + .16 + w * 1.3 * f, c + w * .75 * e, -f, -e]); }
  revolve('rubber', 'rubber', [o, [[...o[14].slice(0, 2), -1, 0], [...q[0].slice(0, 2), -1, 0]], q, [[...q[14].slice(0, 2), -1, 0], [...o[0].slice(0, 2), -1, 0]]], B0, B1, { axis: 'y', x: DX, seg: 56 });
}
revolve('flange', 'cut', ring(DECK + .1, DECK + .16, 1.55, 1.85), B0, B1, { axis: 'y', x: DX, seg: 56 });
box('hold', 2 * HE, .08, 7.5, 0, TT - .04, -.25);
box('hull', 2 * HE, .09, 8.4, 0, KEEL, -.7);
box('hold', 2 * HE, DECK + 2.6, .07, 0, (DECK - 2.6) / 2, -4); box('hull', 2 * HE, DECK - KEEL, .09, 0, (DECK + KEEL) / 2, SIDE);
box('hold', 2 * HE, .07, 1.77, 0, -3.25, -3.4, .8255);
for (const z of [-2.4, 0]) box('hold', 2 * HE, TT - KEEL - .1, .05, 0, (TT + KEEL) / 2, z);
for (let i = 0; i <= 10; i++) {
  const x = -HE + .03 + i * (2 * HE - .06) / 10, s = new T.Shape();
  s.moveTo(-3.5, KEEL + .04); s.lineTo(4.88, KEEL + .04); s.lineTo(4.88, -2.6); s.lineTo(4, -2.6); s.lineTo(2.8, TT - .06); s.lineTo(-3.5, TT - .06); s.closePath();
  for (const z of [-2.6, -1.2, .8, 1.7, 3.1]) { const h = new T.Path(); h.absellipse(z, (TT + KEEL) / 2, .3, .24, 0, 2 * PI, true); s.holes.push(h); }
  extr('hold', s, .05, mat(x - .025, 0, 0, 0, PI / 2, 0), 16);
  box('hullCut', .052, TT - KEEL - .1, .012, x, (TT + KEEL) / 2, 3.502);
  box('hold', .05, DECK + 2.5, .3, x, (DECK - 2.6) / 2, -3.84); box('hold', .2, DECK + 2.5, .04, x, (DECK - 2.6) / 2, -3.68);
  const inHole = Math.abs(x - DX) < 1.9;
  const zf = inHole ? -Math.sqrt(1.9 * 1.9 - (x - DX) ** 2) : -.02;
  box('hold', .05, .26, zf + 4, x, DECK - .2, (zf - 4) / 2);
  if (!inHole) box('hullCut', .052, .26, .012, x, DECK - .2, -.014);
}
for (let y = -1.9; y < 3.2; y += .62) box('hold', 2 * HE, .035, .13, 0, y, -3.93);
box('hullCut', 2 * HE, .084, .012, 0, TT - .04, 3.502); box('hullCut', 2 * HE, .094, .012, 0, KEEL, 3.502);
// rail
for (let x = -HE + .1; x <= HE; x += 1.16) cyl('rail', .025, 1.05, x, DECK + .52, -4.78, 'y', 8);
for (const y of [.36, .7, 1.05]) cyl('rail', .022, 2 * HE, 0, DECK + y, -4.78, 'x', 8);

/* ---------- saddles with a laminated wood bearing ---------- */
function saddle(x, whole) {
  const a0 = whole ? 2 * PI / 3 : PI, a1 = 4 * PI / 3, cap = whole ? 'saddle' : 'hullCut';
  revolve('wood', 'wood', ring(x - .34, x + .34, C1 + .004, C1 + .13), a0, a1);
  revolve('saddle', cap, ring(x - .46, x + .46, C1 + .13, C1 + .19), a0, a1);
  const r = C1 + .19, zt = r * Math.sin(PI / 3), yt = -r / 2, s = new T.Shape();
  if (whole) { s.moveTo(-zt, yt); s.lineTo(-zt - .1, TT); s.lineTo(zt + .1, TT); s.lineTo(zt, yt); s.absarc(0, 0, r, -PI / 6, -5 * PI / 6, true); }
  else { s.moveTo(0, -r); s.lineTo(0, TT); s.lineTo(zt + .1, TT); s.lineTo(zt, yt); s.absarc(0, 0, r, -PI / 6, -PI / 2, true); }
  s.closePath();
  for (const o of [-.3, .24]) extr('saddle', s, .06, mat(x + o, 0, 0, 0, PI / 2, 0), 40);
  for (const z of whole ? [-2.75, -1.9, -1, 0, 1, 1.9, 2.75] : [-2.75, -1.9, -1, -.03]) {
    const top = -Math.sqrt(Math.max(r * r - z * z, (r / 2) ** 2)), h = top - TT;
    box('saddle', .84, h, .05, x, TT + h / 2, z);
  }
  box('saddle', 1.05, .05, whole ? 5.9 : 2.95, x, TT + .025, whole ? 0 : -1.475);
}
saddle(-3.9, true); saddle(3.9, false);

const staticRoot = new T.Group(); scene.add(staticRoot);
const statics = flush(M, staticRoot);
statics.rail.castShadow = false;

/* ---------- the front that closes the tank ---------- */
const cover = new T.Group(); scene.add(cover);
revolve('tSteel', 'tSteelCut', shell(R, S1, CUT.steel, null), 0, PI);
revolve('tFoam', 'tFoamCut', shell(S1, F1, CUT.foam, null), 0, PI);
revolve('tClad', 'tCladCut', shell(F1, C1, CUT.clad, null), 0, PI);
for (let x = CUT.clad + .7; x <= 4.5; x += .8) revolve('tClad', null, ring(x - .035, x + .035, C1, C1 + .014), 0, PI);
domeSump(0, PI);
revolve('dSteel', 'dSteelCut', ring(LID - .2, LID - .1, DR + .07, DR + .36), 0, PI, { axis: 'y', x: DX });
revolve('dSteel', 'dSteelCut', [[[LID - .1, 0, -1, 0], [LID - .1, DR + .36, -1, 0]], [[LID - .1, DR + .36, 0, 1], [LID, DR + .36, 0, 1]], [[LID, DR + .36, 1, 0], [LID, 0, 1, 0]]], 0, PI, { axis: 'y', x: DX });
for (let i = 0; i < 19; i++) { const a = (i + .5) / 19 * PI; cyl('dSteel', .045, .3, DX + 1.5 * Math.cos(a), LID - .08, 1.5 * Math.sin(a), 'y', 6); }
const coverMeshes = Object.values(flush(COVER, cover));

/* ---------- moving parts ---------- */
const shaft = new T.Group(); shaft.position.set(PX, 0, PZ); scene.add(shaft);
cyl('pipe', .04, LID + 3.3, 0, (LID - 2.4) / 2, 0, 'y', 14); box('dark', .012, 6.8, .02, .036, 1.2, 0);
for (const y of [-2.54, -2.82]) {
  cyl('brass', .25, .025, 0, y + .06, 0, 'y', 28);
  cyl('brass', .085, .15, 0, y, 0, 'y', 20, .06);
  for (let i = 0; i < 7; i++) {
    const h = new T.Shape(), p = (r, w) => { const a = i / 7 * 2 * PI + (r - .06) * 5 + w; return [r * Math.cos(a), r * Math.sin(a)]; };
    for (let j = 0; j <= 8; j++) h[j ? 'lineTo' : 'moveTo'](...p(.06 + .18 * j / 8, 0)); for (let j = 8; j >= 0; j--) h.lineTo(...p(.06 + .18 * j / 8, .14)); h.closePath();
    extr('brass', h, .11, mat(0, y - .055, 0, -PI / 2, 0, 0), 4);
  }
}
flush(M, shaft, false);
shaft.children.forEach(m => { m.matrixAutoUpdate = true; });

/* ---------- liquid ---------- */
const U = { t: { value: 0 }, h: { value: 1.4 }, cam: { value: V(0, 0, 0) } };
const glsl = (vs, fs, o) => new T.ShaderMaterial(Object.assign({ vertexShader: vs, fragmentShader: fs + '', transparent: true, depthWrite: false, side: T.DoubleSide }, o));
const face = new T.Group(); scene.add(face);
{
  const s = new T.Shape(); s.moveTo(CUT.steel, -R); s.lineTo(HL, -R); s.absarc(HL, 0, R, -PI / 2, PI / 2, false); s.lineTo(CUT.steel, R); s.closePath();
  const w = new T.Shape(); w.absarc(0, 0, R, PI / 2, 3 * PI / 2, false); w.closePath();
  const b = new T.Shape(); b.moveTo(DX - SR, -R); b.lineTo(DX - SR, SY); b.lineTo(DX + SR, SY); b.lineTo(DX + SR, -R); b.closePath();
  const m = glsl('varying vec3 p; uniform float h,t; void main(){ p=(modelMatrix*vec4(position,1.)).xyz; gl_Position=projectionMatrix*viewMatrix*vec4(p,1.); }',
    `varying vec3 p; uniform float h,t;
     void main(){ float w=h+.012*sin(p.x*3.+t*1.7)+.008*sin(p.x*7.-t*2.3); if(p.y>w) discard;
       float d=w-p.y, line=smoothstep(.05,.0,d);
       vec3 c=mix(vec3(.36,.70,.90),vec3(.05,.25,.50),clamp(d/4.6,0.,1.));
       gl_FragColor=vec4(mix(c,vec3(.93,.98,1.),line*.8), mix(.40,.62,clamp(d/4.6,0.,1.))+line*.3); }`, { uniforms: U });
  const f1 = new T.Mesh(new T.ShapeGeometry(s, 48), m); f1.position.z = .012;
  const f2 = new T.Mesh(new T.ShapeGeometry(w, 48), m); f2.position.x = CUT.steel;
  const f3 = new T.Mesh(new T.ShapeGeometry(b), m); f3.position.z = .012;
  f2.rotation.y = PI / 2;                               // shape -x becomes +z
  f1.renderOrder = f2.renderOrder = f3.renderOrder = 6; face.add(f1, f2, f3);
}
const NX = 110, surfG = new T.BufferGeometry(), surfP = new Float32Array((NX + 1) * 4 * 3);
{
  const ix = [];
  for (let k = 0; k < 2; k++) for (let i = 0; i < NX; i++) { const a = k * (NX + 1) * 2 + i * 2; ix.push(a, a + 1, a + 2, a + 2, a + 1, a + 3); }
  surfG.setAttribute('position', new T.BufferAttribute(surfP, 3)); surfG.setIndex(ix);
}
const surf = new T.Mesh(surfG, glsl(
  'varying vec3 p; void main(){ p=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
  `varying vec3 p; uniform float t; uniform vec3 cam;
   void main(){ vec2 q=p.xz;
     vec2 g=vec2(cos(q.x*3.1+t*1.6+q.y*1.3)*.05+cos(q.x*7.3-t*2.1)*.03+cos(q.x*5.+q.y*9.+t*1.9)*.03, cos(q.y*4.2+t*1.4+q.x)*.05+cos(q.y*8.7-t*2.4+q.x*2.)*.03);
     vec3 n=normalize(vec3(-g.x,1.,-g.y)), v=normalize(cam-p); float f=pow(1.-abs(dot(n,v)),3.);
     vec3 l=normalize(vec3(-7.,13.,-9.)), r=reflect(-v,n);
     float s=pow(max(dot(r,l),0.),60.)+.35*pow(max(dot(r,normalize(vec3(.3,1.,-.5))),0.),10.);
     vec3 c=mix(vec3(.25,.60,.84),vec3(.86,.95,1.),f*.8+.1)+s*.6;
     gl_FragColor=vec4(c,.60+f*.3); }`, { uniforms: U }));
surf.renderOrder = 5; surf.frustumCulled = false; scene.add(surf);
let lastH = 9;
function setLevel(h) {
  U.h.value = h;
  if (Math.abs(h - lastH) < 1e-4) return; lastH = h;
  const c = Math.sqrt(Math.max(0, R * R - h * h)), X = HL + c;
  let o = 0;
  const row = (x, zf) => { const e = Math.max(0, Math.abs(x) - HL), w = Math.sqrt(Math.max(0, c * c - e * e)); surfP[o++] = x; surfP[o++] = h; surfP[o++] = -w; surfP[o++] = x; surfP[o++] = h; surfP[o++] = zf ? w : 0; };
  for (let i = 0; i <= NX; i++) row(-X + (CUT.steel + X) * (1 - Math.cos(i / NX * PI / 2)), true);
  for (let i = 0; i <= NX; i++) row(CUT.steel + (X - CUT.steel) * Math.sin(i / NX * PI / 2), false);
  surfG.attributes.position.needsUpdate = true;
}

/* ---------- flow: bright pulses running along a pipe ---------- */
const FL = [];
function flow(pts, r, colour, modes, bend) {
  const u = { t: U.t, on: { value: 0 }, dir: { value: 1 }, c: { value: new T.Color(colour) } };
  const m = new T.Mesh(tube(pts, r, bend), glsl(
    'varying float s; varying vec3 n; void main(){ s=uv.x; n=normalMatrix*normal; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    `varying float s; varying vec3 n; uniform float t,on,dir; uniform vec3 c;
     void main(){ float k=fract(s*1.1-dir*t*1.5); if(dir<0.) k=1.-k; float a=smoothstep(.15,.85,k)*smoothstep(1.,.93,k);
       float e=.65+.35*normalize(n).z; gl_FragColor=vec4(mix(c,vec3(1.),a*.25)*e, on*(.30+.65*a)); }`, { uniforms: u, side: T.FrontSide }));
  m.visible = false; m.renderOrder = 4; scene.add(m); FL.push({ m, u, modes });
}
const LIQ = '#1f7fd0', VAP = '#e39a18';
const at = (n, a, b) => [V(a, 3.95, LINES[n][0]), V(b, 3.95, LINES[n][0])];
flow([V(PX, -2.3, PZ), V(PX, LID, PZ)], .1, LIQ, { out: 1 });
flow(DIS, .152, LIQ, { out: 1 }, .14 * 2.6); flow(at('liq', PX, HE), .162, LIQ, { out: 1 });
flow(VAPD, .142, VAP, { out: -1, cool: 1 }, .13 * 2.6); flow(at('vap', 3.32, HE), .162, VAP, { out: -1, cool: 1 });
flow(at('cond', HE, .6), .092, LIQ, { cool: 1 }); flow(SPRAY, .072, LIQ, { cool: 1 }, .16);
flow([V(SPX, SPY, SPZ), V(5.3, SPY, SPZ)], .066, LIQ, { cool: 1 }); flow([V(SPX, SPY, SPZ), V(-4.1, SPY, SPZ)], .066, LIQ, { cool: 1 });
for (const [x, z] of PRV) flow([V(x, LID + .02, z), V(x, LID + .86, z), V(x, LID + .86, -1.6)], .102, VAP, { relief: 1 }, .1);
flow(VENT, .142, VAP, { relief: 1 }, .3); flow([V(MX, LID + .86, MZ), V(MX, MTOP - .25, MZ)], .205, VAP, { relief: 1 });

/* ---------- droplets and vented vapour, moved on the graphics chip ---------- */
function particles(n, fill, vs, fs) {
  const g = new T.BufferGeometry(), a = new Float32Array(n * 3), b = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const [p, q] = fill(i); a.set(p, i * 3); b.set(q, i * 3); }
  g.setAttribute('position', new T.BufferAttribute(a, 3)); g.setAttribute('q', new T.BufferAttribute(b, 3));
  const u = { t: U.t, h: U.h, on: { value: 0 }, px: { value: 1000 } };
  const m = new T.Points(g, glsl(vs, fs, { uniforms: u })); m.frustumCulled = false; m.visible = false; m.renderOrder = 7; scene.add(m);
  return { m, u };
}
const spray = particles(2800, i => [[NOZ[i % NOZ.length], SPY - .16, SPZ], [rnd(), rnd() * 2 * PI, Math.sqrt(rnd())]],
  `attribute vec3 q; uniform float t,h,px; varying float a; void main(){ float k=fract(q.x+t*.55), s=k*1.8; vec3 p=position;
     p.x+=cos(q.y)*q.z*s*.85; p.z+=sin(q.y)*q.z*s*.85-.25*s; p.y-=.5*s+1.05*s*s; float r=length(p.yz);
     a=(p.y<h||r>2.58)?0.:(1.-k*.55); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); gl_PointSize=px*.034/gl_Position.w; }`,
  'varying float a; uniform float on; void main(){ float d=length(gl_PointCoord-.5); if(d>.5||a<=0.) discard; gl_FragColor=vec4(mix(vec3(.12,.45,.75),vec3(.8,.94,1.),smoothstep(.5,.1,d)*.7),a*on); }');
const plume = particles(420, () => [[MX, MTOP + .05, MZ], [rnd(), rnd() * 2 * PI, Math.sqrt(rnd())]],
  `attribute vec3 q; uniform float t,h,px; varying float a; void main(){ float k=fract(q.x+t*.32); vec3 p=position; float w=.12+k*.75;
     p.x+=cos(q.y)*q.z*w+k*k*1.5; p.z+=sin(q.y)*q.z*w; p.y+=k*2.1; a=(1.-k)*smoothstep(0.,.06,k); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); gl_PointSize=px*(.3+k*.9)/gl_Position.w; }`,
  'varying float a; uniform float on; void main(){ float d=length(gl_PointCoord-.5); gl_FragColor=vec4(.86,.60,.16,smoothstep(.5,0.,d)*a*.26*on); }');

/* soft contact shadow under the hull section */
{
  const t = noiseTex(256, (g, n) => { const r = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2); r.addColorStop(0, 'rgba(16,32,56,.55)'); r.addColorStop(.55, 'rgba(16,32,56,.3)'); r.addColorStop(1, 'rgba(16,32,56,0)'); g.fillStyle = r; g.fillRect(0, 0, n, n); }, 1);
  const m = new T.Mesh(new T.PlaneGeometry(25, 15), new T.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, toneMapped: false }));
  m.rotation.x = -PI / 2; m.position.set(0, KEEL - .12, -.5); m.renderOrder = -1; scene.add(m);
}

/* ---------- parts and modes ---------- */
// name, words, marker position, camera [target, turn, tilt, distance], inside the tank?
const PARTS = [
  ['Tank shell', 'A pressure vessel. Because it is built to pressure vessel rules, a Type C tank needs no secondary barrier.', [-1.55, .9, 2.55], [[-.9, .3, .6], .5, 1.3, 15], 1],
  ['Insulation', 'Slows the heat coming in from outside, so less cargo boils off. Fully pressurised ships carry cargo at ambient temperature and do not need it.', [-2.3, .9, 2.8], [[-2.2, .3, 1.4], .5, 1.27, 11], 1],
  ['Saddles', 'Two saddles carry the tank on laminated wood. One is fixed. The other lets the tank slide as it shrinks and grows with temperature.', [-3.9, -2.7, 2.6], [[-3.4, -2.3, .8], .35, 1.36, 12], 0],
  ['Swash bulkhead', 'A plate with holes. Liquid can pass through, but it cannot surge from one end of the tank to the other.', [-.07, .55, 0], [[0, .1, -.6], .55, 1.32, 14], 1],
  ['Vapour space', 'The tank is never filled to the top. The limit is normally 98%, because liquid cargo expands as it warms.', [4.9, 1.8, -.3], [[3.2, 1.3, -.6], .15, 1.46, 14], 1],
  ['Deepwell pump', 'The motor stands on the dome and a long shaft turns the impellers at the bottom. The liquid is pushed up, not sucked up: suction would make it boil.', [2.4, .9, .1], [[2.2, 1.6, 0], .22, 1.4, 22], 1],
  ['Sump', 'The lowest point of the tank. The pump takes its suction here, so very little liquid is left behind.', [2.4, -2.98, .1], [[2.4, -2.5, 0], .2, 1.34, 6.5], 1],
  ['Level gauge', 'Measures the liquid level from the dome, with no need to open the tank.', [1.9, 5.35, -.04], [[2.0, 5.3, -.4], -.45, 1.3, 7], 0],
  ['Spray line', 'Sprays a little cold liquid along the top of the tank. It cools the steel slowly and evenly before loading.', [-.9, 2.12, -.36], [[0, 1.3, -.4], .3, 1.4, 12], 1],
  ['Dome', 'Pipes and instruments pass through the dome, above the open deck. A flexible seal closes the gap between dome and deck.', [3.75, 4.35, .0], [[2.4, 4.3, -.6], .25, 1.16, 9.5], 0],
  ['Relief valves', 'Two valves. They open by themselves if the tank pressure gets too high, and close again when it has dropped.', [1.5, 6.3, -.7], [[1.8, 5.3, -.9], -.35, 1.18, 7.5], 0],
  ['Vent mast', 'Takes vapour from the relief valves high above the deck, away from people and ignition sources.', [-1.4, 6.9, -3.75], [[-.3, 6, -2.6], -.1, 1.27, 15], 0]
];
const MODES = {
  rest: ['At sea', 'Cargo at rest', 'Liquid below, vapour above. Heat always leaks in, so some liquid keeps boiling and the pressure slowly rises.', 1.4],
  cool: ['Cool-down', 'Cooling the tank', 'Before loading, cold liquid is sprayed in. It boils on the warm steel and takes the heat with it. The vapour goes back to the reliquefaction plant or to shore.', -2.35],
  out: ['Discharge', 'Pumping the cargo out', 'The deepwell pump lifts the liquid to the deck line. Vapour is let in behind it, so the tank pressure does not fall too low.', 1.4],
  relief: ['Relief valve opens', 'Pressure too high', 'The relief valves lift. Vapour, not liquid, goes to the vent mast until the pressure is back below the set point.', 1.4]
};
const HOME = [[.2, 1.05, -.3], .3, 1.27, 32.5];
const $ = s => document.querySelector(s);
const S = { mode: 'rest', part: -1, closed: false, target: 1.4 };
const list = $('#parts'), dots = $('#dots'), bar = $('#bar');
const marks = PARTS.map(([name, , p, , inside], i) => {
  const li = document.createElement('li'), b = document.createElement('button'); b.innerHTML = `<b>${i + 1}</b><span>${name}</span>`; li.append(b); list.append(li);
  const d = document.createElement('button'); d.innerHTML = `<i>${i + 1}</i>`; d.setAttribute('aria-label', name); dots.append(d);
  b.onclick = d.onclick = () => pick(S.part === i ? -1 : i);
  return { b, d, p: V(...p), inside };
});
const modeBtn = {};
for (const k in MODES) { const b = modeBtn[k] = document.createElement('button'); b.textContent = MODES[k][0]; b.onclick = () => mode(k); bar.append(b); }
const closeBtn = document.createElement('button'); closeBtn.className = 'end'; closeBtn.onclick = () => close(!S.closed); bar.append(closeBtn);
const homeBtn = document.createElement('button'); homeBtn.style.color = 'var(--navy)'; homeBtn.textContent = 'Whole tank'; homeBtn.onclick = () => { pick(-1); }; bar.append(homeBtn);

function words() {
  const p = PARTS[S.part], m = MODES[S.mode];
  $('#say h2').textContent = p ? p[0] : m[1]; $('#say p').textContent = p ? p[1] : m[2];
  marks.forEach((k, i) => { k.b.classList.toggle('on', i === S.part); k.d.classList.toggle('on', i === S.part); });
  for (const k in modeBtn) { modeBtn[k].classList.toggle('on', k === S.mode); modeBtn[k].setAttribute('aria-pressed', k === S.mode); }
  closeBtn.textContent = S.closed ? 'Open the tank' : 'Close the tank';
}
function pick(i) { S.part = i; if (i >= 0 && PARTS[i][4] && S.closed) close(false); fly(i < 0 ? HOME : PARTS[i][3]); words(); wake(); }
function mode(k) {
  S.mode = k; S.t0 = U.t.value; S.target = MODES[k][3];
  if (k === 'out') S.pump = true; else S.pump = false;
  if (S.part >= 0 || k === 'relief') { S.part = -1; fly(k === 'relief' ? [[.3, 3.6, -1.4], -.12, 1.28, 31] : HOME); }
  if (S.closed && k !== 'relief') close(false);
  words(); wake();
}
function close(c) { S.closed = c; words(); wake(); }

/* ---------- camera ---------- */
const C = { t: V(...HOME[0]), a: HOME[1], b: HOME[2], d: HOME[3] }, G = { t: C.t.clone(), a: C.a, b: C.b, d: C.d };
let fit = 1, W = 0, H = 0;
function fly(v) { G.t.set(...v[0]); G.a = v[1]; G.b = v[2]; G.d = v[3]; }
function resize() {
  W = innerWidth - $('#side').offsetWidth; H = innerHeight - bar.offsetHeight;
  ren.setPixelRatio(Math.min(devicePixelRatio || 1, quality)); ren.setSize(W, H, false);
  fit = Math.max(1, 1.5 * H / W);
  canvas.style.width = W + 'px'; canvas.style.height = H + 'px'; cam.aspect = W / H; cam.updateProjectionMatrix();
  spray.u.px.value = plume.u.px.value = H * ren.getPixelRatio() / (2 * Math.tan(PI / 12));
  wake();
}
const fingers = new Map(); let pinch = 0;
canvas.addEventListener('pointerdown', e => { canvas.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.clientX, e.clientY]); pinch = 0; });
canvas.addEventListener('pointermove', e => {
  const f = fingers.get(e.pointerId); if (!f) return;
  const dx = e.clientX - f[0], dy = e.clientY - f[1]; f[0] = e.clientX; f[1] = e.clientY;
  const pan = (x, y) => { const k = G.d * fit * .54 / H; G.t.x -= x * k * Math.cos(G.a); G.t.z += x * k * Math.sin(G.a); G.t.y += y * k; G.t.clamp(V(-7, -4, -4), V(7, 7, 3)); };
  if (fingers.size === 1) { if (e.buttons & 2 || e.shiftKey) pan(dx, dy); else { G.a = Math.max(-1.25, Math.min(1.25, G.a - dx * .005)); G.b = Math.max(.35, Math.min(1.62, G.b - dy * .004)); } }
  else { const [p, q] = [...fingers.values()], l = Math.hypot(p[0] - q[0], p[1] - q[1]); if (pinch) zoom(pinch / l); pinch = l; pan(dx / 2, dy / 2); }
  wake();
});
const drop = e => { fingers.delete(e.pointerId); pinch = 0; };
canvas.addEventListener('pointerup', drop); canvas.addEventListener('pointercancel', drop);
canvas.addEventListener('contextmenu', e => e.preventDefault());
const zoom = k => { G.d = Math.max(4, Math.min(44, G.d * k)); wake(); };
canvas.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(e.deltaY * .001)); }, { passive: false });

/* ---------- draw only when something moves ---------- */
let raf = 0, last = 0, slow = 0, quality = 2, frames = 0, spin = 0;
function wake() { if (!raf) { last = 0; raf = requestAnimationFrame(frame); } }
const ease = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt));
function step(dt) {
  let move = 0; const e = (o, k, to, s) => { const n = ease(o[k], to, s, dt); if (Math.abs(n - to) > .0008) move = 1; o[k] = Math.abs(n - to) > .0008 ? n : to; };
  e(C.t, 'x', G.t.x, 6); e(C.t, 'y', G.t.y, 6); e(C.t, 'z', G.t.z, 6); e(C, 'a', G.a, 7); e(C, 'b', G.b, 7); e(C, 'd', G.d, 6);
  const live = S.mode !== 'rest'; if (live || move) U.t.value += dt;
  // level: the pump draws it down slowly, other changes settle quickly
  let h = U.h.value;
  if (S.pump && Math.abs(h - 1.4) < .02) S.draw = true;
  if (!S.pump) S.draw = false;
  if (S.draw) { h = Math.max(-2.75, h - dt * .27); if (h <= -2.75) { S.pump = S.draw = false; } }
  else if (!(S.mode === 'out' && !S.pump)) { h = ease(h, S.target, 2.6, dt); if (Math.abs(h - S.target) < .004) h = S.target; else move = 1; }
  setLevel(h);
  const pumping = S.draw ? 1 : 0;
  spin = ease(spin, pumping, 2, dt); if (spin > .002) { shaft.rotation.y -= dt * 14 * spin; move = 1; }
  for (const f of FL) {
    const dir = f.modes[S.mode] || 0, want = dir && (S.mode !== 'out' || S.draw) ? 1 : 0;
    f.u.on.value = ease(f.u.on.value, want, 4, dt); if (dir) f.u.dir.value = dir; f.m.visible = f.u.on.value > .01; if (f.m.visible) move = 1;
  }
  for (const [p, k] of [[spray, 'cool'], [plume, 'relief']]) { p.u.on.value = ease(p.u.on.value, S.mode === k ? 1 : 0, 3, dt); p.m.visible = p.u.on.value > .01; if (p.m.visible) move = 1; }
  const g0 = gone.value; gone.value = ease(g0, S.closed ? 0 : 1, 3.2, dt);
  if (Math.abs(gone.value - (S.closed ? 0 : 1)) < .004) gone.value = S.closed ? 0 : 1;
  if (gone.value !== g0) {
    move = 1; cover.position.z = gone.value * 2.6; cover.visible = gone.value < 1;
    for (const m of coverMeshes) m.castShadow = gone.value < .5; ren.shadowMap.needsUpdate = true;
  }
  return move || (S.mode === 'out' && S.pump) || S.mode === 'cool' || S.mode === 'relief';
}
const tmp = V(0, 0, 0), ray = V(0, 0, 0);
/* is a marker in plain view? steps along the line of sight through the big solid parts */
function clear(p) {
  ray.copy(cam.position).sub(p).normalize();
  for (let s = .35; s < 14; s += .06) {
    const x = p.x + ray.x * s, y = p.y + ray.y * s, z = p.z + ray.z * s, e = Math.max(0, Math.abs(x) - HL), q = Math.sqrt(y * y + z * z + e * e);
    if (q > R && q < C1 && (z < 0 || x < CUT.steel) && !(y > 2 && Math.hypot(x - DX, z) < DR)) return false;
    if (Math.abs(x) < HE && z > SIDE && z < 0 && y > DECK - .1 && y < DECK && Math.hypot(x - DX, z) > 1.8) return false;
    if (Math.abs(x) < HE && ((z < -4 && z > SIDE && y < DECK && y > KEEL) || (y < TT && y > KEEL && z < 3.5 && z > SIDE))) return false;
  }
  return true;
}
function draw() {
  const d = C.d * (C.d > 20 ? fit : 1), sb = Math.sin(C.b);
  cam.position.set(C.t.x + d * sb * Math.sin(C.a), C.t.y + d * Math.cos(C.b), C.t.z + d * sb * Math.cos(C.a));
  cam.lookAt(C.t); cam.updateMatrixWorld(); U.cam.value.copy(cam.position);
  ren.render(scene, cam); frames++;
  marks.forEach((m, i) => {
    tmp.copy(m.p).project(cam); const x = (tmp.x + 1) / 2 * W, y = (1 - tmp.y) / 2 * H;
    const show = tmp.z < 1 && x > 20 && x < W - 20 && y > 20 && y < H - 20 && !(m.inside && S.closed) && (S.part === i || clear(m.p)) && (S.part < 0 || S.part === i);
    m.d.style.visibility = show ? 'visible' : 'hidden'; if (show) m.d.style.transform = `translate(${x}px,${y}px)`;
  });
}
function frame(now) {
  raf = 0; const gap = last ? now - last : 16; last = now;
  // a slow tablet gets fewer pixels, never fewer parts
  slow = gap > 30 && gap < 400 ? slow + 1 : Math.max(0, slow - .5);
  if (slow > 24 && quality > 1) { quality = quality > 1.5 ? 1.5 : 1; slow = 0; resize(); }
  const more = step(Math.min(gap, 50) / 1000); draw();
  if (more && !document.hidden && !raf) raf = requestAnimationFrame(frame); else if (!more) last = 0;
}
document.addEventListener('visibilitychange', wake);
addEventListener('resize', resize);
cover.visible = false; ren.shadowMap.needsUpdate = true;
words(); setLevel(1.4); resize();

/* for checks: tank.pose('out', 6) settles a state without waiting for it */
window.tank = {
  pick, mode, close, state: S,
  pose(m, sec = 4, part = -1, closed = false) { mode(m); pick(part); close(closed); for (let i = 0; i < sec * 30; i++) step(1 / 30); draw(); },
  view(t, a, b, d) { fly([t, a, b, d]); for (let i = 0; i < 90; i++) step(1 / 30); draw(); },
  stats() { return { calls: ren.info.render.calls, triangles: ren.info.render.triangles, frames, quality, level: U.h.value }; },
  bench(n = 60) { const gl = ren.getContext(), px = new Uint8Array(4), t = performance.now(); for (let i = 0; i < n; i++) { step(1 / 60); draw(); } gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return (performance.now() - t) / n; }
};
})();
