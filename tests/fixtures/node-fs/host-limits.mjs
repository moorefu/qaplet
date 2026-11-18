import fs from 'node:fs';
import {capture} from 'host:files';
function limit(fn){try{fn();}catch(e){if(e instanceof RangeError&&e.code==='ERR_QAPLET_LIMIT')return;throw e;}throw new Error('limit absent');}
const p='qaplet-fs-26-limits.tmp';fs.writeFileSync(p,'12345678');
limit(()=>fs.writeFileSync(p,'123456789'));
if(fs.readFileSync(p,'utf8')!=='12345678')throw new Error('precheck truncated file');
const a=fs.openSync(p,'r+'),b=fs.openSync(p,'r');
limit(()=>fs.openSync(p,'w'));limit(()=>fs.writeFileSync(p,'X'));
const numericWrite=process.platform==='win32'?0x301:0x241;
limit(()=>fs.openSync(p,numericWrite));limit(()=>fs.writeFileSync(p,'X',{flag:numericWrite}));
fs.closeSync(b);fs.closeSync(a);
if(fs.readFileSync(p,'utf8')!=='12345678')throw new Error('fd limit truncated file');
const n=fs.openSync(p,'r+');fs.writeSync(n,'Z',8,'ascii');
limit(()=>fs.readFileSync(n,'utf8'));fs.closeSync(n);
capture(1);
