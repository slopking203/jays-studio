// writes the bone positions of every pose in ../../cat.js to work/posed.json, for settle.py.  Needs: npm i three@0.128.0
const fs = require("fs"), path = require("path"); global.window = { THREE: require("three") };
(0, eval)(fs.readFileSync(path.join(__dirname, "../../cat.js"), "utf8")); const C = window.StudioCat, o = {};
for (const n in C.POSES) { const b = new Float32Array(C.NB * 12); C.solve(C.POSES[n], b, []); o[n] = Array.from(b); }
fs.writeFileSync("work/posed.json", JSON.stringify(o));
