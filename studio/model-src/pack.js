/* Shrinks the .glb files Blender wrote: numbers rounded to what the eye can tell apart (positions to 0.2 mm), then meshopt.
   node pack.js in_dir out_dir      (needs meshoptimizer) */
const fs = require("fs"), path = require("path"), [, , IN, OUT] = process.argv;
(async () => {
  const { MeshoptEncoder: E, MeshoptDecoder: D } = await import("meshoptimizer"); await E.ready;
  for (const f of fs.readdirSync(IN).filter((f) => f.endsWith(".glb"))) {
    const b = fs.readFileSync(path.join(IN, f)), jl = b.readUInt32LE(12), J = JSON.parse(b.slice(20, 20 + jl)), bin = b.slice(28 + jl);
    const N = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }, T = { 5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array, 5121: Uint8Array };
    const read = (i) => { const a = J.accessors[i], v = J.bufferViews[a.bufferView], n = a.count * N[a.type], A = T[a.componentType], o = (v.byteOffset || 0) + (a.byteOffset || 0); return new A(new Uint8Array(bin.subarray(o, o + n * A.BYTES_PER_ELEMENT)).buffer); };
    const out = { asset: { version: "2.0" }, extensionsUsed: ["KHR_mesh_quantization", "EXT_meshopt_compression"], extensionsRequired: ["KHR_mesh_quantization", "EXT_meshopt_compression"], scene: 0, scenes: [{ nodes: [] }], nodes: [], meshes: [], accessors: [], bufferViews: [], buffers: [] }; const chunks = []; let at = 0, raw = 0, tris = 0;
    const view = (data, count, size, mode, target) => { const e = mode === "TRIANGLES" ? E.encodeGltfBuffer(data, count, size, mode) : E.encodeGltfBuffer(data, count, size, mode); const pad = (4 - e.length % 4) % 4; chunks.push(Buffer.from(e), Buffer.alloc(pad)); out.bufferViews.push({ buffer: 1, byteOffset: raw, byteLength: count * size, ...(mode === "ATTRIBUTES" ? { byteStride: size } : {}), target, extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: at, byteLength: e.length, byteStride: size, count, mode } } }); at += e.length + pad; raw += count * size + (4 - count * size % 4) % 4; return out.bufferViews.length - 1; };
    for (const n of J.nodes) {
      if (n.mesh === undefined) continue; if (n.scale || n.rotation || n.translation || n.matrix) throw new Error("moved node " + n.name);
      const p = J.meshes[n.mesh].primitives; if (p.length !== 1) throw new Error("parts " + n.name); const a = p[0].attributes, P = read(a.POSITION), U = a.TEXCOORD_0 !== undefined ? read(a.TEXCOORD_0) : null, X = a._DETAIL !== undefined ? read(a._DETAIL) : null; let I = Uint32Array.from(read(p[0].indices));
      const nv = P.length / 3, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (let i = 0; i < P.length; i++) { const c = i % 3; lo[c] = Math.min(lo[c], P[i]); hi[c] = Math.max(hi[c], P[i]); }
      const mid = lo.map((v, i) => (v + hi[i]) / 2), s = Math.max(...hi.map((v, i) => v - lo[i])) / 2 || 1, small = /^(screen|pane|move)/.test(n.name), size = 8 + 4 + (X ? 4 : 0);
      const [re, un] = E.reorderMesh(I, true, true), V = new Uint8Array(un * size), dv = new DataView(V.buffer), q = (v) => Math.max(-32767, Math.min(32767, Math.round(v * 32767))), done = new Uint8Array(nv);
      for (let i = 0; i < nv; i++) { const j = re[i]; if (j === 0xffffffff) continue; const o = j * size; for (let c = 0; c < 3; c++) dv.setInt16(o + c * 2, q((P[i * 3 + c] - mid[c]) / s), true);
        if (U) { dv.setUint16(o + 8, Math.round(Math.min(1, Math.max(0, U[i * 2])) * 65535), true); dv.setUint16(o + 10, Math.round(Math.min(1, Math.max(0, U[i * 2 + 1])) * 65535), true); }
        if (X) { const x = Math.round(X[i]); dv.setUint8(o + 12, x & 15); dv.setUint8(o + 13, x >> 4 & 3); dv.setUint8(o + 14, x >> 6 & 127); dv.setUint8(o + 15, x >> 13); } }
      const bv = view(V, un, size, "ATTRIBUTES", 34962), wide = un > 65535, ix = wide ? I : Uint16Array.from(I), bi = view(new Uint8Array(ix.buffer), I.length, wide ? 4 : 2, "TRIANGLES", 34963), A = {}; tris += I.length / 3;
      const acc = (o) => { out.accessors.push(o); return out.accessors.length - 1; };
      A.POSITION = acc({ bufferView: bv, byteOffset: 0, componentType: 5122, normalized: true, count: un, type: "VEC3", min: lo.map((v, i) => q((v - mid[i]) / s)), max: hi.map((v, i) => q((v - mid[i]) / s)) });
      A.TEXCOORD_0 = acc({ bufferView: bv, byteOffset: 8, componentType: 5123, normalized: true, count: un, type: "VEC2" });
      if (X) A._DETAIL = acc({ bufferView: bv, byteOffset: 12, componentType: 5121, count: un, type: "VEC4" });
      out.meshes.push({ name: n.name, primitives: [{ attributes: A, indices: acc({ bufferView: bi, componentType: wide ? 5125 : 5123, count: I.length, type: "SCALAR" }) }] });
      out.nodes.push({ name: n.name, mesh: out.meshes.length - 1, translation: mid, scale: [s, s, s] }); out.scenes[0].nodes.push(out.nodes.length - 1);
    }
    out.buffers = [{ byteLength: at }, { byteLength: raw, extensions: { EXT_meshopt_compression: { fallback: true } } }];
    let js = Buffer.from(JSON.stringify(out)); js = Buffer.concat([js, Buffer.alloc((4 - js.length % 4) % 4, 32)]); const body = Buffer.concat(chunks), h = Buffer.alloc(20), c = Buffer.alloc(8);
    h.write("glTF", 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + body.length, 8); h.writeUInt32LE(js.length, 12); h.writeUInt32LE(0x4E4F534A, 16); c.writeUInt32LE(body.length, 0); c.writeUInt32LE(0x004E4942, 4);
    fs.writeFileSync(path.join(OUT, f), Buffer.concat([h, js, c, body])); console.log(f, Math.round(b.length / 1024) + " KB ->", Math.round((28 + js.length + body.length) / 1024) + " KB,", tris, "triangles");
  }
})().catch((e) => { console.error(e); process.exit(1); });
