import fs from 'node:fs';import {capture} from 'host:files';
fs.writeFileSync('blocker.tmp','safe');const blocker=fs.openSync('blocker.tmp','r'),n=fs.openSync('growth-quota.tmp',0x20000302);capture(n);
try{fs.writeSync(n,'X');throw new Error('section growth quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
if(fs.readFileSync(n).length!==0)throw new Error('quota refusal grew file');fs.closeSync(blocker);capture(n);if(fs.writeSync(n,'X')!==1)throw new Error('growth did not recover');capture(n);fs.closeSync(n);capture(1);if(fs.readFileSync('growth-quota.tmp','utf8')!=='X')throw new Error('recovered growth contents');
