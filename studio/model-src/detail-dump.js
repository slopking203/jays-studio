// Unpacks studio-full.glb and studio-lite.glb into plain position and index files for detail.py.
//   npm i three@0.128.0   (anywhere outside this repo; run with NODE_PATH pointing at its node_modules)
//   node detail-dump.js ../model geo
const fs = require("fs"), path = require("path"), vm = require("vm");
global.window = global; global.self = global; global.THREE = require("three");
const lib = path.join(path.dirname(require.resolve("three")), "../examples/js/");
["loaders/GLTFLoader.js", "libs/meshopt_decoder.js"].forEach((f) => vm.runInThisContext(fs.readFileSync(lib + f, "utf8")));
const [, , model, out] = process.argv;
fs.mkdirSync(out, { recursive: true });
["full", "lite"].forEach((q) => {
  const b = fs.readFileSync(path.join(model, "studio-" + q + ".glb")), loader = new THREE.GLTFLoader();
  loader.setMeshoptDecoder(MeshoptDecoder);
  loader.parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.length), "", (g) => {
    g.scene.updateMatrixWorld(true);
    g.scene.traverse((m) => {
      if (!m.isMesh || !m.name.startsWith(q + "_")) return;
      const p = m.geometry.attributes.position, v = new THREE.Vector3(), a = new Float32Array(p.count * 3);
      for (let i = 0; i < p.count; i++) v.fromBufferAttribute(p, i).multiplyScalar(p.normalized ? 1 / 32767 : 1).applyMatrix4(m.matrixWorld).toArray(a, i * 3);
      fs.writeFileSync(path.join(out, m.name + ".pos"), Buffer.from(a.buffer));
      fs.writeFileSync(path.join(out, m.name + ".idx"), Buffer.from(new Uint32Array(m.geometry.index.array).buffer));
    });
  }, (e) => { throw e; });
});
