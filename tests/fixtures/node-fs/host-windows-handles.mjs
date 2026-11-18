import fs from 'node:fs';import {capture} from 'host:files';
fs.writeFileSync('quota-delete-on-close.tmp','existing payload');
try{fs.openSync('quota-delete-on-close.tmp',0x20000040);throw new Error('expected section quota refusal');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
if(fs.readFileSync('quota-delete-on-close.tmp','utf8')!=='existing payload')throw new Error('recoverable quota refusal deleted or changed existing file');
for(const [path,flags] of [['quota-delete-on-close.tmp',0x20000342],['quota-new-temporary.tmp',0x20000142]]){
 try{fs.openSync(path,flags);throw new Error('expected temporary reopen quota refusal');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
 if(path==='quota-delete-on-close.tmp'){if(fs.readFileSync(path,'utf8')!=='existing payload')throw new Error('quota refusal truncated existing file');}
 else{try{fs.readFileSync(path);throw new Error('quota refusal created a file');}catch(e){if(e.code!=='ENOENT')throw e;}}
}
fs.writeFileSync('windows-quota.tmp','safe');
try{fs.openSync('windows-quota.tmp',0x20000000);throw new Error('nonempty section quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
if(fs.readFileSync('windows-quota.tmp','utf8')!=='safe')throw new Error('nonempty refusal corrupted file');
const n=fs.openSync('single-empty.tmp',0x20000302);capture(n);fs.closeSync(n);capture(1);if(fs.readFileSync('single-empty.tmp').length!==0)throw new Error('empty file changed');
fs.writeFileSync('single-temporary.tmp','seed');const temporary=fs.openSync('single-temporary.tmp',0x42);fs.closeSync(temporary);
try{fs.readFileSync('single-temporary.tmp');throw new Error('one-slot temporary was retained');}catch(e){if(e.code!=='ENOENT')throw e;}
