import fs from 'node:fs';
const a=Buffer.alloc(200000,65),p='qaplet-fs-26-blocks.tmp';let n=fs.openSync(p,'w+');
if(fs.writeSync(n,a,0,a.length,null)!==200000)throw new Error('native block became JS short write');
const b=Buffer.alloc(200000);if(fs.readSync(n,b,0,b.length,0)!==200000||b[199999]!==65)throw new Error('native block became JS short read');
fs.closeSync(n);if(fs.readFileSync(p).length!==200000)throw new Error('whole read length');
fs.writeFileSync(p,'before');n=fs.openSync(p,'r+');fs.readSync(n,Buffer.alloc(2),0,2,null);fs.writeSync(n,'X',-2,'utf8');const next=Buffer.alloc(1);fs.readSync(n,next,0,1,null);
if(next[0]!== (process.platform==='win32'?88:111))throw new Error('negative native position cursor');
fs.closeSync(n);if(fs.readFileSync(p,'utf8')!=='beXore')throw new Error('negative native position offset');
