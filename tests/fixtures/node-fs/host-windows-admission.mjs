import fs from 'node:fs';import {capture} from 'host:files';
fs.writeFileSync('temporary-empty.tmp','');fs.writeFileSync('temporary-nonempty.tmp','seed');fs.writeFileSync('reservation-blocker.tmp','safe');
for(const path of ['temporary-empty.tmp','temporary-nonempty.tmp','temporary-created.tmp']){
 const n=fs.openSync(path,0x20000142);capture(n);
 if(path==='temporary-empty.tmp'){
  const blocker=fs.openSync('reservation-blocker.tmp','r');
  try{fs.writeSync(n,'X');throw new Error('empty temporary growth quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
  if(fs.readFileSync(n).length!==0)throw new Error('growth refusal changed temporary file');
  fs.closeSync(blocker);if(fs.writeSync(n,'X')!==1)throw new Error('fresh growth admission did not recover');
 }
 fs.closeSync(n);capture(1);
 try{fs.readFileSync(path);throw new Error('temporary file was retained');}catch(e){if(e.code!=='ENOENT')throw e;}
}
