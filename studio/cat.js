/* A cat that lives in the 3D studio. It walks around on its own, jumps up on things, washes, stretches and sleeps in
   different places. The page only calls StudioCat.add(...) once and tick(dt) every frame; everything else is here.
   The model, coat and room data are made by model-src/cat (see the README there). */
(function () {
  "use strict";
  if (!window.THREE) return;
  const THREE = window.THREE;

  /* ---------- the coat: change these to change the cat ---------- */
  const LOOK = {
    base: "#D08A48",       // orange
    stripes: "#8F4316",    // darker orange stripes
    cream: "#F2DDBF",      // chin, chest, belly, toes
    nose: "#D98A7C",
    eyes: "#A9A03C"
  };
  const MAP = { x0: -.5, z0: -7.2, s: .025, w: 430, h: 300 };   // the area cat-room.png covers, metres and squares

  /* ---------- the skeleton ----------
     Joints in the standing pose, in metres: x to the cat's left, y up, z forward. The same numbers were used to make
     the model (model-src/cat/rig.py). A pose is a list of numbers (KEYS); solve() turns one into bone matrices. */
  const SPINE = [[0, .224, -.122], [0, .226, -.080], [0, .225, -.040], [0, .222, 0], [0, .220, .038], [0, .222, .076], [0, .236, .122], [0, .255, .152], [0, .275, .179], [0, .293, .203]];
  const TAIL = [[0, .244, -.163], [0, .239, -.205], [0, .224, -.244], [0, .203, -.280], [0, .180, -.314], [0, .158, -.349], [0, .139, -.386], [0, .125, -.425]];
  const FL = { sh: [.031, .246, .082], pt: [.038, .176, .132], el: [.040, .131, .067], wr: [.037, .045, .091], pw: [.037, .012, .104] };   // shoulder blade, point of the shoulder, elbow, wrist, paw
  const HL = { hp: [.032, .208, -.133], kn: [.046, .134, -.078], hk: [.040, .072, -.175], bl: [.040, .012, -.147] };                        // hip, knee, hock, ball of the foot
  const EAR = [.0275, .334, .213];
  const NS = SPINE.length, HEAD = NS - 1, CHEST = 5, B_TAIL = NS, B_LEG = NS + 8, NB = B_LEG + 20;   // bones: back, neck and head, then the tail, then nine for each side, front toes last

  const KEYS = ["hx", "hy", "hz", "hp", "hw", "hr"];          // hips: place, then pitch (nose up), yaw (left), roll
  const BACK = ["h", "a", "b", "c", "s", "d", "n", "l", "m", "k"];                      // hips, four back joints, chest, three neck joints, head
  BACK.slice(1).forEach((s) => KEYS.push(s + "p", s + "w", s + "r"));
  for (let i = 0; i < 8; i++) KEYS.push("t" + i + "p", "t" + i + "w");
  ["fL", "fR", "bL", "bR"].forEach((s) => KEYS.push(s + "x", s + "y", s + "z", s + "p", s + "w", s + "o", s + "r"));   // paws: place, pitch, yaw, how far the elbow or knee points out, roll
  KEYS.push("bLm", "bRm", "fLm", "fRm", "fLs", "fRs", "eL", "eR", "ep", "lid");    // lower leg angles, hind and front, shoulder swing, ears, eyelids (1 open)
  const K = {}; KEYS.forEach((k, i) => { K[k] = i; });
  const NK = KEYS.length;
  const STAND = new Float32Array(NK);
  Object.entries({ hy: .224, hz: -.122, fLx: .037, fLy: .012, fLz: .104, fRx: -.037, fRy: .012, fRz: .104, bLx: .040, bLy: .012, bLz: -.147, bRx: -.040, bRy: .012, bRz: -.147, lid: .85 })
    .forEach(([k, v]) => { STAND[K[k]] = v; });
  const pose = (from, o) => { const p = Float32Array.from(from); for (const k in o) { if (!(k in K)) throw new Error("pose key " + k); p[K[k]] = o[k]; } return p; };

  /* small 3x3 rotation helpers; a rotation is [xx,xy,xz, yx,yy,yz, zx,zy,zz] by rows */
  const mul = (a, b, o) => { o = o || new Array(9); for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) o[r * 3 + c] = a[r * 3] * b[c] + a[r * 3 + 1] * b[3 + c] + a[r * 3 + 2] * b[6 + c]; return o; };
  const app = (m, v) => [m[0] * v[0] + m[1] * v[1] + m[2] * v[2], m[3] * v[0] + m[4] * v[1] + m[5] * v[2], m[6] * v[0] + m[7] * v[1] + m[8] * v[2]];
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], sc = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = (a) => Math.sqrt(dot(a, a)), unit = (a) => sc(a, 1 / (len(a) || 1));
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  function euler(p, w, r) {                                    // yaw, then pitch (nose up is positive), then roll
    const cp = Math.cos(-p), sp = Math.sin(-p), cw = Math.cos(w), sw = Math.sin(w), cr = Math.cos(r), sr = Math.sin(r);
    return mul([cw, 0, sw, 0, 1, 0, -sw, 0, cw], mul([1, 0, 0, 0, cp, -sp, 0, sp, cp], [cr, -sr, 0, sr, cr, 0, 0, 0, 1]));
  }
  function frameOf(d, pole) {                                  // axes: along the bone, sideways, and toward the bend
    const s = unit(cross(pole, d)), q = cross(d, s); return [d[0], s[0], q[0], d[1], s[1], q[1], d[2], s[2], q[2]];
  }
  const T3 = (m) => [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]];
  const aim = (d0, p0, d1, p1) => mul(frameOf(unit(d1), p1), T3(frameOf(unit(d0), p0)));
  /* turns a bone from its resting direction d0 to d1, keeping the hinge of the joint sideways (s0 -> s1) */
  const hinge = (d0, s0, d1, s1) => { const a = unit(d0), b = unit(d1), c = cross(a, s0), d = cross(b, s1); return mul([b[0], s1[0], d[0], b[1], s1[1], d[1], b[2], s1[2], d[2]], [a[0], a[1], a[2], s0[0], s0[1], s0[2], c[0], c[1], c[2]]); };
  const flip = (v, k) => [v[0] * k, v[1], v[2]];
  const REST = {};
  [1, -1].forEach((k) => {
    const f = {}, h = {}; for (const n in FL) f[n] = flip(FL[n], k); for (const n in HL) h[n] = flip(HL[n], k);
    const across = (a, b, c) => unit(cross(sub(c, a), sub(b, a)));   // the hinge direction of a bent limb
    REST[k] = { f, h, ear: flip(EAR, k), fs: across(f.pt, f.el, f.wr), hs: across(h.hp, h.kn, h.hk) };
  });
  const L = { up: len(sub(FL.el, FL.pt)), fo: len(sub(FL.wr, FL.el)), th: len(sub(HL.kn, HL.hp)), sh: len(sub(HL.hk, HL.kn)) };
  /* two bones reaching from a to b: gives the middle joint, bent toward pole */
  function bend(a, b, l1, l2, pole) {
    let d = sub(b, a), D = len(d); const n = unit(d), m = Math.min(D, (l1 + l2) * .998), x = Math.max(-l1, Math.min(l1, (l1 * l1 - l2 * l2 + m * m) / (2 * m || 1)));
    const h = Math.sqrt(Math.max(0, l1 * l1 - x * x)), q = unit(sub(pole, sc(n, dot(pole, n)))); bend.side = cross(n, q); return add(a, add(sc(n, x), sc(q, h)));
  }

  /* the tail never dips into what the cat stands on: a joint that would is bent up just enough */
  function keepUp(Q, T, i) {
    const d = app(Q, sub(i < 7 ? TAIL[i + 1] : [0, .118, -.467], TAIL[i])), l = len(d), low = Math.min(.0145, T[1]); if (T[1] + d[1] >= low) return Q;
    const a = Math.asin(Math.max(-1, Math.min(1, (low - T[1]) / l))) - Math.asin(Math.max(-1, Math.min(1, d[1] / l))), h = Math.hypot(d[0], d[2]) || 1e-6, x = -d[2] / h, z = d[0] / h, c = Math.cos(a), s = Math.sin(a), k = 1 - c;
    return mul([c + x * x * k, -z * s, x * z * k, z * s, c, -x * s, x * z * k, x * s, c + z * z * k], Q);
  }

  /* pose -> bone matrices (three vec4 rows each) in the cat's own space; joints keeps a few places for shadows and eyes */
  function solve(p, out, joints) {
    const g = (k) => p[K[k]];
    const put = (i, R, at, from) => {
      const t = sub(at, app(R, from)), o = i * 12;
      out[o] = R[0]; out[o + 1] = R[1]; out[o + 2] = R[2]; out[o + 3] = t[0]; out[o + 4] = R[3]; out[o + 5] = R[4]; out[o + 6] = R[5]; out[o + 7] = t[1];
      out[o + 8] = R[6]; out[o + 9] = R[7]; out[o + 10] = R[8]; out[o + 11] = t[2];
    };
    let R = euler(p[3], p[4], p[5]), P = [p[0], p[1], p[2]]; const Rs = [R], Ps = [P]; put(0, R, P, SPINE[0]);
    for (let i = 1; i < NS; i++) {
      P = add(P, app(R, sub(SPINE[i], SPINE[i - 1]))); const o = K[BACK[i] + "p"]; R = mul(R, euler(p[o], p[o + 1], p[o + 2])); Rs.push(R); Ps.push(P); put(i, R, P, SPINE[i]);
    }
    let Q = Rs[0], T = add(Ps[0], app(Q, sub(TAIL[0], SPINE[0]))); joints.length = 0; solve.tail = [];
    for (let i = 0; i < 8; i++) {
      if (i) T = add(T, app(Q, sub(TAIL[i], TAIL[i - 1]))); const o = K.t0p + i * 2; Q = mul(Q, euler(p[o], p[o + 1], 0)); Q = keepUp(Q, T, i); put(B_TAIL + i, Q, T, TAIL[i]); solve.tail.push(T);
      if (i & 1) joints.push([T[0], T[1], T[2], .016]);
    }
    for (let s = 0; s < 2; s++) {
      const k = s ? -1 : 1, r = REST[k], b0 = B_LEG + s * 9;
      /* front leg */
      let o = s ? K.fRx : K.fLx; const Rc = Rs[CHEST], pc = Ps[CHEST], paw = [p[o], p[o + 1], p[o + 2]], Ry = mul(euler(0, p[o + 4], 0), euler(0, 0, p[o + 6] * k)), Rp = mul(Ry, euler(p[o + 3], 0, 0));
      const Rw = mul(Ry, euler(p[o + 3] + g(s ? "fRm" : "fLm"), 0, 0)), wr = add(paw, app(Rw, sub(r.f.wr, r.f.pw))), sh = add(pc, app(Rc, sub(r.f.sh, SPINE[CHEST]))), swing = g(s ? "fRs" : "fLs");
      let pt = add(sh, app(mul(Rc, euler(swing, 0, 0)), sub(r.f.pt, r.f.sh)));
      const far = sub(wr, pt), D = len(far), max = (L.up + L.fo) * .985; if (D > max) pt = add(pt, sc(far, (D - max) / D));   // the shoulder slides to help a long reach
      const poleF = app(Rc, [k * p[o + 5], -.25, -1]), el = bend(pt, wr, L.up, L.fo, poleF), hf = bend.side;
      put(b0, aim(sub(r.f.pt, r.f.sh), [k, 0, 0], sub(pt, sh), app(Rc, [k, 0, 0])), sh, r.f.sh);
      put(b0 + 1, hinge(sub(r.f.el, r.f.pt), r.fs, sub(el, pt), hf), pt, r.f.pt);
      put(b0 + 2, hinge(sub(r.f.wr, r.f.el), r.fs, sub(wr, el), hf), el, r.f.el);
      put(b0 + 3, Rw, wr, r.f.wr); put(B_LEG + 18 + s, Rp, paw, r.f.pw);
      joints.push([paw[0], paw[1] + .006, paw[2], .017]);
      /* hind leg */
      o = s ? K.bRx : K.bLx; const Rh = Rs[0], hp = add(Ps[0], app(Rh, sub(r.h.hp, SPINE[0]))), ball = [p[o], p[o + 1], p[o + 2]], Rz = mul(euler(0, p[o + 4], 0), euler(0, 0, p[o + 6] * k)), Rt = mul(Rz, euler(p[o + 3], 0, 0));
      const Rm = mul(Rz, euler(g(s ? "bRm" : "bLm"), 0, 0)), hk = add(ball, app(Rm, sub(r.h.hk, r.h.bl)));
      const poleH = app(euler(p[3] * .35, p[4], p[5]), [k * (.2 + p[o + 5]), .1, 1]), kn = bend(hp, hk, L.th, L.sh, poleH), hh = bend.side;
      put(b0 + 4, hinge(sub(r.h.kn, r.h.hp), r.hs, sub(kn, hp), hh), hp, r.h.hp);
      put(b0 + 5, hinge(sub(r.h.hk, r.h.kn), r.hs, sub(hk, kn), hh), kn, r.h.kn);
      put(b0 + 6, Rm, hk, r.h.hk);
      put(b0 + 7, Rt, ball, r.h.bl);
      joints.push([ball[0], ball[1] + .006, ball[2], .018]);
      const Re = mul(Rs[HEAD], euler(g("ep"), g(s ? "eR" : "eL") * k, 0)); put(b0 + 8, Re, add(Ps[HEAD], app(Rs[HEAD], sub(r.ear, SPINE[HEAD]))), r.ear);
    }
    joints.push([Ps[0][0], Ps[0][1] - .012, Ps[0][2], .062], [Ps[2][0], Ps[2][1] - .018, Ps[2][2], .064], [Ps[4][0], Ps[4][1] - .016, Ps[4][2] + .016, .064]);
    const hc = add(Ps[HEAD], app(Rs[HEAD], [0, .014, .022])); joints.push([hc[0], hc[1], hc[2], .044]);
    solve.head = Ps[HEAD]; solve.headR = Rs[HEAD]; solve.chest = Ps[CHEST]; solve.P = Ps; solve.R = Rs;
  }

  /* ---------- drawing ---------- */
  const lin = (h) => { const c = new THREE.Color(h).convertSRGBToLinear(); return new THREE.Vector3(c.r, c.g, c.b); };
  const SUN = [-.12, -.575, -.81];                             // the way sunlight travels in the baked room
  const SKIN = `
    attribute vec4 bone; attribute vec4 weight; attribute vec4 info; attribute vec3 setA, setAn, setB, setBn;   // where the skin settles in up to two resting poses
    uniform vec4 B[${NB * 3}]; uniform mat4 at; uniform vec2 settle; uniform float breath, lid;
    void skin(out vec3 p, out vec3 n) {
      vec4 a = vec4(0.0), b = vec4(0.0), c = vec4(0.0);
      for (int i = 0; i < 4; i++) { float w = weight[i]; int k = int(bone[i] + 0.5) * 3; a += B[k] * w; b += B[k + 1] * w; c += B[k + 2] * w; }
      float eye = info.w > 0.3 && info.w < 0.5 ? 1.0 : 0.0, shut = (info.w < 0.2 ? smoothstep(0.03, 0.13, info.w) : eye) * (1.0 - smoothstep(0.0, 0.45, lid)); vec3 gaze = vec3(position.x > 0.0 ? 0.42 : -0.42, 0.18, 0.89), nn = normalize(mix(normal, gaze, 0.85 * shut));   // a closed eye lies flatter
      vec4 q = vec4(position * ${(.55).toFixed(2)} - gaze * 0.0009 * shut * eye, 1.0);
      p = (at * vec4(vec3(dot(a, q), dot(b, q), dot(c, q)) + 0.08 * (setA * settle.x + setB * settle.y)
        + normalize(vec3(dot(a.xyz, normal), dot(b.xyz, normal), dot(c.xyz, normal))) * 0.0028 * breath * smoothstep(-0.36, -0.16, position.z) * smoothstep(0.22, 0.02, position.z) * smoothstep(0.24, 0.32, position.y), 1.0)).xyz;
      n = mat3(at) * (normalize(vec3(dot(a.xyz, nn), dot(b.xyz, nn), dot(c.xyz, nn))) + 2.0 * (setAn * settle.x + setBn * settle.y));
    }`;
  const TONE = `
    vec3 tone(vec3 c) {                                        // the room's own tone curve (Khronos PBR Neutral), then its color grade (model-src/grade.py, a little calmer for fur), then to screen
      float x = min(c.r, min(c.g, c.b)), off = x < 0.08 ? x - 6.25 * x * x : 0.04; c -= off;
      float pk = max(c.r, max(c.g, c.b));
      if (pk > 0.76) { float np = 1.0 - 0.0576 / (pk - 0.52); c *= np / pk; c = mix(vec3(np), c, 1.0 / (0.15 * (pk - np) + 1.0)); }
      c = clamp(c, 0.0, 1.0) * 0.90 * vec3(0.965, 1.0, 1.06);
      float y = dot(c, vec3(0.2126, 0.7152, 0.0722)), hi;
      c = max(vec3(0.0), y + (c - y) * 0.80); hi = max(c.r, max(c.g, c.b)); c *= 1.06 / (1.0 + 0.16 * hi * hi);
      c = clamp(mix(1.055 * pow(c, vec3(0.41667)) - 0.055, c * 12.92, vec3(lessThan(c, vec3(0.0031308)))), 0.0, 1.0);
      float b = dot(c, vec3(0.2126, 0.7152, 0.0722)), b2 = b + 0.30 * (b * b * (3.0 - 2.0 * b) - b); vec3 one = c + 0.30 * (c * c * (3.0 - 2.0 * c) - c);
      c = 0.4 * one + 0.6 * c * b2 / max(b, 1e-4) - 0.012 * (1.0 - c) * (1.0 - c); float l = dot(c, vec3(0.33333)), d = 1.0 - l;
      return clamp(c + d * d * d * vec3(-0.010, 0.002, 0.010) + l * l * l * vec3(0.012, 0.004, -0.014), 0.0, 1.0);
    }`;
  const SUNLIT = `
    uniform sampler2D heights; uniform vec3 sun;               // heights: r = where the sun ray through this floor point is first stopped, g = highest surface
    float lit(vec3 p) {
      vec2 f = p.xz - sun.xz * (p.y / sun.y), px = vec2(1.0 / ${MAP.w}.0, 1.0 / ${MAP.h}.0), g = vec2((f.x - ${MAP.x0.toFixed(3)}) / ${(MAP.w * MAP.s).toFixed(3)}, (f.y - ${MAP.z0.toFixed(3)}) / ${(MAP.h * MAP.s).toFixed(3)});
      vec2 c = g / px - 0.5, k = fract(c); g = (floor(c) + 0.5) * px; float y = p.y + 0.03;
      vec4 s = vec4(texture2D(heights, g).r, texture2D(heights, g + vec2(px.x, 0.0)).r, texture2D(heights, g + vec2(0.0, px.y)).r, texture2D(heights, g + px).r) * 2.55;
      s = vec4(greaterThanEqual(vec4(y), s)); return mix(mix(s.x, s.y, k.x), mix(s.z, s.w, k.x), k.y);
    }`;
  function makeMaterials(coat, heights, lite) {
    const u = {
      B: { value: new Float32Array(NB * 12) }, at: { value: new THREE.Matrix4() }, settle: { value: new THREE.Vector2() }, breath: { value: 0 }, coat: { value: coat }, heights: { value: heights }, sun: { value: new THREE.Vector3(...SUN).normalize() },
      sunColor: { value: new THREE.Vector3() }, cube: { value: [0, 1, 2, 3, 4, 5].map(() => new THREE.Vector3(.3, .3, .3)) }, floorY: { value: 0 }, pass: { value: 0 }, lid: { value: 1 }, pupil: { value: .42 }, look: { value: new THREE.Vector2() },
      base: { value: lin(LOOK.base) }, dark: { value: lin(LOOK.stripes) }, cream: { value: lin(LOOK.cream) }, pink: { value: lin(LOOK.nose) }, iris: { value: lin(LOOK.eyes) }
    };
    const fur = new THREE.ShaderMaterial({
      uniforms: u,
      vertexShader: SKIN + `
        varying vec2 vUv; varying vec3 vP; varying vec3 vN; varying vec4 vInfo;
        void main() { skin(vP, vN); vUv = uv; vInfo = info; gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0); }`,
      fragmentShader: `precision highp float;
        varying vec2 vUv; varying vec3 vP; varying vec3 vN; varying vec4 vInfo;
        uniform sampler2D coat; uniform vec3 sunColor, base, dark, cream, pink, iris, cube[6]; uniform float floorY, lid, pupil, pass; uniform vec2 look;` + SUNLIT + TONE + `
        void main() {
          vec3 n = normalize(vN), v = normalize(cameraPosition - vP), c; float wet = 0.0, shade = vInfo.x;
          if (vInfo.w < 0.17) {                                // fur
            vec3 t = texture2D(coat, vUv).rgb; float shut = smoothstep(0.0, 0.10, vInfo.w) * (1.0 - smoothstep(0.0, 0.5, lid));   // no dark rim round a closed eye
            t.rg *= 1.0 - 0.85 * shut; shade = mix(shade, 0.92, 0.8 * shut);
            c = mix(mix(base, dark, t.r), cream, t.g) * (1.0 + 1.5 * (t.b - 0.5));
            c = mix(c, pink * (0.85 + 0.6 * (t.b - 0.5)), max(vInfo.y, vInfo.z * 0.7));
          } else if (vInfo.w < 0.5) {                          // eye: a lid line slides down over it
            vec2 e = (vUv - 0.5) * 2.0; float o = vInfo.y > 0.5 ? e.x : -e.x, w = 0.60 * e.x * e.x, fold = 0.36 * e.x * e.x - 0.26, lidY = mix(fold, 0.84 + 0.16 * o - w, lid), low = mix(fold - 0.01, -0.70 + 0.14 * o + w, lid);
            if (e.y > lidY - 0.0 || e.y < low || lid < 0.06) {
              float line = min(abs(e.y - lidY), abs(e.y - low)), wide = mix(0.13, 0.20, smoothstep(0.0, 0.5, lid)), side = smoothstep(0.98, 0.80, abs(e.x));
              c = mix(base, cream, 0.03 * (1.0 - lid)) * (1.03 + 0.05 * sin(e.x * 17.0 + e.y * 11.0)); c = mix(c, dark * 0.35, smoothstep(wide, wide * 0.3, line) * 0.9 * side); shade = mix(0.92, shade, lid);
            }
            else {
              vec2 q = e - look; float r = length(q), slit = length(q * vec2(1.0 / pupil, 1.35));
              c = mix(iris, iris * vec3(0.55, 0.75, 0.5), smoothstep(0.25, 0.75, r)) * (0.8 + 0.4 * smoothstep(0.5, -0.5, e.y));
              c = mix(c, vec3(0.004), max(smoothstep(0.56, 0.46, slit), smoothstep(0.80, 0.92, r)));
              wet = 1.0; shade = 0.55 + 0.45 * smoothstep(0.0, 0.35, lidY - e.y);
            }
          } else c = vec3(0.75);                               // whiskers
          vec3 n2 = n * n;
          vec3 around = n2.x * (n.x > 0.0 ? cube[0] : cube[1]) + n2.y * (n.y > 0.0 ? cube[2] : cube[3]) + n2.z * (n.z > 0.0 ? cube[4] : cube[5]);
          float h = max(0.0, vP.y - floorY); shade *= mix(1.0, smoothstep(-0.06, 0.09, h + 0.05 * n.y), 0.65);
          float s = dot(n, -sun), direct = clamp((s + 0.18) / 1.18, 0.0, 1.0); direct *= direct > 0.0 ? lit(vP) * mix(0.55, 1.0, shade) : 0.0;
          float edge = 1.0 - max(0.0, dot(n, v)); edge *= edge * edge;
          vec3 light = around * shade + sunColor * direct;
          vec3 o = c * light + (wet > 0.5 ? vec3(0.0) : light * (0.05 + 0.10 * c) * edge);     // light caught in the outer hairs
          if (wet > 0.5) { vec3 r = reflect(-v, n); o += cube[4] * 0.6 * smoothstep(0.90, 0.97, dot(r, normalize(vec3(0.1, 0.55, 0.8)))) + 0.05 * cube[2] * (r.y * 0.5 + 0.5); }
          gl_FragColor = vec4(tone(o), pass > 0.5 ? clamp(vP.y * 0.5, 0.0, 1.0) : 1.0);      // for the floor's mirror picture: how high above the floor
        }`
    });
    return { u, fur };
  }

  /* ---------- poses ----------
     Each is written as changes from standing. f_ and b_ set both front or both hind paws, mirrored. Angles in radians. */
  const PAW4 = ["fL", "fR", "bL", "bR"], probe = (p) => { const j = []; solve(p, new Float32Array(NB * 12), j); return j; };
  const sides = (o) => { const r = {}; for (const k in o) { if (/^[fb]_/.test(k)) { const s = k[0], n = k.slice(2), v = o[k], odd = n === "x" || n === "w"; r[s + "L" + n] = v; r[s + "R" + n] = odd ? -v : v; } else r[k] = o[k]; } return r; };
  const make = (o, from) => pose(from || STAND, sides(o));
  /* lays the tail along the floor: one compass heading for each of its joints (PI is straight back, PI / 2 to the left, 0 forward) */
  const layTail = (p, turns, low) => {
    probe(p); let Q = solve.R[0], at = solve.tail[0];
    turns.forEach((h, i) => {
      const a = TAIL[i], b = i < 7 ? TAIL[i + 1] : [0, .118, -.467], v = sub(b, a), l = len(v), want = Math.max(low || .015, at[1] - l * [.75, .55, .4, .3, .3, .3, .3, .3][i]), dy = Math.max(-.95, Math.min(.95, (want - at[1]) / l)), c = Math.sqrt(1 - dy * dy);
      const D = [Math.sin(h) * c, dy, Math.cos(h) * c], d = app(T3(Q), D), w = Math.atan2(-d[0], -d[2]), e = Math.atan2(d[1], Math.hypot(d[0], d[2])), e0 = Math.atan2(v[1], -v[2]);
      p[K["t" + i + "w"]] = w; p[K["t" + i + "p"]] = e0 - e; Q = mul(Q, euler(e0 - e, w, 0)); at = add(at, sc(D, l));
    });
    return p;
  };
  /* sitting: the pelvis stands on end, the back curves up over it, straight front legs carry the chest */
  const SIT = layTail(make({ hy: .074, hz: -.092, hp: 1.12, ap: -.10, bp: -.17, cp: -.20, sp: -.16, dp: -.04, np: .20, lp: .08, mp: -.22, kp: -.52,
    f_x: .030, f_z: .080, f_s: -.05, f_m: -.05, b_x: .056, b_z: .004, b_w: .16, b_m: .95, b_o: -.06 }), [2.0, 1.5, 1.0, .5, .1, -.1, -.4, -.9]);
  /* sitting, licking a front paw */
  const GROOM = make({ dp: -.14, np: -.10, lp: -.24, mp: -.40, kp: -.62, nw: -.08, kw: -.12, fLp: 1.2, fLw: -.35, fLm: -.2, fLs: .35, fLo: .40, lid: .35, ep: -.1 }, SIT);
  { probe(GROOM); const m = add(solve.head, app(solve.headR, [.004, -.016, .078])); GROOM[K.fLx] = m[0] + .004; GROOM[K.fLy] = m[1] - .012; GROOM[K.fLz] = m[2] + .004; }   // the paw goes to the mouth
  /* lying on folded legs, head up */
  const LOAF = layTail(make({ hy: .080, hz: -.110, hp: .22, ap: -.06, bp: -.11, cp: -.11, sp: -.05, dp: .13, np: .20, lp: .12, mp: .05, kp: -.38,
    f_x: .026, f_y: .012, f_z: .148, f_o: .10, f_s: .40, f_m: 1.05, b_x: .062, b_z: -.036, b_m: 1.02, b_o: .16, lid: .55 }), [2.3, 1.7, 1.1, .55, .2, .0, -.1, -.3]);
  const LIE = make({ f_z: .195, f_x: .034, np: .26, lid: .75 }, LOAF);
  const DOZE = make({ np: -.18, lp: -.12, mp: -.12, kp: -.05, dp: -.06, lid: 0, ep: -.12, f_z: .188 }, LOAF);
  /* curled up asleep: the back bends round to one side and the nose meets the tail */
  const lean = (r, turns) => { const o = {}; turns.forEach((q, i) => { o[BACK[i + 1] + "w"] = q * Math.cos(r); o[BACK[i + 1] + "p"] = -q * Math.sin(r); }); return o; };   // bend level with the floor while the body lies over by r
  const CURL = make(Object.assign({ hx: .030, hy: .062, hz: -.070, hw: -.85, hr: 1.02,
    fLx: .088, fLy: .040, fLz: .050, fRx: .080, fRy: .016, fRz: .030, fLw: 2.4, fRw: 2.4, f_s: -.3,
    bLx: .110, bLy: .040, bLz: .000, bRx: .100, bRy: .014, bRz: -.020, bLw: .5, bRw: .5, b_m: .9, lid: 0, ep: -.15 },
    lean(1.02, [.38, .40, .44, .46, .48, .40, .40, .36, .40]), { kr: -.35 }));
  { probe(CURL); const P = solve.P, c = [0, 2].map((i) => { const v = P.map((q) => q[i]); return (Math.min(...v) + Math.max(...v)) / 2 - [.025, 0, -.01][i]; }); ["x", "z"].forEach((a, i) => { ["h"].concat(PAW4).forEach((n) => { CURL[K[n + a]] -= c[i]; }); }); }
  layTail(CURL, [2.2, 1.75, 1.3, .85, .5, .2, -.1, -.4]);
  /* flopped on one side, legs out */
  const SIDE = layTail(make(Object.assign({ hx: 0, hy: .056, hz: -.10, hw: -.12, hr: 1.40,
    fLx: .185, fLy: .040, fLz: .110, fRx: .195, fRy: .016, fRz: .065, fLw: 1.4, fRw: 1.3, fLr: 1.3, fRr: -1.3, f_p: -.2, bLx: .170, bLy: .040, bLz: -.120, bRx: .180, bRy: .016, bRz: -.165, bLw: 1.2, bRw: 1.2, bLr: 1.3, bRr: -1.3, b_m: .3, lid: 0 }, lean(1.40, [.06, .08, .10, .10, .10, .14, .12, .12, .10]), { cr: -.03, sr: -.03, dr: -.06, kr: -.10 })), [3.2, 2.9, 2.5, 2.2, 2.1, 2.3, 2.6, 2.9]);
  /* the long stretch after a nap: chest down, rump up */
  const STRETCH = make({ hy: .235, hz: -.145, hp: -.50, ap: -.08, bp: 0, cp: .06, sp: .10, dp: .28, np: .30, lp: .16, mp: .12, kp: -.10, f_z: .255, f_x: .040, f_s: .95, b_z: -.135, f_o: 0, lid: .1, ep: -.3, t0p: -1.1, t1p: -.5, t2p: -.3, t3p: .1, t4p: .3, t5p: .3, t6p: .2, t7p: .2 });
  const CROUCH = make({ hy: .150, hz: -.105, hp: .12, ap: -.04, bp: -.04, cp: -.04, sp: -.02, dp: .1, np: .24, lp: .12, mp: .10, kp: -.15, f_z: .100, b_z: -.092, b_m: .45, f_s: -.25, t0w: .1, t0p: .1 });
  const POSES = { stand: STAND, sit: SIT, groom: GROOM, loaf: LOAF, lie: LIE, doze: DOZE, curl: CURL, side: SIDE, stretch: STRETCH, crouch: CROUCH };

  /* ---------- moving ---------- */
  const PI = Math.PI, TAU = PI * 2;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), mix = (a, b, t) => a + (b - a) * t;
  const ease = (t) => { t = clamp(t, 0, 1); return t * t * t * (t * (t * 6 - 15) + 10); }, ramp = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  const turn = (a, b) => { let d = (b - a) % TAU; if (d > PI) d -= TAU; if (d < -PI) d += TAU; return d; };
  const PAWS = ["fL", "fR", "bL", "bR"], PK = PAWS.map((s) => K[s + "x"]), REACH = [[.030, .110], [-.030, .110], [.032, -.137], [-.032, -.137]];
  const PHASE = [.25, .75, 0, .5], STANCE = .64;              // a walking cat: left hind, left front, right hind, right front
  const isPaw = new Uint8Array(NK); PK.forEach((k) => { isPaw[k] = isPaw[k + 1] = isPaw[k + 2] = 1; });
  const SETTLED = new Map([[SIT, 0], [GROOM, 4], [LOAF, 1], [LIE, 1], [DOZE, 1], [CURL, 2], [SIDE, 3]]);

  function makeCat(rnd) {
    const cat = { x: 0, y: 0, z: 0, yaw: 0, p: Float32Array.from(STAND), settle: [0, 0, 0, 0, 0], floor: () => 0, gait: 0, tail: .3, breath: .5, glance: null, watch: 0, pace: 1, moving: false };
    const rand = (a, b) => a + (b - a) * rnd();
    const local = (wx, wz) => { const dx = wx - cat.x, dz = wz - cat.z, c = Math.cos(cat.yaw), s = Math.sin(cat.yaw); return [c * dx - s * dz, s * dx + c * dz]; };
    const place = (o, lx, lz) => { const c = Math.cos(o.yaw), s = Math.sin(o.yaw); return [o.x + c * lx + s * lz, o.z - s * lx + c * lz]; };

    /* ease from the pose it is in to another, stepping the paws there one after the other */
    cat.to = function* (goal, secs, opt) {
      opt = opt || {}; const from = Float32Array.from(cat.p), s0 = cat.settle.slice(), si = SETTLED.has(goal) ? SETTLED.get(goal) : -1; let t = 0;
      const order = opt.order || (goal === SIT ? [2, 3, 0, 1] : from[K.hp] > .7 ? [0, 1, 2, 3] : [2, 0, 3, 1]);   // the hind feet come forward first when it sits down, and go back last when it gets up
      while (t < secs) {
        t += yield; const u = clamp(t / secs, 0, 1), e = ease(u);
        for (let k = 0; k < NK; k++) if (!isPaw[k]) cat.p[k] = mix(from[k], goal[k], e);
        for (let i = 0; i < 4; i++) {
          const k = PK[i], q = ease((u - order[i] * .13) / .58), d = Math.hypot(goal[k] - from[k], goal[k + 2] - from[k + 2]);
          cat.p[k] = mix(from[k], goal[k], q); cat.p[k + 2] = mix(from[k + 2], goal[k + 2], q);
          cat.p[k + 1] = mix(from[k + 1], goal[k + 1], q) + (d > .012 ? Math.min(.028, d * .3) * Math.sin(PI * q) : 0);
        }
        for (let i = 0; i < 5; i++) cat.settle[i] = mix(s0[i], i === si ? 1 : 0, ease(si >= 0 && i === si ? (u - .25) / .75 : u / .8));
      }
    };
    cat.wait = function* (secs) { while (secs > 0) secs -= yield; };

    /* ---------- walking ----------
       First the whole trip is worked out: a point that steers along the path like an animal does, slowing for corners and
       turning on the spot when it has to. Then each paw is given the places where it will stand, and stays there while the
       body passes over it, so nothing slides. */
    cat.plan = function (path, endYaw, v) {
      const T = [], dt = 1 / 60; let x = cat.x, z = cat.z, yaw = cat.yaw, sp = 0, ph = 0, w = 0, i = 0, n = 0;
      const left = (k) => { let d = Math.hypot(path[k][0] - x, path[k][1] - z); for (let j = k; j + 1 < path.length; j++) d += Math.hypot(path[j + 1][0] - path[j][0], path[j + 1][1] - path[j][1]); return d; };
      const push = () => T.push([x, z, yaw, ph]); push();
      while (n++ < 4000) {
        while (i + 1 < path.length && Math.hypot(path[i][0] - x, path[i][1] - z) < .13) i++;
        const d = left(i); if (d < .012) break;
        const want = Math.atan2(path[i][0] - x, path[i][1] - z), err = turn(yaw, want), last = i === path.length - 1 && d < .10;
        const go = last ? v * .35 : v * Math.pow(Math.max(0, Math.cos(clamp(err * 1.15, -PI / 2, PI / 2))), 1.4), top = Math.min(go, Math.sqrt(2 * .55 * d) + .02);
        sp += clamp(top - sp, -1.6 * dt, .8 * dt); const wt = last ? 0 : clamp(err * 4.2, -2.5, 2.5) * (sp < .1 ? .8 : 1); w += clamp(wt - w, -11 * dt, 11 * dt); yaw += w * dt;
        if (last) { const m = Math.min(d, Math.max(sp, .12) * dt); x += Math.sin(want) * m; z += Math.cos(want) * m; } else { x += Math.sin(yaw) * sp * dt; z += Math.cos(yaw) * sp * dt; }
        ph += Math.max(sp / (.27 + .27 * sp), Math.min(1.25, Math.abs(w) * .62)) * dt; push();
      }
      if (endYaw !== undefined && endYaw !== null) { n = 0; while (n++ < 400) { const err = turn(yaw, endYaw); if (Math.abs(err) < .02 && Math.abs(w) < .1) break; w += clamp(clamp(err * 4, -2.2, 2.2) - w, -9 * dt, 9 * dt); yaw += w * dt; ph += Math.min(1.25, Math.abs(w) * .62) * dt; push(); } }
      return T;
    };
    cat.walk = function* (T, opt) {
      opt = opt || {}; const n = T.length - 1, P1 = T[n][3], from = Float32Array.from(cat.p), s0 = cat.settle.slice(); if (P1 < .02) return;
      const at = (ph) => { let a = 0, b = n; while (b - a > 1) { const m = (a + b) >> 1; if (T[m][3] <= ph) a = m; else b = m; } const k = clamp((ph - T[a][3]) / (T[b][3] - T[a][3] || 1), 0, 1); return { x: mix(T[a][0], T[b][0], k), z: mix(T[a][1], T[b][1], k), yaw: T[a][2] + turn(T[a][2], T[b][2]) * k }; };
      const start = PK.map((k) => place(cat, from[k], from[k + 2])), end = { x: T[n][0], z: T[n][1], yaw: T[n][2] };
      const plant = (i, k) => {                                // where paw i stands during its k-th step
        const a = k + PHASE[i], b = a + STANCE; if (a <= 0) return start[i];
        const o = b >= P1 ? end : at(Math.min(P1, (a + b) / 2)), last = b >= P1; return place(o, last ? STAND[PK[i]] : REACH[i][0], last ? STAND[PK[i] + 2] : REACH[i][1]);
      };
      const lat = (f) => { const k = clamp(f, 0, n), a = Math.floor(k), b = Math.min(n, a + 1); return T[a][2] + turn(T[a][2], T[b][2]) * (k - a); };
      const up = rnd() < .45 ? rand(.75, 1) : rand(.1, .45), sway = rand(.05, .11); let f = 0, tail = 0; const P2 = P1 + (1 - STANCE); cat.moving = true;
      while (true) {
        const dt = yield; let ph;
        if (f < n) { f = Math.min(n, f + dt * 60 * (opt.rate || 1)); const a = Math.floor(f), b = Math.min(n, a + 1), k = f - a; cat.x = mix(T[a][0], T[b][0], k); cat.z = mix(T[a][1], T[b][1], k); cat.yaw = T[a][2] + turn(T[a][2], T[b][2]) * k; ph = mix(T[a][3], T[b][3], k); }
        else { tail += dt * 1.5; ph = P1 + tail; if (ph >= P2) break; }
        const p = cat.p, a = Math.floor(f), sp = f < n ? Math.hypot(T[Math.min(n, a + 1)][0] - T[a][0], T[Math.min(n, a + 1)][1] - T[a][1]) * 60 : 0; cat.gait += (clamp(sp / .4, 0, 1) - cat.gait) * Math.min(1, dt * 5);
        const g = cat.gait, inn = ease(ph / .55), c = Math.cos, s = Math.sin, q = TAU * ph;
        if (cat.stop && f < n && !opt.fixed) { opt.halted = true; const r = []; const kStop = Math.min(n, a + 24); for (let i = 0; i <= kStop; i++) r.push(T[i]); cat.stop = false; opt.rest = r; }
        /* trunk */
        const yb = turn(cat.yaw, lat(f - 9)), yf = turn(cat.yaw, lat(f + 13)), yh = turn(cat.yaw, lat(f + 26)), bend_ = clamp(yf - yb, -.9, .9);
        const set = (k, v) => { p[K[k]] = mix(from[K[k]], v, inn); };
        set("hx", .004 * g * s(q)); set("hy", .221 - .006 * g + .0035 * g * c(2 * q + .6)); set("hz", STAND[K.hz]); set("hp", .02 + .018 * g * c(2 * q + 1.9)); set("hw", yb + .05 * g * s(q + .5)); set("hr", .05 * g * s(q + 1.2));
        "abcsd".split("").forEach((n_, i) => { set(n_ + "w", bend_ / 5 - .020 * g * s(q + .5)); set(n_ + "p", (i === 4 ? -.02 : -.004) + .008 * g * c(2 * q + 3.4)); set(n_ + "r", -.016 * g * s(q + 1.2)); });
        const hw = clamp(yh - yf, -.8, .8); set("np", -.12 * g + .02 * g * c(2 * q + .4)); set("lp", -.08 * g); set("mp", -.06 * g); set("kp", .20 * g - .02 * g * c(2 * q + .4)); set("nw", hw * .25); set("lw", hw * .2); set("mw", hw * .2); set("kw", hw * .35); set("nr", 0); set("lr", 0); set("mr", 0); set("kr", 0);
        set("lid", .85); set("eL", 0); set("eR", 0); set("ep", 0);
        for (let i = 0; i < 8; i++) { const lift = [-.95, -.42, -.12, .10, .10, .16, .22, .26][i] * up + [.30, .10, -.02, -.10, -.14, -.16, -.16, -.12][i] * (1 - up); set("t" + i + "p", lift + .03 * g * c(2 * q - i * .5)); set("t" + i + "w", sway * s(q - i * .55 + 1) - bend_ * .10); }
        /* paws */
        for (let i = 0; i < 4; i++) {
          const k = PK[i], r = ph - PHASE[i], m = Math.floor(r), u = r - m, front = i < 2, A = plant(i, m); let wx = A[0], wz = A[1], h = 0, sw = 0;
          let w0 = STANCE, w1 = 1; if (m + PHASE[i] + STANCE < 0) w0 = -(m + PHASE[i]);       // a swing already under way at the start begins from standing
          const standing = u < w0 || (m + PHASE[i] + STANCE >= P1);
          if (!standing) { const B = plant(i, m + 1), t = clamp((u - w0) / (w1 - w0), 0, 1), e = ramp(0, 1, t), d = Math.hypot(B[0] - A[0], B[1] - A[1]); wx = mix(A[0], B[0], e); wz = mix(A[1], B[1], e); sw = Math.sin(PI * Math.pow(t, .8)); h = sw * Math.min(front ? .038 : .030, .012 + d * .12); if (d < .004) { h = 0; sw = 0; } }
          const L_ = local(wx, wz); p[k] = L_[0]; p[k + 2] = L_[1]; p[k + 1] = STAND[k + 1] + h + cat.floor(wx, wz) - cat.y;
          const back_ = standing ? clamp((REACH[i][1] - L_[1]) / .15, -1, 1) : 0, nm = PAWS[i]; p[k + 4] = mix(from[k + 4], 0, inn); p[k + 6] = mix(from[k + 6], 0, inn);
          if (front) { p[k + 3] = -1.0 * sw; p[K[nm + "s"]] = mix(from[K[nm + "s"]], clamp((L_[1] - STAND[k + 2]) * 3.4, -.5, .6) + .25 * sw, inn); p[K[nm + "m"]] = mix(from[K[nm + "m"]], -.28 * Math.max(0, back_) , inn); p[k + 5] = mix(from[k + 5], .05, inn); }
          else { p[k + 3] = -.7 * sw; p[K[nm + "m"]] = mix(from[K[nm + "m"]], standing ? .10 * Math.max(0, -back_) - .55 * Math.pow(Math.max(0, back_), 1.4) : -.35 * (1 - u) / (1 - STANCE) - .1 * sw, inn); p[k + 5] = mix(from[k + 5], 0, inn); }
        }
        for (let i = 0; i < 5; i++) cat.settle[i] = s0[i] * (1 - inn);
      }
      cat.x = end.x; cat.z = end.z; cat.yaw = end.yaw; cat.moving = false; cat.gait = 0;
    };

    /* ---------- jumping ---------- */
    const LAUNCH = make({ hy: .247, hz: -.090, hp: .42, ap: .04, bp: .03, cp: .02, sp: .02, dp: .01, np: -.10, lp: -.06, mp: -.06, kp: -.15, f_y: .150, f_z: .160, f_p: -.6, f_s: .7, b_z: -.190, b_m: -.75, b_p: 0, ep: -.1, t0p: .25, t1p: .1 });
    const FLY = make({ hy: .224, hz: -.122, hp: .05, ap: -.04, bp: -.04, cp: -.04, sp: -.04, dp: .03, np: .07, lp: .04, mp: .04, kp: -.12, f_y: .100, f_z: .205, f_p: -.35, f_s: .8, b_y: .070, b_z: -.190, b_p: -.7, b_m: -.35, t0p: -.35, t1p: -.15, t2p: -.1 });
    const TOUCH = make({ hy: .217, hz: -.112, hp: -.28, ap: -.08, bp: -.08, cp: -.06, sp: -.03, dp: .10, np: .20, lp: .10, mp: .10, kp: -.10, f_z: .142, f_s: .6, b_y: .090, b_z: -.085, b_p: -.5, b_m: .2, t0p: -.55, t1p: -.25 });
    cat.jump = function* (to) {
      const a = { x: cat.x, y: cat.y, z: cat.z, yaw: cat.yaw }, rise = to.y - a.y, dist = Math.hypot(to.x - a.x, to.z - a.z), down = rise < -.05;
      cat.glance = [to.x, to.y + .05, to.z];
      yield* cat.to(down ? make({ hy: .207, hp: -.22, dp: .05, np: -.08, lp: -.06, mp: -.06, kp: -.25, f_z: .128, f_s: .3, b_z: -.112, b_m: .15 }) : CROUCH, down ? .55 : .5);
      if (!down) { let t = 0; const n = rnd() < .5 ? .55 : .12; while (t < n) { t += yield; cat.p[K.hw] = .05 * Math.sin(t * 24) * ramp(0, .1, t) * ramp(n, n - .1, t); } }      // the little wiggle
      const from = Float32Array.from(cat.p), keys = down ? [[0, from], [.22, make({}, FLY)], [.72, TOUCH], [1, CROUCH]] : [[0, from], [.20, LAUNCH], [.55, FLY], [.82, TOUCH], [1, CROUCH]];
      const T = .34 + .16 * Math.sqrt(Math.abs(rise)) + .06 * dist, hop = down ? .05 : .10 + .05 * rise, floorA = PK.map((k) => place(a, from[k], from[k + 2])); let t = 0; cat.glance = null; cat.moving = true;
      while (t < T) {
        t += yield; const u = clamp(t / T, 0, 1); let i = 0; while (i < keys.length - 2 && u > keys[i + 1][0]) i++;
        const e = ramp(keys[i][0], keys[i + 1][0], u), A = keys[i][1], B = keys[i + 1][1], fly = clamp((u - .12) / .80, 0, 1), v = fly * fly * (3 - 2 * fly) * .35 + fly * .65;
        cat.x = mix(a.x, to.x, v); cat.z = mix(a.z, to.z, v); cat.y = a.y + (down ? rise * fly * fly : rise * (1 - (1 - fly) * (1 - fly))) + hop * 4 * fly * (1 - fly) * (down ? .6 : .45); cat.yaw = a.yaw + turn(a.yaw, to.yaw === undefined ? a.yaw : to.yaw) * v;
        for (let k = 0; k < NK; k++) cat.p[k] = mix(A[k], B[k], e);
        for (let j = 0; j < 4; j++) {                          // paws leave the ground and meet the new one at their own time
          const k = PK[j], front = j < 2, off = front ? ramp(.02, .14, u) : ramp(.12, .26, u), on = front ? ramp(.62, .86, u) : ramp(.80, .98, u);
          let L_ = local(floorA[j][0], floorA[j][1]); cat.p[k] = mix(L_[0], cat.p[k], off); cat.p[k + 1] = mix(a.y - cat.y + .012, cat.p[k + 1], off); cat.p[k + 2] = mix(L_[1], cat.p[k + 2], off);
          const W = place({ x: to.x, z: to.z, yaw: to.yaw === undefined ? a.yaw : to.yaw }, CROUCH[k], CROUCH[k + 2]); L_ = local(W[0], W[1]); cat.p[k] = mix(cat.p[k], L_[0], on); cat.p[k + 1] = mix(cat.p[k + 1], to.y - cat.y + .012, on); cat.p[k + 2] = mix(cat.p[k + 2], L_[1], on);
        }
      }
      cat.x = to.x; cat.y = to.y; cat.z = to.z; cat.moving = false; yield* cat.to(STAND, .45);
    };
    cat.rand = rand; cat.local = local; cat.place = place;
    return cat;
  }

  /* ---------- finding a way across the floor ----------
     The floor is a grid of 4 cm squares; the ones with furniture on them (at cat height) come from the room model. */
  const NAV = { w: 244, h: 160, s: .04, z0: -6.4 };
  function makeNav(bits) {
    const W = NAV.w, H = NAV.h, far = new Float32Array(W * H).fill(9); const idx = (x, z) => clamp(Math.floor(x / NAV.s), 0, W - 1) + clamp(Math.floor((z - NAV.z0) / NAV.s), 0, H - 1) * W;
    for (let i = 0; i < W * H; i++) { const x = i % W, y = (i / W) | 0; if (bits[i >> 3] >> (i & 7) & 1) far[i] = 0; else far[i] = Math.min(x + 1, y + 1, W - x, H - y) * NAV.s; }
    const near = (i, j, d) => { if (far[j] + d < far[i]) far[i] = far[j] + d; }, a = NAV.s, b = a * 1.4142;      // how far each square is from the nearest furniture
    for (let y = 1; y < H; y++) for (let x = 1; x < W - 1; x++) { const i = y * W + x; near(i, i - 1, a); near(i, i - W, a); near(i, i - W - 1, b); near(i, i - W + 1, b); }
    for (let y = H - 2; y >= 0; y--) for (let x = W - 2; x > 0; x--) { const i = y * W + x; near(i, i + 1, a); near(i, i + W, a); near(i, i + W + 1, b); near(i, i + W - 1, b); }
    const ROOM = .105, room = (x, z) => far[idx(x, z)], pt = (i) => [(i % W + .5) * NAV.s, NAV.z0 + (((i / W) | 0) + .5) * NAV.s];
    const clear = (a_, b_, who) => { const d = Math.hypot(b_[0] - a_[0], b_[1] - a_[1]), n = Math.ceil(d / .02); for (let i = 0; i <= n; i++) { const x = mix(a_[0], b_[0], i / n), z = mix(a_[1], b_[1], i / n); if (room(x, z) < ROOM + .02 || (who && Math.hypot(x - who.x, z - who.z) < .42)) return false; } return true; };
    const g = new Float32Array(W * H), from = new Int32Array(W * H);
    function path(x0, z0, x1, z1, who) {                       // shortest way that keeps off the furniture, and off the visitor's feet
      const A = idx(x0, z0), B = idx(x1, z1); g.fill(1e9); from.fill(-1); g[A] = 0; const heap = [[0, A]];
      const up = (n) => { heap.push(n); let i = heap.length - 1; while (i) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; const t = heap[p]; heap[p] = heap[i]; heap[i] = t; i = p; } };
      const pop = () => { const r = heap[0], l = heap.pop(); if (heap.length) { heap[0] = l; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= heap.length) break; if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++; if (heap[i][0] <= heap[c][0]) break; const t = heap[c]; heap[c] = heap[i]; heap[i] = t; i = c; } } return r; };
      const hx = B % W, hy = (B / W) | 0;
      while (heap.length) {
        const [, i] = pop(); if (i === B) break; const x = i % W, y = (i / W) | 0;
        for (let k = 0; k < 8; k++) {
          const dx = [1, -1, 0, 0, 1, 1, -1, -1][k], dy = [0, 0, 1, -1, 1, -1, 1, -1][k], X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue;
          const j = Y * W + X, f = far[j]; if (f < ROOM && j !== B) continue;
          let c = g[i] + (k < 4 ? 1 : 1.4142) * (1 + 1.4 * Math.max(0, .24 - f) / .24);
          if (who) { const p = pt(j), d = Math.hypot(p[0] - who.x, p[1] - who.z); if (d < .55) c += (.55 - d) * 60; }
          if (c < g[j]) { g[j] = c; from[j] = i; up([c + Math.hypot(X - hx, Y - hy), j]); }
        }
      }
      if (from[B] < 0 && A !== B) return null;
      const P = [[x1, z1]]; for (let i = from[B]; i >= 0 && i !== A; i = from[i]) P.push(pt(i)); P.push([x0, z0]); P.reverse();
      const out = []; let i = 0; while (i < P.length - 1) { let j = Math.min(P.length - 1, i + 30); while (j > i + 1 && !clear(P[i], P[j], who)) j--; const n = Math.max(1, Math.round(Math.hypot(P[j][0] - P[i][0], P[j][1] - P[i][1]) / .10)); for (let k = 1; k <= n; k++) out.push([mix(P[i][0], P[j][0], k / n), mix(P[i][1], P[j][1], k / n)]); i = j; }
      return out;
    }
    return { path, room, clear };
  }

  /* ---------- where the cat likes to be ----------
     at: middle of the spot (x, z), y: height of the surface, face: which ways it may look (0 = toward the front windows,
     PI = the kitchen, PI/2 = the bedroom side, -PI/2 = the TV). up: jump from this floor place to that place on top.
     down: the same for leaving. does: what it does there. Add, move or delete lines freely. */
  const SPOTS = [
    { name: "sofa seat", at: [3.16, -1.72], y: .468, face: [0, PI], up: [[2.60, -1.74], [3.14, -1.72]], down: [[3.12, -1.72], [2.58, -1.76]], does: ["curl", "side", "loaf"] },
    { name: "sofa arm", at: [3.24, -1.00], y: .612, face: [-PI / 2], up: [[3.62, -.48], [3.32, -1.00]], down: [[3.16, -1.00], [2.66, -.60]], does: ["loaf", "lie"] },
    { name: "green pouf", at: [2.16, -.98], y: .347, face: [0, -PI / 2, PI], up: [[2.64, -.66], [2.18, -.97]], down: [[2.14, -.97], [1.60, -.86]], does: ["curl", "sit"] },
    { name: "bench under the window", at: [1.42, -.29], y: .458, face: [PI, PI / 2, -PI / 2], up: [[1.46, -.98], [1.42, -.32]], down: [[1.42, -.32], [1.22, -1.00]], does: ["lie", "loaf", "sit"] },
    { name: "foot of the bed", at: [8.03, -1.95], y: .692, face: [0, -PI / 2, PI], up: [[7.18, -2.14], [7.86, -2.06]], down: [[7.86, -1.98], [7.18, -2.20]], does: ["curl", "side", "doze"] },
    { name: "desk chair", at: [6.71, -1.10], y: .508, face: [-PI / 2, 0, PI], up: [[6.76, -1.80], [6.71, -1.14]], down: [[6.71, -1.14], [6.78, -1.82]], does: ["curl", "loaf"] },
    { name: "rug by the sofa", at: [2.55, -2.20], y: .016, face: [0, PI], does: ["side", "loaf", "sit"] },
    { name: "sunny floor by the TV", at: [1.02, -2.06], y: 0, face: [0, PI], does: ["side", "sit"] },
    { name: "sunny floor in the bedroom", at: [7.12, -2.52], y: 0, face: [0, -PI / 2], does: ["side", "loaf"] },
    { name: "beside the bookshelf", at: [.74, -3.62], y: 0, face: [PI / 2, .5], does: ["sit", "loaf"] },
    { name: "by the fridge", at: [.66, -5.24], y: 0, face: [PI, PI / 2], does: ["sit"] },
    { name: "bath mat", at: [7.38, -5.32], y: .028, face: [-PI / 2, PI / 2], does: ["loaf", "side"] }
  ];
  const START = { at: [2.75, -3.46], yaw: 2.45, first: 1 };   // it is sitting here when the room opens, in view of the front door, and then makes for the sofa arm
  const RUGS = [[1.15, 3.588, -3.525, -.475, .016], [4.50, 5.31, -6.20, -5.70, .013], [6.976, 7.802, -5.584, -5.056, .028]];   // the rug, the door mat, the bath mat, and how thick they are
  const rugAt = (x, z) => { for (const r of RUGS) if (x > r[0] && x < r[1] && z > r[2] && z < r[3]) return r[4]; return 0; };

  function makeLife(cat, nav, o) {
    const rand = cat.rand, pick = (a) => a[Math.floor(rand(0, a.length - .001))], who = () => o.visitor && o.visitor();
    let level = 0;
    cat.floor = (x, z) => level > .05 ? level : rugAt(x, z);
    const grounded = function* (g) { let r = g.next(); while (!r.done) { const dt = yield; const h = cat.floor(cat.x, cat.z); cat.y += clamp(h - cat.y, -.08 * dt * 3, .08 * dt * 3); r = g.next(dt); } };
    const nearMe = (d) => { const w = who(); return w && Math.hypot(w.x - cat.x, w.z - cat.z) < d; };
    cat.place_ = "";
    function* go(x, z, face, v) {                              // walk somewhere on the floor, going round whatever is in the way
      for (let tries = 0; tries < 4; tries++) {
        const w = who(), P = nav.path(cat.x, cat.z, x, z, w) || nav.path(cat.x, cat.z, x, z); if (!P) return false;
        const T = cat.plan(P, face, v || rand(.42, .54)), opt = {}, g = grounded(cat.walk(T, opt)); let r = g.next(), stopped = false, i = 0;
        while (!r.done) {
          const dt = yield; i += dt * 60;
          if (!stopped && tries < 3) { const n = Math.min(T.length - 1, Math.floor(i) + 50), q = T[n], w2 = who(); if (w2 && n < T.length - 40 && Math.hypot(q[0] - w2.x, q[1] - w2.z) < .34 && Math.hypot(w2.x - (w ? w.x : 9), w2.z - (w ? w.z : 9)) > .1) { stopped = true; break; } }
          r = g.next(dt);
        }
        if (!stopped) return true;
        /* someone stepped into its way: it stops, looks up at them, and picks another way */
        cat.moving = false; cat.gait = 0; o.meet(); yield* cat.to(STAND, .4); yield* cat.wait(rand(.8, 1.8));
      }
      return true;
    }
    function* along(x, z, face) { if (Math.hypot(x - cat.x, z - cat.z) > .03 || Math.abs(turn(cat.yaw, face)) > .1) yield* cat.walk(cat.plan([[x, z]], face, .26), { fixed: true }); }
    const lookAbout = function* (secs) { let t = 0; while (secs > 0) { if (t <= 0) { t = rand(1.2, 3.2); const r = rnd_(); if (r < .45 && nearMe(4.5)) o.meet(); else if (r < .85) { const a = cat.yaw + rand(-1.2, 1.2); cat.glance = [cat.x + Math.sin(a) * 2, cat.y + rand(.0, 1.0), cat.z + Math.cos(a) * 2]; } else cat.glance = null; } const d = yield; t -= d; secs -= d; } cat.glance = null; };
    const rnd_ = () => rand(0, 1);
    const groom = function* (secs) {                           // lick, lick, pause
      yield* cat.to(GROOM, .9); let t = 0; cat.glance = null;
      while (t < secs) { t += yield; const w = ramp(0, .3, t) * ramp(secs, secs - .3, t), a = t * TAU * 1.7, on = Math.sin(t * 1.3) > -.75 ? 1 : 0; cat.p[K.kp] = GROOM[K.kp] + .13 * Math.sin(a) * w * on; cat.p[K.mp] = GROOM[K.mp] + .05 * Math.sin(a + .6) * w * on; cat.p[K.fLy] = GROOM[K.fLy] + .006 * Math.sin(a + 2) * w * on; }
      yield* cat.to(SIT, .8);
    };
    const POSE = { sit: SIT, loaf: LOAF, lie: LIE, doze: DOZE, curl: CURL, side: SIDE };
    function* rest(spot, secs, what) {                         // settle down, stay, and get up again
      const down = what === "curl" || what === "side";
      yield* cat.to(SIT, 1.3); yield* lookAbout(rand(1.5, 4));
      if (rnd_() < .45) yield* groom(rand(3, 6));
      if (what === "sit") { yield* lookAbout(secs); return SIT; }
      yield* cat.to(LOAF, 1.3); if (down) { yield* cat.wait(rand(.6, 1.6)); yield* cat.to(POSE[what], 1.9, { order: what === "side" ? [2, 1, 0, 0] : [0, 1, 2, 3] }); } else if (what !== "loaf") yield* cat.to(POSE[what], 1);
      let t = 0, wake = rand(8, 16); const lids = !down && what !== "doze";
      while (t < secs) {
        const d = yield; t += d; wake -= d;
        if (lids) { const sleepy = ramp(3, 14, t); cat.p[K.lid] = mix(POSE[what][K.lid], .12, sleepy * (cat.glance ? .2 : 1)); if (wake < 0) { wake = rand(7, 15); if (rnd_() < .5) yield* lookAbout(rand(1.5, 3)); } }
        if (spot && spot.y < .05 && nearMe(.32) && t > 2) break;    // you are standing over it
      }
      if (down) yield* cat.to(LOAF, 1.6, { order: [2, 3, 0, 1] });
      return LOAF;
    }
    function* rise() { yield* cat.to(STAND, .95); if (rnd_() < .55) { yield* cat.to(STRETCH, 1.0, { order: [3, 0, 2, 1] }); yield* cat.wait(rand(.5, 1.1)); yield* cat.to(STAND, .9); } }
    function* hopUp(s) { const [g, t] = s.up; yield* go(g[0], g[1], Math.atan2(t[0] - g[0], t[1] - g[1])); cat.y = cat.floor(cat.x, cat.z); const f = pick(s.face); yield* cat.jump({ x: t[0], y: s.y, z: t[1], yaw: Math.abs(turn(cat.yaw, f)) < 1.9 ? f : cat.yaw }); level = s.y; yield* cat.wait(rand(.1, .5)); yield* along(s.at[0], s.at[1], f); }
    function* hopDown(s) { const [t, g] = s.down, y = Math.atan2(g[0] - t[0], g[1] - t[1]); yield* along(t[0], t[1], y); const h = nav ? rugAt(g[0], g[1]) : 0; yield* cat.jump({ x: g[0], y: h, z: g[1], yaw: y }); level = 0; }
    function* life() {
      cat.x = START.at[0]; cat.z = START.at[1]; cat.yaw = START.yaw; cat.p.set(SIT); cat.settle[0] = 1; const seen = SPOTS.map(() => -9); let n = 0, now = -1;
      o.meet(); yield* cat.wait(2.2); yield* lookAbout(rand(1, 3)); yield* cat.to(STAND, .8);
      for (;;) {
        const w = who(); let best = -1, score = -1e9;          // somewhere it hasn't been for a while, not too far, and not where you stand
        SPOTS.forEach((s, i) => { if (i === now) return; const g = s.up ? s.up[0] : s.at, d = Math.hypot(g[0] - cat.x, g[1] - cat.z); let q = Math.min(6, n - seen[i]) - d * .22 + rand(0, 3); if (w && (s.at[0] < 5.7) === (w.x < 5.7)) q += 1.2; if (w && Math.hypot(g[0] - w.x, g[1] - w.z) < .6) q -= 20; if (q > score) { score = q; best = i; } });
        if (!n && score > -9) best = START.first;
        const s = SPOTS[best]; now = best; seen[best] = n++; cat.place_ = "to " + s.name;
        if (n > 1 && rnd_() < .3) { const m = pick(SPOTS.filter((q, i) => i !== best && !q.up)).at; if (Math.hypot(m[0] - cat.x, m[1] - cat.z) > .8) { yield* go(m[0], m[1]); yield* cat.to(STAND, .3); if (rnd_() < .5) { yield* cat.to(SIT, 1.1); yield* (rnd_() < .5 ? groom(rand(3, 5)) : lookAbout(rand(2, 5))); yield* cat.to(STAND, .9); } else yield* lookAbout(rand(1, 2.5)); } }
        if (s.up) yield* hopUp(s); else { yield* go(s.at[0], s.at[1], pick(s.face)); }
        cat.place_ = s.name; const what = pick(s.does); cat.doing = what;
        yield* rest(s, what === "sit" ? rand(7, 14) : what === "loaf" || what === "lie" ? rand(12, 24) : rand(18, 40), what);
        yield* rise(); cat.doing = "";
        if (s.down) yield* hopDown(s);
      }
    }
    function* asleep() {                                       // for visitors who ask for less motion: one nap, no walking
      const s = SPOTS[o.spot === undefined ? 2 : o.spot]; cat.x = s.at[0]; cat.z = s.at[1]; cat.y = level = s.y; cat.yaw = s.face[0]; cat.p.set(CURL); cat.settle[2] = 1; cat.place_ = s.name; cat.doing = "curl"; for (;;) yield;
    }
    return { life, asleep, go, rest, groom, stand: STAND, stretch: STRETCH, hopUp, hopDown, rise, spots: SPOTS, pose: POSE, setLevel: (y) => { level = y; } };
  }

  /* ---------- putting it in the room ---------- */
  const PROBE = { nx: 33, nz: 22, ny: 3, x0: .15, x1: 9.6, z0: -6.25, z1: -.15, y0: .10, y1: .80, max: 1.8 };
  function makeLight(b) {                                      // the light at any place, from the grid worked out in the room model
    const v = new Float32Array(b.length); for (let i = 0; i < b.length; i++) v[i] = b[i] * b[i] / 65025 * PROBE.max; const o = new Float32Array(18);
    return (x, y, z) => {
      const fx = clamp((x - PROBE.x0) / (PROBE.x1 - PROBE.x0), 0, 1) * (PROBE.nx - 1), fz = clamp((z - PROBE.z0) / (PROBE.z1 - PROBE.z0), 0, 1) * (PROBE.nz - 1), fy = clamp((y - PROBE.y0) / (PROBE.y1 - PROBE.y0), 0, 1) * (PROBE.ny - 1);
      const ix = Math.min(PROBE.nx - 2, fx | 0), iz = Math.min(PROBE.nz - 2, fz | 0), iy = Math.min(PROBE.ny - 2, fy | 0), a = fx - ix, c = fz - iz, e = fy - iy; o.fill(0);
      for (let k = 0; k < 8; k++) { const w = (k & 1 ? a : 1 - a) * (k & 2 ? c : 1 - c) * (k & 4 ? e : 1 - e); if (w <= 0) continue; const j = (((iy + (k >> 2)) * PROBE.nz + iz + (k >> 1 & 1)) * PROBE.nx + ix + (k & 1)) * 18; for (let q = 0; q < 18; q++) o[q] += w * v[j + q]; }
      return o;
    };
  }
  function unpack(buf, D) {                                    // the model file: sizes, then compressed blocks (made by model-src/cat/pack.js)
    const h = new Uint32Array(buf, 0, 11), u8 = new Uint8Array(buf), nv = h[1], ni = h[2], S = h[3]; if (h[0] !== 0x54414331) throw new Error("cat model"); let at = 44;
    const block = (n, size, len, tri) => { const o = new Uint8Array(n * size); D[tri ? "decodeIndexBuffer" : "decodeVertexBuffer"](o, n, size, u8.subarray(at, at + len)); at += len; return o; };
    const v = block(nv, S, h[4]), ix = block(ni, 2, h[5], true), g = new THREE.BufferGeometry(), I = (T, n) => new THREE.InterleavedBuffer(new T(v.buffer), n), A = (n, b, s, o, m) => g.setAttribute(n, new THREE.InterleavedBufferAttribute(b, s, o, m));
    const i16 = I(Int16Array, S / 2), i8 = I(Int8Array, S), u16 = I(Uint16Array, S / 2), u = I(Uint8Array, S);
    A("position", i16, 3, 0, true); A("normal", i8, 3, 8, true); A("uv", u16, 2, 6, true); A("bone", u, 4, 16, false); A("weight", u, 4, 20, true); A("info", u, 4, 24, true); g.setIndex(new THREE.BufferAttribute(new Uint16Array(ix.buffer), 1));
    const sets = [0, 1, 2, 3, 4].map((s) => { const b = new THREE.InterleavedBuffer(new Int8Array(block(nv, 8, h[6 + s]).buffer), 8); return [new THREE.InterleavedBufferAttribute(b, 3, 0, true), new THREE.InterleavedBufferAttribute(b, 3, 4, true)]; });
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 9); return { g, sets };
  }

  function build(o, model, coat, heights, room) {
    const { scene, camera } = o, lite = !!o.lite, still = !!o.still, { u, fur } = makeMaterials(coat, heights, lite), { g, sets } = model, cells = PROBE.nx * PROBE.nz * PROBE.ny * 18, light = makeLight(room.subarray(0, cells)), nav = makeNav(room.subarray(cells));
    const group = new THREE.Group(); group.name = "cat"; const off = () => {}, add_ = (geo, mat, order) => { const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.raycast = off; m.renderOrder = order; group.add(m); return m; };
    add_(g, fur, 0);
    /* contact shadow: how much of the open air above each floor point the cat's body covers */
    const spots_ = []; for (let i = 0; i < 16; i++) spots_.push(new THREE.Vector4(0, 0, 0, .001));
    const under = Object.assign({ body: { value: spots_ }, level: { value: 0 }, shade: { value: new THREE.Vector3(1, 1, 1) } }, { heights: u.heights, sun: u.sun, B: u.B, at: u.at, settle: u.settle, breath: u.breath, lid: u.lid });
    const onTop = `float here(vec2 p) { if (level < 0.05) return 1.0; vec2 g = vec2((p.x - ${MAP.x0.toFixed(3)}) / ${(MAP.w * MAP.s).toFixed(3)}, (p.y - ${MAP.z0.toFixed(3)}) / ${(MAP.h * MAP.s).toFixed(3)}); return smoothstep(0.075, 0.045, abs(texture2D(heights, g).g * 1.275 - level)); }`;
    const multiply = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.DstColorFactor, blendDst: THREE.ZeroFactor, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 };
    const pad = add_(new THREE.PlaneGeometry(1.3, 1.3).rotateX(-PI / 2), new THREE.ShaderMaterial(Object.assign({ uniforms: under,
      vertexShader: "varying vec3 vP; void main() { vec4 p = modelMatrix * vec4(position, 1.0); vP = p.xyz; gl_Position = projectionMatrix * viewMatrix * p; }",
      fragmentShader: `precision highp float; varying vec3 vP; uniform vec4 body[16]; uniform float level; uniform sampler2D heights; ${onTop}
        void main() { float open = 1.0; for (int i = 0; i < 16; i++) { vec3 d = body[i].xyz - vP; float h = max(d.y, body[i].w * 0.55), q = dot(d.xz, d.xz) + h * h; open *= 1.0 - min(0.9, body[i].w * body[i].w * h / (q * sqrt(q)) * 0.85); }
          float edge = smoothstep(0.62, 0.40, length(vP.xz - body[14].xz)); gl_FragColor = vec4(vec3(mix(1.0, pow(max(open, 0.02), 0.55), edge * here(vP.xz))), 1.0); }` }, multiply)), 1);
    /* the shadow the sun throws: the same cat pressed flat along the sunlight. Each point darkens once (stencil). */
    const attrs = o.renderer && o.renderer.getContext && o.renderer.getContext().getContextAttributes(), thrown = attrs && attrs.stencil ? add_(g, new THREE.ShaderMaterial(Object.assign({ uniforms: under, side: THREE.DoubleSide,
      stencilWrite: true, stencilRef: 1, stencilFunc: THREE.NotEqualStencilFunc, stencilZPass: THREE.ReplaceStencilOp,
      vertexShader: SKIN + "uniform vec3 sun; uniform float level; varying vec3 vP; void main() { vec3 n; skin(vP, n); vP += sun * ((vP.y - level) / -sun.y); vP.y = level + 0.004; gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0); }",
      fragmentShader: "precision highp float; varying vec3 vP; uniform float level; uniform vec3 shade;" + SUNLIT + onTop + "void main() { gl_FragColor = vec4(mix(vec3(1.0), shade, lit(vP) * here(vP.xz)), 1.0); }" }, multiply)), 2) : null;
    scene.add(group);

    const cat = makeCat(o.random || Math.random), pose_ = new Float32Array(NK), joints = []; let watchFor = 0;
    const look = { w: 0, p: 0, e: 0 }, timers = { blink: 2, ear: 3, flick: 2 }, idle = { blink: 9, earL: 0, earR: 0, flick: 0 };
    const life = makeLife(cat, nav, { visitor: o.visitor, spot: o.spot, meet: () => { cat.glance = null; watchFor = cat.rand(1.6, 4); } }), mind = o.script ? o.script(cat, life) : still ? life.asleep() : life.life(); mind.next();
    const cube = new Float32Array(18); let first = true, clock = 0; const ball = new THREE.Sphere(new THREE.Vector3(), .62), frus = new THREE.Frustum(), pm = new THREE.Matrix4(), sunRgb = new THREE.Vector3(1.592, 1.480, 1.273), cv = new THREE.Vector3();

    function tick(dt) {
      if (!still) clock += dt; mind.next(still ? 0 : dt);
      ball.center.set(cat.x, cat.y + .15, cat.z); frus.setFromProjectionMatrix(pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)); group.visible = frus.intersectsSphere(ball); if (!group.visible && !first) return;
      const p = pose_; p.set(cat.p); const awake = ramp(.15, .5, cat.p[K.lid]), down = cat.settle[2] + cat.settle[3];
      /* small things a living animal never stops doing */
      if (!still) {
        for (const k in timers) timers[k] -= dt; idle.blink += dt; idle.flick += dt;
        if (timers.blink < 0) { timers.blink = cat.rand(1.8, 6.5); idle.blink = 0; } if (timers.ear < 0) { timers.ear = cat.rand(1.5, 6); idle[cat.rand(0, 1) < .5 ? "earL" : "earR"] = cat.rand(-.5, .35); } if (timers.flick < 0) { timers.flick = cat.rand(2.5, 9); idle.flick = 0; }
        idle.earL *= Math.pow(.05, dt); idle.earR *= Math.pow(.05, dt); p[K.eL] += idle.earL; p[K.eR] += idle.earR;
        p[K.lid] *= 1 - ramp(0, .07, idle.blink) * ramp(.24, .12, idle.blink);
        const br = Math.sin(clock * (down > .5 || awake < .3 ? 1.9 : 2.9)); u.breath.value = (1 - cat.gait) * .5 * (br + 1); p[K.hy] += .0008 * br * (1 - cat.gait);
        const fl = ramp(0, .2, idle.flick) * ramp(1.1, .5, idle.flick) * Math.sin(idle.flick * 11), rest = 1 - cat.gait; for (let i = 3; i < 8; i++) p[K["t" + i + "w"]] += (.05 * Math.sin(clock * .9 - i * .5) + .10 * fl) * rest * (down > .5 ? .5 : 1);
      }
      /* turning the head to look at something, or at you */
      let ty = 0, tp = 0; watchFor -= dt; let T = cat.glance; if (!T && watchFor > 0) T = [camera.position.x, camera.position.y, camera.position.z];
      const head = solve.head ? [cat.x, cat.y + .28, cat.z] : [cat.x, .3, cat.z];
      if (T && down < .3) { const hd = cat.yaw + BACK.reduce((w, b, i) => i < 7 ? w + p[K[b + "w"]] : w, 0), a = turn(hd, Math.atan2(T[0] - head[0], T[2] - head[2])), far = Math.hypot(T[0] - head[0], T[2] - head[2]); if (Math.abs(a) < 2.3) { ty = clamp(a, -1.25, 1.25); tp = clamp(Math.atan2(T[1] - head[1], far), -.55, .75); } }
      const f = 1 - Math.pow(.012, dt); look.w += (ty - look.w) * f; look.p += (tp - look.p) * f; const a_ = awake * (1 - down);
      const by = (s, w, h) => { p[K[s + "w"]] += look.w * w * a_; p[K[s + "p"]] += look.p * h * a_; }; by("n", .18, .14); by("l", .20, .16); by("m", .22, .18); by("k", .40, .48); p[K.kr] -= look.w * look.p * .25 * a_;
      solve(p, u.B.value, joints); u.at.value.makeRotationY(cat.yaw).setPosition(cat.x, cat.y, cat.z); u.lid.value = clamp(p[K.lid], 0, 1);
      const s = cat.settle; let A = 0, B = 1; for (let i = 1; i < 5; i++) if (s[i] > s[A]) A = i; B = A === 0 ? 1 : 0; for (let i = 0; i < 5; i++) if (i !== A && s[i] > s[B]) B = i;
      if (g.userData.a !== A || g.userData.b !== B) { g.setAttribute("setA", sets[A][0]); g.setAttribute("setAn", sets[A][1]); g.setAttribute("setB", sets[B][0]); g.setAttribute("setBn", sets[B][1]); g.userData.a = A; g.userData.b = B; } u.settle.value.set(s[A], s[B]);
      /* light where it is */
      const L_ = light(cat.x, cat.y + .12, cat.z), k = first ? 1 : 1 - Math.pow(.002, dt); for (let i = 0; i < 18; i++) cube[i] += (L_[i] - cube[i]) * k; for (let i = 0; i < 6; i++) u.cube.value[i].set(cube[i * 3], cube[i * 3 + 1], cube[i * 3 + 2]);
      u.sunColor.value.copy(sunRgb); const level = cat.y > .05 ? (cat.moving ? cat.y : Math.max(cat.y, cat.floor(cat.x, cat.z))) : cat.floor(cat.x, cat.z); under.level.value = level; u.floorY.value = level;
      for (let i = 0; i < 3; i++) { const e = cube[6 + i], q = e / (e + sunRgb.getComponent(i) * .575); under.shade.value.setComponent(i, Math.pow(q, .4545)); }
      const c = Math.cos(cat.yaw), n = Math.sin(cat.yaw); joints.forEach((j, i) => { if (i < 16) spots_[i].set(cat.x + c * j[0] + n * j[2], cat.y + j[1], cat.z - n * j[0] + c * j[2], j[3]); });
      spots_[14].set(cat.x, level, cat.z, .0001); pad.position.set(cat.x, level + .005, cat.z); pad.updateMatrixWorld(); const near = clamp(1 - (cat.y - level) / .5, 0, 1); pad.visible = near > .05;
      if (thrown) { const rt = o.renderer.getRenderTarget && o.renderer.getRenderTarget(); thrown.visible = !(rt && !rt.stencilBuffer) && Math.abs(cat.y - level) < .3; }
      first = false;
    }
    return { tick, cat, group, life, look: u };
  }

  /* add({ scene, camera, renderer, lite, still, visitor }) -> { tick(dt) }. Loads by itself after the room is up; the room works without it. */
  window.StudioCat = { LOOK, SPOTS, POSES, NB, solve, build, unpack, add(o) {
    const base = o.path || "model/", q = o.lite ? "lite" : "full", get = (f) => fetch(base + f).then((r) => { if (!r.ok) throw new Error(f); return r.arrayBuffer(); });
    const tex = (f) => new Promise((ok, no) => new THREE.TextureLoader().load(base + f, ok, undefined, no)); let me = null;
    const gl = o.renderer.getContext(); if (gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS) < NB * 3 + 40) return { tick() {}, get cat() { return null; } };   // too many joints for a very old graphics chip
    Promise.all([get("cat-" + q + ".bin"), get("cat-room.bin"), tex("cat-" + q + ".webp"), tex("cat-room.png"), window.MeshoptDecoder.ready]).then((r) => {
      const [, , coat, map] = r; [coat, map].forEach((t) => { t.flipY = false; }); coat.anisotropy = o.lite ? 2 : 4;
      map.minFilter = map.magFilter = THREE.NearestFilter; map.generateMipmaps = false; me = build(o, unpack(r[0], window.MeshoptDecoder), coat, map, new Uint8Array(r[1]));
    }).catch((e) => { if (window.console) console.warn("The cat stayed home:", e); });
    return { tick(dt) { if (!me) return; try { me.tick(dt); } catch (e) { o.scene.remove(me.group); me = null; if (window.console) console.warn("The cat left:", e); } }, get cat() { return me; } };   // whatever happens to the cat, the room carries on
  } };
})();
