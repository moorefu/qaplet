import fs from 'node:fs';import {capture} from 'host:files';
fs.writeFileSync('quota-delete-on-close.tmp','existing payload');
try{fs.openSync('quota-delete-on-close.tmp',0x20000040);throw new Error('expected section quota refusal');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
if(fs.readFileSync('quota-delete-on-close.tmp','utf8')!=='existing payload')throw new Error('recoverable quota refusal deleted or changed existing file');
fs.writeFileSync('windows-quota.tmp','safe');
try{fs.openSync('windows-quota.tmp',0x20000000);throw new Error('nonempty section quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
if(fs.readFileSync('windows-quota.tmp','utf8')!=='safe')throw new Error('nonempty refusal corrupted file');
const n=fs.openSync('single-empty.tmp',0x20000302);capture(n);fs.closeSync(n);capture(1);if(fs.readFileSync('single-empty.tmp').length!==0)throw new Error('empty file changed');
