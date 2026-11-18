import fs from 'node:fs';
const p='qaplet-fs-26-high-view.tmp',data=Buffer.from('ABC'),sentinel=new Error('sentinel');
fs.writeFileSync(p,'before');Object.defineProperty(data,'byteLength',{get(){throw sentinel;}});
try{fs.writeFileSync(p,data);throw new Error('metadata getter skipped');}catch(e){if(e!==sentinel)throw e;}
if(fs.readFileSync(p).length!==0)throw new Error('truncation rollback invented');
let count=0;const short=Buffer.from('XYZ');Object.defineProperty(short,'byteLength',{get(){count++;return 1;}});fs.writeFileSync(p,short);
if(fs.readFileSync(p,'utf8')!=='X'||count!==2)throw new Error('high-level public metadata extent');
