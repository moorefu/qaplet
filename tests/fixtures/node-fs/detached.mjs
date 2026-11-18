import fs from 'node:fs';
const p='qaplet-fs-26-detached.tmp';
let ab=new ArrayBuffer(4),view=new Uint8Array(ab);ab.transfer();fs.writeFileSync(p,'before');
fs.writeFileSync(p,view);if(fs.readFileSync(p).length!==0)throw new Error('detached empty view did not truncate');
let n=fs.openSync(p,'r+');if(fs.writeSync(n,view,0,0,null)!==0)throw new Error('detached zero write');fs.closeSync(n);
ab=new ArrayBuffer(4);const dv=new DataView(ab);ab.transfer();fs.writeFileSync(p,'before');
try{fs.writeFileSync(p,dv);throw new Error('detached DataView absent');}catch(e){if(!(e instanceof TypeError))throw e;}
if(fs.readFileSync(p).length!==0)throw new Error('post-open DataView exception rolled back');
