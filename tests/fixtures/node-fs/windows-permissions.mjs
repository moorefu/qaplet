import fs from 'node:fs';import path from 'node:path';
const file='readonly-file.tmp';
for(const open of [()=>fs.openSync(file,'r+'),()=>fs.writeFileSync(file,'X'),()=>fs.appendFileSync(file,'X'),()=>fs.openSync(file,0x20000002),()=>fs.openSync(file,0x1002)]){
 let refused=false;
 try{open();}catch(e){if(e.constructor!==Error||e.code!=='EPERM'||e.errno!==-4048||e.syscall!=='open'||e.path!==path.resolve(file))throw e;refused=true;}
 if(!refused)throw new Error('readonly write admission unexpectedly succeeded');
 if(fs.readFileSync(file,'utf8')!=='seed')throw new Error('readonly refusal changed payload');
}
