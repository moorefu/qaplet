import {writeFileSync} from 'node:fs';
function forbidden(){writeFileSync(process.env.QAPLET_CHECKPOINT_FORBIDDEN,'ran');}
queueMicrotask(()=>{process.nextTick(forbidden);Promise.resolve().then(forbidden);queueMicrotask(forbidden);throw new TypeError('uncaught checkpoint callback');});
queueMicrotask(forbidden);
