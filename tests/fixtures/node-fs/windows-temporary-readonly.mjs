import fs from 'node:fs';
import pathModule from 'node:path';
if(process.platform==='win32'){
 for(const flags of [0x142,0x20000142]){
  const path=flags&0x20000000?'mapped-readonly-temporary.tmp':'readonly-temporary.tmp';
  let refused=false;
  try{fs.openSync(path,flags,0o444);}catch(e){if(e.constructor!==Error||e.code!=='EPERM'||e.errno!==-4048||e.syscall!=='open'||e.path!==pathModule.resolve(path))throw e;refused=true;}
  if(!refused)throw new Error('readonly temporary creation unexpectedly succeeded');
  try{fs.readFileSync(path);throw new Error('readonly temporary refusal created a file');}catch(e){if(e.code!=='ENOENT')throw e;}
 }
}
