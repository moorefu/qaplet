import fs from 'node:fs';import {capture} from 'host:files';
fs.writeFileSync('temporary-empty.tmp','');fs.writeFileSync('temporary-nonempty.tmp','seed');
for(const path of ['temporary-empty.tmp','temporary-nonempty.tmp','temporary-created.tmp']){
 const n=fs.openSync(path,0x20000142);capture(n);fs.closeSync(n);capture(1);
 try{fs.readFileSync(path);throw new Error('temporary file was retained');}catch(e){if(e.code!=='ENOENT')throw e;}
}
