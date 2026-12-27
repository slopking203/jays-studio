// arrays -> meshopt-compressed .bin:  [magic, vertices, indices, stride, bytes of each block x7] then the blocks: vertices, triangles, five settled poses
const fs=require('fs');(async()=>{const {MeshoptEncoder:E}=await import('meshoptimizer');await E.ready;
for(const q of ['full','lite']){let v=new Uint8Array(fs.readFileSync('work/'+q+'.v')),i=new Uint32Array(new Uint8Array(fs.readFileSync('work/'+q+'.i')).buffer);const S=28,n=v.length/S;
const [re,u]=E.reorderMesh(i,true,true);const w=new Uint8Array(u*S);for(let k=0;k<n;k++)if(re[k]!==0xffffffff)w.set(v.subarray(k*S,k*S+S),re[k]*S);
const blocks=[E.encodeVertexBuffer(w,u,S),E.encodeIndexBuffer(new Uint8Array(new Uint16Array(i).buffer),i.length,2)];
for(let s=0;s<5;s++){const d=new Uint8Array(fs.readFileSync('work/'+q+'.s'+s)),o=new Uint8Array(u*8);for(let k=0;k<n;k++)if(re[k]!==0xffffffff)o.set(d.subarray(k*8,k*8+8),re[k]*8);blocks.push(E.encodeVertexBuffer(o,u,8))}
const h=new Uint32Array([0x54414331,u,i.length,S,...blocks.map(b=>b.length)]);const o=Buffer.concat([Buffer.from(h.buffer),...blocks.map(b=>Buffer.from(b))]);fs.writeFileSync(process.argv[2]+'/cat-'+q+'.bin',o);console.log(q,u,i.length/3,blocks.map(b=>b.length).join(' '),'->',o.length)}})();
