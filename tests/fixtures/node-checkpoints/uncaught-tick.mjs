import {writeFileSync} from 'node:fs';
function forbidden(){writeFileSync(process.env.QAPLET_CHECKPOINT_FORBIDDEN,'ran');}
process.nextTick(()=>{process.nextTick(forbidden);Promise.resolve().then(forbidden);queueMicrotask(forbidden);throw new TypeError('uncaught checkpoint callback');});
process.nextTick(forbidden);
